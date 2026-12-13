"""Tabelas usadas pelo serviço de trocas no MySQL."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .banco import Base


class Troca(Base):
    __tablename__ = "trocas"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    usuario_nome: Mapped[str] = mapped_column(String(120))
    # Livro oferecido pelo usuário
    titulo: Mapped[str] = mapped_column(String(200))
    autor: Mapped[str] = mapped_column(String(200))
    estado: Mapped[str] = mapped_column(String(20))
    selos: Mapped[list] = mapped_column(JSON, default=list)
    fotos: Mapped[list] = mapped_column(JSON, default=list)
    historia: Mapped[str | None] = mapped_column(Text)
    # Origem do envio (cópia do endereço) e frete pago pelo usuário
    endereco: Mapped[dict] = mapped_column(JSON)
    frete_envio: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # Termos atuais da negociação
    retorno: Mapped[str] = mapped_column(String(10))  # credito ou item
    produto_id: Mapped[int | None]
    produto_titulo: Mapped[str | None] = mapped_column(String(200))
    valor_credito: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(15), default="enviada")
    # Produto criado no catálogo a partir do livro recebido
    produto_criado_id: Mapped[int | None]
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )

    mensagens: Mapped[list["MensagemTroca"]] = relationship(
        lazy="selectin", order_by="MensagemTroca.id", cascade="all, delete-orphan"
    )


class MensagemTroca(Base):
    """Histórico da negociação: cada ação, quem fez, quando e a oferta da vez."""

    __tablename__ = "trocas_mensagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    troca_id: Mapped[int] = mapped_column(ForeignKey("trocas.id"))
    autor: Mapped[str] = mapped_column(String(10))  # usuario, admin ou sistema
    autor_id: Mapped[int | None]
    autor_nome: Mapped[str | None] = mapped_column(String(120))
    acao: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(15))  # status da troca depois da ação
    mensagem: Mapped[str | None] = mapped_column(Text)
    oferta: Mapped[dict | None] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class Credito(Base):
    """Saldo de crédito na loja de cada usuário."""

    __tablename__ = "creditos"

    usuario_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    saldo: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))


class MovimentoCredito(Base):
    __tablename__ = "creditos_movimentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2))  # positivo entra, negativo sai
    origem: Mapped[str] = mapped_column(String(10))  # troca ou pedido
    referencia_id: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class EventoSaida(Base):
    """Eventos a publicar no RabbitMQ (transactional outbox)."""

    __tablename__ = "eventos_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(50))
    dados: Mapped[dict] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    publicado_em: Mapped[datetime | None]


class Endereco(Base):
    """Tabela do serviço de pedidos: a origem do envio vem do endereço salvo."""

    __tablename__ = "enderecos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    destinatario: Mapped[str] = mapped_column(String(120))
    telefone: Mapped[str] = mapped_column(String(11))
    cep: Mapped[str] = mapped_column(String(8))
    logradouro: Mapped[str] = mapped_column(String(200))
    numero: Mapped[str] = mapped_column(String(20))
    complemento: Mapped[str | None] = mapped_column(String(100))
    bairro: Mapped[str] = mapped_column(String(100))
    cidade: Mapped[str] = mapped_column(String(100))
    uf: Mapped[str] = mapped_column(String(2))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class Produto(Base):
    """Tabela do catálogo: consulta do livro pedido e cadastro do livro recebido."""

    __tablename__ = "produtos"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(200))
    autor: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(20))
    genero: Mapped[str | None] = mapped_column(String(60))
    preco: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    estado: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str | None] = mapped_column(Text)
    historia: Mapped[str | None] = mapped_column(Text)
    selos: Mapped[list] = mapped_column(JSON, default=list)
    fotos: Mapped[list] = mapped_column(JSON, default=list)
    exemplar_unico: Mapped[bool] = mapped_column(default=True)
    estoque: Mapped[int] = mapped_column(default=1)
