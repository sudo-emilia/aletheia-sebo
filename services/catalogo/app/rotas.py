"""Rotas da API do catálogo.

O cadastro de um produto e a volta de um produto esgotado ao estoque geram
os eventos `produto.cadastrado` e `produto.disponivel`. O evento é gravado em
`eventos_saida` na mesma transação da alteração e publicado no RabbitMQ pelo
retransmissor do serviço de trocas; o serviço de lista de desejos avisa quem
esperava pelo item.
"""

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from . import cache, fotos
from .autenticacao import exigir_admin
from .banco import obter_sessao
from .config import config
from .esquemas import Estado, Ordem, PaginaProdutos, ProdutoEntrada, ProdutoSaida, Tipo
from .modelos import EventoSaida, Produto

router = APIRouter()


def registrar_evento(sessao: AsyncSession, tipo: str, produto: Produto) -> None:
    """Adiciona o evento à transação em andamento (sai no próximo commit)."""
    sessao.add(EventoSaida(tipo=tipo, dados={
        "produto_id": produto.id, "titulo": produto.titulo, "autor": produto.autor,
        "tipo": produto.tipo, "preco": float(produto.preco), "estoque": produto.estoque,
    }))


def resposta_json(dados, origem: str, codigo: int = 200) -> JSONResponse:
    """Resposta JSON com o cabeçalho X-Cache (HIT = Redis, MISS = MySQL)."""
    return JSONResponse(content=dados, status_code=codigo, headers={"X-Cache": origem})


@router.get("/produtos", response_model=PaginaProdutos, tags=["Produtos"])
async def listar_produtos(
    busca: str | None = Query(None, description="Trecho do título ou do autor/artista"),
    tipo: list[Tipo] | None = Query(None),
    genero: str | None = None,
    estado: list[Estado] | None = Query(None),
    selo: list[str] | None = Query(None, description="Todos os selos informados"),
    preco_min: float | None = Query(None, ge=0),
    preco_max: float | None = Query(None, ge=0),
    disponivel_troca: bool = Query(False, description="Somente livros"),
    incluir_esgotados: bool = False,
    ordem: Ordem = "recentes",
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(12, ge=1, le=60),
    sessao: AsyncSession = Depends(obter_sessao),
):
    parametros = {
        "busca": busca, "tipo": tipo, "genero": genero, "estado": estado,
        "selo": selo, "preco_min": preco_min, "preco_max": preco_max,
        "disponivel_troca": disponivel_troca, "incluir_esgotados": incluir_esgotados,
        "ordem": ordem, "pagina": pagina, "por_pagina": por_pagina,
    }

    # 1. Consulta no Redis
    chave = await cache.chave_lista("lista", parametros)
    dados = await cache.ler(chave)
    if dados is not None:
        return resposta_json(dados, "HIT")

    # 2. Consulta no MySQL
    filtros = []
    if busca:
        termo = f"%{busca.strip()}%"
        filtros.append(or_(Produto.titulo.ilike(termo), Produto.autor.ilike(termo)))
    if tipo:
        filtros.append(Produto.tipo.in_(tipo))
    if disponivel_troca:
        filtros.append(Produto.tipo.in_(["livro_novo", "livro_usado", "independente"]))
    if genero:
        filtros.append(Produto.genero == genero)
    if estado:
        filtros.append(Produto.estado.in_(estado))
    for s in selo or []:
        filtros.append(func.json_contains(Produto.selos, func.json_quote(s)) == 1)
    if preco_min is not None:
        filtros.append(Produto.preco >= preco_min)
    if preco_max is not None:
        filtros.append(Produto.preco <= preco_max)
    if not incluir_esgotados:
        filtros.append(Produto.estoque > 0)

    ordenacao = {
        "recentes": [Produto.criado_em.desc(), Produto.id.desc()],
        "menor_preco": [Produto.preco.asc(), Produto.id.asc()],
        "maior_preco": [Produto.preco.desc(), Produto.id.asc()],
    }[ordem]

    total = await sessao.scalar(select(func.count()).select_from(Produto).where(*filtros))
    resultado = await sessao.scalars(
        select(Produto)
        .where(*filtros)
        .order_by(*ordenacao)
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
    )
    pagina_produtos = PaginaProdutos(
        itens=[ProdutoSaida.model_validate(p) for p in resultado],
        total=total,
        pagina=pagina,
        por_pagina=por_pagina,
    )
    dados = pagina_produtos.model_dump(mode="json")

    # 3. Gravação no Redis para as próximas consultas
    await cache.gravar(chave, dados)
    return resposta_json(dados, "MISS")


@router.get("/produtos/{produto_id}", response_model=ProdutoSaida, tags=["Produtos"])
async def obter_produto(produto_id: int, sessao: AsyncSession = Depends(obter_sessao)):
    chave = cache.chave_produto(produto_id)
    dados = await cache.ler(chave)
    if dados is not None:
        return resposta_json(dados, "HIT")

    produto = await sessao.get(Produto, produto_id)
    if produto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado.")
    dados = ProdutoSaida.model_validate(produto).model_dump(mode="json")
    await cache.gravar(chave, dados)
    return resposta_json(dados, "MISS")


@router.get("/generos", response_model=list[str], tags=["Produtos"])
async def listar_generos(sessao: AsyncSession = Depends(obter_sessao)):
    chave = await cache.chave_lista("generos", {})
    dados = await cache.ler(chave)
    if dados is not None:
        return resposta_json(dados, "HIT")

    resultado = await sessao.scalars(
        select(Produto.genero).where(Produto.genero.is_not(None)).distinct().order_by(Produto.genero)
    )
    dados = list(resultado)
    await cache.gravar(chave, dados)
    return resposta_json(dados, "MISS")


@router.post(
    "/produtos", response_model=ProdutoSaida, status_code=201, tags=["Administração"],
    dependencies=[Depends(exigir_admin)],
)
async def criar_produto(entrada: ProdutoEntrada, sessao: AsyncSession = Depends(obter_sessao)):
    produto = Produto(**entrada.model_dump())
    sessao.add(produto)
    await sessao.flush()  # gera o id do produto, usado no evento
    registrar_evento(sessao, "produto.cadastrado", produto)
    await sessao.commit()
    await sessao.refresh(produto)
    await cache.invalidar()
    return resposta_json(ProdutoSaida.model_validate(produto).model_dump(mode="json"), "MISS", 201)


@router.post(
    "/fotos", status_code=201, tags=["Administração"], dependencies=[Depends(exigir_admin)],
)
async def enviar_foto(arquivo: UploadFile = File(..., description="JPG, PNG ou WebP, até 5 MB")):
    """Recebe uma foto de produto e devolve a URL, usada no campo `fotos` do cadastro."""
    return {"url": await fotos.salvar(arquivo)}


@router.put(
    "/produtos/{produto_id}", response_model=ProdutoSaida, tags=["Administração"],
    dependencies=[Depends(exigir_admin)],
)
async def atualizar_produto(
    produto_id: int, entrada: ProdutoEntrada, sessao: AsyncSession = Depends(obter_sessao)
):
    produto = await sessao.get(Produto, produto_id)
    if produto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado.")
    estava_esgotado = produto.estoque <= 0
    for campo, valor in entrada.model_dump().items():
        setattr(produto, campo, valor)
    if estava_esgotado and produto.estoque > 0:
        registrar_evento(sessao, "produto.disponivel", produto)
    await sessao.commit()
    await sessao.refresh(produto)
    await cache.invalidar(produto_id)
    return resposta_json(ProdutoSaida.model_validate(produto).model_dump(mode="json"), "MISS")


@router.delete(
    "/produtos/{produto_id}", status_code=204, tags=["Administração"],
    dependencies=[Depends(exigir_admin)],
)
async def remover_produto(produto_id: int, sessao: AsyncSession = Depends(obter_sessao)):
    produto = await sessao.get(Produto, produto_id)
    if produto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Produto não encontrado.")
    await sessao.delete(produto)
    await sessao.commit()
    await cache.invalidar(produto_id)


@router.get("/cache/estatisticas", tags=["Sistema"])
async def estatisticas_cache():
    """Chaves no Redis, acertos (hits), faltas (misses) e taxa de acerto."""
    return await cache.estatisticas()


@router.get("/saude", tags=["Sistema"])
async def saude(sessao: AsyncSession = Depends(obter_sessao)):
    """Estado da réplica e das suas dependências."""
    try:
        await sessao.execute(text("SELECT 1"))
        mysql = "ok"
    except Exception:
        mysql = "indisponivel"
    redis = "ok" if await cache.redis_ok() else "indisponivel"
    codigo = 200 if mysql == "ok" else 503
    return JSONResponse(
        {"servidor": config.servidor_nome, "mysql": mysql, "redis": redis},
        status_code=codigo,
    )
