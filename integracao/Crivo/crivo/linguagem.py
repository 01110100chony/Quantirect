"""Compilador da linguagem Crivo 1. Sem eval, imports ou plugins de usuário."""

import re
from dataclasses import asdict, dataclass


class Erro(ValueError):
    pass


@dataclass(frozen=True)
class Regra:
    tipo: str
    janela: int
    pb: int

    def testar(self, taxas, t):
        x = taxas[t]
        n, b = self.janela, self.pb
        if self.tipo == "abaixo":
            return n * x < sum(taxas[t - n + 1 : t + 1])
        if self.tipo == "acima":
            return n * x > sum(taxas[t - n + 1 : t + 1])
        if self.tipo == "queda":
            return taxas[t - n] >= x + b
        if self.tipo == "alta":
            return x >= taxas[t - n] + b
        if self.tipo == "piso":
            return x >= b
        if self.tipo == "teto":
            return x <= b
        raise Erro("Operador desconhecido")


@dataclass(frozen=True)
class Plano:
    nome: str
    regras: tuple[Regra, ...]
    qualquer: bool
    peso: int
    limite: int
    passo: int
    atraso: int
    custo: int
    fita: tuple = ()

    def ir(self):
        d = asdict(self)
        d.pop("fita")
        return d

    def sinal(self, taxas, indice):
        t = indice - self.atraso
        if t < max(r.janela for r in self.regras) or t >= len(taxas):
            raise Erro("Histórico insuficiente para avaliar o sinal")
        if self.fita:
            return self.peso if self.fita[t] else 0
        testes = [r.testar(taxas, t) for r in self.regras]
        return self.peso if (any(testes) if self.qualquer else all(testes)) else 0


def regra(s):
    m = re.fullmatch(r"taxa\s*([<>])\s*media\(([0-9]{1,3})\)", s)
    if m:
        r = Regra("abaixo" if m[1] == "<" else "acima", int(m[2]), 0)
    elif m := re.fullmatch(r"(queda|alta)\(([0-9]{1,3})\)\s*>=\s*([0-9]{1,4})pb", s):
        r = Regra(m[1], int(m[2]), int(m[3]))
    elif m := re.fullmatch(r"taxa\s*(>=|<=)\s*([0-9]{1,4})pb", s):
        r = Regra("piso" if m[1] == ">=" else "teto", 1, int(m[2]))
    else:
        raise Erro("E03 • expressão inválida em quando. Consulte a gramática.")
    if not 1 <= r.janela <= 180:
        raise Erro("E04 • janela fora de 1–180 observações")
    return r


def compilar(texto, *, fita=()):
    if not isinstance(texto, str) or not 0 < len(texto) <= 4096:
        raise Erro("E01 • programa vazio ou maior que 4.096 caracteres")
    chaves = {"estrategia", "ativo", "quando", "alocar", "limite", "a_cada", "atraso", "custo"}
    itens = {}
    for i, linha in enumerate(texto.splitlines(), 1):
        linha = linha.split("#")[0].strip()
        if not linha:
            continue
        partes = linha.split(None, 1)
        if len(partes) != 2 or partes[0] not in chaves or partes[0] in itens:
            raise Erro(f"E01 • linha {i}, diretiva desconhecida, repetida ou vazia")
        itens[partes[0]] = partes[1]
    if set(itens) != chaves:
        raise Erro("E01 • falta " + ", ".join(sorted(chaves - set(itens))))
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,39}", itens["estrategia"]):
        raise Erro("E02 • use um identificador de até 40 caracteres ASCII")
    if itens["ativo"] != "PREFIXADO_LONGO":
        raise Erro("E02 • ativo suportado nesta versão é PREFIXADO_LONGO")
    pred = re.split(r"\s+(e|ou)\s+", itens["quando"])
    if len(pred) > 7 or len(set(pred[1::2])) > 1:
        raise Erro("E03 • use até 4 condições com somente e ou somente ou")
    if fita:
        if pred != ["externo"] or not all(type(x) is bool for x in fita):
            raise Erro("Modo externo requer fita booleana e quando externo")
        regras = (Regra("externo", 1, 0),)
    else:
        regras = tuple(regra(s) for s in pred[::2])

    def numero(k, u, lo, hi):
        m = re.fullmatch("([0-9]{1,4})" + u, itens[k])
        if not m or not lo <= int(m[1]) <= hi:
            raise Erro(f"E05 • {k} exige inteiro entre {lo} e {hi}{u}")
        return int(m[1])

    peso = numero("alocar", "%", 1, 80) * 100
    limite = numero("limite", "%", 1, 80) * 100
    if peso > limite:
        raise Erro("E06 • alocação acima do limite")
    return Plano(
        itens["estrategia"],
        regras,
        "ou" in pred[1::2],
        peso,
        limite,
        numero("a_cada", "", 1, 63),
        numero("atraso", "", 2, 20),
        numero("custo", "pb", 0, 100),
        tuple(fita),
    )
