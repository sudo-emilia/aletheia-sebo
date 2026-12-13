"""Tabelas usadas pelo serviço de lista de desejos no MySQL."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from .banco import Base


class Desejo(Base):
    __tablename__ = "desejos"
    __table_args__ = (UniqueConstraint("usuario_id", "produto_id", name="uq_desejos_usuario_produto"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    produto_id: Mapped[int]
    # Cópia dos dados da obra, para reconhecer novos exemplares
    titulo: Mapped[str] = mapped_column(String(200))
    autor: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(20))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class EventoProcessado(Base):
    """Eventos de produto já tratados (deduplicação)."""

    __tablename__ = "desejos_eventos"

    evento_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    processado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class EventoSaida(Base):
    """Eventos a publicar no RabbitMQ (transactional outbox, publicados pelo serviço de trocas)."""

    __tablename__ = "eventos_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(50))
    dados: Mapped[dict] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    publicado_em: Mapped[datetime | None]


class Produto(Base):
    """Somente leitura: situação atual dos produtos do acervo."""

    __tablename__ = "produtos"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(200))
    autor: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(20))
    preco: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    estado: Mapped[str] = mapped_column(String(20))
    fotos: Mapped[list] = mapped_column(JSON, default=list)
    exemplar_unico: Mapped[bool] = mapped_column(default=True)
    estoque: Mapped[int] = mapped_column(default=1)
