"""Tabelas usadas pelo serviço de usuários no MySQL."""

from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .banco import Base


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(60))  # hash bcrypt
    papel: Mapped[str] = mapped_column(String(10), default="cliente")  # cliente ou admin
    # Administrador que criou a conta (vazio no cadastro público e no admin inicial)
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )


class EventoSaida(Base):
    """Eventos a publicar no RabbitMQ (transactional outbox, publicados pelo serviço de trocas)."""

    __tablename__ = "eventos_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(50))
    dados: Mapped[dict] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    publicado_em: Mapped[datetime | None]
