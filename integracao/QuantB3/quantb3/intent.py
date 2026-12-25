"""Tradução determinística de um subconjunto explícito do português para a DSL."""

from __future__ import annotations

import re
from unicodedata import normalize

from .dsl import DSLError, parse

__all__ = ["IntentError", "translate"]

_ACCENTS = str.maketrans("áàâãéêíóôõúüç", "aaaaeeiooouuc")
_DIRECT = {
    "fechamento": "close", "lucro": "profit", "lucro liquido": "profit", "roe": "roe",
}
_WINDOW = {"momentum": "momentum", "liquidez": "liquidity", "media movel": "sma",
           "volatilidade": "volatility"}
_OP = {
    "acima de": ">", "abaixo de": "<", "maior ou igual a": ">=",
    "menor ou igual a": "<=", "igual a": "==",
}
_FREQUENCY = {"diario": "daily", "semanal": "weekly", "mensal": "monthly"}


class IntentError(ValueError):
    """O pedido está fora da gramática controlada ou geraria uma DSL inválida."""


def _signal(words: str) -> str:
    if words in _DIRECT:
        return _DIRECT[words]
    match = re.fullmatch(r"(momentum|liquidez|media movel|volatilidade) de ([0-9]+) preg(?:ao|oes)", words)
    if not match:
        raise IntentError(
            f"Sinal não reconhecido em {words[:80]!r}. Use ROE, lucro, fechamento, "
            "momentum, volatilidade, liquidez ou média móvel. Os quatro últimos exigem janela em pregões."
        )
    name, window = match.groups()
    return f"{_WINDOW[name]}({window})"


def _condition(words: str) -> str:
    match = re.fullmatch(
        r"(.+?) (acima de|abaixo de|maior ou igual a|menor ou igual a|igual a) "
        r"(r\$ ?)?([+-]?[0-9]+(?:,[0-9]+)?)( ?%)?", words,
    )
    if not match:
        raise IntentError(
            f"Filtro não reconhecido em {words[:80]!r}. Exemplo válido — "
            "liquidez de 5 pregões acima de 1000000. Use vírgula decimal e omita separadores de milhar."
        )
    name, operator, reais, amount, percent = match.groups()
    if reais and percent:
        raise IntentError("Não combine R$ com % no mesmo limite.")
    literal = amount.replace(",", ".") + ("%" if percent else "")
    return f"{_signal(name)} {_OP[operator]} {literal}"


def translate(text: str) -> str:
    """Retorna a estratégia completa para revisão. Não executa a estratégia."""
    if not isinstance(text, str) or len(text) > 2_048 or not text.strip():
        raise IntentError("Informe uma ideia de 1 a 2048 caracteres.")
    normalized = normalize("NFC", text).lower().translate(_ACCENTS)
    sentence = " ".join(normalized.split()).removesuffix(".")
    # Uma vírgula de seção é seguida de uma palavra. A decimal é seguida de dígitos.
    parts = re.split(r", *(?=[a-z])", sentence)
    if len(parts) not in (2, 3):
        raise IntentError(
            "Use uma seleção, um bloco opcional de filtros e o rebalanceamento, "
            "separados por vírgulas. Nenhuma regra foi gerada."
        )
    start = re.fullmatch(r"escolha ([0-9]+) ac(?:ao|oes) por (maior|menor) (.+)", parts[0])
    if not start:
        raise IntentError("Comece com “Escolha 3 ações por maior momentum de 20 pregões” ou equivalente.")
    top, order, ranking = start.groups()
    rank = _signal(ranking)
    direction = "desc" if order == "maior" else "asc"

    filters = "true"
    if len(parts) == 3:
        if not parts[1].startswith("com "):
            raise IntentError("Inicie os filtros com “com” e separe as condições com “e”.")
        conditions = parts[1][4:].split(" e ")
        if len(conditions) > 4:
            raise IntentError("Descreva até quatro filtros ou escreva a regra diretamente na DSL.")
        filters = " and ".join(_condition(c) for c in conditions)
    tail = re.fullmatch(
        r"rebalanceamento (diario|semanal|mensal) e limite de ([0-9]+(?:,[0-9]+)?) ?% por acao",
        parts[-1],
    )
    if not tail:
        raise IntentError(
            "Termine com frequência e teto, por exemplo “rebalanceamento mensal e limite "
            "de 35% por ação”. Para outras restrições, use diretamente a DSL."
        )
    frequency, cap = tail.groups()
    source = f"""strategy IdeiaBR {{
    universe B3;
    rebalance {_FREQUENCY[frequency]};
    where {filters};
    rank {rank} {direction};
    top {top};
    weight equal;
    cap {cap.replace(',', '.')}%;
    execution next_open;
    fee 2 bps;
    slippage 5 bps;
    lot 100;
    cash 100000;
}}
"""
    try:
        parse(source)
    except DSLError as exc:
        raise IntentError(f"Confira os parâmetros da ideia. {exc.message}") from exc
    return source
