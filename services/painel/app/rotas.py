"""Rotas do painel administrativo: visão geral e status do sistema."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import verificacao
from .autenticacao import exigir_admin
from .banco import obter_sessao
from .config import config
from .modelos import Pedido, Produto, Troca

router = APIRouter(dependencies=[Depends(exigir_admin)])


async def _contar(sessao: AsyncSession, modelo, *filtros) -> int:
    return await sessao.scalar(select(func.count()).select_from(modelo).where(*filtros))


@router.get("/visao-geral", tags=["Painel"])
async def visao_geral(sessao: AsyncSession = Depends(obter_sessao)):
    """Números da primeira tela do painel e o aviso, em linguagem simples, sobre o site."""
    status = await verificacao.status_completo()
    baixo = await sessao.scalars(
        select(Produto)
        .where(Produto.exemplar_unico.is_(False), Produto.estoque <= config.estoque_baixo)
        .order_by(Produto.estoque, Produto.titulo)
        .limit(20)
    )
    return {
        "site": {"situacao": status["situacao"], "mensagem": status["mensagem"]},
        "trocas_aguardando": await _contar(sessao, Troca, Troca.status.in_(("enviada", "em_analise"))),
        "pedidos_para_separar": await _contar(sessao, Pedido, Pedido.status == "pago"),
        "pedidos_para_enviar": await _contar(sessao, Pedido, Pedido.status == "separando"),
        "reservados_agora": status["reservas"],
        "estoque_baixo": [
            {"id": p.id, "titulo": p.titulo, "autor": p.autor, "tipo": p.tipo, "estoque": p.estoque}
            for p in baixo
        ],
    }


@router.get("/status", tags=["Painel"])
async def status_do_sistema():
    """Réplicas e serviços no ar, cache, filas do RabbitMQ, consumidores e eventos pendentes."""
    return await verificacao.status_completo()
