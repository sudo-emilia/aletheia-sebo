"""Tabelas usadas pelo serviço de pedidos no MySQL."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .banco import Base


class Produto(Base):
    """Tabela do catálogo. Aqui é lida e tem o estoque baixado na compra."""

    __tablename__ = "produtos"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(200))
    autor: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(20))
    preco: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    fotos: Mapped[list] = mapped_column(JSON, default=list)
    isbn: Mapped[str | None] = mapped_column(String(13))
    exemplar_unico: Mapped[bool] = mapped_column(default=True)
    estoque: Mapped[int] = mapped_column(default=1)


class Endereco(Base):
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


class Pedido(Base):
    __tablename__ = "pedidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    endereco_id: Mapped[int | None]
    # Cópia do endereço no momento da compra
    endereco: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(15), default="pago")
    metodo_pagamento: Mapped[str] = mapped_column(String(10))
    cartao_final: Mapped[str | None] = mapped_column(String(4))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    frete: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    credito_usado: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # Entrega simulada: código fictício no formato dos Correios e previsão em dias úteis
    codigo_rastreio: Mapped[str | None] = mapped_column(String(13))
    previsao_entrega: Mapped[date | None]
    # Quem registrou a entrega: os Correios (pelo painel) ou o próprio cliente
    entrega_confirmada_por: Mapped[str | None] = mapped_column(String(10))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    atualizado_em: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )

    itens: Mapped[list["ItemPedido"]] = relationship(
        lazy="selectin", order_by="ItemPedido.id", cascade="all, delete-orphan"
    )
    historico: Mapped[list["HistoricoStatus"]] = relationship(
        lazy="selectin", order_by="HistoricoStatus.id", cascade="all, delete-orphan"
    )


class ItemPedido(Base):
    """Item comprado, com os dados do produto copiados no momento da compra."""

    __tablename__ = "itens_pedido"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"))
    produto_id: Mapped[int]
    titulo: Mapped[str] = mapped_column(String(200))
    autor: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(20))
    exemplar_unico: Mapped[bool]
    preco_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    quantidade: Mapped[int]


class HistoricoStatus(Base):
    """Cada mudança de status do pedido, com quem fez e quando."""

    __tablename__ = "pedidos_historico"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"))
    status: Mapped[str] = mapped_column(String(15))
    alterado_por: Mapped[int | None]
    alterado_por_nome: Mapped[str | None] = mapped_column(String(120))
    alterado_em: Mapped[datetime] = mapped_column(server_default=func.now())


# ---- Tabelas do serviço de trocas usadas na compra ------------------------

class Troca(Base):
    """Troca aceita com livro do acervo: o exemplar fica separado para o usuário."""

    __tablename__ = "trocas"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    titulo: Mapped[str] = mapped_column(String(200))
    retorno: Mapped[str] = mapped_column(String(10))
    produto_id: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(15))


class MensagemTroca(Base):
    __tablename__ = "trocas_mensagens"

    id: Mapped[int] = mapped_column(primary_key=True)
    troca_id: Mapped[int]
    autor: Mapped[str] = mapped_column(String(10))
    autor_id: Mapped[int | None]
    autor_nome: Mapped[str | None] = mapped_column(String(120))
    acao: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(15))
    mensagem: Mapped[str | None] = mapped_column(String(2000))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class Credito(Base):
    __tablename__ = "creditos"

    usuario_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    saldo: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class MovimentoCredito(Base):
    __tablename__ = "creditos_movimentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int]
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    origem: Mapped[str] = mapped_column(String(10))
    referencia_id: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class EventoSaida(Base):
    """Eventos a publicar no RabbitMQ (publicados pelo retransmissor do serviço de trocas)."""

    __tablename__ = "eventos_saida"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(50))
    dados: Mapped[dict] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    publicado_em: Mapped[datetime | None]
