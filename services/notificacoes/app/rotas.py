"""Rotas da API de notificações e o WebSocket."""

import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import conexoes, consumidor
from .autenticacao import TokenInvalido, decodificar, usuario_do_token
from .banco import Sessao, obter_sessao
from .config import config
from .esquemas import NotificacaoSaida, PaginaNotificacoes
from .modelos import Notificacao
from .processamento import contar_nao_lidas

router = APIRouter()


def _agora() -> datetime:
    return datetime.now().replace(microsecond=0)


async def _avisar_contador(usuario_id: int, sessao: AsyncSession) -> None:
    """Atualiza o contador do sino nas outras abas abertas do usuário."""
    if conexoes.conectado(usuario_id):
        await conexoes.enviar(usuario_id, {
            "tipo": "nao_lidas", "nao_lidas": await contar_nao_lidas(sessao, usuario_id),
        })


# ---- Tempo real ---------------------------------------------------------

@router.websocket("/ws")
async def websocket(ws: WebSocket):
    """Canal de notificações em tempo real.

    Depois de abrir a conexão, o navegador envia `{"token": "<JWT>"}` como
    primeira mensagem. O token não vai na URL, para não ficar registrado nos
    logs de acesso. Sem token válido no prazo, a conexão é fechada (código 4401).
    """
    await ws.accept()
    try:
        primeira = await asyncio.wait_for(ws.receive_json(), timeout=config.ws_prazo_token)
        usuario = decodificar(str(primeira.get("token", "")))
    except (asyncio.TimeoutError, TokenInvalido, ValueError, AttributeError, KeyError):
        await ws.close(code=4401, reason="Login necessário")
        return
    except WebSocketDisconnect:
        return

    usuario_id = usuario["id"]
    conexoes.adicionar(usuario_id, ws)
    try:
        async with Sessao() as sessao:
            nao_lidas = await contar_nao_lidas(sessao, usuario_id)
        await ws.send_json({"tipo": "conectado", "usuario": usuario.get("nome"), "nao_lidas": nao_lidas})
        # Mantém a conexão aberta; o navegador pode enviar "ping" para testar
        while True:
            mensagem = await ws.receive_text()
            if mensagem == "ping":
                await ws.send_json({"tipo": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        conexoes.remover(usuario_id, ws)


# ---- Histórico (sino) ---------------------------------------------------

@router.get("/notificacoes", response_model=PaginaNotificacoes, tags=["Notificações"])
async def listar(
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(20, ge=1, le=100),
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Notificações do usuário, das mais recentes para as mais antigas."""
    filtro = Notificacao.usuario_id == usuario["id"]
    total = await sessao.scalar(select(func.count()).select_from(Notificacao).where(filtro))
    itens = await sessao.scalars(
        select(Notificacao).where(filtro).order_by(Notificacao.id.desc())
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    )
    return PaginaNotificacoes(
        itens=[NotificacaoSaida.model_validate(n) for n in itens],
        total=total,
        nao_lidas=await contar_nao_lidas(sessao, usuario["id"]),
        pagina=pagina,
        por_pagina=por_pagina,
    )


@router.post("/notificacoes/{notificacao_id}/lida", status_code=204, tags=["Notificações"])
async def marcar_lida(
    notificacao_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    notificacao = await sessao.get(Notificacao, notificacao_id)
    if notificacao is None or notificacao.usuario_id != usuario["id"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notificação não encontrada.")
    if notificacao.lida_em is None:
        notificacao.lida_em = _agora()
        await sessao.commit()
        await _avisar_contador(usuario["id"], sessao)


@router.post("/notificacoes/lidas", status_code=204, tags=["Notificações"])
async def marcar_todas_lidas(
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    await sessao.execute(
        update(Notificacao)
        .where(Notificacao.usuario_id == usuario["id"], Notificacao.lida_em.is_(None))
        .values(lida_em=_agora())
    )
    await sessao.commit()
    await _avisar_contador(usuario["id"], sessao)


# ---- Sistema ------------------------------------------------------------

@router.get("/estatisticas", tags=["Sistema"])
async def estatisticas():
    """Conexão com o RabbitMQ, mensagens tratadas e conexões WebSocket abertas."""
    return {"fila": "notificacoes", **consumidor.estado, **conexoes.estatisticas()}


@router.get("/saude", tags=["Sistema"])
async def saude(sessao: AsyncSession = Depends(obter_sessao)):
    try:
        await sessao.execute(text("SELECT 1"))
        mysql = "ok"
    except Exception:
        mysql = "indisponivel"
    return JSONResponse(
        {"servidor": config.servidor_nome, "mysql": mysql, "rabbitmq": consumidor.estado["rabbitmq"]},
        status_code=200 if mysql == "ok" else 503,
    )
