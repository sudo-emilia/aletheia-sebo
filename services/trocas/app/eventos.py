"""Eventos no RabbitMQ com transactional outbox.

Cada decisão grava o evento na tabela `eventos_saida` na MESMA transação
que altera a troca. Uma tarefa em segundo plano (o retransmissor) lê os
eventos pendentes e publica no RabbitMQ. Assim:

- se o RabbitMQ estiver fora do ar, a decisão é gravada normalmente e o
  evento sai quando ele voltar;
- nenhum evento é publicado para uma decisão que foi desfeita (rollback).

A entrega é "pelo menos uma vez": se o serviço cair entre a publicação e a
marcação como publicado, o evento sai de novo. Cada mensagem leva o id do
evento (message_id), para que os consumidores ignorem repetições.

Topologia: exchange `aletheia.eventos` (topic) e as filas duráveis
`notificacoes`, `email` e `desejos`, que guardam as mensagens até serem
consumidas. Os serviços consumidores declaram a mesma topologia, então
ela existe qualquer que seja o serviço que sobe primeiro.

A tabela `eventos_saida` também recebe eventos de outros serviços (catálogo,
pedidos, usuários e lista de desejos); este retransmissor publica todos.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

import aio_pika
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .banco import Sessao
from .config import config
from .modelos import EventoSaida

log = logging.getLogger("uvicorn.error")

EXCHANGE = "aletheia.eventos"
FILAS = {
    "notificacoes": ["troca.#", "credito.#", "pedido.#", "desejo.#"],
    "email": ["troca.#", "credito.#", "pedido.#", "usuario.#", "desejo.#"],
    "desejos": ["produto.#"],
}
LOTE = 50

# Situação da conexão, exibida em /eventos/estatisticas
estado = {"rabbitmq": "desconectado", "publicados": 0}


def registrar(sessao: AsyncSession, tipo: str, dados: dict) -> None:
    """Adiciona o evento à transação em andamento (sai no próximo commit)."""
    sessao.add(EventoSaida(tipo=tipo, dados=dados))


def _corpo(evento: EventoSaida) -> bytes:
    return json.dumps(
        {
            "id": evento.id,
            "tipo": evento.tipo,
            "ocorrido_em": evento.criado_em.isoformat() if evento.criado_em else None,
            "dados": evento.dados,
        },
        ensure_ascii=False,
        default=str,
    ).encode()


async def preparar_topologia(canal: aio_pika.abc.AbstractChannel):
    exchange = await canal.declare_exchange(EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True)
    for nome, chaves in FILAS.items():
        fila = await canal.declare_queue(nome, durable=True)
        for chave in chaves:
            await fila.bind(exchange, routing_key=chave)
    return exchange


async def publicar_pendentes(publicar) -> int:
    """Publica os eventos pendentes, em ordem, e marca cada um como publicado."""
    async with Sessao() as sessao:
        eventos = list(await sessao.scalars(
            select(EventoSaida)
            .where(EventoSaida.publicado_em.is_(None))
            .order_by(EventoSaida.id)
            .limit(LOTE)
        ))
        for evento in eventos:
            await publicar(evento)
            evento.publicado_em = datetime.now(timezone.utc).replace(tzinfo=None)
            await sessao.commit()
            estado["publicados"] += 1
        return len(eventos)


async def retransmissor() -> None:
    """Laço em segundo plano: conecta ao RabbitMQ e publica o que estiver pendente."""
    url = (
        f"amqp://{config.rabbitmq_user}:{config.rabbitmq_password}"
        f"@{config.rabbitmq_host}:{config.rabbitmq_port}/"
    )
    conexao = None
    while True:
        try:
            if conexao is None or conexao.is_closed:
                conexao = await aio_pika.connect(url, timeout=5)
                # Com confirmação do broker: publish só retorna depois que a mensagem foi aceita
                canal = await conexao.channel(publisher_confirms=True)
                exchange = await preparar_topologia(canal)
                estado["rabbitmq"] = "conectado"
                log.info("Retransmissor conectado ao RabbitMQ")

            async def publicar(evento: EventoSaida):
                await exchange.publish(
                    aio_pika.Message(
                        body=_corpo(evento),
                        content_type="application/json",
                        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                        message_id=str(evento.id),
                        type=evento.tipo,
                    ),
                    routing_key=evento.tipo,
                )

            enviados = await publicar_pendentes(publicar)
            await asyncio.sleep(0.2 if enviados else 1)
        except asyncio.CancelledError:
            break
        except Exception as erro:
            estado["rabbitmq"] = "desconectado"
            log.warning("RabbitMQ indisponível; eventos aguardam no MySQL: %s", erro)
            if conexao is not None:
                try:
                    await conexao.close()
                except Exception:
                    pass
            conexao = None
            await asyncio.sleep(3)
    if conexao is not None and not conexao.is_closed:
        await conexao.close()


async def estatisticas() -> dict:
    async with Sessao() as sessao:
        pendentes = await sessao.scalar(
            select(func.count()).select_from(EventoSaida).where(EventoSaida.publicado_em.is_(None))
        )
    return {"rabbitmq": estado["rabbitmq"], "pendentes": pendentes, "publicados": estado["publicados"]}
