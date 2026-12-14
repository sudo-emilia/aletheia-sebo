"""Entrega simulada pelos Correios: código de rastreio, previsão e posições.

Não há integração real com os Correios. Ao ser enviado, o pedido recebe um
código no formato usado por eles (duas letras, oito dígitos, dígito
verificador e "BR") e uma previsão de entrega em dias úteis, conforme a
região do destino (a mesma faixa usada no frete). As posições do rastreio
são montadas a partir do histórico de status do pedido.
"""

import secrets
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import frete
from .config import config

PREFIXO = "AL"
PESOS = (8, 6, 4, 2, 3, 5, 9, 7)


def digito_verificador(numero: str) -> str:
    """Dígito verificador dos objetos dos Correios (módulo 11 com pesos fixos)."""
    resto = sum(int(d) * p for d, p in zip(numero, PESOS)) % 11
    if resto == 0:
        return "5"
    if resto == 1:
        return "0"
    return str(11 - resto)


def novo_codigo() -> str:
    numero = f"{secrets.randbelow(10**8):08d}"
    return f"{PREFIXO}{numero}{digito_verificador(numero)}BR"


def agora() -> datetime:
    """Data e hora local, sem fuso (o MySQL grava DATETIME sem fuso)."""
    return datetime.now(ZoneInfo(config.tz)).replace(tzinfo=None, microsecond=0)


def somar_dias_uteis(inicio: date, dias: int) -> date:
    atual = inicio
    while dias > 0:
        atual += timedelta(days=1)
        if atual.weekday() < 5:
            dias -= 1
    return atual


def prazo(endereco: dict) -> int:
    _, faixa = frete.calcular(endereco.get("cidade", ""), endereco.get("uf", ""))
    return {
        "mesma_cidade": config.prazo_mesma_cidade,
        "mesmo_estado": config.prazo_mesmo_estado,
        "outros_estados": config.prazo_outros_estados,
    }[faixa]


def previsao(endereco: dict, envio: date) -> date:
    return somar_dias_uteis(envio, prazo(endereco))


def posicoes(historico, endereco: dict, confirmada_por: str | None) -> list[dict]:
    """Posições do rastreio, da mais recente para a mais antiga."""
    destino = f"{endereco.get('cidade', '')}/{endereco.get('uf', '')}"
    lista = []
    for registro in historico:
        if registro.status == "enviado":
            lista.append({"descricao": "Objeto postado", "local": frete.origem(),
                          "momento": registro.alterado_em})
        elif registro.status == "saiu_entrega":
            lista.append({"descricao": "Objeto saiu para entrega ao destinatário", "local": destino,
                          "momento": registro.alterado_em})
        elif registro.status == "entregue":
            descricao = ("Recebimento confirmado pelo destinatário" if confirmada_por == "cliente"
                         else "Objeto entregue ao destinatário")
            lista.append({"descricao": descricao, "local": destino, "momento": registro.alterado_em})
    return list(reversed(lista))
