"""Senhas (bcrypt) e tokens JWT.

O token é assinado com JWT_SEGREDO. Os outros serviços conferem a mesma
assinatura sem consultar este serviço, por isso nenhum servidor precisa
guardar sessão.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import config
from .modelos import Usuario

ALGORITMO = "HS256"
EMISSOR = "aletheia-usuarios"

esquema_bearer = HTTPBearer(
    auto_error=False, description="Token JWT obtido em /login ou /cadastro"
)

# Hash usado quando o e-mail não existe, para que o tempo de resposta
# do login não revele se a conta existe
_HASH_FICTICIO = bcrypt.hashpw(b"senha-ficticia", bcrypt.gensalt()).decode()


# ---- Senhas -------------------------------------------------------------

async def gerar_hash(senha: str) -> str:
    # O bcrypt é lento de propósito; roda em outra thread para não travar o servidor
    hash_ = await asyncio.to_thread(bcrypt.hashpw, senha.encode(), bcrypt.gensalt())
    return hash_.decode()


async def conferir_senha(senha: str, hash_: str | None) -> bool:
    alvo = (hash_ or _HASH_FICTICIO).encode()
    correta = await asyncio.to_thread(bcrypt.checkpw, senha.encode(), alvo)
    return correta and hash_ is not None


# ---- Tokens -------------------------------------------------------------

def criar_token(usuario: Usuario) -> tuple[str, datetime]:
    agora = datetime.now(timezone.utc)
    expira = agora + timedelta(hours=config.jwt_expiracao_horas)
    dados = {
        "sub": str(usuario.id),
        "nome": usuario.nome,
        "papel": usuario.papel,
        "iss": EMISSOR,
        "iat": agora,
        "exp": expira,
    }
    return jwt.encode(dados, config.jwt_segredo, algorithm=ALGORITMO), expira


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
