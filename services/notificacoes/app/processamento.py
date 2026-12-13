"""Tratamento de cada evento da fila `notificacoes`.

1. Monta o texto do aviso (textos.py) e descobre os destinatários.
2. Grava uma notificação por destinatário no MySQL (histórico do sino).
3. Envia pelo WebSocket para quem estiver com o site aberto.

A chave única (evento_id, usuario_id) faz a deduplicação: se o mesmo evento
chega de novo, a gravação falha e nada é reenviado ao navegador.
"""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from . import conexoes, textos
from .banco import Sessao
from .esquemas import NotificacaoSaida
from .modelos import Notificacao, Usuario


async def contar_nao_lidas(sessao: AsyncSession, usuario_id: int) -> int:
    return await sessao.scalar(
        select(func.count()).select_from(Notificacao)
        .where(Notificacao.usuario_id == usuario_id, Notificacao.lida_em.is_(None))
    )


async def _destinatarios(sessao: AsyncSession, aviso: textos.Aviso, dados: dict) -> list[int]:
    if aviso.destinatario == "admins":
        return list(await sessao.scalars(select(Usuario.id).where(Usuario.papel == "admin")))
    usuario_id = dados.get("usuario_id")
    return [int(usuario_id)] if usuario_id is not None else []


async def processar(evento: dict) -> str:
    aviso = textos.montar(evento)
    if aviso is None:
        return "ignoradas"

    async with Sessao() as sessao:
        ids = await _destinatarios(sessao, aviso, evento["dados"])
        if not ids:
            return "ignoradas"
        novas = [
            Notificacao(
                usuario_id=uid, evento_id=evento["id"], tipo=evento["tipo"],
                titulo=aviso.titulo[:120], mensagem=aviso.mensagem[:500],
                ref_tipo=aviso.ref_tipo, ref_id=aviso.ref_id,
            )
            for uid in ids
        ]
        sessao.add_all(novas)
        try:
            await sessao.commit()
        except IntegrityError:
            # O evento já tinha sido tratado (entrega repetida pelo RabbitMQ)
            await sessao.rollback()
            return "repetidas"

        for notificacao in novas:
            if conexoes.conectado(notificacao.usuario_id):
                await sessao.refresh(notificacao)
                await conexoes.enviar(notificacao.usuario_id, {
                    "tipo": "notificacao",
                    "notificacao": NotificacaoSaida.model_validate(notificacao).model_dump(mode="json"),
                    "nao_lidas": await contar_nao_lidas(sessao, notificacao.usuario_id),
                })
    return "processadas"
