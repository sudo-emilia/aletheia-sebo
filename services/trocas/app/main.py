"""Serviço de trocas do Aletheia — Sebo.

Propostas de troca de livros entre o usuário e o sebo, negociação com
contrapropostas, recebimento do livro e crédito na loja. Cada decisão gera
um evento, publicado no RabbitMQ pelo retransmissor (ver eventos.py).
"""

import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError

from . import eventos, redis_cliente
from .banco import motor
from .config import config
from .rotas import router

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    tarefa = asyncio.create_task(eventos.retransmissor())
    yield
    tarefa.cancel()
    await asyncio.gather(tarefa, return_exceptions=True)
    await motor.dispose()
    await redis_cliente.redis.aclose()


app = FastAPI(
    title="Aletheia — Trocas",
    description="Propostas de troca, negociação, crédito na loja e eventos no RabbitMQ.",
    version="1.0.0",
    root_path="/api/trocas",
    lifespan=ciclo_de_vida,
)


@app.exception_handler(RedisError)
async def redis_indisponivel(request: Request, erro: RedisError):
    log.warning("Redis indisponível: %s", erro)
    return JSONResponse(
        {"detail": "Serviço temporariamente indisponível. Tente novamente em instantes."},
        status_code=503,
    )


@app.middleware("http")
async def cabecalhos_de_rastreio(request: Request, call_next):
    inicio = time.perf_counter()
    resposta = await call_next(request)
    resposta.headers["X-Servidor"] = config.servidor_nome
    resposta.headers["X-Tempo-Resposta"] = f"{(time.perf_counter() - inicio) * 1000:.1f}ms"
    return resposta


app.include_router(router)
