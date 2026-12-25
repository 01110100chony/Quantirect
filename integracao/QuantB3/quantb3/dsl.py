"""Compilador da DSL QuantB3. O único produto da análise é uma árvore JSON."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import NoReturn

__all__ = ["DSLError", "parse"]

_MAX_CHARS = 65_536
_MAX_TOKENS = 2_048
_MAX_DEPTH = 32
_MAX_WINDOW = 10_000
_LEXEME = re.compile(
    r"(?P<skip>[ \t\n]+|(?:\#|//)[^\n]*)"
    r"|(?P<word>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<number>[0-9]+(?:\.[0-9]+)?)"
    r"|(?P<symbol>>=|<=|==|!=|[><{},();%+\-])"
)
_CHOICES = {
    "universe": ("B3",),
    "rebalance": ("daily", "weekly", "monthly"),
    "weight": ("equal",),
    "execution": ("next_open",),
}
_CLAUSES = (
    "universe", "rebalance", "where", "rank", "top", "weight",
    "cap", "execution", "fee", "slippage", "lot", "cash",
)
_OPS = {">": "gt", ">=": "ge", "<": "lt", "<=": "le", "==": "eq", "!=": "ne"}
_TYPES = {
    "close": "price", "sma": "price", "profit": "brl", "liquidity": "brl",
    "roe": "ratio", "momentum": "ratio", "volatility": "ratio",
}
_LABEL = {"price": "preço em reais", "brl": "montante em reais", "ratio": "razão"}


class DSLError(ValueError):
    """Diagnóstico localizado. Linha e coluna começam em 1."""

    def __init__(self, message: str, line: int = 1, column: int = 1):
        self.line, self.column, self.message = line, column, message
        super().__init__(f"Linha {line}, coluna {column} — {message}")


@dataclass(frozen=True, slots=True)
class _Token:
    kind: str
    text: str
    line: int
    column: int

    def fail(self, message: str) -> NoReturn:
        raise DSLError(message, self.line, self.column)


def _tokenize(source: str) -> list[_Token]:
    if not isinstance(source, str):
        raise DSLError("A estratégia deve ser um texto.")
    if len(source) > _MAX_CHARS:
        raise DSLError(f"O limite é de {_MAX_CHARS} caracteres.")
    source = source.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    tokens = []
    pos, line, start = 0, 1, 0
    while pos < len(source):
        column = pos - start + 1
        match = _LEXEME.match(source, pos)
        if not match:
            raise DSLError(f"Caractere não permitido {source[pos]!r}.", line, column)
        kind, text = match.lastgroup, match.group()
        pos = match.end()
        if kind == "skip":
            line += text.count("\n")
            if "\n" in text:
                start = pos - len(text) + text.rindex("\n") + 1
            continue
        if kind == "number" and len(text.replace(".", "")) > 18:
            raise DSLError("Use no máximo 18 algarismos por número.", line, column)
        if kind == "word" and len(text) > 64:
            raise DSLError("Identificador com mais de 64 caracteres.", line, column)
        if len(tokens) >= _MAX_TOKENS:
            raise DSLError(f"O limite é de {_MAX_TOKENS} tokens.", line, column)
        tokens.append(_Token(kind, text, line, column))
    tokens.append(_Token("eof", "fim do arquivo", line, pos - start + 1))
    return tokens


def _decimal(text: str, negative: bool, percent: bool) -> str:
    """Desloca a vírgula em base dez sem depender de floats ou contexto decimal."""
    whole, _, fraction = text.partition(".")
    if percent:
        whole = whole.zfill(3)
        whole, fraction = whole[:-2], whole[-2:] + fraction
    whole, fraction = whole.lstrip("0") or "0", fraction.rstrip("0")
    value = whole + ("." + fraction if fraction else "")
    return "-" + value if negative and value != "0" else value


class _Parser:
    def __init__(self, tokens: list[_Token]):
        self.tokens, self.pos = tokens, 0

    @property
    def current(self) -> _Token:
        return self.tokens[self.pos]

    def _take(self, text: str) -> bool:
        if self.current.text == text:
            self.pos += 1
            return True
        return False

    def _expect(self, text: str) -> None:
        if not self._take(text):
            self.current.fail(f"Esperado {text!r}, encontrado {self.current.text!r}.")

    def _choice(self, options: tuple[str, ...]) -> str:
        tok = self.current
        if tok.text not in options:
            tok.fail(f"Use {' ou '.join(options)}. Encontrado {tok.text!r}.")
        self.pos += 1
        return tok.text

    def _number(self) -> str:
        tok = self.current
        if tok.kind != "number":
            tok.fail("Esperado um número decimal sem sinal. Use ponto como separador.")
        self.pos += 1
        return tok.text

    def _integer(self, low: int, high: int) -> int:
        tok = self.current
        if tok.kind != "number" or "." in tok.text or not low <= int(tok.text) <= high:
            tok.fail(f"Use um inteiro entre {low} e {high}.")
        self.pos += 1
        return int(tok.text)

    def _hundredths(self) -> int:
        tok = self.current
        whole, _, fraction = self._number().partition(".")
        if len(fraction) > 2:
            tok.fail("Use no máximo duas casas decimais.")
        return int(whole) * 100 + int(fraction.ljust(2, "0"))

    def _check_depth(self, depth: int) -> None:
        if depth > _MAX_DEPTH:
            self.current.fail(f"Expressão com mais de {_MAX_DEPTH} níveis.")

    def _signal(self, depth: int = 1) -> tuple[dict, str]:
        self._check_depth(depth)
        tok = self.current
        op = tok.text
        if op not in _TYPES and op != "lag":
            tok.fail(f"Sinal inválido {op!r}. Use {', '.join(_TYPES)} ou lag.")
        self.pos += 1
        if op == "lag":
            self._expect("(")
            inner, unit = self._signal(depth + 1)
            self._expect(",")
            n = self._integer(1, _MAX_WINDOW)
            self._expect(")")
            return {"op": op, "n": n, "arg": inner}, unit
        node = {"op": op}
        if op in ("sma", "liquidity", "momentum", "volatility"):
            self._expect("(")
            node["n"] = self._integer(1, _MAX_WINDOW)
            self._expect(")")
        return node, _TYPES[op]

    def _rhs(self, unit: str, depth: int) -> dict:
        tok = self.current
        if tok.kind == "word":
            other, other_unit = self._signal(depth)
            if unit != other_unit:
                tok.fail(f"Comparação incompatível entre {_LABEL[unit]} e {_LABEL[other_unit]}.")
            return other
        negative = self._take("-")
        if not negative:
            self._take("+")
        text = self._number()
        percent = self._take("%")
        if unit == "ratio" and not percent:
            tok.fail("Razões exigem porcentagem, por exemplo 5% para 0.05.")
        if unit != "ratio" and percent:
            tok.fail("Um valor em reais deve ser informado sem o símbolo %.")
        return {
            "op": "const", "unit": "ratio" if percent else "brl",
            "value": _decimal(text, negative, percent),
        }

    def _predicate(self, depth: int = 1, precedence: int = 0) -> dict:
        self._check_depth(depth)
        if self._take("not"):
            left = {"op": "not", "arg": self._predicate(depth + 1, 3)}
        elif self._take("("):
            left = self._predicate(depth + 1)
            self._expect(")")
        elif self.current.text in ("true", "false"):
            left = {"op": "bool", "value": self.current.text == "true"}
            self.pos += 1
        else:
            lhs, unit = self._signal(depth + 1)
            op = _OPS[self._choice(tuple(_OPS))]
            left = {"op": op, "left": lhs, "right": self._rhs(unit, depth + 1)}
        # As cadeias and/or são associativas à esquerda. A pilha recursiva
        # só aumenta quando há parênteses, negação ou maior precedência.
        levels = {"or": 1, "and": 2}
        while (level := levels.get(self.current.text, -1)) >= precedence:
            op = self.current.text
            self.pos += 1
            right = self._predicate(depth + 1, level + 1)
            left = {"op": op, "left": left, "right": right}
        return left

    def _clause(self, key: str) -> dict:
        tok = self.current
        if key in _CHOICES:
            return {key: self._choice(_CHOICES[key])}
        if key == "where":
            predicate = self._predicate()
            # Mesmo uma cadeia plana de and/or pode produzir uma árvore profunda.
            stack = [(predicate, 1)]
            while stack:
                node, depth = stack.pop()
                if depth > _MAX_DEPTH:
                    tok.fail(f"Árvore lógica com mais de {_MAX_DEPTH} níveis. Divida a regra.")
                stack.extend((v, depth + 1) for v in node.values() if isinstance(v, dict))
            return {key: predicate}
        if key == "rank":
            signal, _ = self._signal()
            return {key: signal, "direction": self._choice(("asc", "desc"))}
        if key == "top":
            return {key: self._integer(1, 100)}
        if key == "lot":
            return {key: int(self._choice(("1", "100")))}
        if key in ("fee", "slippage"):
            amount = self._integer(0, 500)
            self._expect("bps")
            return {key + "_bps": amount}
        if key == "cap":
            amount = self._hundredths()
            self._expect("%")
            if not 1 <= amount <= 10_000:
                tok.fail("O teto deve estar entre 0.01% e 100%.")
            return {"cap_bps": amount}
        if key == "cash":
            amount = self._hundredths()
            if amount == 0:
                tok.fail("O caixa inicial deve ser positivo.")
            return {"cash_cents": amount}
        raise AssertionError(f"Cláusula sem implementação: {key}")

    def compile(self) -> dict:
        self._expect("strategy")
        name = self.current
        if name.kind != "word":
            name.fail("Esperado um identificador para a estratégia.")
        self.pos += 1
        self._expect("{")
        clauses = {}
        while self.current.text != "}":
            key = self.current
            if key.kind == "eof":
                key.fail("Falta fechar a estratégia com '}'.")
            if key.text not in _CLAUSES:
                key.fail(f"Cláusula desconhecida {key.text!r}. Verifique a gramática.")
            if key.text in clauses:
                key.fail(f"Cláusula duplicada {key.text!r}. Mantenha apenas uma.")
            self.pos += 1
            clauses[key.text] = self._clause(key.text)
            self._expect(";")
        missing = [key for key in _CLAUSES if key not in clauses]
        if missing:
            self.current.fail(f"Cláusulas ausentes — {', '.join(missing)}.")
        self._expect("}")
        if self.current.kind != "eof":
            self.current.fail("Conteúdo após a estratégia. Forneça uma única estratégia.")
        result = {"name": name.text}
        for key in _CLAUSES:
            result.update(clauses[key])
        return result


def parse(source: str) -> dict:
    """Analisa uma estratégia completa ou lança DSLError no primeiro erro."""
    return _Parser(_tokenize(source)).compile()
