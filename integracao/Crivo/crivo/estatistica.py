"""Desempenho pareado, risco e incerteza. Somente biblioteca padrão."""

from math import exp, log, sqrt
from random import Random
from statistics import mean, stdev

from .motor import CAPITAL, CORTE


def retornos(dias):
    p = b = CAPITAL
    for d in dias:
        yield d["dia"], d["nav"] / p - 1, d["selic"] / b - 1
        p, b = d["nav"], d["selic"]


def resumo(r):
    dias = r["dias"]
    pico = CAPITAL
    dd = 0
    for d in dias:
        pico = max(pico, d["nav"])
        dd = min(dd, d["nav"] / pico - 1)
    a = dias[-1]["nav"] / CAPITAL
    b = dias[-1]["selic"] / CAPITAL
    excesso = [x - y for _, x, y in list(retornos(dias))[1:]]
    vol = stdev(excesso) if len(excesso) > 1 else 0
    ordens = r["ordens"]
    return dict(
        final_cent=dias[-1]["nav"],
        selic_cent=dias[-1]["selic"],
        retorno=round(a - 1, 9),
        retorno_selic=round(b - 1, 9),
        diferenca_pp=round((a - b) * 100, 7),
        drawdown=round(dd, 9),
        sharpe_excesso=round(mean(excesso) * sqrt(252) / vol, 6) if vol else None,
        ordens=len(ordens),
        tarifa_cent=sum(o["tarifa"] for o in ordens),
        spread_cent=sum(o["spread"] for o in ordens),
        dias_deriva=sum(d["acima"] for d in dias),
        decisoes=len(r["decisoes"]),
    )


def janelas(r):
    anos = {}
    for data, x, y in retornos(r["dias"]):
        v = anos.setdefault(data[:4], [1.0, 1.0])
        v[0] *= 1 + x
        v[1] *= 1 + y
    return [
        dict(ano=k, retorno=round(x - 1, 8), selic=round(y - 1, 8), teste=k >= CORTE[:4])
        for k, (x, y) in anos.items()
    ]


def incerteza(r, amostras=1000, bloco=21):
    # Bootstrap circular em blocos de log-retornos relativos. Inclui custos.
    dados = [log(1 + x) - log(1 + y) for d, x, y in retornos(r["dias"]) if d >= CORTE]
    n = len(dados)
    if n < 2 * bloco:
        raise ValueError("Amostra curta para reamostrar")
    rng = Random(1729)
    dup = dados * 2
    valores = []
    for _ in range(amostras):
        soma = 0.0
        for offset in range(0, n, bloco):
            k = rng.randrange(n)
            soma += sum(dup[k : k + min(bloco, n - offset)])
        valores.append(exp(252 * soma / n) - 1)
    valores.sort()
    return dict(
        inicio=CORTE,
        n=n,
        bloco=bloco,
        replicas=amostras,
        semente=1729,
        relativo_anual=round(exp(252 * mean(dados)) - 1, 8),
        p025=round(valores[int(0.025 * amostras)], 8),
        p975=round(valores[int(0.975 * amostras) - 1], 8),
    )
