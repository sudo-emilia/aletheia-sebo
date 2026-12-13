"""Verificação do token JWT emitido pelo serviço de usuários.

O serviço não consulta o serviço de usuários a cada requisição: a assinatura
do token é conferida aqui, com o segredo compartilhado (JWT_SEGREDO).
A mesma verificação vale para as rotas HTTP e para o WebSocket.
"""

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import config

ALGORITMO = "HS256"
EMISSOR = "aletheia-usuarios"

esquema_bearer = HTTPBearer(
    auto_error=False, description="Token JWT obtido em /api/usuarios/login"
)


class TokenInvalido(Exception):
    pass


def decodificar(token: str) -> dict:
    """Dados do usuário contidos no token (id, nome e papel)."""
    try:
        dados = jwt.decode(
            token,
            config.jwt_segredo,
            algorithms=[ALGORITMO],
            issuer=EMISSOR,
            options={"require": ["sub", "exp", "iss"]},
        )
    except jwt.ExpiredSignatureError:
        raise TokenInvalido("Sessão expirada. Entre novamente.")
    except jwt.InvalidTokenError:
        raise TokenInvalido("Token inválido.")
    dados["id"] = int(dados["sub"])
    return dados


def usuario_do_token(
    credenciais: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
) -> dict:
    if credenciais is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Login necessário.", headers={"WWW-Authenticate": "Bearer"}
        )
    try:
        return decodificar(credenciais.credentials)
    except TokenInvalido as erro:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, str(erro), headers={"WWW-Authenticate": "Bearer"}
        )
