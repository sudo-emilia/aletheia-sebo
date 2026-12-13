"""Serviço de catálogo do Aletheia — Sebo.

Várias réplicas deste serviço rodam ao mesmo tempo atrás do Nginx.
Nenhuma guarda estado próprio: os dados ficam no MySQL e o cache no Redis,
compartilhados por todas.
"""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import cache
from .banco import motor
from .config import config
from .rotas import router


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    yield
    await motor.dispose()
    await cache.redis.aclose()


app = FastAPI(
    title="Aletheia — Catálogo",
    description="Produtos, busca e filtros do sebo, com cache no Redis.",
    version="1.0.0",
    root_path="/api/catalogo",
    lifespan=ciclo_de_vida,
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
