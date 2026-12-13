"""Tabelas do catálogo no MySQL."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .banco import Base


class Produto(Base):
    __tablename__ = "produtos"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(200))
    autor: Mapped[str] = mapped_column(String(200))  # autor, artista ou diretor
    tipo: Mapped[str] = mapped_column(String(20))
    genero: Mapped[str | None] = mapped_column(String(60))
    preco: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    estado: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str | None] = mapped_column(Text)
    historia: Mapped[str | None] = mapped_column(Text)  # "história do exemplar"
    selos: Mapped[list] = mapped_column(JSON, default=list)
    fotos: Mapped[list] = mapped_column(JSON, default=list)
    exemplar_unico: Mapped[bool] = mapped_column(default=True)
    estoque: Mapped[int] = mapped_column(default=1)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )
