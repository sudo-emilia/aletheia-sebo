"""Formatos de entrada e saída da API de pedidos."""

import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from . import entrega

UF = Literal[
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
]
Status = Literal["pago", "separando", "enviado", "saiu_entrega", "entregue"]

# Situação de cada item no carrinho
Situacao = Literal[
    "reservado",            # exemplar único reservado para este usuário
    "reserva_expirada",     # exemplar único ainda disponível, mas sem reserva
    "reservado_por_outro",  # exemplar único no carrinho de outra pessoa
    "aguardando_troca",     # separado para a troca do usuário; sai depois que o sebo recebe o livro dele
    "vendido",              # exemplar único já comprado
    "disponivel",           # item com estoque, quantidade disponível
    "estoque_insuficiente", # item com estoque menor que a quantidade pedida
    "esgotado",             # item com estoque zerado
    "indisponivel",         # produto removido do acervo
]


def _so_digitos(tamanhos: tuple[int, ...], nome: str):
    def validar(valor: str) -> str:
        digitos = re.sub(r"\D", "", valor)
        if len(digitos) not in tamanhos:
            raise ValueError(f"{nome} inválido.")
        return digitos
    return validar


def _limpar(texto: str) -> str:
    return " ".join(texto.split())


def Texto(maximo: int):
    """Texto obrigatório, com espaços repetidos removidos."""
    return Annotated[str, Field(min_length=1, max_length=maximo), AfterValidator(_limpar)]


Cep = Annotated[str, AfterValidator(_so_digitos((8,), "CEP"))]
Telefone = Annotated[str, AfterValidator(_so_digitos((10, 11), "Telefone"))]


# ---- Endereços ------------------------------------------------------------

class EnderecoEntrada(BaseModel):
    destinatario: Texto(120)
    telefone: Telefone
    cep: Cep
    logradouro: Texto(200)
    numero: Texto(20)
    complemento: Annotated[str, Field(max_length=100), AfterValidator(_limpar)] | None = None
    bairro: Texto(100)
    cidade: Texto(100)
    uf: UF


class EnderecoSaida(EnderecoEntrada):
    model_config = ConfigDict(from_attributes=True)

    id: int
    frete: float = 0


class FreteSaida(BaseModel):
    valor: float
    faixa: Literal["mesma_cidade", "mesmo_estado", "outros_estados"]
    origem: str


# ---- Carrinho -------------------------------------------------------------

class ItemCarrinhoEntrada(BaseModel):
    produto_id: int = Field(gt=0)
    quantidade: int = Field(default=1, ge=1, le=99)


class QuantidadeEntrada(BaseModel):
    quantidade: int = Field(ge=1, le=99)


class SincronizarEntrada(BaseModel):
    """Itens do carrinho montado no navegador antes do login."""

    itens: list[ItemCarrinhoEntrada] = Field(max_length=50)


class ProdutoResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titulo: str
    autor: str
    tipo: str
    preco: float
    fotos: list[str]
    isbn: str | None = None
    exemplar_unico: bool
    estoque: int


class ItemCarrinhoSaida(BaseModel):
    produto_id: int
    produto: ProdutoResumo | None
    quantidade: int
    situacao: Situacao
    mensagem: str | None = None
    reserva_expira_em: datetime | None = None
    subtotal: float


class ItemRecusado(BaseModel):
    produto_id: int
    mensagem: str


class CarrinhoSaida(BaseModel):
    itens: list[ItemCarrinhoSaida]
    # Soma dos itens que podem ser comprados agora
    subtotal: float
    reserva_expira_em: datetime | None = None
    aviso: str | None = None
    # Itens que não entraram no carrinho (na sincronização após o login)
    nao_adicionados: list[ItemRecusado] = []


# ---- Pedidos --------------------------------------------------------------

class PagamentoEntrada(BaseModel):
    """Pagamento simulado: Pix é aprovado; cartão terminado em 0002 é recusado."""

    metodo: Literal["pix", "cartao"]
    numero_cartao: str | None = Field(default=None, examples=["4111 1111 1111 1111"])

    @model_validator(mode="after")
    def validar_cartao(self):
        if self.metodo == "cartao":
            digitos = re.sub(r"\D", "", self.numero_cartao or "")
            if not 13 <= len(digitos) <= 19:
                raise ValueError("Número do cartão inválido.")
            self.numero_cartao = digitos
        else:
            self.numero_cartao = None
        return self


class PedidoEntrada(BaseModel):
    endereco_id: int
    # Usa o crédito de troca disponível; o restante é cobrado no pagamento
    usar_credito: bool = False
    # Dispensável quando o crédito cobre o total
    pagamento: PagamentoEntrada | None = None


class ItemPedidoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    produto_id: int
    titulo: str
    autor: str
    tipo: str
    exemplar_unico: bool
    preco_unitario: float
    quantidade: int


class HistoricoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Status
    alterado_por: int | None
    alterado_por_nome: str | None
    alterado_em: datetime


class PosicaoRastreio(BaseModel):
    descricao: str
    local: str
    momento: datetime


class PedidoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario_id: int
    status: Status
    endereco: dict
    metodo_pagamento: Literal["pix", "cartao", "credito"]
    cartao_final: str | None
    subtotal: float
    frete: float
    credito_usado: float
    total: float
    valor_pago: float = 0
    criado_em: datetime
    itens: list[ItemPedidoSaida]
    historico: list[HistoricoSaida]
    # Entrega simulada (preenchida a partir do envio)
    codigo_rastreio: str | None = None
    previsao_entrega: date | None = None
    entrega_confirmada_por: Literal["correios", "cliente"] | None = None
    rastreio: list[PosicaoRastreio] = []

    @model_validator(mode="after")
    def calcular_campos(self):
        # Valor cobrado no Pix ou no cartão, depois do crédito
        self.valor_pago = round(self.total - self.credito_usado, 2)
        self.rastreio = [
            PosicaoRastreio(**p)
            for p in entrega.posicoes(self.historico, self.endereco, self.entrega_confirmada_por)
        ]
        return self


class PaginaPedidos(BaseModel):
    itens: list[PedidoSaida]
    total: int
    pagina: int
    por_pagina: int


class StatusEntrada(BaseModel):
    """Próximo status pelo painel. A entrega é registrada pelos Correios ou pelo cliente."""

    status: Literal["separando", "enviado", "saiu_entrega"]
