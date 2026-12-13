"""Formatos de entrada e saída da API do catálogo."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

Tipo = Literal["livro_novo", "livro_usado", "independente", "vinil", "cd", "dvd"]
Estado = Literal["novo", "muito_bom", "bom", "regular"]
Ordem = Literal["recentes", "menor_preco", "maior_preco"]

TIPOS_LIVRO = {"livro_novo", "livro_usado", "independente"}


class ProdutoEntrada(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    autor: str = Field(min_length=1, max_length=200)
    tipo: Tipo
    genero: str | None = Field(default=None, max_length=60)
    preco: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    estado: Estado
    descricao: str | None = None
    historia: str | None = None
    selos: list[str] = []
    fotos: list[str] = []
    exemplar_unico: bool = True
    estoque: int = Field(default=1, ge=0)

    @model_validator(mode="after")
    def validar_estoque(self):
        # Exemplar único tem no máximo uma unidade
        if self.exemplar_unico and self.estoque > 1:
            raise ValueError("Exemplar único deve ter estoque 0 ou 1.")
        return self


class ProdutoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titulo: str
    autor: str
    tipo: Tipo
    genero: str | None
    preco: float
    estado: Estado
    descricao: str | None
    historia: str | None
    selos: list[str]
    fotos: list[str]
    exemplar_unico: bool
    estoque: int
    criado_em: datetime

    @computed_field
    @property
    def disponivel_troca(self) -> bool:
        # Somente livros podem ser pedidos em uma troca
        return self.tipo in TIPOS_LIVRO


class PaginaProdutos(BaseModel):
    itens: list[ProdutoSaida]
    total: int
    pagina: int
    por_pagina: int
