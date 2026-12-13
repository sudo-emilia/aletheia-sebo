"""Verificação do estado do sistema, usada pelo painel administrativo.

Cada réplica é consultada diretamente pelo nome do container (por exemplo,
catalogo-2), sem passar pelo Nginx: assim fica visível qual servidor
específico está fora do ar. As consultas rodam em paralelo, cada uma com
tempo limite curto, para que um serviço parado não atrase a página.

Fontes:
- `/saude` e `/estatisticas` de cada microserviço (HTTP interno);
- API de gerenciamento do RabbitMQ (filas, mensagens e consumidores);
- Redis (estatísticas do cache e reservas ativas);
- MySQL (eventos aguardando publicação).
"""

import asyncio

import httpx
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select, text

from .banco import Sessao
from .config import config
from .modelos import EventoSaida

PORTA = 8000

# Grupos de servidores: réplicas de um mesmo serviço ficam juntas
GRUPOS = {
    "catalogo": ["catalogo-1", "catalogo-2", "catalogo-3"],
    "pedidos": ["pedidos-1", "pedidos-2"],
    "usuarios": ["usuarios"],
    "trocas": ["trocas"],
    "notificacoes": ["notificacoes"],
    "desejos": ["desejos"],
    "email": ["email"],
}

# Serviços sem os quais o site não funciona (todas as réplicas fora = falha grave)
ESSENCIAIS = {"catalogo", "pedidos", "usuarios"}

# Serviços que consomem filas do RabbitMQ
CONSUMIDORES = {"notificacoes": "notificacoes", "email": "email", "desejos": "desejos"}

MENSAGENS = {
    "ok": "Site funcionando normalmente.",
    "alerta": "Um dos servidores está com problema, mas o site continua no ar. Avise o suporte técnico.",
    "falha": "O site está com uma falha grave e pode estar fora do ar. Avise o suporte técnico.",
}

redis = Redis(
    host=config.redis_host,
    port=config.redis_port,
    password=config.redis_password or None,
    decode_responses=True,
    socket_timeout=1,
    socket_connect_timeout=1,
)


async def _get_json(cliente: httpx.AsyncClient, url: str, **kwargs) -> dict:
    resposta = await cliente.get(url, timeout=config.verificacao_timeout, **kwargs)
    resposta.raise_for_status()
    return resposta.json()


async def _servidor(cliente: httpx.AsyncClient, nome: str) -> dict:
    try:
        dados = await _get_json(cliente, f"http://{nome}:{PORTA}/saude")
        return {"nome": nome, "no_ar": True, "detalhes": dados}
    except Exception as erro:
        return {"nome": nome, "no_ar": False, "erro": type(erro).__name__}


async def _consumidor(cliente: httpx.AsyncClient, servico: str) -> dict | None:
    try:
        return await _get_json(cliente, f"http://{servico}:{PORTA}/estatisticas")
    except Exception:
        return None


async def _filas(cliente: httpx.AsyncClient) -> dict:
    try:
        dados = await _get_json(
            cliente,
            f"http://{config.rabbitmq_host}:{config.rabbitmq_api_porta}/api/queues/%2F",
            auth=(config.rabbitmq_user, config.rabbitmq_password),
        )
    except Exception:
        return {"rabbitmq": "indisponivel", "filas": []}
    filas = [
        {
            "nome": f["name"],
            "mensagens": f.get("messages", 0),
            "prontas": f.get("messages_ready", 0),
            "em_processamento": f.get("messages_unacknowledged", 0),
            "consumidores": f.get("consumers", 0),
        }
        for f in dados
    ]
    return {"rabbitmq": "ok", "filas": sorted(filas, key=lambda f: f["nome"])}


async def _retransmissor(cliente: httpx.AsyncClient) -> dict | None:
    try:
        return await _get_json(cliente, f"http://trocas:{PORTA}/eventos/estatisticas")
    except Exception:
        return None


async def _cache() -> dict:
    try:
        dados = await redis.hgetall("catalogo:estatisticas")
        chaves = 0
        async for _ in redis.scan_iter(match="catalogo:*", count=500):
            chaves += 1
    except RedisError:
        return {"redis": "indisponivel"}
    hits, misses = int(dados.get("hits", 0)), int(dados.get("misses", 0))
    total = hits + misses
    return {
        "redis": "ok", "chaves": chaves, "hits": hits, "misses": misses,
        "taxa_acerto": round(hits / total, 3) if total else 0.0,
    }


async def reservas_ativas() -> dict | None:
    """Exemplares reservados agora: no carrinho (com prazo) e separados para trocas (sem prazo)."""
    try:
        carrinho = troca = 0
        async for chave in redis.scan_iter(match="reserva:produto:*", count=500):
            if await redis.pttl(chave) == -1:
                troca += 1
            else:
                carrinho += 1
    except RedisError:
        return None
    return {"total": carrinho + troca, "carrinho": carrinho, "troca": troca}


async def _banco() -> dict:
    try:
        async with Sessao() as sessao:
            await sessao.execute(text("SELECT 1"))
            pendentes = await sessao.scalar(
                select(func.count()).select_from(EventoSaida).where(EventoSaida.publicado_em.is_(None))
            )
        return {"mysql": "ok", "eventos_pendentes": pendentes}
    except Exception:
        return {"mysql": "indisponivel", "eventos_pendentes": None}


def situacao_geral(grupos: dict, banco: dict, cache: dict, filas: dict) -> str:
    if banco["mysql"] != "ok":
        return "falha"
    if any(grupos[g]["no_ar"] == 0 for g in ESSENCIAIS):
        return "falha"
    if any(g["no_ar"] < g["total"] for g in grupos.values()):
        return "alerta"
    if cache.get("redis") != "ok" or filas["rabbitmq"] != "ok":
        return "alerta"
    return "ok"


async def status_completo() -> dict:
    async with httpx.AsyncClient() as cliente:
        nomes = [n for servidores in GRUPOS.values() for n in servidores]
        servidores, consumidores, filas, retransmissor, cache, banco, reservas = await asyncio.gather(
            asyncio.gather(*(_servidor(cliente, n) for n in nomes)),
            asyncio.gather(*(_consumidor(cliente, s) for s in CONSUMIDORES)),
            _filas(cliente),
            _retransmissor(cliente),
            _cache(),
            _banco(),
            reservas_ativas(),
        )
    por_nome = {s["nome"]: s for s in servidores}
    grupos = {
        grupo: {
            "no_ar": sum(por_nome[n]["no_ar"] for n in membros),
            "total": len(membros),
            "servidores": [por_nome[n] for n in membros],
        }
        for grupo, membros in GRUPOS.items()
    }
    situacao = situacao_geral(grupos, banco, cache, filas)
    return {
        "situacao": situacao,
        "mensagem": MENSAGENS[situacao],
        "servicos": grupos,
        "banco": banco,
        "cache": cache,
        "reservas": reservas,
        "mensageria": {**filas, "retransmissor": retransmissor},
        "consumidores": dict(zip(CONSUMIDORES, consumidores)),
    }
