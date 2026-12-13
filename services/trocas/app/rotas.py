"""Rotas da API de trocas."""

from fastapi import APIRouter, Body, Depends, File, Query, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from . import eventos, fotos, regras
from . import redis_cliente as rc
from .autenticacao import exigir_admin, usuario_do_token
from .banco import obter_sessao
from .config import config
from .esquemas import (
    CatalogoEntrada,
    CreditoSaida,
    FotoSaida,
    PaginaTrocas,
    PropostaEntrada,
    RespostaAdmin,
    RespostaUsuario,
    Status,
    TrocaSaida,
)
from .modelos import Credito, MovimentoCredito, Troca

router = APIRouter()


# ---- Usuário ----------------------------------------------------------------

@router.post("/fotos", response_model=FotoSaida, status_code=201, tags=["Propostas"])
async def enviar_foto(arquivo: UploadFile = File(...), _: dict = Depends(usuario_do_token)):
    """Recebe uma foto (JPG, PNG ou WebP, até 5 MB). A URL devolvida entra na proposta."""
    return FotoSaida(url=await fotos.salvar(arquivo))


@router.post("/trocas", response_model=TrocaSaida, status_code=201, tags=["Propostas"])
async def propor_troca(
    entrada: PropostaEntrada,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Envia uma proposta de troca (até 3 em análise por usuário)."""
    return await regras.criar_proposta(sessao, usuario, entrada)


@router.get("/trocas", response_model=list[TrocaSaida], tags=["Propostas"])
async def minhas_trocas(
    usuario: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)
):
    resultado = await sessao.scalars(
        select(Troca).where(Troca.usuario_id == usuario["id"]).order_by(Troca.id.desc())
    )
    return list(resultado)


@router.get("/trocas/{troca_id}", response_model=TrocaSaida, tags=["Propostas"])
async def ver_troca(
    troca_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    return await regras.carregar_do_usuario(sessao, troca_id, usuario["id"])


@router.post("/trocas/{troca_id}/responder", response_model=TrocaSaida, tags=["Propostas"])
async def responder_contraproposta(
    troca_id: int,
    entrada: RespostaUsuario,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Resposta à contraproposta do sebo: aceitar, recusar ou contrapropor."""
    return await regras.responder_usuario(sessao, troca_id, usuario, entrada)


@router.post("/trocas/{troca_id}/cancelar", response_model=TrocaSaida, tags=["Propostas"])
async def cancelar_proposta(
    troca_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Cancela a proposta enquanto nenhum administrador a abriu (status Enviada)."""
    return await regras.cancelar_pelo_usuario(sessao, troca_id, usuario)


@router.get("/credito", response_model=CreditoSaida, tags=["Crédito"])
async def meu_credito(
    usuario: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)
):
    """Saldo de crédito na loja e extrato (entradas por troca, saídas em pedidos)."""
    saldo = await sessao.scalar(select(Credito.saldo).where(Credito.usuario_id == usuario["id"]))
    movimentos = await sessao.scalars(
        select(MovimentoCredito)
        .where(MovimentoCredito.usuario_id == usuario["id"])
        .order_by(MovimentoCredito.id.desc())
    )
    return CreditoSaida(saldo=float(saldo or 0), movimentos=list(movimentos))


# ---- Administração ----------------------------------------------------------

@router.get(
    "/admin/trocas", response_model=PaginaTrocas, tags=["Administração"],
    dependencies=[Depends(exigir_admin)],
)
async def fila_de_propostas(
    status_troca: Status | None = Query(None, alias="status"),
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(20, ge=1, le=100),
    sessao: AsyncSession = Depends(obter_sessao),
):
    filtros = [Troca.status == status_troca] if status_troca else []
    total = await sessao.scalar(select(func.count()).select_from(Troca).where(*filtros))
    resultado = await sessao.scalars(
        select(Troca).where(*filtros).order_by(Troca.id)
        .offset((pagina - 1) * por_pagina).limit(por_pagina)
    )
    return PaginaTrocas(itens=list(resultado), total=total, pagina=pagina, por_pagina=por_pagina)


@router.get("/admin/trocas/{troca_id}", response_model=TrocaSaida, tags=["Administração"])
async def abrir_proposta(
    troca_id: int,
    admin: dict = Depends(exigir_admin),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Abre a proposta. Na primeira abertura, ela passa para "Em análise"."""
    return await regras.abrir_para_analise(sessao, troca_id, admin)


@router.post("/admin/trocas/{troca_id}/responder", response_model=TrocaSaida, tags=["Administração"])
async def decidir_proposta(
    troca_id: int,
    entrada: RespostaAdmin,
    admin: dict = Depends(exigir_admin),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Aceitar (com o valor do crédito), recusar ou contrapropor (com mensagem)."""
    return await regras.responder_admin(sessao, troca_id, admin, entrada)


@router.post("/admin/trocas/{troca_id}/receber", response_model=TrocaSaida, tags=["Administração"])
async def marcar_recebido(
    troca_id: int,
    admin: dict = Depends(exigir_admin),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Marca o livro como recebido e libera o crédito (valor do livro + frete)."""
    return await regras.receber(sessao, troca_id, admin)


@router.post("/admin/trocas/{troca_id}/cancelar", response_model=TrocaSaida, tags=["Administração"])
async def cancelar_troca_aceita(
    troca_id: int,
    mensagem: str | None = Body(None, embed=True),
    admin: dict = Depends(exigir_admin),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Encerra uma troca aceita cujo livro não chegou e libera o livro reservado."""
    return await regras.cancelar_pelo_admin(sessao, troca_id, admin, mensagem)


@router.post("/admin/trocas/{troca_id}/catalogo", response_model=TrocaSaida, tags=["Administração"])
async def adicionar_ao_catalogo(
    troca_id: int,
    entrada: CatalogoEntrada,
    admin: dict = Depends(exigir_admin),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Cadastra o livro recebido como novo exemplar do acervo."""
    return await regras.adicionar_ao_catalogo(sessao, troca_id, admin, entrada)


# ---- Sistema ----------------------------------------------------------------

@router.get("/eventos/estatisticas", tags=["Sistema"])
async def estatisticas_eventos():
    """Conexão com o RabbitMQ e eventos aguardando publicação."""
    return await eventos.estatisticas()


@router.get("/saude", tags=["Sistema"])
async def saude(sessao: AsyncSession = Depends(obter_sessao)):
    try:
        await sessao.execute(text("SELECT 1"))
        mysql = "ok"
    except Exception:
        mysql = "indisponivel"
    redis = "ok" if await rc.redis_ok() else "indisponivel"
    return JSONResponse(
        {"servidor": config.servidor_nome, "mysql": mysql, "redis": redis,
         "rabbitmq": eventos.estado["rabbitmq"]},
        status_code=200 if mysql == "ok" else 503,
    )
