"""Conexão com o Redis (códigos temporários de redefinição de senha)."""

from fastapi import HTTPException, status
from redis.asyncio import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from .config import config

redis = Redis(
    host=config.redis_host,
    port=config.redis_port,
    password=config.redis_password or None,
    decode_responses=True,
    socket_timeout=0.5,
    socket_connect_timeout=0.5,
    retry=Retry(NoBackoff(), 0),
)

PREFIXO = "usuarios:redefinicao"


def chave_codigo(codigo: str) -> str:
    return f"{PREFIXO}:codigo:{codigo}"


def chave_usuario(usuario_id: int) -> str:
    # Guarda o código mais recente do usuário, para invalidar o anterior
    return f"{PREFIXO}:usuario:{usuario_id}"


def indisponivel(_: RedisError) -> HTTPException:
    return HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Redefinição de senha temporariamente indisponível.",
    )


async def redis_ok() -> bool:
    try:
        return await redis.ping()
    except RedisError:
        return False
