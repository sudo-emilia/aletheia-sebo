"""Cache do catálogo no Redis (padrão cache-aside).

Fluxo de leitura: o serviço consulta o Redis; se a chave não existe (miss),
busca no MySQL e grava o resultado no Redis com TTL.
Fluxo de escrita: o serviço grava no MySQL e invalida o cache.

Invalidação das listas: as chaves de busca incluem um número de versão
(catalogo:versao). Cada alteração no catálogo incrementa a versão, e as
chaves antigas deixam de ser usadas e expiram pelo TTL.

Se o Redis estiver fora do ar, as funções não geram erro: o serviço
continua respondendo direto do MySQL, apenas mais devagar. Após uma falha,
o Redis deixa de ser consultado por alguns segundos (PAUSA_APOS_FALHA), para
que cada requisição não espere o tempo limite de conexão.
"""

import hashlib
import json
import logging
import time

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError

from .config import config

log = logging.getLogger("catalogo.cache")

PREFIXO = "catalogo"
CHAVE_VERSAO = f"{PREFIXO}:versao"
CHAVE_ESTATISTICAS = f"{PREFIXO}:estatisticas"
PAUSA_APOS_FALHA = 5  # segundos

redis = Redis(
    host=config.redis_host,
    port=config.redis_port,
    password=config.redis_password or None,
    decode_responses=True,
    socket_timeout=0.5,
    socket_connect_timeout=0.5,
    retry=Retry(NoBackoff(), 0),  # sem novas tentativas: a falha é tratada pela pausa
)

_redis_pausado_ate = 0.0


def _disponivel() -> bool:
    return time.monotonic() >= _redis_pausado_ate


def _registrar_falha(operacao: str, erro: Exception) -> None:
    global _redis_pausado_ate
    _redis_pausado_ate = time.monotonic() + PAUSA_APOS_FALHA
    log.warning("Redis indisponível (%s): %s", operacao, erro)


async def _contar(campo: str) -> None:
    try:
        await redis.hincrby(CHAVE_ESTATISTICAS, campo, 1)
    except RedisError as erro:
        _registrar_falha("estatísticas", erro)


async def ler(chave: str | None):
    """Devolve o valor guardado ou None (miss ou Redis indisponível)."""
    if chave is None or not _disponivel():
        return None
    try:
        valor = await redis.get(chave)
    except RedisError as erro:
        _registrar_falha("leitura", erro)
        return None
    await _contar("hits" if valor is not None else "misses")
    return json.loads(valor) if valor is not None else None


async def gravar(chave: str | None, dados) -> None:
    if chave is None or not _disponivel():
        return
    try:
        await redis.set(chave, json.dumps(dados, ensure_ascii=False), ex=config.cache_ttl)
    except RedisError as erro:
        _registrar_falha("gravação", erro)


async def chave_lista(nome: str, parametros: dict) -> str | None:
    """Chave de uma consulta de lista, ligada à versão atual do catálogo."""
    if not _disponivel():
        return None
    try:
        versao = await redis.get(CHAVE_VERSAO) or "0"
    except RedisError as erro:
        _registrar_falha("versão", erro)
        return None
    texto = json.dumps(parametros, sort_keys=True, default=str)
    resumo = hashlib.sha1(texto.encode()).hexdigest()[:16]
    return f"{PREFIXO}:v{versao}:{nome}:{resumo}"


def chave_produto(produto_id: int) -> str:
    return f"{PREFIXO}:produto:{produto_id}"


async def invalidar(produto_id: int | None = None) -> None:
    """Descarta o cache afetado por uma alteração no catálogo."""
    # A invalidação é sempre tentada, mesmo durante a pausa, para não deixar
    # dados desatualizados no cache quando o Redis voltar
    try:
        await redis.incr(CHAVE_VERSAO)
        if produto_id is not None:
            await redis.delete(chave_produto(produto_id))
    except RedisError as erro:
        _registrar_falha("invalidação", erro)


async def estatisticas() -> dict:
    try:
        dados = await redis.hgetall(CHAVE_ESTATISTICAS)
        chaves = 0
        async for _ in redis.scan_iter(match=f"{PREFIXO}:*", count=500):
            chaves += 1
    except RedisError:
        return {"redis": "indisponivel"}
    hits = int(dados.get("hits", 0))
    misses = int(dados.get("misses", 0))
    total = hits + misses
    return {
        "redis": "ok",
        "chaves": chaves,
        "hits": hits,
        "misses": misses,
        "taxa_acerto": round(hits / total, 3) if total else 0.0,
    }


async def redis_ok() -> bool:
    try:
        return bool(await redis.ping())
    except RedisError:
        return False
