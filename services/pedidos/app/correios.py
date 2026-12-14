"""Correios simulados: atualizam a entrega dos pedidos enviados.

Uma tarefa em segundo plano confere, a cada CORREIOS_INTERVALO segundos, os
pedidos a caminho. No dia da previsão de entrega, o pedido sai para entrega
a partir de CORREIOS_HORA_SAIDA e é entregue a partir de CORREIOS_HORA_ENTREGA
(hora local); com a previsão vencida, é entregue direto. O cliente pode
confirmar o recebimento antes, em "Recebi meu pedido".

A tarefa roda nas duas réplicas de pedidos. As mudanças usam o mesmo UPDATE
condicional do painel: se as duas réplicas tentarem atualizar o mesmo pedido,
só uma consegue e os eventos não se repetem.
"""

import asyncio
import logging
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select

from . import compra, entrega
from .banco import Sessao
from .config import config
from .modelos import Pedido

log = logging.getLogger("uvicorn.error")


def proximo_status(status: str, previsao, agora: datetime) -> str | None:
    """Status que os Correios registrariam agora, ou None se nada muda."""
    if previsao is None or status not in ("enviado", "saiu_entrega"):
        return None
    hoje = agora.date()
    if hoje > previsao or (hoje == previsao and agora.hour >= config.correios_hora_entrega):
        return "entregue"
    if hoje == previsao and agora.hour >= config.correios_hora_saida and status == "enviado":
        return "saiu_entrega"
    return None


async def verificar() -> int:
    """Atualiza os pedidos a caminho. Devolve quantas mudanças foram feitas."""
    agora = entrega.agora()
    async with Sessao() as sessao:
        pedidos = (await sessao.execute(
            select(Pedido.id, Pedido.status, Pedido.previsao_entrega)
            .where(Pedido.status.in_(("enviado", "saiu_entrega")),
                   Pedido.previsao_entrega <= agora.date())
        )).all()
    mudancas = 0
    for pedido_id, status, previsao in pedidos:
        novo = proximo_status(status, previsao, agora)
        if novo is None:
            continue
        async with Sessao() as sessao:
            try:
                await compra.registrar_correios(pedido_id, novo, sessao)
                mudancas += 1
            except HTTPException:
                # Outra réplica ou o cliente registrou antes
                pass
    return mudancas


async def rodar() -> None:
    while True:
        try:
            await verificar()
        except asyncio.CancelledError:
            raise
        except Exception as erro:  # MySQL fora do ar: tenta de novo na próxima volta
            log.warning("Correios simulados: verificação falhou: %s", erro)
        await asyncio.sleep(config.correios_intervalo)
