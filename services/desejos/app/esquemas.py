"""Formatos de entrada e saída da API da lista de desejos."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Situacao = Literal["disponivel", "esgotado", "removido"]


class DesejoEntrada(BaseModel):
    produto_id: int


class NovoExemplar(BaseModel):
    """Outro exemplar da mesma obra (mesmo título e autor) disponível no acervo."""

    produto_id: int
    preco: float
    estado: str


class DesejoSaida(BaseModel):
    produto_id: int
    titulo: str
    autor: str
    tipo: str
    criado_em: datetime
    situacao: Situacao
    preco: float | None
    foto: str | None
    novo_exemplar: NovoExemplar | None = None


class MaisDesejado(BaseModel):
    titulo: str
    autor: str
    leitores: int
    disponivel: bool
