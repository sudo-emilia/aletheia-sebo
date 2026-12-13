"""Tratamento dos eventos de produto da fila `desejos`.

Quando um produto chega ao acervo (`produto.cadastrado`) ou volta a ter
estoque (`produto.disponivel`), o serviço procura quem tem na lista:

- o próprio produto (ele voltou ao estoque), ou
- outro exemplar da mesma obra, com o mesmo título e autor (por exemplo, um
  livro usado que foi vendido e agora chegou de novo, por uma troca).

Para cada leitor encontrado é gravado um evento `desejo.disponivel` na tabela
`eventos_saida`, publicado no RabbitMQ pelo retransmissor. Os serviços de
notificações e de e-mail avisam o leitor.

O id do evento de produto é gravado em `desejos_eventos` na mesma transação:
se o evento chegar de novo, a gravação falha e nenhum aviso é repetido.
"""

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError

from .banco import Sessao
from .modelos import Desejo, EventoProcessado, EventoSaida, Produto

TIPOS = {"produto.cadastrado", "produto.disponivel"}

# Avisos gerados desde o início do serviço, exibidos em /estatisticas
estado = {"avisos_gerados": 0}


async def processar(evento: dict) -> str:
    if evento["tipo"] not in TIPOS or evento["dados"].get("produto_id") is None:
        return "ignoradas"

    async with Sessao() as sessao:
        if await sessao.get(EventoProcessado, evento["id"]):
            return "repetidas"

        avisos = []
        produto = await sessao.get(Produto, int(evento["dados"]["produto_id"]))
        if produto is not None and produto.estoque > 0:
            desejos = list(await sessao.scalars(
                select(Desejo)
                .where(or_(
                    Desejo.produto_id == produto.id,
                    and_(Desejo.titulo == produto.titulo, Desejo.autor == produto.autor),
                ))
                .order_by(Desejo.id)
            ))
            # Um aviso por leitor; o desejo do próprio produto tem preferência
            por_usuario: dict[int, Desejo] = {}
            for desejo in sorted(desejos, key=lambda d: d.produto_id != produto.id):
                por_usuario.setdefault(desejo.usuario_id, desejo)

            for usuario_id, desejo in por_usuario.items():
                avisos.append(EventoSaida(tipo="desejo.disponivel", dados={
                    "usuario_id": usuario_id,
                    "destinatario": "usuario",
                    "motivo": "de_volta" if desejo.produto_id == produto.id else "novo_exemplar",
                    "produto_id": produto.id,
                    "titulo": produto.titulo,
                    "autor": produto.autor,
                    "tipo": produto.tipo,
                    "preco": float(produto.preco),
                    "estado": produto.estado,
                    "exemplar_unico": produto.exemplar_unico,
                }))

        sessao.add_all(avisos)
        sessao.add(EventoProcessado(evento_id=evento["id"]))
        try:
            await sessao.commit()
        except IntegrityError:
            # Outro processamento do mesmo evento terminou antes
            await sessao.rollback()
            return "repetidas"

    estado["avisos_gerados"] += len(avisos)
    return "processadas"
