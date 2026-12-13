"""Carrinho e reservas no Redis (estado temporário compartilhado pelas réplicas).

Chaves:
- carrinho:{usuario_id}      hash produto_id -> quantidade (expira após CARRINHO_TTL sem uso)
- reserva:produto:{id}       id do usuário que reservou o exemplar único (expira após RESERVA_TTL;
                             sem prazo quando o exemplar foi separado para uma troca aceita)
- pedidos:checkout:{usuario} trava contra dois envios simultâneos do mesmo pedido

A reserva funciona como um lock distribuído: só um usuário consegue criar a
chave de um exemplar. As operações de reservar e liberar rodam em scripts Lua,
executados pelo Redis de forma atômica, para que a verificação do dono e a
alteração aconteçam juntas, sem outra réplica no meio.
"""

from datetime import datetime, timedelta, timezone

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

# Reserva ou renova cada exemplar: cria a chave se estiver livre, renova o
# prazo se já for do usuário, e não mexe se for de outra pessoa. Reserva sem
# prazo (troca aceita) continua sem prazo.
# Devolve 1 (reservado para o usuário) ou 0 (reservado por outro), por chave.
_LUA_RESERVAR = """
local resultado = {}
for i, chave in ipairs(KEYS) do
    local dono = redis.call('GET', chave)
    if not dono then
        redis.call('SET', chave, ARGV[1], 'PX', ARGV[2])
        resultado[i] = 1
    elseif dono == ARGV[1] then
        if redis.call('PTTL', chave) > 0 then
            redis.call('PEXPIRE', chave, ARGV[2])
        end
        resultado[i] = 1
    else
        resultado[i] = 0
    end
end
return resultado
"""

# Apaga apenas as reservas que pertencem ao usuário. A reserva sem prazo de
# uma troca só é apagada com ARGV[2] = '1' (depois da compra do exemplar).
_LUA_LIBERAR = """
local apagadas = 0
for _, chave in ipairs(KEYS) do
    if redis.call('GET', chave) == ARGV[1]
       and (ARGV[2] == '1' or redis.call('PTTL', chave) ~= -1) then
        redis.call('DEL', chave)
        apagadas = apagadas + 1
    end
end
return apagadas
"""

_reservar = redis.register_script(_LUA_RESERVAR)
_liberar = redis.register_script(_LUA_LIBERAR)


def chave_carrinho(usuario_id: int) -> str:
    return f"carrinho:{usuario_id}"


def chave_reserva(produto_id: int) -> str:
    return f"reserva:produto:{produto_id}"


def chave_checkout(usuario_id: int) -> str:
    return f"pedidos:checkout:{usuario_id}"


# ---- Carrinho -------------------------------------------------------------

async def itens(usuario_id: int) -> dict[int, int]:
    dados = await redis.hgetall(chave_carrinho(usuario_id))
    return {int(pid): int(qtd) for pid, qtd in dados.items()}


async def gravar_item(usuario_id: int, produto_id: int, quantidade: int) -> None:
    chave = chave_carrinho(usuario_id)
    async with redis.pipeline(transaction=True) as pipe:
        pipe.hset(chave, str(produto_id), quantidade)
        pipe.expire(chave, config.carrinho_ttl)
        await pipe.execute()


async def remover_item(usuario_id: int, produto_id: int) -> None:
    await redis.hdel(chave_carrinho(usuario_id), str(produto_id))


async def esvaziar(usuario_id: int) -> None:
    await redis.delete(chave_carrinho(usuario_id))


# ---- Reservas -------------------------------------------------------------

async def reservar(usuario_id: int, produtos: list[int]) -> dict[int, bool]:
    """Reserva (ou renova) os exemplares únicos para o usuário."""
    if not produtos:
        return {}
    resultado = await _reservar(
        keys=[chave_reserva(p) for p in produtos],
        args=[str(usuario_id), config.reserva_ttl * 1000],
    )
    return {p: bool(r) for p, r in zip(produtos, resultado)}


async def liberar(usuario_id: int, produtos: list[int], inclusive_trocas: bool = False) -> None:
    if produtos:
        await _liberar(
            keys=[chave_reserva(p) for p in produtos],
            args=[str(usuario_id), "1" if inclusive_trocas else "0"],
        )


async def situacao_reservas(produtos: list[int]) -> dict[int, tuple[str | None, datetime | None]]:
    """Dono e horário de expiração da reserva de cada exemplar (None se não tiver prazo)."""
    if not produtos:
        return {}
    async with redis.pipeline(transaction=False) as pipe:
        for p in produtos:
            pipe.get(chave_reserva(p))
            pipe.pttl(chave_reserva(p))
        respostas = await pipe.execute()
    agora = datetime.now(timezone.utc)
    situacao = {}
    for i, p in enumerate(produtos):
        dono, pttl = respostas[2 * i], respostas[2 * i + 1]
        expira = agora + timedelta(milliseconds=pttl) if dono and pttl > 0 else None
        situacao[p] = (dono, expira)
    return situacao


# ---- Integração com o cache do catálogo -----------------------------------

async def invalidar_catalogo(produtos: list[int]) -> None:
    """Descarta o cache do catálogo dos produtos que tiveram o estoque alterado.

    Usa as mesmas chaves do serviço de catálogo: a versão das listas
    (catalogo:versao) e o detalhe de cada produto (catalogo:produto:{id}).
    """
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incr("catalogo:versao")
        for p in produtos:
            pipe.delete(f"catalogo:produto:{p}")
        await pipe.execute()


async def redis_ok() -> bool:
    try:
        return bool(await redis.ping())
    except Exception:
        return False
