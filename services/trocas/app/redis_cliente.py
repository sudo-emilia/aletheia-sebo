"""Reserva do livro do acervo escolhido na troca e integração com o cache do catálogo.

A reserva usa a mesma chave do carrinho (reserva:produto:{id}), mas sem
tempo de vida: o exemplar fica separado para o usuário até a troca terminar.
"""

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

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

# Livre: cria a reserva sem prazo. Já do usuário (no carrinho dele): tira o prazo.
# De outra pessoa: não mexe. Devolve 1 (reservado) ou 0 (reservado por outro).
_LUA_RESERVAR_TROCA = """
local dono = redis.call('GET', KEYS[1])
if not dono then
    redis.call('SET', KEYS[1], ARGV[1])
    return 1
elseif dono == ARGV[1] then
    redis.call('PERSIST', KEYS[1])
    return 1
end
return 0
"""

# Apaga a reserva somente se for do usuário
_LUA_LIBERAR = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""

_reservar = redis.register_script(_LUA_RESERVAR_TROCA)
_liberar = redis.register_script(_LUA_LIBERAR)


def chave_reserva(produto_id: int) -> str:
    return f"reserva:produto:{produto_id}"


async def dono_da_reserva(produto_id: int) -> str | None:
    return await redis.get(chave_reserva(produto_id))


async def reservar_para_troca(usuario_id: int, produto_id: int) -> bool:
    return bool(await _reservar(keys=[chave_reserva(produto_id)], args=[str(usuario_id)]))


async def liberar(usuario_id: int, produto_id: int) -> None:
    await _liberar(keys=[chave_reserva(produto_id)], args=[str(usuario_id)])


async def invalidar_catalogo(produto_id: int | None = None) -> None:
    """Descarta o cache do catálogo (mesmas chaves do serviço de catálogo)."""
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incr("catalogo:versao")
        if produto_id is not None:
            pipe.delete(f"catalogo:produto:{produto_id}")
        await pipe.execute()


async def redis_ok() -> bool:
    try:
        return bool(await redis.ping())
    except Exception:
        return False
