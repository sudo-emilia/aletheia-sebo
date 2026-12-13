"""Formatos de entrada e saída da API de trocas."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

Estado = Literal["novo", "muito_bom", "bom", "regular"]
Retorno = Literal["credito", "item"]
Status = Literal[
    "enviada", "em_analise", "contraproposta", "aceita",
    "recusada", "recebida", "concluida", "cancelada",
]
SELOS_LIVRO = {
    "com_dedicatoria", "com_anotacoes", "marcas_leitura",
    "paginas_amareladas", "capa_original", "primeira_edicao",
}
PREFIXO_FOTOS = "/uploads/trocas/"


def _limpar(texto: str) -> str:
    return " ".join(texto.split())


def _validar_selos(selos: list[str]) -> list[str]:
    invalidos = set(selos) - SELOS_LIVRO
    if invalidos:
        raise ValueError(f"Selos inválidos: {', '.join(sorted(invalidos))}.")
    return sorted(set(selos))


def _validar_fotos(fotos: list[str]) -> list[str]:
    for foto in fotos:
        if not foto.startswith(PREFIXO_FOTOS) or "/" in foto[len(PREFIXO_FOTOS):]:
            raise ValueError("Use fotos enviadas por /fotos.")
    return fotos


Texto200 = Annotated[str, Field(min_length=1, max_length=200), AfterValidator(_limpar)]
Mensagem = Annotated[str, Field(min_length=1, max_length=2000), AfterValidator(str.strip)]
Valor = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]


class Oferta(BaseModel):
    """O que o usuário recebe pelo livro."""

    retorno: Retorno
    produto_id: int | None = Field(default=None, description="Livro do acervo, quando retorno = item")
    valor_credito: Valor | None = Field(default=None, description="Valor do livro oferecido, em crédito")

    @model_validator(mode="after")
    def validar_item(self):
        if self.retorno == "item" and self.produto_id is None:
            raise ValueError("Informe o livro do acervo desejado.")
        if self.retorno == "credito":
            self.produto_id = None
        return self


class PropostaEntrada(BaseModel):
    # 1. Sobre o livro
    titulo: Texto200
    autor: Texto200
    estado: Estado
    selos: Annotated[list[str], AfterValidator(_validar_selos)] = []
    fotos: Annotated[list[str], Field(max_length=5), AfterValidator(_validar_fotos)] = []
    historia: Annotated[str, Field(max_length=2000), AfterValidator(str.strip)] | None = None
    # 2. Localização: endereço salvo (serviço de pedidos), usado para o frete
    endereco_id: int
    # 3. O que quer em troca
    retorno: Retorno
    produto_id: int | None = None
    mensagem: Annotated[str, Field(max_length=2000), AfterValidator(str.strip)] | None = None

    @model_validator(mode="after")
    def validar_item(self):
        if self.retorno == "item" and self.produto_id is None:
            raise ValueError("Informe o livro do acervo desejado.")
        if self.retorno == "credito":
            self.produto_id = None
        return self


class RespostaAdmin(BaseModel):
    acao: Literal["aceitar", "recusar", "contrapropor"]
    mensagem: Mensagem | None = None
    # Aceitar: valor do livro em crédito (obrigatório se ainda não houver valor combinado)
    valor_credito: Valor | None = None
    # Contrapropor: novos termos (opcional; sem eles, vale só a mensagem)
    oferta: Oferta | None = None

    @model_validator(mode="after")
    def validar(self):
        if self.acao == "contrapropor" and not self.mensagem:
            raise ValueError("A contraproposta precisa de uma mensagem.")
        return self


class RespostaUsuario(BaseModel):
    acao: Literal["aceitar", "recusar", "contrapropor"]
    mensagem: Mensagem | None = None
    oferta: Oferta | None = None

    @model_validator(mode="after")
    def validar(self):
        if self.acao == "contrapropor" and not self.mensagem:
            raise ValueError("A contraproposta precisa de uma mensagem.")
        return self


class CatalogoEntrada(BaseModel):
    """Dados que faltam para o livro recebido entrar no acervo."""

    preco: Valor
    genero: Annotated[str, Field(max_length=60)] | None = None
    descricao: str | None = None


class MensagemSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    autor: Literal["usuario", "admin", "sistema"]
    autor_id: int | None
    autor_nome: str | None
    acao: str
    status: Status
    mensagem: str | None
    oferta: dict | None
    criado_em: datetime


class TrocaSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    usuario_id: int
    usuario_nome: str
    titulo: str
    autor: str
    estado: Estado
    selos: list[str]
    fotos: list[str]
    historia: str | None
    endereco: dict
    frete_envio: float
    retorno: Retorno
    produto_id: int | None
    produto_titulo: str | None
    valor_credito: float | None
    status: Status
    produto_criado_id: int | None
    criado_em: datetime
    mensagens: list[MensagemSaida]


class PaginaTrocas(BaseModel):
    itens: list[TrocaSaida]
    total: int
    pagina: int
    por_pagina: int


class MovimentoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    valor: float
    origem: Literal["troca", "pedido"]
    referencia_id: int
    descricao: str
    criado_em: datetime


class CreditoSaida(BaseModel):
    saldo: float
    movimentos: list[MovimentoSaida]


class FotoSaida(BaseModel):
    url: str
