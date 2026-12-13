"""Formatos de saída da API de notificações."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificacaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: str
    titulo: str
    mensagem: str
    ref_tipo: str | None
    ref_id: int | None
    criado_em: datetime
    lida_em: datetime | None


class PaginaNotificacoes(BaseModel):
    itens: list[NotificacaoSaida]
    total: int
    nao_lidas: int
    pagina: int
    por_pagina: int
