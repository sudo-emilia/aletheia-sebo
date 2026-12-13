"""Serviço de lista de desejos do Aletheia — Sebo.

Guarda os itens marcados com ♥ e consome a fila `desejos` do RabbitMQ: quando
um produto desejado chega ao acervo, gera o aviso para cada leitor.
"""

import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import consumidor
from .banco import motor
from .config import config
from .processamento import processar
from .rotas import router

FILA = "desejos"
CHAVES = ["produto.#"]


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    tarefa = asyncio.create_task(consumidor.consumir(config.rabbitmq_url, FILA, CHAVES, processar))
    yield
    tarefa.cancel()
    await asyncio.gather(tarefa, return_exceptions=True)
    await motor.dispose()


app = FastAPI(
    title="Aletheia — Lista de desejos",
    description="Itens desejados pelos leitores e aviso quando eles chegam ao acervo.",
    version="1.0.0",
    root_path="/api/desejos",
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
