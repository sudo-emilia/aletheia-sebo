"""Frete simulado com preço fixo por região.

A origem é a cidade do sebo (SEBO_CIDADE / SEBO_UF). O destino é comparado
pela cidade e pelo estado do endereço: mesma cidade, mesmo estado ou outro
estado. Não há integração com os Correios.
"""

import unicodedata
from decimal import Decimal
from typing import Literal

from .config import config

Faixa = Literal["mesma_cidade", "mesmo_estado", "outros_estados"]


def _normalizar(texto: str) -> str:
    """Compara nomes sem acento, sem diferença de maiúsculas e de espaços."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


def calcular(cidade: str, uf: str) -> tuple[Decimal, Faixa]:
    if uf.upper() != config.sebo_uf.upper():
        return config.frete_outros_estados, "outros_estados"
    if _normalizar(cidade) == _normalizar(config.sebo_cidade):
        return config.frete_mesma_cidade, "mesma_cidade"
    return config.frete_mesmo_estado, "mesmo_estado"


def origem() -> str:
    return f"{config.sebo_cidade}/{config.sebo_uf.upper()}"
