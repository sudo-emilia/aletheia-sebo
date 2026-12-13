"""Regras do carrinho: adicionar itens, reservar exemplares e montar a visão do carrinho."""

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import redis_cliente as rc
from .config import config
from .esquemas import CarrinhoSaida, ItemCarrinhoSaida, ItemRecusado, ProdutoResumo
from .modelos import Produto, Troca

MENSAGENS = {
    "reserva_expirada": "Reserva expirada. Confirme a disponibilidade.",
    "reservado_por_outro": "Este exemplar está reservado por outro leitor no momento.",
    "vendido": "Este exemplar acabou de encontrar um novo leitor.",
    "esgotado": "Este item esgotou.",
    "indisponivel": "Este item não está mais no acervo.",
    "aguardando_troca": (
        "Separado para a sua troca. A compra fica liberada quando o sebo receber o seu livro."
    ),
    "troca": "Separado para a sua troca.",
}
# Situações em que o item pode ser comprado
COMPRAVEIS = {"reservado", "disponivel"}

ERRO_VENDIDO = "Este exemplar acabou de ser vendido."
ERRO_RESERVADO = (
    "Este exemplar está no carrinho de outro leitor. "
    "Ele volta a ficar disponível se a compra não for finalizada."
)


def hora_local(momento: datetime) -> str:
    return momento.astimezone(ZoneInfo(config.tz)).strftime("%H:%M")


def erro(codigo: int, mensagem: str) -> HTTPException:
    return HTTPException(codigo, mensagem)


async def buscar_produtos(sessao: AsyncSession, ids) -> dict[int, Produto]:
    ids = list(ids)
    if not ids:
        return {}
    # populate_existing: lê o estoque atual, mesmo que o objeto já esteja na sessão
    resultado = await sessao.scalars(
        select(Produto).where(Produto.id.in_(ids)).execution_options(populate_existing=True)
    )
    return {p.id: p for p in resultado}


def exemplares_unicos(itens: dict[int, int], produtos: dict[int, Produto]) -> list[int]:
    return [p for p in itens if p in produtos and produtos[p].exemplar_unico]


async def trocas_do_usuario(sessao: AsyncSession, usuario_id: int, produtos) -> dict[int, Troca]:
    """Trocas aceitas ou recebidas em que o usuário escolheu um destes livros do acervo."""
    produtos = list(produtos)
    if not produtos:
        return {}
    resultado = await sessao.scalars(
        select(Troca)
        .where(
            Troca.usuario_id == usuario_id,
            Troca.retorno == "item",
            Troca.produto_id.in_(produtos),
            Troca.status.in_(("aceita", "recebida")),
        )
        .execution_options(populate_existing=True)
    )
    return {t.produto_id: t for t in resultado}


# ---- Montagem do carrinho ---------------------------------------------------

def situacao_item(
    usuario_id: int, produto: Produto | None, quantidade: int, dono: str | None,
    troca: Troca | None = None,
) -> tuple[str, str | None]:
    if produto is None:
        return "indisponivel", MENSAGENS["indisponivel"]
    if produto.exemplar_unico:
        if produto.estoque <= 0:
            return "vendido", MENSAGENS["vendido"]
        if dono == str(usuario_id):
            if troca is not None and troca.status == "aceita":
                return "aguardando_troca", MENSAGENS["aguardando_troca"]
            if troca is not None:
                return "reservado", MENSAGENS["troca"]
            return "reservado", None
        if dono is None:
            return "reserva_expirada", MENSAGENS["reserva_expirada"]
        return "reservado_por_outro", MENSAGENS["reservado_por_outro"]
    if produto.estoque <= 0:
        return "esgotado", MENSAGENS["esgotado"]
    if produto.estoque < quantidade:
        return "estoque_insuficiente", f"Restam apenas {produto.estoque} unidade(s)."
    return "disponivel", None


async def montar(
    usuario_id: int, sessao: AsyncSession, recusados: list[ItemRecusado] | None = None
) -> CarrinhoSaida:
    itens = await rc.itens(usuario_id)
    produtos = await buscar_produtos(sessao, itens)
    reservas = await rc.situacao_reservas(exemplares_unicos(itens, produtos))
    trocas = await trocas_do_usuario(sessao, usuario_id, itens)

    saida, subtotal, expiracoes = [], 0.0, []
    for produto_id, quantidade in itens.items():
        produto = produtos.get(produto_id)
        dono, expira = reservas.get(produto_id, (None, None))
        situacao, mensagem = situacao_item(usuario_id, produto, quantidade, dono, trocas.get(produto_id))
        valor = float(produto.preco) * quantidade if produto else 0.0
        if situacao in COMPRAVEIS:
            subtotal += valor
        meu_prazo = expira if situacao == "reservado" else None
        if meu_prazo:
            expiracoes.append(meu_prazo)
        saida.append(
            ItemCarrinhoSaida(
                produto_id=produto_id,
                produto=ProdutoResumo.model_validate(produto) if produto else None,
                quantidade=quantidade,
                situacao=situacao,
                mensagem=mensagem,
                reserva_expira_em=meu_prazo,
                subtotal=round(valor, 2),
            )
        )

    expira_em = min(expiracoes) if expiracoes else None
    aviso = None
    if expira_em:
        aviso = (
            f"Seus exemplares estão reservados até {hora_local(expira_em)}. "
            "Se a compra não for finalizada até lá, eles voltam a ficar "
            "disponíveis para outros leitores."
        )
    return CarrinhoSaida(
        itens=saida,
        subtotal=round(subtotal, 2),
        reserva_expira_em=expira_em,
        aviso=aviso,
        nao_adicionados=recusados or [],
    )


# ---- Alterações -------------------------------------------------------------

async def adicionar(usuario_id: int, produto_id: int, quantidade: int, sessao: AsyncSession) -> None:
    """Coloca o item no carrinho. Exemplar único é reservado na hora."""
    produto = await sessao.get(Produto, produto_id, populate_existing=True)
    if produto is None:
        raise erro(status.HTTP_404_NOT_FOUND, "Produto não encontrado.")
    itens = await rc.itens(usuario_id)

    if produto.exemplar_unico:
        if produto.estoque <= 0:
            raise erro(status.HTTP_409_CONFLICT, ERRO_VENDIDO)
        reservado = await rc.reservar(usuario_id, [produto_id])
        if not reservado[produto_id]:
            raise erro(status.HTTP_409_CONFLICT, ERRO_RESERVADO)
        await rc.gravar_item(usuario_id, produto_id, 1)
        # Os outros exemplares do carrinho passam a ter o mesmo prazo
        outros = [p for p in itens if p != produto_id]
        produtos = await buscar_produtos(sessao, outros)
        await rc.reservar(usuario_id, [p for p in exemplares_unicos(itens, produtos) if produtos[p].estoque > 0])
        return

    total = itens.get(produto_id, 0) + quantidade
    if produto.estoque <= 0:
        raise erro(status.HTTP_409_CONFLICT, MENSAGENS["esgotado"])
    if total > produto.estoque:
        raise erro(status.HTTP_409_CONFLICT, f"Restam apenas {produto.estoque} unidade(s).")
    await rc.gravar_item(usuario_id, produto_id, total)


async def alterar_quantidade(
    usuario_id: int, produto_id: int, quantidade: int, sessao: AsyncSession
) -> None:
    itens = await rc.itens(usuario_id)
    if produto_id not in itens:
        raise erro(status.HTTP_404_NOT_FOUND, "Este item não está no carrinho.")
    produto = await sessao.get(Produto, produto_id, populate_existing=True)
    if produto is None:
        raise erro(status.HTTP_404_NOT_FOUND, "Produto não encontrado.")
    if produto.exemplar_unico:
        if quantidade != 1:
            raise erro(status.HTTP_400_BAD_REQUEST, "Exemplar único tem apenas uma unidade.")
        return
    if quantidade > produto.estoque:
        raise erro(status.HTTP_409_CONFLICT, f"Restam apenas {produto.estoque} unidade(s).")
    await rc.gravar_item(usuario_id, produto_id, quantidade)


async def remover(usuario_id: int, produto_id: int) -> None:
    await rc.remover_item(usuario_id, produto_id)
    await rc.liberar(usuario_id, [produto_id])


async def esvaziar(usuario_id: int) -> None:
    itens = await rc.itens(usuario_id)
    await rc.esvaziar(usuario_id)
    await rc.liberar(usuario_id, list(itens))


async def renovar_reservas(usuario_id: int, sessao: AsyncSession) -> None:
    """Tenta reservar de novo os exemplares cujo prazo acabou ("Confirmar disponibilidade")."""
    itens = await rc.itens(usuario_id)
    produtos = await buscar_produtos(sessao, itens)
    disponiveis = [p for p in exemplares_unicos(itens, produtos) if produtos[p].estoque > 0]
    await rc.reservar(usuario_id, disponiveis)


async def sincronizar(
    usuario_id: int, itens: list[tuple[int, int]], sessao: AsyncSession
) -> list[ItemRecusado]:
    """Leva para o Redis o carrinho montado no navegador antes do login."""
    atuais = await rc.itens(usuario_id)
    recusados = []
    for produto_id, quantidade in itens:
        if produto_id in atuais:
            continue  # já está no carrinho
        try:
            await adicionar(usuario_id, produto_id, quantidade, sessao)
        except HTTPException as excecao:
            recusados.append(ItemRecusado(produto_id=produto_id, mensagem=excecao.detail))
    return recusados
