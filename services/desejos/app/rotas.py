"""Rotas da API da lista de desejos."""

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import and_, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from . import consumidor, processamento
from .autenticacao import exigir_admin, usuario_do_token
from .banco import obter_sessao
from .config import config
from .esquemas import DesejoEntrada, DesejoSaida, MaisDesejado, NovoExemplar
from .modelos import Desejo, Produto

router = APIRouter()


async def _outro_exemplar(sessao: AsyncSession, desejo: Desejo) -> Produto | None:
    """Exemplar disponível da mesma obra, o de menor preço."""
    return await sessao.scalar(
        select(Produto)
        .where(
            Produto.titulo == desejo.titulo, Produto.autor == desejo.autor,
            Produto.estoque > 0, Produto.id != desejo.produto_id,
        )
        .order_by(Produto.preco, Produto.id)
        .limit(1)
    )


async def _saida(sessao: AsyncSession, desejo: Desejo, produto: Produto | None) -> DesejoSaida:
    if produto is None:
        situacao = "removido"
    elif produto.estoque > 0:
        situacao = "disponivel"
    else:
        situacao = "esgotado"
    novo = None
    if situacao != "disponivel":
        outro = await _outro_exemplar(sessao, desejo)
        if outro is not None:
            novo = NovoExemplar(produto_id=outro.id, preco=float(outro.preco), estado=outro.estado)
    return DesejoSaida(
        produto_id=desejo.produto_id, titulo=desejo.titulo, autor=desejo.autor, tipo=desejo.tipo,
        criado_em=desejo.criado_em, situacao=situacao,
        preco=float(produto.preco) if produto else None,
        foto=(produto.fotos or [None])[0] if produto else None,
        novo_exemplar=novo,
    )


@router.get("/desejos", response_model=list[DesejoSaida], tags=["Lista de desejos"])
async def listar(usuario: dict = Depends(usuario_do_token), sessao: AsyncSession = Depends(obter_sessao)):
    """Itens da lista, com a situação atual de cada um e, para os esgotados,
    outro exemplar da mesma obra que esteja disponível."""
    desejos = list(await sessao.scalars(
        select(Desejo).where(Desejo.usuario_id == usuario["id"]).order_by(Desejo.id.desc())
    ))
    ids = [d.produto_id for d in desejos]
    produtos = {p.id: p for p in await sessao.scalars(select(Produto).where(Produto.id.in_(ids)))} if ids else {}
    return [await _saida(sessao, d, produtos.get(d.produto_id)) for d in desejos]


@router.post("/desejos", response_model=DesejoSaida, status_code=201, tags=["Lista de desejos"])
async def adicionar(
    entrada: DesejoEntrada,
    resposta: Response,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Marca um produto com ♥. Se ele já estiver na lista, nada muda (resposta 200)."""
    produto = await sessao.get(Produto, entrada.produto_id)
    if produto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado.")

    existente = await sessao.scalar(
        select(Desejo).where(Desejo.usuario_id == usuario["id"], Desejo.produto_id == produto.id)
    )
    if existente is None:
        total = await sessao.scalar(
            select(func.count()).select_from(Desejo).where(Desejo.usuario_id == usuario["id"])
        )
        if total >= config.limite_desejos:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"A lista de desejos aceita até {config.limite_desejos} itens.",
            )
        existente = Desejo(
            usuario_id=usuario["id"], produto_id=produto.id,
            titulo=produto.titulo, autor=produto.autor, tipo=produto.tipo,
        )
        sessao.add(existente)
        try:
            await sessao.commit()
        except IntegrityError:
            # Mesmo item marcado ao mesmo tempo em outra aba
            await sessao.rollback()
            existente = await sessao.scalar(
                select(Desejo).where(Desejo.usuario_id == usuario["id"], Desejo.produto_id == produto.id)
            )
            resposta.status_code = 200
        else:
            await sessao.refresh(existente)
    else:
        resposta.status_code = 200
    return await _saida(sessao, existente, produto)


@router.delete("/desejos/{produto_id}", status_code=204, tags=["Lista de desejos"])
async def remover(
    produto_id: int,
    usuario: dict = Depends(usuario_do_token),
    sessao: AsyncSession = Depends(obter_sessao),
):
    desejo = await sessao.scalar(
        select(Desejo).where(Desejo.usuario_id == usuario["id"], Desejo.produto_id == produto_id)
    )
    if desejo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este item não está na lista de desejos.")
    await sessao.delete(desejo)
    await sessao.commit()


@router.get(
    "/admin/mais-desejados", response_model=list[MaisDesejado], tags=["Administração"],
    dependencies=[Depends(exigir_admin)],
)
async def mais_desejados(
    limite: int = Query(10, ge=1, le=50),
    sessao: AsyncSession = Depends(obter_sessao),
):
    """Obras com mais leitores à espera, para orientar a compra de novos exemplares."""
    leitores = func.count(func.distinct(Desejo.usuario_id))
    linhas = await sessao.execute(
        select(Desejo.titulo, Desejo.autor, leitores)
        .group_by(Desejo.titulo, Desejo.autor)
        .order_by(leitores.desc(), Desejo.titulo)
        .limit(limite)
    )
    resultado = []
    for titulo, autor, total in linhas:
        disponivel = await sessao.scalar(
            select(func.count()).select_from(Produto)
            .where(and_(Produto.titulo == titulo, Produto.autor == autor, Produto.estoque > 0))
        )
        resultado.append(MaisDesejado(titulo=titulo, autor=autor, leitores=total, disponivel=disponivel > 0))
    return resultado


@router.get("/estatisticas", tags=["Sistema"])
async def estatisticas():
    """Conexão com o RabbitMQ, eventos de produto tratados e avisos gerados."""
    return {"fila": "desejos", **consumidor.estado, **processamento.estado}


@router.get("/saude", tags=["Sistema"])
async def saude(sessao: AsyncSession = Depends(obter_sessao)):
    try:
        await sessao.execute(text("SELECT 1"))
        mysql = "ok"
    except Exception:
        mysql = "indisponivel"
    return JSONResponse(
        {"servidor": config.servidor_nome, "mysql": mysql, "rabbitmq": consumidor.estado["rabbitmq"]},
        status_code=200 if mysql == "ok" else 503,
    )
