"""Conexão com o Redis.

O serviço de usuários guarda o código de redefinição de senha mais recente
de cada usuário em `usuarios:redefinicao:usuario:{id}`, com validade de 15
minutos. O evento de "esqueci minha senha" leva apenas o id do usuário: o
código é lido aqui, na hora do envio, e nunca passa pelo MySQL nem pela fila.
"""

from redis.asyncio import Redis

from .config import config

redis = Redis(
    host=config.redis_host,
    port=config.redis_port,
    password=config.redis_password or None,
    decode_responses=True,
    socket_timeout=2,
    socket_connect_timeout=2,
)


async def codigo_redefinicao(usuario_id: int) -> str | None:
    return await redis.get(f"usuarios:redefinicao:usuario:{usuario_id}")


async def redis_ok() -> bool:
    try:
        return await redis.ping()
    except Exception:
        return False
