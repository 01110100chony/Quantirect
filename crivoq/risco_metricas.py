"""Valores esperados a partir de saldos e negócios. Nunca usa metrics ou resumo para calculá-los."""

from __future__ import annotations

import math
from fractions import Fraction
from itertools import pairwise
from statistics import fmean, stdev

from .mandato import exigir


# Cada métrica tem unidade, rótulo humano e fórmula exibíveis fora do teste.
CAMPOS = {
    "initial_equity_cents": ("Capital inicial", "centavos", "Capital do mandato"),
    "final_equity_cents": ("Patrimônio final", "centavos", "Último patrimônio diário"),
    "total_return": (
        "Retorno acumulado",
        "fracao",
        "Patrimônio final dividido pelo inicial menos um",
    ),
    "max_drawdown": ("Pior recuo", "fracao", "Menor retorno desde o pico de patrimônio até então"),
    "volatility_annualized": (
        "Volatilidade anualizada",
        "fracao",
        "Desvio padrão amostral de retornos diários × √252",
    ),
    "turnover": (
        "Giro bruto",
        "vezes",
        "Soma dos valores brutos negociados ÷ patrimônio médio diário",
    ),
    "fees_cents": ("Tarifas", "centavos", "Soma das tarifas por negócio, arredondadas ao centavo"),
    "slippage_cents": (
        "Deslizamento",
        "centavos",
        "Soma das diferenças absolutas ao preço de abertura × quantidade",
    ),
    "dividends_cents": ("Direitos gerados", "centavos", "Soma dos proventos na data ex"),
    "dividends_paid_cents": ("Proventos recebidos", "centavos", "Soma dos créditos no pagamento"),
    "receivables_cents": (
        "Direitos em aberto",
        "centavos",
        "Direitos gerados menos proventos recebidos",
    ),
    "delist_proceeds_cents": ("Liquidações por saída", "centavos", "Recebimentos em deslistagens"),
    "trade_count": ("Negócios", "contagem", "Número de execuções"),
    "pending_order_count": ("Ordens pendentes", "contagem", "Planos finais aguardando abertura"),
    "stale_days": (
        "Dias com preço antigo",
        "contagem",
        "Dias com posição sem preço de fechamento na data",
    ),
    "selic_cent": ("Referência final", "centavos", "Último saldo da referência da base"),
    "retorno_selic": (
        "Retorno da referência",
        "fracao",
        "Saldo final da referência dividido pelo capital menos um",
    ),
    "diferenca_pp": (
        "Excesso acumulado",
        "pontos_percentuais",
        "Diferença entre saldos finais × 100 ÷ capital",
    ),
    "sharpe_excesso": (
        "Sharpe do excesso",
        "vezes",
        "Média do excesso diário × √252 ÷ desvio padrão amostral",
    ),
    "spread_cent": (
        "Diferença de compra e venda",
        "centavos",
        "Soma do spread de entrada em centavos",
    ),
    "dias_deriva": (
        "Dias acima do teto",
        "contagem",
        "Sessões com valor marcado acima do teto contratado",
    ),
    "decisoes": ("Decisões", "contagem", "Número de avaliações da regra"),
}
for _campo, _origem in {
    "final_cent": "final_equity_cents",
    "retorno": "total_return",
    "drawdown": "max_drawdown",
    "ordens": "trade_count",
    "tarifa_cent": "fees_cents",
}.items():
    CAMPOS[_campo] = CAMPOS[_origem]


def _recuo(saldos, capital):
    pico, pior = capital, Fraction(0)
    for v in saldos:
        pico = max(pico, v)
        pior = min(pior, Fraction(v - pico, pico))
    return float(pior)


def barras_por_data(dados):
    dias = dados.calendar or sorted({b["date"] for b in dados.bars})
    exigir(dias and list(dias) == sorted(set(dias)), "Calendário ambíguo")
    barras = {d: {} for d in dias}
    for b in dados.bars:
        d, s = b["date"], b["symbol"]
        exigir(d in barras and s not in barras[d], f"{d} {s} • Cotação duplicada ou fora da agenda")
        barras[d][s] = b
    return barras


def exposicoes(mercado, dados, r, *, barras=None):
    """Mede maior posição individual por fechamento e a primeira ultrapassagem.

    A comparação é feita com inteiros, sem arredondar para exibição.
    """
    acoes = mercado == "acoes"
    teto = r["strategy"]["cap_bps"] if acoes else r["programa"].limite
    registros = r["equity"] if acoes else r["dias"]
    if acoes and barras is None:
        barras = barras_por_data(dados)
    marcas = {}
    pico = Fraction(0)
    violacoes = []
    pior_dia = pior_papel = None
    dias_antigos = 0
    for x in registros:
        if acoes:
            dia, nav = x["date"], x["equity_cents"]
            cotacoes = barras[dia]
            marcas.update({s: b["close_cents"] for s, b in cotacoes.items()})
            dias_antigos += bool(x["positions"].keys() - cotacoes.keys())
            valores = {s: q * marcas[s] for s, q in x["positions"].items()}
        else:
            dia, nav = x["dia"], x["nav"]
            valores = {x["titulo"]: x["posicao"]} if x["titulo"] else {}
        if not valores:
            continue
        exigir(nav > 0, f"{dia} • Patrimônio insuficiente para calcular a exposição")
        codigo = max(valores, key=valores.get)
        valor = valores[codigo]
        razao = Fraction(valor * 10000, nav)
        if razao > pico:
            pico = razao
            pior_dia, pior_papel = dia, codigo
        if razao > teto:
            violacoes.append(
                {
                    "dia": dia,
                    "papel": codigo,
                    "posicao_cent": valor,
                    "nav_cent": nav,
                    "exposicao_pb": round(float(razao), 6),
                }
            )
    return {
        "teto_pb": teto,
        "pico_pb": round(float(pico), 6),
        "dias_acima": len(violacoes),
        "primeira_data": violacoes[0]["dia"] if violacoes else None,
        "primeiro_desvio": violacoes[0] if violacoes else None,
        "dia_pico": pior_dia,
        "papel_pico": pior_papel,
        "dias_marca_antiga": dias_antigos,
        "escopo": "INSTRUMENTO",
        "tipo": "ALVO" if acoes else "POS_REBALANCEAMENTO",
    }


def _acoes(dados, r, exposicao):
    capital = r["strategy"]["cash_cents"]
    saldos = [x["equity_cents"] for x in r["equity"]]
    retornos = [Fraction(b - a, a) for a, b in pairwise(saldos) if a > 0]
    vol = (
        stdev(retornos) * math.sqrt(252)
        if len(retornos) >= 2 and len(retornos) == len(saldos) - 1
        else None
    )
    financeiro = [t["price_cents"] * t["qty"] for t in r["trades"]]
    tarifa = r["strategy"]["fee_bps"]
    gerados = sum(e["dividend_cents"] for e in r["events"] if e["kind"] == "ADJUSTMENT")
    recebidos = sum(e.get("paid_cents", 0) for e in r["events"])
    return {
        "initial_equity_cents": capital,
        "final_equity_cents": saldos[-1],
        "total_return": float(Fraction(saldos[-1] - capital, capital)),
        "max_drawdown": _recuo(saldos, capital),
        "volatility_annualized": vol,
        "turnover": float(Fraction(sum(financeiro) * len(saldos), sum(saldos))),
        "fees_cents": sum((valor * tarifa + 5000) // 10000 for valor in financeiro),
        "slippage_cents": sum(abs(t["price_cents"] - t["open_cents"]) * t["qty"] for t in r["trades"]),
        "dividends_cents": gerados,
        "dividends_paid_cents": recebidos,
        "receivables_cents": gerados - recebidos,
        "delist_proceeds_cents": sum(e["proceeds_cents"] for e in r["events"] if e["kind"] == "DELIST"),
        "trade_count": len(financeiro),
        "pending_order_count": sum(
            len(t["planned_qty"]) for t in r["decisions"] if t["date"] == r["equity"][-1]["date"]
        ),
        "stale_days": exposicao["dias_marca_antiga"],
    }


def _juros(dados, r, exposicao):
    from crivo.motor import CAPITAL

    saldos = [x["nav"] for x in r["dias"]]
    ref = [x["selic"] for x in r["dias"]]
    excesso = [
        float(Fraction(b - a, a) - Fraction(d - c, c))
        for (a, b), (c, d) in zip(pairwise(saldos), pairwise(ref))
    ]
    vol = stdev(excesso) if len(excesso) > 1 else 0
    taxas = spread = 0
    indices = {d: i for i, d in enumerate(dados.dias)}
    for o in r["ordens"]:
        q, pu = o["q"], o["pu"]
        bruto = abs(-q * pu // 100)
        taxas += (bruto * r["programa"].custo + 9999) // 10000
        if q > 0:
            _, compra, venda = dados.livros[indices[o["dia"]]][o["vencimento"]]
            spread += (q * (compra - venda) + 99) // 100
    return {
        "final_cent": saldos[-1],
        "selic_cent": ref[-1],
        "retorno": round((saldos[-1] - CAPITAL) / CAPITAL, 9),
        "retorno_selic": round((ref[-1] - CAPITAL) / CAPITAL, 9),
        "diferenca_pp": round((saldos[-1] - ref[-1]) * 100 / CAPITAL, 7),
        "drawdown": round(_recuo(saldos, CAPITAL), 9),
        "sharpe_excesso": round(fmean(excesso) * math.sqrt(252) / vol, 6) if vol else None,
        "ordens": len(r["ordens"]),
        "tarifa_cent": taxas,
        "spread_cent": spread,
        "dias_deriva": exposicao["dias_acima"],
        "decisoes": len(r["decisoes"]),
    }


def recalcular(mercado, dados, r, *, barras=None):
    exposicao = exposicoes(mercado, dados, r, barras=barras)
    esperado = (_acoes if mercado == "acoes" else _juros)(dados, r, exposicao)
    return esperado, exposicao


def _igual(valor, esperado):
    if type(esperado) is float:
        return (
            type(valor) in (int, float)
            and math.isfinite(valor)
            and math.isclose(valor, esperado, rel_tol=1e-12, abs_tol=1e-12)
        )
    return type(valor) is type(esperado) and valor == esperado


def comparar(publicado, esperado, n):
    itens = []
    for k in dict.fromkeys([*esperado, *publicado]):
        v = publicado.get(k)
        e = esperado.get(k)
        nome, unidade, formula = CAMPOS.get(k, (k, "desconhecida", "Cobertura ausente"))
        if k not in esperado:
            estado = "NAO_EXECUTADO"
        elif k not in publicado or not _igual(v, e):
            estado = "FALHOU"
        elif e is None:
            estado = "INCONCLUSIVO"
        else:
            estado = "PASSOU"
        if type(v) not in (int, float) or (isinstance(v, float) and not math.isfinite(v)):
            v = None
        itens.append(
            {
                "campo": k,
                "nome": nome,
                "valor": v,
                "esperado": e,
                "unidade": unidade,
                "estado": estado,
                "amostra": n - 1 if k in {"volatility_annualized", "sharpe_excesso"} else n,
                "formula": formula,
                "tolerancia": 1e-12 if type(e) is float else 0,
                "presente": k in publicado,
            }
        )
    return itens
