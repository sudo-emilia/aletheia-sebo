"""Rotas da API de usuários."""

import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from . import redis_cliente as rc
from .banco import obter_sessao
from .config import config
from .esquemas import (
    CadastroEntrada,
    EsqueciSenhaEntrada,
    EsqueciSenhaSaida,
    LoginEntrada,
    PaginaUsuarios,
    Papel,
    PerfilEntrada,
    RedefinirSenhaEntrada,
    TokenSaida,
    TrocaSenhaEntrada,
    UsuarioSaida,
)
from .modelos import EventoSaida, Usuario
from .seguranca import conferir_senha, criar_token, exigir_admin, gerar_hash, usuario_do_token

router = APIRouter()

EMAIL_EM_USO = "Já existe uma conta com este e-mail."


def resposta_token(usuario: Usuario) -> TokenSaida:
    token, expira = criar_token(usuario)
    return TokenSaida(
        access_token=token, expira_em=expira, usuario=UsuarioSaida.model_validate(usuario)
    )


async def buscar_por_email(sessao: AsyncSession, email: str) -> Usuario | None:
    return await sessao.scalar(select(Usuario).where(Usuario.email == email))


async def usuario_logado(
    dados: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)
) -> Usuario:
    usuario = await sessao.get(Usuario, dados["id"])
    if usuario is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Conta não encontrada.")
    return usuario


async def criar_usuario(
    sessao: AsyncSession, entrada: CadastroEntrada, papel: str, criado_por: int | None = None
) -> Usuario:
    usuario = Usuario(
        nome=entrada.nome,
        email=entrada.email,
        senha_hash=await gerar_hash(entrada.senha),
        papel=papel,
        criado_por=criado_por,
    )
    sessao.add(usuario)
    try:
        await sessao.commit()
    except IntegrityError:
        # E-mail repetido (índice único no MySQL), inclusive em cadastros simultâneos
        await sessao.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_EM_USO)
    await sessao.refresh(usuario)
    return usuario


# ---- Cadastro, login e perfil -------------------------------------------

@router.post("/cadastro", response_model=TokenSaida, status_code=201, tags=["Conta"])
async def cadastrar(entrada: CadastroEntrada, sessao: AsyncSession = Depends(obter_sessao)):
    """Cria uma conta de cliente e já devolve o token de acesso."""
    if await buscar_por_email(sessao, entrada.email):
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_EM_USO)
    usuario = await criar_usuario(sessao, entrada, "cliente")
    return resposta_token(usuario)


@router.post("/login", response_model=TokenSaida, tags=["Conta"])
async def login(entrada: LoginEntrada, sessao: AsyncSession = Depends(obter_sessao)):
    usuario = await buscar_por_email(sessao, entrada.email)
    senha_correta = await conferir_senha(entrada.senha, usuario.senha_hash if usuario else None)
    if not senha_correta:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    return resposta_token(usuario)


@router.get("/me", response_model=UsuarioSaida, tags=["Conta"])
async def meus_dados(usuario: Usuario = Depends(usuario_logado)):
    return usuario


@router.put("/me", response_model=TokenSaida, tags=["Conta"])
async def atualizar_meus_dados(
    entrada: PerfilEntrada,
    usuario: Usuario = Depends(usuario_logado),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Altera o nome. Devolve um novo token, já com o nome atualizado."""
    usuario.nome = entrada.nome
    await sessao.commit()
    await sessao.refresh(usuario)
    return resposta_token(usuario)


@router.put("/me/senha", status_code=204, tags=["Conta"])
async def trocar_senha(
    entrada: TrocaSenhaEntrada,
    usuario: Usuario = Depends(usuario_logado),
    sessao: AsyncSession = Depends(obter_sessao),
):
    if not await conferir_senha(entrada.senha_atual, usuario.senha_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A senha atual não confere.")
    usuario.senha_hash = await gerar_hash(entrada.nova_senha)
    await sessao.commit()


# ---- Esqueci minha senha ------------------------------------------------

@router.post("/senha/esqueci", response_model=EsqueciSenhaSaida, tags=["Senha"])
async def esqueci_senha(
    entrada: EsqueciSenhaEntrada, sessao: AsyncSession = Depends(obter_sessao)
):
    """Gera um código de redefinição, guardado no Redis com tempo de vida.

    O e-mail com o link é enviado pelo serviço de e-mail: aqui é gravado o
    evento `usuario.senha_esqueci` (somente com o id do usuário). O código não
    vai no evento; o serviço de e-mail o lê do Redis na hora do envio.
    A resposta é a mesma exista ou não a conta, para não revelar e-mails cadastrados.
    """
    resposta = EsqueciSenhaSaida(
        mensagem="Se houver uma conta com este e-mail, enviamos um link para criar uma nova senha."
    )
    usuario = await buscar_por_email(sessao, entrada.email)
    if usuario is None:
        return resposta

    codigo = secrets.token_urlsafe(32)
    try:
        # Um novo pedido invalida o código anterior do mesmo usuário
        anterior = await rc.redis.get(rc.chave_usuario(usuario.id))
        async with rc.redis.pipeline(transaction=True) as pipe:
            if anterior:
                pipe.delete(rc.chave_codigo(anterior))
            pipe.set(rc.chave_codigo(codigo), usuario.id, ex=config.redefinicao_ttl)
            pipe.set(rc.chave_usuario(usuario.id), codigo, ex=config.redefinicao_ttl)
            await pipe.execute()
    except RedisError as erro:
        raise rc.indisponivel(erro)

    sessao.add(EventoSaida(
        tipo="usuario.senha_esqueci",
        dados={"usuario_id": usuario.id, "destinatario": "usuario"},
    ))
    await sessao.commit()
    return resposta


@router.post("/senha/redefinir", status_code=204, tags=["Senha"])
async def redefinir_senha(
    entrada: RedefinirSenhaEntrada, sessao: AsyncSession = Depends(obter_sessao)
):
    """Troca a senha usando o código. O código vale uma única vez."""
    try:
        # GETDEL lê e apaga na mesma operação: dois usos simultâneos não passam
        usuario_id = await rc.redis.getdel(rc.chave_codigo(entrada.codigo))
    except RedisError as erro:
        raise rc.indisponivel(erro)
    if usuario_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Link inválido ou expirado.")

    usuario = await sessao.get(Usuario, int(usuario_id))
    if usuario is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Link inválido ou expirado.")
    usuario.senha_hash = await gerar_hash(entrada.nova_senha)
    await sessao.commit()
    try:
        await rc.redis.delete(rc.chave_usuario(usuario.id))
    except RedisError:
        pass  # a chave expira sozinha


# ---- Administração ------------------------------------------------------

@router.get(
    "/usuarios",
    response_model=PaginaUsuarios,
    tags=["Administração"],
    dependencies=[Depends(exigir_admin)],
)
async def listar_usuarios(
    busca: str | None = Query(None, description="Trecho do nome ou do e-mail"),
    papel: Papel | None = None,
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(20, ge=1, le=100),
    sessao: AsyncSession = Depends(obter_sessao),
):
    filtros = []
    if busca:
        termo = f"%{busca.strip()}%"
        filtros.append(or_(Usuario.nome.ilike(termo), Usuario.email.ilike(termo)))
    if papel:
        filtros.append(Usuario.papel == papel)

    total = await sessao.scalar(select(func.count()).select_from(Usuario).where(*filtros))
    resultado = await sessao.scalars(
        select(Usuario)
        .where(*filtros)
        .order_by(Usuario.nome, Usuario.id)
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
    )
    return PaginaUsuarios(
        itens=[UsuarioSaida.model_validate(u) for u in resultado],
        total=total,
        pagina=pagina,
        por_pagina=por_pagina,
    )


@router.post(
    "/usuarios/admins", response_model=UsuarioSaida, status_code=201, tags=["Administração"]
)
async def criar_admin(
    entrada: CadastroEntrada,
    admin: dict = Depends(exigir_admin),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Cria outra conta de administrador, registrando quem a criou."""
    if await buscar_por_email(sessao, entrada.email):
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_EM_USO)
    return await criar_usuario(sessao, entrada, "admin", criado_por=admin["id"])


# ---- Sistema ------------------------------------------------------------

@router.get("/saude", tags=["Sistema"])
async def saude(sessao: AsyncSession = Depends(obter_sessao)):
    """Estado do serviço e das suas dependências."""
    try:
        await sessao.execute(text("SELECT 1"))
        mysql = "ok"
    except Exception:
        mysql = "indisponivel"
    redis = "ok" if await rc.redis_ok() else "indisponivel"
    codigo = 200 if mysql == "ok" else 503
    return JSONResponse(
        {"servidor": config.servidor_nome, "mysql": mysql, "redis": redis},
        status_code=codigo,
    )
