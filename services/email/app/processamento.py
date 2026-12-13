"""Tratamento de cada evento da fila `email`.

1. Ignora o evento se o e-mail dele já foi enviado (deduplicação pelo id do
   evento, registrado em `emails_enviados`).
2. Monta o conteúdo, busca o nome e o e-mail do cliente e envia por SMTP.
3. Registra o envio. Se o SMTP estiver fora do ar, a exceção devolve a
   mensagem à fila e o envio é tentado de novo depois.
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import envio, textos
from . import redis_cliente as rc
from .banco import Sessao
from .modelos import EmailEnviado, Usuario


async def _conteudo(evento: dict) -> textos.Email | None:
    if evento["tipo"] == "usuario.senha_esqueci":
        codigo = await rc.codigo_redefinicao(int(evento["dados"]["usuario_id"]))
        # Sem código, o pedido expirou ou foi substituído por um mais novo (que gera outro evento)
        return textos.senha(codigo) if codigo else None
    return textos.montar(evento)


async def processar(evento: dict) -> str:
    usuario_id = evento["dados"].get("usuario_id")
    if usuario_id is None:
        return "ignoradas"

    async with Sessao() as sessao:
        if await sessao.scalar(select(EmailEnviado.id).where(EmailEnviado.evento_id == evento["id"])):
            return "repetidas"

        email = await _conteudo(evento)
        if email is None:
            return "ignoradas"
        usuario = await sessao.get(Usuario, int(usuario_id))
        if usuario is None:
            return "ignoradas"

        await envio.enviar(usuario.nome, usuario.email, email)

        sessao.add(EmailEnviado(
            evento_id=evento["id"], tipo=evento["tipo"], para=usuario.email, assunto=email.assunto[:200],
        ))
        try:
            await sessao.commit()
        except IntegrityError:
            await sessao.rollback()
    return "processadas"
