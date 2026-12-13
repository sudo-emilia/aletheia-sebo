"""Serviço do painel administrativo do Aletheia — Sebo.

Reúne, para os administradores, os números do dia (trocas, pedidos, reservas,
estoque) e o estado de todo o sistema distribuído (réplicas, cache, filas).
"""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import verificacao
from .banco import motor
from .config import config
from .rotas import router


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    yield
    await motor.dispose()
    await verificacao.redis.aclose()


app = FastAPI(
    title="Aletheia — Painel",
    description="Visão geral e status do sistema para os administradores.",
    version="1.0.0",
    root_path="/api/painel",
    lifespan=ciclo_de_vida,
)


@app.middleware("http")
async def cabecalhos_de_rastreio(request: Request, call_next):
    inicio = time.perf_counter()
    resposta = await call_next(request)
    resposta.headers["X-Servidor"] = config.servidor_nome
    resposta.headers["X-Tempo-Resposta"] = f"{(time.perf_counter() - inicio) * 1000:.1f}ms"
    return resposta


@app.get("/saude", tags=["Sistema"])
async def saude():
    return JSONResponse({"servidor": config.servidor_nome})


app.include_router(router)
