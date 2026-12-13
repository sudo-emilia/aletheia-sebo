"""Tabelas usadas pelo serviço de notificações no MySQL."""

from datetime import datetime

from sqlalchemy import String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from .banco import Base


class Notificacao(Base):
    __tablename__ = "notificacoes"
    __table_args__ = (UniqueConstraint("evento_id", "usuario_id", name="uq_notificacoes_evento"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    evento_id: Mapped[int]
    tipo: Mapped[str] = mapped_column(String(50))
    titulo: Mapped[str] = mapped_column(String(120))
    mensagem: Mapped[str] = mapped_column(String(500))
    # Item relacionado (troca, pedido, crédito ou produto), usado pelo site para abrir o detalhe
    ref_tipo: Mapped[str | None] = mapped_column(String(20))
    ref_id: Mapped[int | None]
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    lida_em: Mapped[datetime | None]


class Usuario(Base):
    """Somente leitura: usada para encontrar os administradores."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    papel: Mapped[str] = mapped_column(String(10))
