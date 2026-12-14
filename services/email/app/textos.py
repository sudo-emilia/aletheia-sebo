"""Conteúdo dos e-mails enviados aos clientes.

Os e-mails vão somente para o cliente dono da troca ou do pedido. Os avisos
destinados aos administradores (nova proposta, contraproposta do usuário...)
chegam apenas pelo painel, em tempo real.
"""

from dataclasses import dataclass, field
from datetime import datetime
from html import escape

from .config import config

FRASE = "Toda história merece encontrar um novo leitor."


@dataclass
class Email:
    assunto: str
    titulo: str
    paragrafos: list[str] = field(default_factory=list)
    botao_texto: str | None = None
    botao_link: str | None = None


def reais(valor) -> str:
    texto = f"{float(valor):,.2f}"
    return "R$ " + texto.replace(",", "_").replace(".", ",").replace("_", ".")


def data_br(iso: str | None) -> str:
    """Data ISO (2026-12-18) no formato 18/12/2026."""
    if not iso:
        return ""
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y")


def data_hora_br(iso: str | None) -> str:
    """Data e hora ISO no formato 18/12/2026 às 14:20."""
    if not iso:
        return ""
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y às %H:%M")


def _link(caminho: str) -> str:
    return config.site_url.rstrip("/") + caminho


def _minha_conta(aba: str) -> tuple[str, str]:
    return "Abrir Minha conta", _link(f"/minha-conta.html?aba={aba}")


def senha(codigo: str) -> Email:
    return Email(
        assunto="Aletheia — Sebo: redefinição de senha",
        titulo="Redefinição de senha",
        paragrafos=[
            "Recebemos um pedido para criar uma nova senha para a sua conta.",
            "O link vale por 15 minutos e pode ser usado uma única vez. "
            "Se você não fez esse pedido, ignore este e-mail: a senha atual continua valendo.",
        ],
        botao_texto="Criar nova senha",
        botao_link=_link(f"/redefinir-senha.html?codigo={codigo}"),
    )


def _troca(tipo: str, d: dict) -> Email | None:
    if d.get("destinatario", "usuario") != "usuario":
        return None
    titulo = d.get("titulo", "")
    msg = d.get("mensagem")
    nota = [f"Mensagem do sebo: “{msg.strip()}”"] if msg else []
    botao = _minha_conta("trocas")

    if tipo == "troca.contraproposta":
        return Email(f"Contraproposta para “{titulo}”", "O sebo fez uma contraproposta",
                     [f"Avaliamos o livro “{titulo}” e respondemos com uma contraproposta.", *nota,
                      "Você pode aceitar, recusar ou responder com outra proposta."], *botao)
    if tipo == "troca.aceita":
        oferta = d.get("oferta") or {}
        if oferta.get("retorno") == "item" and oferta.get("produto_titulo"):
            detalhe = f"O livro “{oferta['produto_titulo']}” fica reservado para você até a troca terminar."
        elif oferta.get("valor_credito") is not None:
            detalhe = (f"Quando o livro chegar, você recebe {reais(oferta['valor_credito'])} de crédito "
                       "na loja, mais o valor do frete pago no envio.")
        else:
            detalhe = ""
        return Email(f"Troca aceita: “{titulo}”", "Sua proposta de troca foi aceita!",
                     [f"O sebo aceitou a troca do livro “{titulo}”.", detalhe, *nota,
                      "Agora é só enviar o livro pelos Correios."], *botao)
    if tipo == "troca.recusada":
        return Email(f"Proposta de troca: “{titulo}”", "Sua proposta não foi aceita",
                     [f"Desta vez o sebo não aceitou a troca do livro “{titulo}”.", *nota,
                      "Você pode enviar uma nova proposta quando quiser."], *botao)
    if tipo == "troca.cancelada":
        return Email(f"Troca cancelada: “{titulo}”", "A troca foi cancelada",
                     [f"A troca do livro “{titulo}” foi cancelada pelo sebo.", *nota], *botao)
    if tipo == "troca.recebida":
        return Email(f"Recebemos “{titulo}”", "Seu livro chegou ao sebo",
                     [f"O livro “{titulo}” chegou e já está com a gente. Obrigado!"], *botao)
    if tipo == "troca.concluida":
        return Email(f"Troca concluída: “{titulo}”", "Troca concluída",
                     [f"A troca do livro “{titulo}” foi concluída.",
                      "Uma troca pode começar uma nova história."], *botao)
    return None


def _pedido(tipo: str, d: dict) -> Email | None:
    numero = d.get("pedido_id")
    botao = _minha_conta("pedidos")
    if tipo == "pedido.criado":
        itens = d.get("itens") or []
        lista = "; ".join(f"“{i}”" for i in itens)
        pagamento = [f"Total: {reais(d.get('total', 0))}."]
        if d.get("credito_usado"):
            pagamento.append(f"Crédito de troca usado: {reais(d['credito_usado'])}; "
                             f"valor pago: {reais(d.get('valor_pago', 0))}.")
        return Email(f"Pedido nº {numero} confirmado", "Pedido confirmado!",
                     [f"Recebemos o seu pedido nº {numero}.", f"Itens: {lista}." if lista else "",
                      *pagamento, "Avisaremos quando ele for separado e enviado."], *botao)
    if tipo == "pedido.status":
        if d.get("status") == "separando":
            return Email(f"Pedido nº {numero} em separação", "Estamos separando seu pedido",
                         [f"O pedido nº {numero} está sendo separado e embalado com cuidado."], *botao)
        if d.get("status") == "enviado":
            paragrafos = [f"O pedido nº {numero} foi enviado pelos Correios."]
            if d.get("codigo_rastreio"):
                paragrafos.append(f"Código de rastreio: {d['codigo_rastreio']}.")
            if d.get("previsao_entrega"):
                paragrafos.append(f"Previsão de entrega: {data_br(d['previsao_entrega'])}.")
            paragrafos.append("A posição da entrega aparece em Minha conta, em Meus pedidos.")
            return Email(f"Pedido nº {numero} enviado", "Seu pedido está a caminho", paragrafos, *botao)
    if tipo == "pedido.saiu_entrega":
        return Email(f"Pedido nº {numero} saiu para entrega", "Seu pedido saiu para entrega",
                     [f"O pedido nº {numero} (código {d.get('codigo_rastreio', '')}) saiu para entrega "
                      f"em {d.get('destino', 'sua cidade')} e deve chegar hoje.",
                      "Se não houver ninguém para receber, os Correios tentam de novo no próximo dia útil."],
                     *botao)
    if tipo == "pedido.entregue":
        if d.get("destinatario", "usuario") != "usuario":
            return None
        origem = ("Confirmado por você em Minha conta." if d.get("confirmada_por") == "cliente"
                  else "Entrega informada pelos Correios.")
        return Email(f"Pedido nº {numero} entregue", "Pedido entregue",
                     [f"O pedido nº {numero} foi entregue. Esperamos que cada página e cada faixa "
                      "encontrem um bom lugar na sua estante.",
                      "Comprovante de entrega",
                      f"Pedido: nº {numero} · Código de rastreio: {d.get('codigo_rastreio', '')}",
                      f"Entregue em: {data_hora_br(d.get('entregue_em'))}"
                      + (f" · Recebedor: {d['destinatario_nome']}" if d.get("destinatario_nome") else ""),
                      origem], *botao)
    return None


def montar(evento: dict) -> Email | None:
    tipo = evento["tipo"]
    dados = evento.get("dados") or {}
    if tipo.startswith("troca."):
        return _troca(tipo, dados)
    if tipo.startswith("pedido."):
        return _pedido(tipo, dados)
    if tipo == "desejo.disponivel":
        titulo = dados.get("titulo", "")
        preco = f" por {reais(dados['preco'])}" if dados.get("preco") is not None else ""
        if dados.get("motivo") == "de_volta":
            abertura = f"“{titulo}”, de {dados.get('autor', '')}, está disponível de novo{preco}."
        else:
            abertura = f"Chegou ao sebo um exemplar de “{titulo}”, de {dados.get('autor', '')}{preco.replace(' por', ', por')}."
        paragrafos = [abertura]
        if dados.get("exemplar_unico"):
            paragrafos.append("É um exemplar único: ele fica com o primeiro leitor que finalizar a compra.")
        return Email(f"Chegou: “{titulo}”", "Um item da sua lista de desejos chegou", paragrafos,
                     "Ver o item", _link(f"/produto.html?id={dados.get('produto_id')}"))
    if tipo == "credito.liberado":
        return Email("Crédito disponível na loja", "Seu crédito está disponível",
                     [f"{reais(dados.get('valor', 0))} de crédito foram adicionados à sua conta.",
                      "O crédito pode pagar parte ou todo o valor de uma compra."],
                     *_minha_conta("credito"))
    return None


def texto_simples(email: Email, nome: str) -> str:
    linhas = [f"Olá, {nome}!", "", *[p for p in email.paragrafos if p]]
    if email.botao_link:
        linhas += ["", f"{email.botao_texto}: {email.botao_link}"]
    linhas += ["", "—", "Aletheia — Sebo · Livros, discos e memórias", FRASE]
    return "\n".join(linhas)


def html(email: Email, nome: str) -> str:
    paragrafos = "".join(
        f'<p style="margin:0 0 14px;line-height:1.55">{escape(p)}</p>' for p in email.paragrafos if p
    )
    botao = ""
    if email.botao_link:
        botao = (
            f'<p style="margin:22px 0 6px"><a href="{escape(email.botao_link, quote=True)}" '
            'style="background:#7A2E2E;color:#F4EBDD;text-decoration:none;padding:11px 22px;'
            f'border-radius:4px;display:inline-block;font-weight:bold">{escape(email.botao_texto)}</a></p>'
        )
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>{escape(email.assunto)}</title></head>
<body style="margin:0;background:#F4EBDD;font-family:Arial,Helvetica,sans-serif;color:#2B2420">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#F4EBDD;padding:24px 0">
<tr><td align="center">
<table role="presentation" width="560" cellspacing="0" cellpadding="0" style="max-width:560px;width:100%;background:#FFFDF8;border:1px solid #E2D4BE">
<tr><td style="background:#1F2E25;padding:18px 28px;color:#D9B26A;font-family:Georgia,'Times New Roman',serif;font-size:22px;letter-spacing:2px">ALETHEIA — SEBO</td></tr>
<tr><td style="padding:28px">
<h1 style="margin:0 0 18px;font-family:Georgia,'Times New Roman',serif;font-size:22px;color:#1F2E25">{escape(email.titulo)}</h1>
<p style="margin:0 0 14px">Olá, {escape(nome)}!</p>
{paragrafos}{botao}
</td></tr>
<tr><td style="padding:16px 28px;border-top:1px solid #E2D4BE;font-size:13px;color:#6E4E38;font-family:Georgia,'Times New Roman',serif;font-style:italic">{FRASE}</td></tr>
</table>
<p style="font-size:12px;color:#6E4E38;margin:14px 0 0">Aletheia — Sebo · Livros, discos e memórias</p>
</td></tr></table>
</body></html>"""
