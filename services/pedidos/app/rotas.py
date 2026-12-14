"""Rotas da API de pedidos: carrinho, endereços, frete, compra e status."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from . import carrinho, compra, frete
from . import redis_cliente as rc
from .autenticacao import exigir_admin, usuario_do_token
from .banco import obter_sessao
from .config import config
from .esquemas import (
    UF,
    CarrinhoSaida,
    EnderecoEntrada,
    EnderecoSaida,
    FreteSaida,
    ItemCarrinhoEntrada,
    PaginaPedidos,
    PedidoEntrada,
    PedidoSaida,
    QuantidadeEntrada,
    SincronizarEntrada,
    Status,
    StatusEntrada,
)
from .modelos import Endereco, Pedido

router = APIRouter()


# ---- Carrinho (exige login) -------------------------------------------------

@router.get("/carrinho", response_model=CarrinhoSaida, tags=["Carrinho"])
async def ver_carrinho(
    usuario: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)
):
    """Itens, situação de cada um (reservado, vendido...) e prazo da reserva."""
    return await carrinho.montar(usuario["id"], sessao)


@router.post("/carrinho/itens", response_model=CarrinhoSaida, tags=["Carrinho"])
async def adicionar_item(
    entrada: ItemCarrinhoEntrada,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Adiciona ao carrinho. Exemplar único é reservado na hora (409 se já for de outro leitor)."""
    await carrinho.adicionar(usuario["id"], entrada.produto_id, entrada.quantidade, sessao)
    return await carrinho.montar(usuario["id"], sessao)


@router.put("/carrinho/itens/{produto_id}", response_model=CarrinhoSaida, tags=["Carrinho"])
async def alterar_quantidade(
    produto_id: int,
    entrada: QuantidadeEntrada,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    await carrinho.alterar_quantidade(usuario["id"], produto_id, entrada.quantidade, sessao)
    return await carrinho.montar(usuario["id"], sessao)


@router.delete("/carrinho/itens/{produto_id}", response_model=CarrinhoSaida, tags=["Carrinho"])
async def remover_item(
    produto_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Remove o item e libera a reserva do exemplar."""
    await carrinho.remover(usuario["id"], produto_id)
    return await carrinho.montar(usuario["id"], sessao)


@router.delete("/carrinho", status_code=204, tags=["Carrinho"])
async def esvaziar_carrinho(usuario: dict = Depends(usuario_do_token)):
    await carrinho.esvaziar(usuario["id"])


@router.post("/carrinho/reservar", response_model=CarrinhoSaida, tags=["Carrinho"])
async def confirmar_disponibilidade(
    usuario: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)
):
    """Reserva de novo os exemplares cujo prazo acabou, se ainda estiverem livres."""
    await carrinho.renovar_reservas(usuario["id"], sessao)
    return await carrinho.montar(usuario["id"], sessao)


@router.post("/carrinho/sincronizar", response_model=CarrinhoSaida, tags=["Carrinho"])
async def sincronizar_carrinho(
    entrada: SincronizarEntrada,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Recebe o carrinho montado no navegador antes do login e reserva os exemplares.

    Os itens que não puderam entrar aparecem em `nao_adicionados`, com o motivo.
    """
    recusados = await carrinho.sincronizar(
        usuario["id"], [(i.produto_id, i.quantidade) for i in entrada.itens], sessao
    )
    return await carrinho.montar(usuario["id"], sessao, recusados)


# ---- Endereços (exige login) ------------------------------------------------

def _endereco_saida(endereco: Endereco) -> EnderecoSaida:
    saida = EnderecoSaida.model_validate(endereco)
    saida.frete = float(frete.calcular(endereco.cidade, endereco.uf)[0])
    return saida


async def _meu_endereco(endereco_id: int, usuario_id: int, sessao: AsyncSession) -> Endereco:
    endereco = await sessao.get(Endereco, endereco_id)
    if endereco is None or endereco.usuario_id != usuario_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Endereço não encontrado.")
    return endereco


@router.get("/enderecos", response_model=list[EnderecoSaida], tags=["Endereços"])
async def listar_enderecos(
    usuario: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)
):
    """Endereços salvos, cada um com o frete calculado. Lista vazia na primeira compra."""
    resultado = await sessao.scalars(
        select(Endereco).where(Endereco.usuario_id == usuario["id"]).order_by(Endereco.id)
    )
    return [_endereco_saida(e) for e in resultado]


@router.post("/enderecos", response_model=EnderecoSaida, status_code=201, tags=["Endereços"])
async def criar_endereco(
    entrada: EnderecoEntrada,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    endereco = Endereco(usuario_id=usuario["id"], **entrada.model_dump())
    sessao.add(endereco)
    await sessao.commit()
    await sessao.refresh(endereco)
    return _endereco_saida(endereco)


@router.put("/enderecos/{endereco_id}", response_model=EnderecoSaida, tags=["Endereços"])
async def alterar_endereco(
    endereco_id: int,
    entrada: EnderecoEntrada,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    endereco = await _meu_endereco(endereco_id, usuario["id"], sessao)
    for campo, valor in entrada.model_dump().items():
        setattr(endereco, campo, valor)
    await sessao.commit()
    await sessao.refresh(endereco)
    return _endereco_saida(endereco)


@router.delete("/enderecos/{endereco_id}", status_code=204, tags=["Endereços"])
async def remover_endereco(
    endereco_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Remove o endereço. Os pedidos já feitos guardam uma cópia dele."""
    endereco = await _meu_endereco(endereco_id, usuario["id"], sessao)
    await sessao.delete(endereco)
    await sessao.commit()


@router.get("/frete", response_model=FreteSaida, tags=["Endereços"])
async def calcular_frete(cidade: str = Query(min_length=1), uf: UF = Query()):
    """Frete de um destino, pela tabela fixa por região."""
    valor, faixa = frete.calcular(cidade, uf)
    return FreteSaida(valor=float(valor), faixa=faixa, origem=frete.origem())


# ---- Pedidos ----------------------------------------------------------------

@router.post("/pedidos", response_model=PedidoSaida, status_code=201, tags=["Pedidos"])
async def finalizar_compra(
    entrada: PedidoEntrada,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Finaliza a compra do carrinho.

    - **409**: algum item deixou de estar disponível (lista em `detail.itens`)
    - **402**: pagamento recusado (cartão de teste terminado em 0002)
    """
    return await compra.finalizar(usuario["id"], entrada, sessao)


@router.get("/pedidos", response_model=list[PedidoSaida], tags=["Pedidos"])
async def meus_pedidos(
    usuario: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)
):
    resultado = await sessao.scalars(
        select(Pedido).where(Pedido.usuario_id == usuario["id"]).order_by(Pedido.id.desc())
    )
    return list(resultado)


@router.get("/pedidos/{pedido_id}", response_model=PedidoSaida, tags=["Pedidos"])
async def obter_pedido(
    pedido_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    pedido = await sessao.get(Pedido, pedido_id)
    if pedido is None or (pedido.usuario_id != usuario["id"] and usuario.get("papel") != "admin"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
    return pedido


@router.post("/pedidos/{pedido_id}/recebido", response_model=PedidoSaida, tags=["Pedidos"])
async def recebi_meu_pedido(
    pedido_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """O cliente confirma que recebeu o pedido enviado (status passa a "Entregue").

    - **409**: o pedido ainda não foi enviado ou a entrega já foi registrada
    """
    return await compra.confirmar_recebimento(pedido_id, usuario, sessao)


# ---- Administração ----------------------------------------------------------

@router.get(
    "/admin/pedidos", response_model=PaginaPedidos, tags=["Administração"],
    dependencies=[Depends(exigir_admin)],
)
async def listar_pedidos(
    status_pedido: Status | None = Query(None, alias="status"),
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(20, ge=1, le=100),
    sessao: AsyncSession = Depends(obter_sessao),
):
    filtros = [Pedido.status == status_pedido] if status_pedido else []
    total = await sessao.scalar(select(func.count()).select_from(Pedido).where(*filtros))
    resultado = await sessao.scalars(
        select(Pedido).where(*filtros).order_by(Pedido.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    )
    return PaginaPedidos(itens=list(resultado), total=total, pagina=pagina, por_pagina=por_pagina)


@router.put("/admin/pedidos/{pedido_id}/status", response_model=PedidoSaida, tags=["Administração"])
async def alterar_status(
    pedido_id: int,
    entrada: StatusEntrada,
    admin: dict = Depends(exigir_admin),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Avança o status: Pago → Separando → Enviado → Saiu para entrega. Registra quem alterou e quando.

    Ao marcar "Enviado", o pedido recebe o código de rastreio e a previsão de entrega.
    "Saiu para entrega" faz o papel dos Correios na demonstração (eles também marcam
    sozinhos no dia da previsão). "Entregue" é registrado pelos Correios (simulados)
    ou pelo cliente, em "Recebi meu pedido".
    """
    return await compra.alterar_status(pedido_id, entrada.status, admin, sessao)


# ---- Sistema ----------------------------------------------------------------

@router.get("/saude", tags=["Sistema"])
async def saude(sessao: AsyncSession = Depends(obter_sessao)):
    """Estado da réplica e das suas dependências."""
    try:
        await sessao.execute(text("SELECT 1"))
        mysql = "ok"
    except Exception:
        mysql = "indisponivel"
    redis = "ok" if await rc.redis_ok() else "indisponivel"
    codigo = 200 if mysql == "ok" and redis == "ok" else 503
    return JSONResponse(
        {"servidor": config.servidor_nome, "mysql": mysql, "redis": redis},
        status_code=codigo,
    )
