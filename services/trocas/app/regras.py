"""Regras da troca: proposta, negociação, recebimento e crédito.

Status:
  enviada → em_analise            um administrador abriu a proposta
  enviada | em_analise → aceita | recusada | contraproposta        (administrador)
  contraproposta → aceita | recusada | em_analise                  (usuário; em_analise
                                   quando ele responde com outra contraproposta)
  aceita → recebida               o livro chegou; o crédito é liberado
  recebida → concluida            crédito: na hora; livro do acervo: quando o usuário
                                   finaliza a compra dele (serviço de pedidos)
  enviada → cancelada             pelo usuário, antes de algum administrador abrir
  aceita → cancelada              pelo administrador, se o livro não chegar

Concorrência: cada mudança é um UPDATE condicional ("somente se o status ainda
for o lido"). Se dois administradores decidirem a mesma proposta ao mesmo
tempo, só a primeira decisão vale; a segunda recebe 409 com o nome de quem decidiu.
"""

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import eventos, frete, fotos
from . import redis_cliente as rc
from .config import config
from .esquemas import CatalogoEntrada, Oferta, PropostaEntrada, RespostaAdmin, RespostaUsuario
from .modelos import Credito, Endereco, MensagemTroca, MovimentoCredito, Produto, Troca

TIPOS_LIVRO = {"livro_novo", "livro_usado", "independente"}
ABERTAS = ("enviada", "em_analise", "contraproposta")
ROTULOS = {
    "enviada": "Enviada", "em_analise": "Em análise", "contraproposta": "Contraproposta",
    "aceita": "Aceita", "recusada": "Recusada", "recebida": "Recebida",
    "concluida": "Concluída", "cancelada": "Cancelada",
}


# ---- Apoio ----------------------------------------------------------------

async def carregar(sessao: AsyncSession, troca_id: int) -> Troca | None:
    return await sessao.get(Troca, troca_id, populate_existing=True)


async def carregar_do_usuario(sessao: AsyncSession, troca_id: int, usuario_id: int) -> Troca:
    troca = await carregar(sessao, troca_id)
    if troca is None or troca.usuario_id != usuario_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proposta não encontrada.")
    return troca


async def carregar_admin(sessao: AsyncSession, troca_id: int) -> Troca:
    troca = await carregar(sessao, troca_id)
    if troca is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proposta não encontrada.")
    return troca


async def _mudar(sessao: AsyncSession, troca_id: int, de: tuple, para: str, **valores) -> bool:
    """UPDATE condicional: só muda se a troca ainda estiver num dos status esperados."""
    resultado = await sessao.execute(
        update(Troca)
        .where(Troca.id == troca_id, Troca.status.in_(de))
        .values(status=para, **valores)
        .execution_options(synchronize_session=False)
    )
    return resultado.rowcount == 1


async def _conflito(sessao: AsyncSession, troca_id: int) -> HTTPException:
    """Mensagem para quem tentou decidir uma proposta que já mudou."""
    await sessao.rollback()
    troca = await carregar(sessao, troca_id)
    ultima = await sessao.scalar(
        select(MensagemTroca)
        .where(MensagemTroca.troca_id == troca_id, MensagemTroca.autor != "sistema")
        .order_by(MensagemTroca.id.desc())
        .limit(1)
        .execution_options(populate_existing=True)
    )
    if ultima is not None and ultima.autor == "admin" and ultima.acao != "em_analise":
        texto = f"Esta proposta já foi avaliada por {ultima.autor_nome}."
    else:
        texto = f"A proposta está como \"{ROTULOS[troca.status]}\" e não aceita esta ação."
    return HTTPException(status.HTTP_409_CONFLICT, texto)


def _mensagem(sessao, troca, autor: str, pessoa: dict | None, acao: str, novo_status: str,
              mensagem: str | None = None, oferta: dict | None = None) -> None:
    sessao.add(MensagemTroca(
        troca_id=troca.id, autor=autor,
        autor_id=pessoa["id"] if pessoa else None,
        autor_nome=pessoa.get("nome") if pessoa else None,
        acao=acao, status=novo_status, mensagem=mensagem, oferta=oferta,
    ))


def _evento(sessao, tipo: str, troca: Troca, novo_status: str, **extra) -> None:
    eventos.registrar(sessao, tipo, {
        "troca_id": troca.id,
        "usuario_id": troca.usuario_id,
        "usuario_nome": troca.usuario_nome,
        "titulo": troca.titulo,
        "status": novo_status,
        **extra,
    })


def _termos(troca: Troca, oferta: Oferta | None) -> dict:
    """Termos atuais da troca, com as mudanças da nova oferta."""
    termos = {
        "retorno": troca.retorno,
        "produto_id": troca.produto_id,
        "valor_credito": troca.valor_credito,
    }
    if oferta is not None:
        termos["retorno"] = oferta.retorno
        termos["produto_id"] = oferta.produto_id
        if oferta.valor_credito is not None:
            termos["valor_credito"] = oferta.valor_credito
    return termos


def _oferta_json(termos: dict, produto_titulo: str | None) -> dict:
    valor = termos.get("valor_credito")
    return {
        "retorno": termos["retorno"],
        "produto_id": termos.get("produto_id"),
        "produto_titulo": produto_titulo,
        "valor_credito": float(valor) if valor is not None else None,
    }


async def validar_produto(sessao: AsyncSession, produto_id: int, usuario_id: int) -> Produto:
    """O livro pedido em troca precisa existir, ser livro e estar disponível."""
    produto = await sessao.get(Produto, produto_id, populate_existing=True)
    if produto is None or produto.tipo not in TIPOS_LIVRO:
        raise HTTPException(422, "Escolha um livro do acervo.")
    if produto.estoque <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este livro não está mais disponível.")
    dono = await rc.dono_da_reserva(produto_id)
    if dono is not None and dono != str(usuario_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Este livro está reservado por outro leitor no momento.")
    return produto


async def _titulo_produto(sessao, termos: dict, usuario_id: int) -> str | None:
    if termos["retorno"] != "item":
        return None
    return (await validar_produto(sessao, termos["produto_id"], usuario_id)).titulo


# ---- Proposta do usuário --------------------------------------------------

async def criar_proposta(sessao: AsyncSession, usuario: dict, entrada: PropostaEntrada) -> Troca:
    abertas = await sessao.scalar(
        select(func.count()).select_from(Troca)
        .where(Troca.usuario_id == usuario["id"], Troca.status.in_(ABERTAS))
    )
    if abertas >= config.limite_propostas:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Você já tem {config.limite_propostas} propostas em análise. Aguarde a resposta do sebo.",
        )

    endereco = await sessao.get(Endereco, entrada.endereco_id)
    if endereco is None or endereco.usuario_id != usuario["id"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Endereço não encontrado.")
    for foto in entrada.fotos:
        if not fotos.existe(foto):
            raise HTTPException(422, "Uma das fotos não foi encontrada.")

    termos = {"retorno": entrada.retorno, "produto_id": entrada.produto_id, "valor_credito": None}
    produto_titulo = await _titulo_produto(sessao, termos, usuario["id"])
    valor_frete, _ = frete.calcular(endereco.cidade, endereco.uf)

    troca = Troca(
        usuario_id=usuario["id"],
        usuario_nome=usuario.get("nome") or "",
        titulo=entrada.titulo, autor=entrada.autor, estado=entrada.estado,
        selos=entrada.selos, fotos=entrada.fotos, historia=entrada.historia or None,
        endereco={c: getattr(endereco, c) for c in ("cidade", "uf", "cep")},
        frete_envio=valor_frete,
        retorno=entrada.retorno, produto_id=entrada.produto_id, produto_titulo=produto_titulo,
        status="enviada",
    )
    sessao.add(troca)
    await sessao.flush()
    _mensagem(sessao, troca, "usuario", usuario, "proposta", "enviada",
              entrada.mensagem or None, _oferta_json(termos, produto_titulo))
    _evento(sessao, "troca.enviada", troca, "enviada", destinatario="admins")
    await sessao.commit()
    return await carregar(sessao, troca.id)


async def cancelar_pelo_usuario(sessao: AsyncSession, troca_id: int, usuario: dict) -> Troca:
    troca = await carregar_do_usuario(sessao, troca_id, usuario["id"])
    if not await _mudar(sessao, troca.id, ("enviada",), "cancelada"):
        await sessao.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "O sebo já começou a avaliar esta proposta; ela não pode mais ser cancelada.",
        )
    _mensagem(sessao, troca, "usuario", usuario, "cancelamento", "cancelada")
    _evento(sessao, "troca.cancelada", troca, "cancelada", destinatario="admins")
    await sessao.commit()
    return await carregar(sessao, troca.id)


# ---- Decisões (administrador e usuário) -----------------------------------

async def _aceitar(sessao, troca: Troca, de: tuple, autor: str, pessoa: dict,
                   termos: dict, mensagem: str | None) -> None:
    if termos["valor_credito"] is None:
        if autor == "admin":
            raise HTTPException(422, "Informe o valor do crédito para aceitar.")
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A contraproposta ainda não tem valor de crédito. Responda com uma contraproposta.",
        )
    produto_titulo = await _titulo_produto(sessao, termos, troca.usuario_id)
    if not await _mudar(sessao, troca.id, de, "aceita",
                        retorno=termos["retorno"], produto_id=termos["produto_id"],
                        produto_titulo=produto_titulo, valor_credito=termos["valor_credito"]):
        raise await _conflito(sessao, troca.id)

    item = termos["retorno"] == "item"
    if item and not await rc.reservar_para_troca(troca.usuario_id, termos["produto_id"]):
        await sessao.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "O livro pedido acabou de ser reservado por outro leitor. Faça uma contraproposta.",
        )
    oferta = _oferta_json(termos, produto_titulo)
    _mensagem(sessao, troca, autor, pessoa, "aceite", "aceita", mensagem, oferta)
    _evento(sessao, "troca.aceita", troca, "aceita", destinatario="usuario" if autor == "admin" else "admins",
            autor_nome=pessoa.get("nome"), oferta=oferta)
    try:
        await sessao.commit()
    except Exception:
        if item:
            await rc.liberar(troca.usuario_id, termos["produto_id"])
        raise


async def _recusar(sessao, troca: Troca, de: tuple, autor: str, pessoa: dict, mensagem: str | None) -> None:
    if not await _mudar(sessao, troca.id, de, "recusada"):
        raise await _conflito(sessao, troca.id)
    _mensagem(sessao, troca, autor, pessoa, "recusa", "recusada", mensagem)
    _evento(sessao, "troca.recusada", troca, "recusada", destinatario="usuario" if autor == "admin" else "admins",
            autor_nome=pessoa.get("nome"), mensagem=mensagem)
    await sessao.commit()


async def _contrapropor(sessao, troca: Troca, de: tuple, para: str, autor: str, pessoa: dict,
                        oferta: Oferta | None, mensagem: str) -> None:
    termos = _termos(troca, oferta)
    produto_titulo = await _titulo_produto(sessao, termos, troca.usuario_id)
    if not await _mudar(sessao, troca.id, de, para,
                        retorno=termos["retorno"], produto_id=termos["produto_id"],
                        produto_titulo=produto_titulo, valor_credito=termos["valor_credito"]):
        raise await _conflito(sessao, troca.id)
    oferta_json = _oferta_json(termos, produto_titulo)
    _mensagem(sessao, troca, autor, pessoa, "contraproposta", para, mensagem, oferta_json)
    tipo = "troca.contraproposta" if autor == "admin" else "troca.contraproposta_usuario"
    _evento(sessao, tipo, troca, para, destinatario="usuario" if autor == "admin" else "admins",
            autor_nome=pessoa.get("nome"), mensagem=mensagem, oferta=oferta_json)
    await sessao.commit()


async def abrir_para_analise(sessao: AsyncSession, troca_id: int, admin: dict) -> Troca:
    """O primeiro administrador que abre a proposta a coloca "Em análise"."""
    troca = await carregar_admin(sessao, troca_id)
    if troca.status == "enviada":
        if await _mudar(sessao, troca.id, ("enviada",), "em_analise"):
            _mensagem(sessao, troca, "admin", admin, "em_analise", "em_analise")
            _evento(sessao, "troca.em_analise", troca, "em_analise", destinatario="usuario",
                    autor_nome=admin.get("nome"))
            await sessao.commit()
        else:
            await sessao.rollback()
        troca = await carregar(sessao, troca_id)
    return troca


async def responder_admin(sessao: AsyncSession, troca_id: int, admin: dict, entrada: RespostaAdmin) -> Troca:
    troca = await carregar_admin(sessao, troca_id)
    de = ("enviada", "em_analise")
    if troca.status not in de:
        raise await _conflito(sessao, troca.id)
    if entrada.acao == "aceitar":
        termos = _termos(troca, entrada.oferta)
        if entrada.valor_credito is not None:
            termos["valor_credito"] = entrada.valor_credito
        await _aceitar(sessao, troca, de, "admin", admin, termos, entrada.mensagem)
    elif entrada.acao == "recusar":
        await _recusar(sessao, troca, de, "admin", admin, entrada.mensagem)
    else:
        await _contrapropor(sessao, troca, de, "contraproposta", "admin", admin, entrada.oferta, entrada.mensagem)
    return await carregar(sessao, troca_id)


async def responder_usuario(sessao: AsyncSession, troca_id: int, usuario: dict, entrada: RespostaUsuario) -> Troca:
    troca = await carregar_do_usuario(sessao, troca_id, usuario["id"])
    de = ("contraproposta",)
    if troca.status not in de:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A proposta está como \"{ROTULOS[troca.status]}\"; não há contraproposta para responder.",
        )
    if entrada.acao == "aceitar":
        await _aceitar(sessao, troca, de, "usuario", usuario, _termos(troca, None), entrada.mensagem)
    elif entrada.acao == "recusar":
        await _recusar(sessao, troca, de, "usuario", usuario, entrada.mensagem)
    else:
        # A resposta com nova contraproposta volta para a análise do sebo
        await _contrapropor(sessao, troca, de, "em_analise", "usuario", usuario, entrada.oferta, entrada.mensagem)
    return await carregar(sessao, troca_id)


async def cancelar_pelo_admin(sessao: AsyncSession, troca_id: int, admin: dict, mensagem: str | None) -> Troca:
    """Encerra uma troca aceita cujo livro não chegou, liberando o livro reservado."""
    troca = await carregar_admin(sessao, troca_id)
    if not await _mudar(sessao, troca.id, ("aceita",), "cancelada"):
        raise await _conflito(sessao, troca.id)
    _mensagem(sessao, troca, "admin", admin, "cancelamento", "cancelada", mensagem)
    _evento(sessao, "troca.cancelada", troca, "cancelada", destinatario="usuario",
            autor_nome=admin.get("nome"), mensagem=mensagem)
    await sessao.commit()
    if troca.retorno == "item" and troca.produto_id:
        await rc.liberar(troca.usuario_id, troca.produto_id)
    return await carregar(sessao, troca_id)


# ---- Recebimento e crédito ------------------------------------------------

async def creditar(sessao: AsyncSession, usuario_id: int, valor: Decimal, troca_id: int, descricao: str) -> None:
    resultado = await sessao.execute(
        update(Credito).where(Credito.usuario_id == usuario_id)
        .values(saldo=Credito.saldo + valor)
        .execution_options(synchronize_session=False)
    )
    if resultado.rowcount == 0:
        sessao.add(Credito(usuario_id=usuario_id, saldo=valor))
    sessao.add(MovimentoCredito(
        usuario_id=usuario_id, valor=valor, origem="troca", referencia_id=troca_id, descricao=descricao,
    ))


async def receber(sessao: AsyncSession, troca_id: int, admin: dict) -> Troca:
    """Marca o livro como recebido e libera o crédito: valor do livro + frete pago."""
    troca = await carregar_admin(sessao, troca_id)
    if not await _mudar(sessao, troca.id, ("aceita",), "recebida"):
        raise await _conflito(sessao, troca.id)

    valor = troca.valor_credito + troca.frete_envio
    await creditar(
        sessao, troca.usuario_id, valor, troca.id,
        f"Troca #{troca.id}: {troca.titulo} (livro R$ {troca.valor_credito:.2f} + frete R$ {troca.frete_envio:.2f})",
    )
    _mensagem(sessao, troca, "admin", admin, "recebimento", "recebida")
    _evento(sessao, "troca.recebida", troca, "recebida", destinatario="usuario", autor_nome=admin.get("nome"))
    eventos.registrar(sessao, "credito.liberado", {
        "usuario_id": troca.usuario_id, "troca_id": troca.id, "valor": float(valor),
    })

    if troca.retorno == "credito":
        await _mudar(sessao, troca.id, ("recebida",), "concluida")
        _mensagem(sessao, troca, "sistema", None, "conclusao", "concluida",
                  f"Crédito de R$ {valor:.2f} disponível em Minha conta.")
        _evento(sessao, "troca.concluida", troca, "concluida", destinatario="usuario")
    await sessao.commit()
    return await carregar(sessao, troca_id)


async def adicionar_ao_catalogo(sessao: AsyncSession, troca_id: int, admin: dict, entrada: CatalogoEntrada) -> Troca:
    """Cadastra o livro recebido como novo exemplar do acervo."""
    troca = await carregar_admin(sessao, troca_id)
    if troca.status not in ("recebida", "concluida"):
        raise HTTPException(status.HTTP_409_CONFLICT, "O livro ainda não foi recebido pelo sebo.")
    produto = Produto(
        titulo=troca.titulo, autor=troca.autor, tipo="livro_usado", genero=entrada.genero,
        preco=entrada.preco, estado=troca.estado, descricao=entrada.descricao,
        historia=troca.historia, selos=troca.selos, fotos=troca.fotos,
        exemplar_unico=True, estoque=1,
    )
    sessao.add(produto)
    await sessao.flush()
    resultado = await sessao.execute(
        update(Troca).where(Troca.id == troca.id, Troca.produto_criado_id.is_(None))
        .values(produto_criado_id=produto.id)
        .execution_options(synchronize_session=False)
    )
    if resultado.rowcount != 1:
        await sessao.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Este livro já foi adicionado ao catálogo.")
    _mensagem(sessao, troca, "admin", admin, "catalogo", troca.status,
              f"Livro adicionado ao acervo (produto #{produto.id}).")
    eventos.registrar(sessao, "produto.cadastrado", {
        "produto_id": produto.id, "titulo": produto.titulo, "autor": produto.autor, "tipo": produto.tipo,
    })
    await sessao.commit()
    await rc.invalidar_catalogo()
    return await carregar(sessao, troca_id)
