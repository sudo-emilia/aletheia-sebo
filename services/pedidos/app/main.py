"""Serviço de pedidos do Aletheia — Sebo.

Carrinho, reservas, endereços, frete e compra. Várias réplicas rodam ao mesmo
tempo atrás do Nginx; o carrinho e as reservas ficam no Redis e os pedidos no
MySQL, por isso qualquer réplica atende qualquer usuário.
"""

import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError

from . import correios, redis_cliente
from .banco import motor
from .config import config
from .rotas import router

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    tarefa = asyncio.create_task(correios.rodar())
    yield
    tarefa.cancel()
    await motor.dispose()
    await redis_cliente.redis.aclose()


app = FastAPI(
    title="Aletheia — Pedidos",
    description="Carrinho com reserva no Redis, endereços, frete e compra com controle de concorrência.",
    version="1.0.0",
    root_path="/api/pedidos",
    lifespan=ciclo_de_vida,
)


@app.exception_handler(RedisError)
async def redis_indisponivel(request: Request, erro: RedisError):
    """Sem o Redis não há carrinho nem reserva: a compra fica suspensa."""
    log.warning("Redis indisponível: %s", erro)
    return JSONResponse(
        {"detail": "Carrinho temporariamente indisponível. Tente novamente em instantes."},
        status_code=503,
    )


@app.middleware("http")
async def cabecalhos_de_rastreio(request: Request, call_next):
    """Identifica a réplica que respondeu e o tempo de processamento."""
    inicio = time.perf_counter()
    resposta = await call_next(request)
    resposta.headers["X-Servidor"] = config.servidor_nome
    resposta.headers["X-Tempo-Resposta"] = f"{(time.perf_counter() - inicio) * 1000:.1f}ms"
    return resposta


app.include_router(router)
