"""Um par explícito de ações, duas consultas identificadas na mesma prévia."""
from decimal import Decimal
import re

from . import _comparar
from .. import publico
from ...nl_regras import normalizar
from ...util import exigir, sha


def pedido(x):
    unico = publico.pedido(x)
    if unico or any(x.get(k) for k in ("id","piloto","teste","contexto")):
        return unico
    t = normalizar(x["texto"])
    m = re.fullmatch(
        r"(?:(?:por favor|me|pode|voce|quero|ver|a|o|qual|e|uma|um|calcule|calcular|mostre|mostrar|faca) )*"
        r"(?:compare|comparar|comparacao|correlacao|covariancia|desempenho comparado|grafico comparativo)"
        r"(?: (?:de|da|do|entre|das acoes|dos retornos|o desempenho de|os retornos de))* "
        r"([a-z0-9]+) (?:com|e|x|vs|versus) (?:a |o )?([a-z0-9]+)(?: por favor)?", t)
    if m:
        a,b = m[1].upper(),m[2].upper()
        if a in publico.ACOES and b in publico.ACOES and a!=b:
            return a+"+"+b
    return None


def previa(codigo):
    if type(codigo) is not str or "+" not in codigo:
        return publico.previa(codigo)
    par = codigo.split("+")
    exigir(len(par)==2 and par[0]!=par[1] and all(s in publico.ACOES for s in par),
           "Escolha duas ações públicas distintas.")
    fontes = [publico.previa(s) for s in par]
    return dict(codigo=codigo,nome=" × ".join(par),host=fontes[0]["host"],periodo=fontes[0]["periodo"],
                fonte=fontes[0]["fonte"],consultas=fontes)


def buscar(ficha, simulado, conferir):
    if "consultas" not in ficha:
        return publico.buscar(ficha,simulado=simulado)
    exigir(ficha==previa(ficha["codigo"]), "Prévia vencida. Revise novamente as duas consultas.")
    series = []
    for alvo in ficha["consultas"]:
        conferir()
        series.append(publico.buscar(alvo,simulado=simulado))
    par = _comparar([s["codigo"] for s in series],
                    [[p["dia"] for p in s["pontos"]] for s in series],
                    [[Decimal(str(p["valor"])) for p in s["pontos"]] for s in series])
    origens = [{k:s[k] for k in ("codigo","host","caminho","obtido_em","sha256")} for s in series]
    return dict(**par,fonte=ficha["fonte"],origens=origens,sha256=sha(dict(analise=par,origens=origens)))
