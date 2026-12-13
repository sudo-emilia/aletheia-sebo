"""Conexões WebSocket abertas, agrupadas por usuário.

Um mesmo usuário pode estar com o site aberto em várias abas ou aparelhos:
cada notificação é enviada para todas as conexões dele. As conexões vivem
na memória deste serviço, que roda em uma única instância.
"""

import logging
from collections import defaultdict

from fastapi import WebSocket

log = logging.getLogger("uvicorn.error")

_conexoes: dict[int, set[WebSocket]] = defaultdict(set)


def adicionar(usuario_id: int, ws: WebSocket) -> None:
    _conexoes[usuario_id].add(ws)


def remover(usuario_id: int, ws: WebSocket) -> None:
    abertas = _conexoes.get(usuario_id)
    if abertas is not None:
        abertas.discard(ws)
        if not abertas:
            del _conexoes[usuario_id]


def conectado(usuario_id: int) -> bool:
    return bool(_conexoes.get(usuario_id))


async def enviar(usuario_id: int, mensagem: dict) -> int:
    """Envia a mensagem a todas as conexões do usuário; devolve quantas receberam."""
    entregues = 0
    for ws in list(_conexoes.get(usuario_id, ())):
        try:
            await ws.send_json(mensagem)
            entregues += 1
        except Exception:
            # Conexão encerrada sem aviso: sai da lista
            remover(usuario_id, ws)
    return entregues


def estatisticas() -> dict:
    return {
        "usuarios_conectados": len(_conexoes),
        "conexoes_abertas": sum(len(c) for c in _conexoes.values()),
    }
