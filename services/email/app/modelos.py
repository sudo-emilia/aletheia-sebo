"""Tabelas usadas pelo serviço de e-mail no MySQL."""

from datetime import datetime

from sqlalchemy import String, func
from sqlalchemy.orm import Mapped, mapped_column

from .banco import Base


class EmailEnviado(Base):
    """Registro de cada e-mail enviado; evento_id é único (deduplicação)."""

    __tablename__ = "emails_enviados"

    id: Mapped[int] = mapped_column(primary_key=True)
    evento_id: Mapped[int] = mapped_column(unique=True)
    tipo: Mapped[str] = mapped_column(String(50))
    para: Mapped[str] = mapped_column(String(254))
    assunto: Mapped[str] = mapped_column(String(200))
    enviado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class Usuario(Base):
    """Somente leitura: nome e e-mail do destinatário."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
