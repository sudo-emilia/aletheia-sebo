"""Texto de cada notificação, montado a partir do evento recebido.

O campo `destinatario` do evento indica quem é avisado: `usuario` (o dono da
troca ou do pedido) ou `admins` (todos os administradores). Eventos sem
texto definido aqui são ignorados por este serviço.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Aviso:
    destinatario: str  # usuario ou admins
    titulo: str
    mensagem: str
    ref_tipo: str | None = None
    ref_id: int | None = None


def reais(valor) -> str:
    """Valor no formato brasileiro: R$ 1.234,56."""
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


def _com_mensagem(texto: str, mensagem: str | None) -> str:
    if mensagem:
        return f"{texto} Mensagem: “{mensagem.strip()}”"
    return texto


def _detalhe_aceite(oferta: dict | None) -> str:
    oferta = oferta or {}
    if oferta.get("retorno") == "item" and oferta.get("produto_titulo"):
        return f"O livro “{oferta['produto_titulo']}” está reservado para você até a troca terminar."
    if oferta.get("valor_credito") is not None:
        return f"Crédito combinado: {reais(oferta['valor_credito'])} (mais o frete do envio)."
    return ""


def _troca(tipo: str, d: dict) -> Aviso | None:
    para = d.get("destinatario", "usuario")
    titulo = d.get("titulo", "")
    quem = d.get("usuario_nome") or "O usuário"
    msg = d.get("mensagem")
    ref = ("troca", d.get("troca_id"))

    if tipo == "troca.enviada":
        return Aviso("admins", "Nova proposta de troca", f"{quem} ofereceu “{titulo}”.", *ref)
    if tipo == "troca.em_analise":
        return Aviso("usuario", "Proposta em análise", f"O sebo começou a avaliar “{titulo}”.", *ref)
    if tipo == "troca.contraproposta":
        return Aviso("usuario", "Contraproposta do sebo",
                     _com_mensagem(f"O sebo respondeu à proposta de “{titulo}”.", msg), *ref)
    if tipo == "troca.contraproposta_usuario":
        return Aviso("admins", "Nova contraproposta",
                     _com_mensagem(f"{quem} respondeu sobre “{titulo}”.", msg), *ref)
    if tipo == "troca.aceita":
        if para == "admins":
            return Aviso("admins", "Contraproposta aceita", f"{quem} aceitou os termos para “{titulo}”.", *ref)
        texto = f"O sebo aceitou “{titulo}”. {_detalhe_aceite(d.get('oferta'))}".strip()
        return Aviso("usuario", "Troca aceita!", texto, *ref)
    if tipo == "troca.recusada":
        if para == "admins":
            return Aviso("admins", "Contraproposta recusada",
                         _com_mensagem(f"{quem} recusou os termos para “{titulo}”.", msg), *ref)
        return Aviso("usuario", "Proposta recusada",
                     _com_mensagem(f"O sebo não aceitou “{titulo}”.", msg), *ref)
    if tipo == "troca.cancelada":
        if para == "admins":
            return Aviso("admins", "Proposta cancelada", f"{quem} cancelou a proposta de “{titulo}”.", *ref)
        return Aviso("usuario", "Troca cancelada",
                     _com_mensagem(f"A troca de “{titulo}” foi cancelada pelo sebo.", msg), *ref)
    if tipo == "troca.recebida":
        return Aviso("usuario", "Livro recebido", f"“{titulo}” chegou ao sebo.", *ref)
    if tipo == "troca.concluida":
        return Aviso("usuario", "Troca concluída",
                     f"A troca de “{titulo}” foi concluída. Uma troca pode começar uma nova história.", *ref)
    return None


def _pedido(tipo: str, d: dict) -> Aviso | None:
    numero = d.get("pedido_id")
    ref = ("pedido", numero)
    if tipo == "pedido.criado":
        itens = d.get("itens") or []
        qtd = f"{len(itens)} item" if len(itens) == 1 else f"{len(itens)} itens"
        return Aviso("usuario", "Pedido confirmado",
                     f"Pedido nº {numero} confirmado: {qtd}, total {reais(d.get('total', 0))}.", *ref)
    if tipo == "pedido.status":
        if d.get("status") == "separando":
            return Aviso("usuario", "Pedido em separação", f"Estamos separando o pedido nº {numero}.", *ref)
        if d.get("status") == "enviado":
            texto = f"O pedido nº {numero} está a caminho."
            if d.get("codigo_rastreio"):
                texto += f" Código de rastreio: {d['codigo_rastreio']}."
            if d.get("previsao_entrega"):
                texto += f" Previsão de entrega: {data_br(d['previsao_entrega'])}."
            return Aviso("usuario", "Pedido enviado", texto, *ref)
    if tipo == "pedido.saiu_entrega":
        return Aviso("usuario", "Saiu para entrega",
                     f"O pedido nº {numero} saiu para entrega e chega hoje.", *ref)
    if tipo == "pedido.entregue":
        quando = data_hora_br(d.get("entregue_em"))
        if d.get("destinatario") == "admins":
            quem = d.get("destinatario_nome") or "o cliente"
            origem = "confirmada pelo cliente" if d.get("confirmada_por") == "cliente" else "informada pelos Correios"
            return Aviso("admins", "Pedido entregue",
                         f"Pedido nº {numero} entregue a {quem} em {quando} ({origem}).", *ref)
        return Aviso("usuario", "Pedido entregue",
                     f"O pedido nº {numero} foi entregue em {quando}. Boas leituras!", *ref)
    return None


def montar(evento: dict) -> Aviso | None:
    tipo = evento["tipo"]
    dados = evento.get("dados") or {}
    if tipo.startswith("troca."):
        return _troca(tipo, dados)
    if tipo.startswith("pedido."):
        return _pedido(tipo, dados)
    if tipo == "desejo.disponivel":
        preco = f" por {reais(dados['preco'])}" if dados.get("preco") is not None else ""
        if dados.get("motivo") == "de_volta":
            texto = f"“{dados.get('titulo', '')}” está disponível de novo{preco}."
        else:
            texto = f"Chegou um exemplar de “{dados.get('titulo', '')}”, de {dados.get('autor', '')}{preco.replace(' por', ', por')}."
        if dados.get("exemplar_unico"):
            texto += " É exemplar único."
        return Aviso("usuario", "Chegou um item da sua lista de desejos", texto,
                     "produto", dados.get("produto_id"))
    if tipo == "credito.liberado":
        return Aviso("usuario", "Crédito disponível",
                     f"{reais(dados.get('valor', 0))} de crédito na loja, já disponível em Minha conta.",
                     "credito", dados.get("troca_id"))
    return None
