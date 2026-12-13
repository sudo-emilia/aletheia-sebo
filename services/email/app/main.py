"""Serviço de e-mail do Aletheia — Sebo.

Consome a fila `email` do RabbitMQ e envia os e-mails por SMTP (Mailpit).
Recebe os mesmos eventos que o serviço de notificações, cada um na sua fila:
um único evento tem dois consumidores independentes.
"""

import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import consumidor, redis_cliente
from .banco import motor
from .config import config
from .processamento import processar
from .rotas import router

FILA = "email"
CHAVES = ["troca.#", "credito.#", "pedido.#", "usuario.#", "desejo.#"]


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    tarefa = asyncio.create_task(consumidor.consumir(config.rabbitmq_url, FILA, CHAVES, processar))
    yield
    tarefa.cancel()
    await asyncio.gather(tarefa, return_exceptions=True)
    await motor.dispose()
    await redis_cliente.redis.aclose()


app = FastAPI(
    title="Aletheia — E-mail",
    description="Envio dos e-mails de pedidos, trocas e redefinição de senha.",
    version="1.0.0",
    root_path="/api/email",
    lifespan=ciclo_de_vida,
)


@app.middleware("http")
async def cabecalhos_de_rastreio(request: Request, call_next):
    inicio = time.perf_counter()
    resposta = await call_next(request)
    resposta.headers["X-Servidor"] = config.servidor_nome
    resposta.headers["X-Tempo-Resposta"] = f"{(time.perf_counter() - inicio) * 1000:.1f}ms"
    return resposta


app.include_router(router)
