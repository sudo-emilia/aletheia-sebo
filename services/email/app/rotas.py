"""Rotas de acompanhamento do serviço de e-mail."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from . import consumidor, envio
from . import redis_cliente as rc
from .banco import obter_sessao
from .config import config

router = APIRouter()


@router.get("/estatisticas", tags=["Sistema"])
async def estatisticas():
    """Conexão com o RabbitMQ, mensagens tratadas e situação do SMTP."""
    return {"fila": "email", **consumidor.estado, **envio.estado}


@router.get("/saude", tags=["Sistema"])
async def saude(sessao: AsyncSession = Depends(obter_sessao)):
    try:
        await sessao.execute(text("SELECT 1"))
        mysql = "ok"
    except Exception:
        mysql = "indisponivel"
    return JSONResponse(
        {
            "servidor": config.servidor_nome,
            "mysql": mysql,
            "redis": "ok" if await rc.redis_ok() else "indisponivel",
            "rabbitmq": consumidor.estado["rabbitmq"],
            "smtp": envio.estado["smtp"],
        },
        status_code=200 if mysql == "ok" else 503,
    )
