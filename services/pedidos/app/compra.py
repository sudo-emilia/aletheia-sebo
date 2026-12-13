"""Finalização da compra e mudança de status do pedido.

Controle de concorrência em duas camadas:
1. Redis: a reserva do exemplar único é um lock. Só o dono da reserva chega
   à compra; uma reserva vencida é retomada se o exemplar estiver livre.
2. MySQL: a baixa do estoque é um UPDATE condicional dentro de uma transação
   (estoque = estoque - n somente se estoque >= n). Se dois pedidos chegarem
   juntos ao banco, o InnoDB executa um de cada vez e o segundo não encontra
   estoque: a transação dele é desfeita e nenhum item é vendido duas vezes.

O crédito de troca usado no pedido sai na mesma transação, também com UPDATE
condicional (saldo = saldo - x somente se saldo >= x). Os eventos do pedido
são gravados em `eventos_saida` nessa transação e publicados no RabbitMQ pelo
retransmissor do serviço de trocas.
"""

import logging
from decimal import Decimal

from fastapi import HTTPException, status
from redis.exceptions import RedisError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import carrinho, frete
from . import redis_cliente as rc
from .esquemas import PagamentoEntrada, PedidoEntrada
from .modelos import (
    Credito,
    Endereco,
    EventoSaida,
    HistoricoStatus,
    ItemPedido,
    MensagemTroca,
    MovimentoCredito,
    Pedido,
    Produto,
    Troca,
)

log = logging.getLogger("uvicorn.error")

ROTULOS = {"pago": "Pago", "separando": "Separando", "enviado": "Enviado"}
PROXIMO_STATUS = {"pago": "separando", "separando": "enviado"}
CARTAO_RECUSADO = "0002"  # final do cartão de teste recusado


def _conflito(itens: list[dict]) -> HTTPException:
    return HTTPException(
        status.HTTP_409_CONFLICT,
        {"mensagem": "Alguns itens do carrinho não estão mais disponíveis.", "itens": itens},
    )


def _pagamento_aprovado(pagamento: PagamentoEntrada) -> bool:
    """Pagamento simulado: Pix aprova; cartão terminado em 0002 é recusado."""
    return not (pagamento.metodo == "cartao" and pagamento.numero_cartao.endswith(CARTAO_RECUSADO))


def endereco_para_pedido(endereco: Endereco) -> dict:
    campos = ("destinatario", "telefone", "cep", "logradouro", "numero",
              "complemento", "bairro", "cidade", "uf")
    return {c: getattr(endereco, c) for c in campos}


async def finalizar(
    usuario_id: int, entrada: PedidoEntrada, sessao: AsyncSession
) -> Pedido:
    # Trava contra o mesmo pedido enviado duas vezes (clique duplo, duas abas)
    if not await rc.redis.set(rc.chave_checkout(usuario_id), "1", nx=True, ex=30):
        raise HTTPException(status.HTTP_409_CONFLICT, "Seu pedido já está sendo processado.")
    try:
        pedido = await _finalizar(usuario_id, entrada, sessao)
    finally:
        await rc.redis.delete(rc.chave_checkout(usuario_id))

    # Pedido gravado: libera as reservas, esvazia o carrinho e atualiza o catálogo
    produtos = [item.produto_id for item in pedido.itens]
    try:
        await rc.liberar(usuario_id, produtos, inclusive_trocas=True)
        await rc.esvaziar(usuario_id)
        await rc.invalidar_catalogo(produtos)
    except RedisError as erro:
        # As chaves expiram sozinhas; o pedido já está confirmado no MySQL
        log.warning("Limpeza do carrinho após o pedido %s falhou: %s", pedido.id, erro)
    return pedido


async def _finalizar(usuario_id: int, entrada: PedidoEntrada, sessao: AsyncSession) -> Pedido:
    itens = await rc.itens(usuario_id)
    if not itens:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Seu carrinho está vazio.")

    endereco = await sessao.get(Endereco, entrada.endereco_id)
    if endereco is None or endereco.usuario_id != usuario_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Endereço não encontrado.")

    # 1. Redis: garante a reserva de cada exemplar único (renova ou retoma)
    produtos = await carrinho.buscar_produtos(sessao, itens)
    exemplares = [p for p in carrinho.exemplares_unicos(itens, produtos) if produtos[p].estoque > 0]
    reservas = await rc.reservar(usuario_id, exemplares)
    trocas = await carrinho.trocas_do_usuario(sessao, usuario_id, itens)

    problemas = []
    for produto_id, quantidade in itens.items():
        produto = produtos.get(produto_id)
        dono = str(usuario_id) if reservas.get(produto_id) else "outro"
        situacao, mensagem = carrinho.situacao_item(
            usuario_id, produto, quantidade, dono, trocas.get(produto_id)
        )
        if situacao not in carrinho.COMPRAVEIS:
            problemas.append({
                "produto_id": produto_id,
                "titulo": produto.titulo if produto else None,
                "situacao": situacao,
                "mensagem": mensagem,
            })
    if problemas:
        raise _conflito(problemas)

    # Valores: subtotal + frete, menos o crédito de troca (se o usuário escolheu usar)
    subtotal = sum((produtos[p].preco * q for p, q in itens.items()), Decimal("0"))
    valor_frete, _ = frete.calcular(endereco.cidade, endereco.uf)
    total = subtotal + valor_frete
    credito = Decimal("0")
    if entrada.usar_credito:
        saldo = await sessao.scalar(
            select(Credito.saldo).where(Credito.usuario_id == usuario_id)
            .execution_options(populate_existing=True)
        )
        credito = min(saldo or Decimal("0"), total)
    a_pagar = total - credito
    if a_pagar > 0 and entrada.pagamento is None:
        raise HTTPException(422, "Escolha a forma de pagamento.")

    # 2. MySQL: baixa condicional do estoque, tudo na mesma transação
    for produto_id, quantidade in itens.items():
        resultado = await sessao.execute(
            update(Produto)
            .where(Produto.id == produto_id, Produto.estoque >= quantidade)
            .values(estoque=Produto.estoque - quantidade)
            .execution_options(synchronize_session=False)
        )
        if resultado.rowcount != 1:
            # Dados lidos antes do rollback, que descarta o estado dos objetos da sessão
            produto = produtos[produto_id]
            situacao = "vendido" if produto.exemplar_unico else "esgotado"
            item = {
                "produto_id": produto_id,
                "titulo": produto.titulo,
                "situacao": situacao,
                "mensagem": carrinho.MENSAGENS[situacao],
            }
            await sessao.rollback()
            raise _conflito([item])

    # Uso do crédito, na mesma transação
    if credito > 0:
        resultado = await sessao.execute(
            update(Credito)
            .where(Credito.usuario_id == usuario_id, Credito.saldo >= credito)
            .values(saldo=Credito.saldo - credito)
            .execution_options(synchronize_session=False)
        )
        if resultado.rowcount != 1:
            await sessao.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "Seu saldo de crédito mudou. Confira e tente de novo.")

    # 3. Pagamento simulado: se recusado, a transação é desfeita e as reservas continuam
    if a_pagar > 0 and not _pagamento_aprovado(entrada.pagamento):
        await sessao.rollback()
        expira = (await rc.situacao_reservas(exemplares)).values()
        prazos = [e for _, e in expira if e]
        complemento = (
            f" Seus exemplares continuam reservados até {carrinho.hora_local(min(prazos))}."
            if prazos else ""
        )
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            "Pagamento recusado pela operadora (simulação)." + complemento,
        )

    # 4. Gravação do pedido
    pagamento = entrada.pagamento if a_pagar > 0 else None
    pedido = Pedido(
        usuario_id=usuario_id,
        endereco_id=endereco.id,
        endereco=endereco_para_pedido(endereco),
        status="pago",
        metodo_pagamento=pagamento.metodo if pagamento else "credito",
        cartao_final=((pagamento.numero_cartao or "")[-4:] or None) if pagamento else None,
        subtotal=subtotal,
        frete=valor_frete,
        credito_usado=credito,
        total=total,
        itens=[
            ItemPedido(
                produto_id=p,
                titulo=produtos[p].titulo,
                autor=produtos[p].autor,
                tipo=produtos[p].tipo,
                exemplar_unico=produtos[p].exemplar_unico,
                preco_unitario=produtos[p].preco,
                quantidade=q,
            )
            for p, q in itens.items()
        ],
        historico=[HistoricoStatus(status="pago")],
    )
    sessao.add(pedido)
    await sessao.flush()

    if credito > 0:
        sessao.add(MovimentoCredito(
            usuario_id=usuario_id, valor=-credito, origem="pedido",
            referencia_id=pedido.id, descricao=f"Pedido #{pedido.id}",
        ))
    # Trocas cujo livro do acervo foi comprado agora ficam concluídas
    for produto_id, troca in trocas.items():
        if troca.status != "recebida":
            continue
        concluiu = await sessao.execute(
            update(Troca).where(Troca.id == troca.id, Troca.status == "recebida")
            .values(status="concluida")
            .execution_options(synchronize_session=False)
        )
        if concluiu.rowcount == 1:
            sessao.add(MensagemTroca(
                troca_id=troca.id, autor="sistema", acao="conclusao", status="concluida",
                mensagem=f"Livro do acervo comprado no pedido #{pedido.id}.",
            ))
            sessao.add(EventoSaida(tipo="troca.concluida", dados={
                "troca_id": troca.id, "usuario_id": usuario_id, "titulo": troca.titulo,
                "status": "concluida", "pedido_id": pedido.id, "destinatario": "usuario",
            }))
    sessao.add(EventoSaida(tipo="pedido.criado", dados={
        "pedido_id": pedido.id, "usuario_id": usuario_id, "status": "pago",
        "total": float(total), "credito_usado": float(credito), "valor_pago": float(a_pagar),
        "itens": [produtos[p].titulo for p in itens], "destinatario": "usuario",
    }))
    await sessao.commit()
    return await sessao.get(Pedido, pedido.id, populate_existing=True)


async def alterar_status(
    pedido_id: int, novo: str, admin: dict, sessao: AsyncSession
) -> Pedido:
    """Avança o status (Pago → Separando → Enviado), registrando quem alterou.

    Se dois administradores alterarem o mesmo pedido ao mesmo tempo, o UPDATE
    condicional (somente se o status ainda for o lido) deixa passar só o primeiro.
    """
    pedido = await sessao.get(Pedido, pedido_id)
    if pedido is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
    atual = pedido.status

    if PROXIMO_STATUS.get(atual) == novo:
        resultado = await sessao.execute(
            update(Pedido)
            .where(Pedido.id == pedido_id, Pedido.status == atual)
            .values(status=novo)
            .execution_options(synchronize_session=False)
        )
        if resultado.rowcount == 1:
            sessao.add(HistoricoStatus(
                pedido_id=pedido_id, status=novo,
                alterado_por=admin["id"], alterado_por_nome=admin.get("nome"),
            ))
            sessao.add(EventoSaida(tipo="pedido.status", dados={
                "pedido_id": pedido_id, "usuario_id": pedido.usuario_id, "status": novo,
                "alterado_por_nome": admin.get("nome"), "destinatario": "usuario",
            }))
            await sessao.commit()
            return await sessao.get(Pedido, pedido_id, populate_existing=True)
        await sessao.rollback()

    # Não avançou: o pedido já tinha esse status, ou outro admin alterou antes
    registro = await sessao.scalar(
        select(HistoricoStatus)
        .where(HistoricoStatus.pedido_id == pedido_id, HistoricoStatus.status == novo)
        .execution_options(populate_existing=True)
    )
    if registro is not None:
        quem = registro.alterado_por_nome or "outro administrador"
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Este pedido já foi marcado como \"{ROTULOS[novo]}\" por {quem}.",
        )
    pedido = await sessao.get(Pedido, pedido_id, populate_existing=True)
    raise HTTPException(
        status.HTTP_409_CONFLICT,
        f"O pedido está como \"{ROTULOS[pedido.status]}\" e não pode passar para \"{ROTULOS[novo]}\".",
    )
