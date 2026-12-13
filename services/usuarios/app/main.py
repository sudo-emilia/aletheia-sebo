"""Serviço de usuários do Aletheia — Sebo.

Cadastro, login e perfil. O login gera um token JWT assinado; os demais
serviços conferem o token por conta própria, sem sessão guardada em servidor.
"""

import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import redis_cliente
from .banco import Sessao, motor
from .config import config
from .modelos import Usuario
from .rotas import router
from .seguranca import gerar_hash

log = logging.getLogger("uvicorn.error")


async def criar_admin_inicial(tentativas: int = 15, intervalo: float = 3.0) -> None:
    """Cria o administrador definido no .env, caso ainda não exista.

    Repete a tentativa enquanto o MySQL termina de criar as tabelas.
    """
    for tentativa in range(1, tentativas + 1):
        try:
            async with Sessao() as sessao:
                email = config.admin_email.strip().lower()
                if await sessao.scalar(select(Usuario.id).where(Usuario.email == email)):
                    return
                sessao.add(
                    Usuario(
                        nome=config.admin_nome,
                        email=email,
                        senha_hash=await gerar_hash(config.admin_senha),
                        papel="admin",
                    )
                )
                await sessao.commit()
                log.info("Administrador inicial criado: %s", email)
                return
        except IntegrityError:
            return  # criado ao mesmo tempo por outra inicialização
        except Exception as erro:
            log.warning("MySQL indisponível (%s/%s): %s", tentativa, tentativas, erro)
            await asyncio.sleep(intervalo)
    raise RuntimeError("Não foi possível criar o administrador inicial.")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    await criar_admin_inicial()
    yield
    await motor.dispose()
    await redis_cliente.redis.aclose()


app = FastAPI(
    title="Aletheia — Usuários",
    description="Cadastro, login (JWT), perfil e contas de administrador.",
    version="1.0.0",
    root_path="/api/usuarios",
    lifespan=ciclo_de_vida,
)


@app.middleware("http")
async def cabecalhos_de_rastreio(request: Request, call_next):
    """Identifica o servidor que respondeu e o tempo de processamento."""
    inicio = time.perf_counter()
    resposta = await call_next(request)
    resposta.headers["X-Servidor"] = config.servidor_nome
    resposta.headers["X-Tempo-Resposta"] = f"{(time.perf_counter() - inicio) * 1000:.1f}ms"
    return resposta


app.include_router(router)
