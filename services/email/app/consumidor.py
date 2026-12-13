"""Consumo de uma fila do RabbitMQ, com reconexão automática.

O serviço declara a exchange `aletheia.eventos`, a sua fila durável e as
ligações (bindings). A declaração é idempotente: não importa qual serviço
sobe primeiro, a topologia fica igual.

Cada mensagem é confirmada (ack) somente depois de processada. Se o
processamento falha (por exemplo, MySQL ou servidor de e-mail fora do ar),
a mensagem volta para a fila (nack com requeue) e é tentada de novo depois
de alguns segundos. Assim nenhuma mensagem se perde.

A entrega é "pelo menos uma vez": uma mensagem pode chegar repetida (por
exemplo, se a conexão cai antes do ack). A função de processamento recebe o
id do evento e devolve "repetida" quando ele já foi tratado.
"""

import asyncio
import json
import logging
from typing import Awaitable, Callable

import aio_pika

log = logging.getLogger("uvicorn.error")

EXCHANGE = "aletheia.eventos"
ESPERA_FALHA = 3  # segundos antes de devolver à fila uma mensagem que falhou

# Contadores exibidos em /estatisticas
estado = {
    "rabbitmq": "desconectado",
    "recebidas": 0,
    "processadas": 0,
    "repetidas": 0,
    "ignoradas": 0,
    "falhas": 0,
}

Processar = Callable[[dict], Awaitable[str]]


async def tratar_mensagem(processar: Processar, mensagem: aio_pika.abc.AbstractIncomingMessage) -> None:
    estado["recebidas"] += 1
    try:
        evento = json.loads(mensagem.body)
        evento["id"] = int(evento["id"])
        evento["tipo"] = str(evento["tipo"])
        evento.setdefault("dados", {})
    except (ValueError, KeyError, TypeError):
        # Mensagem malformada: tentar de novo não resolve, então ela é descartada
        log.error("Mensagem inválida descartada: %r", mensagem.body[:200])
        estado["ignoradas"] += 1
        await mensagem.ack()
        return

    try:
        resultado = await processar(evento)
    except Exception as erro:
        estado["falhas"] += 1
        log.warning("Falha no evento %s (%s); volta para a fila: %s", evento["id"], evento["tipo"], erro)
        await asyncio.sleep(ESPERA_FALHA)
        await mensagem.nack(requeue=True)
        return

    estado[resultado] = estado.get(resultado, 0) + 1
    await mensagem.ack()


async def consumir(url: str, fila: str, chaves: list[str], processar: Processar) -> None:
    """Laço em segundo plano: conecta, consome e reconecta se o RabbitMQ cair."""
    while True:
        conexao = None
        try:
            conexao = await aio_pika.connect(url, timeout=5)
            canal = await conexao.channel()
            # Uma mensagem por vez: os eventos são tratados na ordem em que chegam
            await canal.set_qos(prefetch_count=1)
            exchange = await canal.declare_exchange(EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True)
            q = await canal.declare_queue(fila, durable=True)
            for chave in chaves:
                await q.bind(exchange, routing_key=chave)
            await q.consume(lambda m: tratar_mensagem(processar, m))
            estado["rabbitmq"] = "conectado"
            log.info("Consumindo a fila %s", fila)
            while not conexao.is_closed:
                await asyncio.sleep(1)
            raise ConnectionError("conexão com o RabbitMQ encerrada")
        except asyncio.CancelledError:
            break
        except Exception as erro:
            estado["rabbitmq"] = "desconectado"
            log.warning("RabbitMQ indisponível; nova tentativa em 3 s: %s", erro)
            await asyncio.sleep(3)
        finally:
            if conexao is not None and not conexao.is_closed:
                try:
                    await conexao.close()
                except Exception:
                    pass
    estado["rabbitmq"] = "desconectado"
