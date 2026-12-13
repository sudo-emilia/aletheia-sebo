"""Verificação do token JWT emitido pelo serviço de usuários.

O catálogo não consulta o serviço de usuários a cada requisição: a assinatura
do token é conferida aqui, com o segredo compartilhado (JWT_SEGREDO). Assim
qualquer réplica valida o token sozinha, sem sessão guardada.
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


def _erro_401(mensagem: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, mensagem, headers={"WWW-Authenticate": "Bearer"}
    )


def usuario_do_token(
    credenciais: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
) -> dict:
    """Dados do usuário contidos no token (id, nome e papel)."""
    if credenciais is None:
        raise _erro_401("Login necessário.")
    try:
        dados = jwt.decode(
            credenciais.credentials,
            config.jwt_segredo,
            algorithms=[ALGORITMO],
            issuer=EMISSOR,
            options={"require": ["sub", "exp", "iss"]},
        )
    except jwt.ExpiredSignatureError:
        raise _erro_401("Sessão expirada. Entre novamente.")
    except jwt.InvalidTokenError:
        raise _erro_401("Token inválido.")
    dados["id"] = int(dados["sub"])
    return dados


def exigir_admin(usuario: dict = Depends(usuario_do_token)) -> dict:
    if usuario.get("papel") != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso restrito aos administradores.")
    return usuario
