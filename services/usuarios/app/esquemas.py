"""Formatos de entrada e saída da API de usuários."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

Papel = Literal["cliente", "admin"]


def _validar_senha(senha: str) -> str:
    # O bcrypt considera no máximo 72 bytes da senha
    if len(senha.encode("utf-8")) > 72:
        raise ValueError("A senha deve ter no máximo 72 bytes.")
    return senha


def _normalizar_email(email: str) -> str:
    return email.strip().lower()


Senha = Annotated[str, Field(min_length=8), AfterValidator(_validar_senha)]
Email = Annotated[EmailStr, AfterValidator(_normalizar_email)]
Nome = Annotated[str, Field(min_length=1, max_length=120), AfterValidator(str.strip)]


class CadastroEntrada(BaseModel):
    nome: Nome
    email: Email
    senha: Senha


class LoginEntrada(BaseModel):
    email: Email
    senha: str


class UsuarioSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: str
    papel: Papel
    criado_por: int | None
    criado_em: datetime


class TokenSaida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_em: datetime
    usuario: UsuarioSaida


class PerfilEntrada(BaseModel):
    nome: Nome


class TrocaSenhaEntrada(BaseModel):
    senha_atual: str
    nova_senha: Senha


class EsqueciSenhaEntrada(BaseModel):
    email: Email


class SimulacaoEmail(BaseModel):
    para: str
    assunto: str
    link: str


class EsqueciSenhaSaida(BaseModel):
    mensagem: str
    # Conteúdo do e-mail de redefinição, exibido na tela enquanto não há envio real
    simulacao_email: SimulacaoEmail | None = None


class RedefinirSenhaEntrada(BaseModel):
    codigo: str = Field(min_length=10, max_length=100)
    nova_senha: Senha


class PaginaUsuarios(BaseModel):
    itens: list[UsuarioSaida]
    total: int
    pagina: int
    por_pagina: int
