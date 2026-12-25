"""Experimentos históricos de refutação. Sem busca de uma estratégia para comprar."""

import math
from dataclasses import replace
from itertools import combinations
from random import Random
from statistics import NormalDist, median, stdev

from .estatistica import retornos
from .motor import CAPITAL, CORTE, executar


def _mom(s):
    return len(s), math.fsum(s), math.fsum(x * x for x in s)


def _sr(m):
    n, a, b = m
    if n < 2:
        return None
    var = (b - a * a / n) / (n - 1)
    return (a / n) / math.sqrt(var) if var > 1e-24 else None


def deflacionado(colunas):
    """DSR da primeira configuração, diário. N bruto como cenário de independência."""
    xs = colunas[0]
    n = len(xs)
    sh = [_sr(_mom(c)) for c in colunas]
    validos = [a for a in sh if a is not None]
    k = len(validos)
    if sh[0] is None or k < 2 or n < 4 or stdev(validos) < 1e-12:
        return None
    normal = NormalDist()
    g = 0.5772156649015329
    lim = stdev(validos) * (
        (1 - g) * normal.inv_cdf(1 - 1 / k) + g * normal.inv_cdf(1 - 1 / (k * math.e))
    )
    media = math.fsum(xs) / n
    sd = math.sqrt(math.fsum((x - media) ** 2 for x in xs) / n)
    z = [(x - media) / sd for x in xs]
    skew = math.fsum(x**3 for x in z) / n
    kurt = math.fsum(x**4 for x in z) / n
    fator = 1 - skew * sh[0] + (kurt - 1) * sh[0] ** 2 / 4
    if fator <= 0:
        return None
    return dict(
        dsr=round(normal.cdf((sh[0] - lim) * math.sqrt((n - 1) / fator)), 7),
        n=n,
        tentativas=k,
        sr_diario=round(sh[0], 9),
        limiar_diario=round(lim, 9),
        assimetria=round(skew, 6),
        curtose=round(kurt, 6),
    )


def cscv(colunas):
    """Oito blocos cronológicos. Empates de treino recebem pesos iguais."""
    n = len(colunas[0])
    if len(colunas) < 2 or n < 16 or any(len(s) != n for s in colunas):
        return None
    grupos = [[_mom(s[i * n // 8 : (i + 1) * n // 8]) for i in range(8)] for s in colunas]
    erros = []
    for partes in combinations(range(8), 4):

        def scores(indices):
            return [
                _sr(tuple(math.fsum(bloco[j][k] for j in indices) for k in range(3)))
                for bloco in grupos
            ]

        treino = scores(partes)
        teste = scores([i for i in range(8) if i not in partes])
        if None in treino + teste or max(treino) - min(treino) < 1e-12:
            continue
        melhores = [i for i, v in enumerate(treino) if abs(v - max(treino)) < 1e-12]
        pontos = []
        for i in melhores:
            abaixo = sum(v < teste[i] - 1e-12 for v in teste)
            iguais = sum(abs(v - teste[i]) <= 1e-12 for v in teste)
            rank = abaixo + (iguais + 1) / 2
            pontos.append(float(rank < (len(teste) + 1) / 2))
        erros.append(sum(pontos) / len(pontos))
    if not erros:
        return None
    return dict(
        pbo=round(sum(erros) / len(erros), 7),
        particoes=len(erros),
        total=70,
        configuracoes=len(colunas),
    )


def _analisar(r):
    xs = list(retornos(r["dias"]))
    amostra = [math.log1p(a) - math.log1p(b) for d, a, b in xs if d >= CORTE]
    return dict(
        acumulado_pp=round((r["dias"][-1]["nav"] - r["dias"][-1]["selic"]) * 100 / CAPITAL, 7),
        teste_aa=round(math.expm1(math.fsum(amostra) * 252 / len(amostra)), 8),
        ordens=len(r["ordens"]),
        deriva=sum(d["acima"] for d in r["dias"]),
    )


def variacoes(p):
    opcoes = {"original": p}
    for campo, delta, minimo, maximo in [("passo", 5, 1, 63), ("atraso", 2, 2, 20)]:
        for sinal in (-1, 1):
            v = getattr(p, campo) + sinal * delta
            if minimo <= v <= maximo:
                opcoes[f"{campo}_{v}"] = replace(p, **{campo: v})
    if p.fita:
        return opcoes
    a = p.regras[0]
    atributo = "pb" if a.tipo in ("piso", "teto", "alta", "queda") else "janela"
    for delta in [-1, 1]:
        v = getattr(a, atributo) + delta * (25 if atributo == "pb" else 5)
        if 1 <= v <= (9999 if atributo == "pb" else 180):
            opcoes[f"regra1_{atributo}_{v}"] = replace(
                p, regras=(replace(a, **{atributo: v}), *p.regras[1:])
            )
    return opcoes


def walk_forward(m, planos, trilhas):
    # Seleção sobre prefixos. Cada ano de teste começa em caixa e encerra liquidado.
    anual = []
    for ano in ("2023", "2024", "2025"):
        dias = [d for d in m.dias if d.startswith(ano)]
        if len(dias) < 120:
            continue
        candidatos = {}
        for chave, r in trilhas.items():
            xs = [a - b for d, a, b in retornos(r["dias"]) if d < dias[0]]
            v = _sr(_mom(xs))
            if v is not None:
                candidatos[chave] = v
        if not candidatos:
            continue
        eleito = max(candidatos, key=candidatos.get)
        b = executar(planos[eleito], m, inicio=dias[0], fim=dias[-1])
        anual.append(
            dict(
                ano=ano,
                escolha=eleito,
                treino_ate=m.dias[m.dias.index(dias[0]) - 1],
                teste_inicio=dias[0],
                teste_fim=dias[-1],
                **_analisar(b),
            )
        )
    return anual


def regimes(m, r):
    medidor = [m.meta[d] for d in m.dias] if m.meta else m.taxas
    part = {s: [] for s in ("alta", "queda", "estavel")}
    idx = {d: i for i, d in enumerate(m.dias)}
    for d, a, b in retornos(r["dias"]):
        i = idx[d] - 2
        delta = medidor[i] - medidor[i - 63]
        part["alta" if delta >= 50 else "queda" if delta <= -50 else "estavel"].append(
            math.log1p(a) - math.log1p(b)
        )
    return dict(
        serie="Meta Selic" if m.meta else "Taxa prefixada longa",
        grupos={
            s: dict(dias=len(g), relativo=round(math.expm1(math.fsum(g)), 8))
            for s, g in part.items()
        },
    )


def investigar(p, m, base):
    opcoes = variacoes(p)
    trilhas = {k: base if q == p else executar(q, m) for k, q in opcoes.items()}
    cols = [[a - b for _, a, b in retornos(r["dias"])] for r in trilhas.values()]
    dsr = deflacionado(cols)
    pbo = cscv(cols)
    fases = [
        dict(fase=i, **_analisar(executar(p, m, fase=i) if i else base)) for i in range(p.passo)
    ]
    ruim = min(fases, key=lambda t: t["acumulado_pp"])
    amplo = max(fases, key=lambda t: t["acumulado_pp"])
    mediana = median(t["teste_aa"] for t in fases)
    positivas = sum(t["teste_aa"] > 0 for t in fases)
    agenda = dict(
        fases=fases,
        pior=ruim,
        melhor=amplo,
        mediana_teste_aa=round(mediana, 8),
        positivas=positivas,
    )
    # Escolha adversarial dependente do resultado. Não conta como teste independente.
    custo = min(100, p.custo + 15)
    choque = executar(replace(p, custo=custo), m, fase=ruim["fase"])
    conjunto = dict(fase=ruim["fase"], custo_pb=custo, **_analisar(choque))
    rng = Random(91027)
    sinais = [d["alvo"] for d in base["decisoes"] if not d["final"]]
    agenda_i = [d["i"] for d in base["decisoes"] if not d["final"]]
    nulos = []
    if len(set(sinais)) > 1:
        for _ in range(32):
            valores = sinais.copy()
            rng.shuffle(valores)
            sim = executar(p, m, sinais=dict(zip(agenda_i, valores)))
            nulos.append(_analisar(sim)["acumulado_pp"])
    pp = fases[0]["acumulado_pp"]
    placebo = dict(
        semente=91027,
        amostras=len(nulos),
        excessos_pp=nulos,
        melhores_ou_iguais=sum(u >= pp for u in nulos),
    )
    liquidez = None
    if m.volume and base["ordens"]:
        maior = max(
            (abs(o["q"]) / (100 * m.volume[o["dia"], o["vencimento"]]), o["dia"])
            for o in base["ordens"]
        )
        liquidez = dict(max_fracao=round(maior[0], 8), dia=maior[1], limite=0.01)
    alertas = []
    if ruim["acumulado_pp"] <= 0:
        alertas.append("Alguma fase perdeu para a referência ou empatou")
    if mediana <= 0:
        alertas.append("Mediana das fases sem vantagem no teste")
    if conjunto["acumulado_pp"] <= 0:
        alertas.append("Pior fase com custo adicional sem vantagem")
    if not dsr or dsr["dsr"] < 0.95:
        alertas.append("Sharpe deflacionado ausente ou abaixo de 0,95")
    if not pbo or pbo["pbo"] >= 0.5 or pbo["particoes"] < 70:
        alertas.append("CSCV inconclusivo ou PBO de pelo menos 50%")
    if liquidez and liquidez["max_fracao"] > liquidez["limite"]:
        alertas.append("Participação superior a 1% do volume diário")
    return dict(
        calendario=agenda,
        choque_combinado=conjunto,
        placebo=placebo,
        parametros={k: _analisar(r) for k, r in trilhas.items()},
        walk_forward=walk_forward(m, opcoes, trilhas),
        dsr=dsr,
        cscv=pbo,
        regimes=regimes(m, base),
        liquidez=liquidez,
        alertas=alertas,
    )
