"""Interpretador da árvore tipada, com aritmética racional e acesso temporal restrito."""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from datetime import datetime
from fractions import Fraction
from math import isqrt
import operator

from .data import BRT

_CMP = {"gt": operator.gt, "ge": operator.ge, "lt": operator.lt,
        "le": operator.le, "eq": operator.eq, "ne": operator.ne}


def label(expr: dict) -> str:
    op = expr["op"]
    if op == "lag":
        return f"lag({label(expr['arg'])},{expr['n']})"
    return f"{op}({expr['n']})" if "n" in expr else op


def _show(value):
    if value is None:
        return None
    return {"exact": str(value), "value": float(value)}


class Market:
    """Índices prefixados. O índice t é comum aos ativos, inclusive em suspensões."""

    def __init__(self, bars: list[dict], fundamentals: list[dict], calendar=None):
        observed = {b["date"] for b in bars}
        self.days = sorted(observed) if calendar is None else list(calendar)
        if self.days != sorted(set(self.days)) or not observed.issubset(self.days):
            raise ValueError("O calendário precisa ser ordenado, sem repetição, e cobrir as barras.")
        self.indices = {d: i for i, d in enumerate(self.days)}
        self.universe = defaultdict(list)
        self.prices = {}
        self.volumes = {}
        # prefixos por ativo, inclusive no índice i. O fator acumulado compara
        # preços por ação antiga, sem reajustar o passado com eventos futuros.
        sums = {}
        for bar in sorted(bars, key=lambda b: (b["date"], b["symbol"])):
            sym, t = bar["symbol"], self.indices[bar["date"]]
            if (sym, t) in self.prices:
                raise ValueError(f"Barra repetida {sym} {bar['date']}.")
            self.universe[t].append(sym)
            self.volumes[sym, t] = bar["volume_cents"]
            factor, psum, volume, count = sums.get(sym, (Fraction(1), 0, 0, 0))
            factor *= Fraction(bar["split_num"], bar["split_den"])
            price = Fraction(bar["close_cents"], 100)
            scaled = price * factor
            prefix = factor, psum + scaled, volume + bar["volume_cents"], count + 1
            sums[sym] = prefix
            self.prices[sym, t] = (price, scaled, *prefix)
        self.stamps = defaultdict(list)
        self.snapshots = defaultdict(list)
        for f in sorted(fundamentals, key=lambda x: (x["ts"], x["period"])):
            sym = f["symbol"]
            versions = self.snapshots[sym]
            if versions and versions[-1]["period"] > f["period"]:
                continue  # Retificação de exercício antigo, posterior a um mais novo.
            self.stamps[sym].append(f["ts"])
            versions.append(f)
        self.cutoffs = [datetime.fromisoformat(d + "T20:00:00").replace(tzinfo=BRT)
                        for d in self.days]

    def asof(self, sym: str, t: int):
        if t < 0:
            return None
        k = bisect_right(self.stamps.get(sym, ()), self.cutoffs[t]) - 1
        return self.snapshots[sym][k] if k >= 0 else None

    def observation(self, sym: str, t: int, op: str, n: int = 0):
        if t < 0:
            return None
        if op in ("profit", "roe"):
            row = self.asof(sym, t)
            return None if row is None else row[op]
        now = self.prices.get((sym, t))
        if now is None:
            return None
        price, scaled, factor, psum, volume, count = now
        if op == "close":
            return price
        if op == "momentum":
            past = self.prices.get((sym, t - n))
            return scaled / past[1] - 1 if past else None
        if op == "volatility":
            # n retornos simples consecutivos sobre n+1 fechamentos. O prefixo
            # ajusta o preço antigo pelo split sem consultar eventos futuros.
            first = self.prices.get((sym, t - n))
            if n < 1 or not first or count - first[5] != n:
                return None
            previous = first[1]
            total = squares = Fraction()
            for i in range(t - n + 1, t + 1):
                current = self.prices[sym, i][1]
                r = current / previous - 1
                total += r
                squares += r * r
                previous = current
            variance = squares / n - (total / n) ** 2
            # floor(sqrt(v) * 10^6), sem converter a ponto flutuante.
            return Fraction(isqrt(variance.numerator * 10**12 // variance.denominator), 10**6)
        if op not in ("liquidity", "sma"):
            raise ValueError(f"Operador desconhecido {op}.")
        first = self.prices.get((sym, t - n + 1))
        if not first or count - first[5] + 1 != n:
            return None
        if op == "sma":
            return (psum - first[3] + first[1]) / (factor * n)
        # O prefixo de volumes é inclusivo. O volume da primeira barra
        # fica em índice esparso para lidar com o pregão anterior ausente.
        return Fraction(volume - first[4] + self.volumes[sym, t - n + 1], 100 * n)

    def evaluate(self, expr: dict, sym: str, t: int, trace: dict):
        op = expr["op"]
        if op == "const":
            return Fraction(expr["value"])
        if op == "bool":
            return expr["value"]
        if op == "not":
            x = self.evaluate(expr["arg"], sym, t, trace)
            return None if x is None else not x
        if op in _CMP or op in ("and", "or"):
            left = self.evaluate(expr["left"], sym, t, trace)
            right = self.evaluate(expr["right"], sym, t, trace)
            if left is None or right is None:
                return None  # Ausência estrita, inclusive em disjunção.
            if op == "and":
                return left and right
            if op == "or":
                return left or right
            return _CMP[op](left, right)
        key = label(expr)
        while op == "lag":
            t -= expr["n"]
            expr = expr["arg"]
            op = expr["op"]
        value = self.observation(sym, t, op, expr.get("n", 0))
        item = {"session": self.days[t] if t >= 0 else None, "reading": _show(value)}
        if op in ("profit", "roe"):
            row = self.asof(sym, t)
            if row:
                item.update(period=row["period"], source=row["source"],
                            available_at=row["ts"].isoformat())
        trace[key] = item
        return value

    def decide(self, strategy: dict, day: str) -> dict:
        t = self.indices[day]
        audit, scores = [], []
        for sym in self.universe[t]:
            trace = {}
            passed = self.evaluate(strategy["where"], sym, t, trace)
            score = self.evaluate(strategy["rank"], sym, t, trace)
            if passed is False:
                state = "filtered"
            elif passed is None or score is None:
                state = "missing"
            else:
                state = "outside_top"
                scores.append((score, sym))
            audit.append({"symbol": sym, "status": state, "filter": passed,
                          "score": _show(score), "inputs": trace})
        direction = 1 if strategy["direction"] == "asc" else -1
        scores.sort(key=lambda pair: (direction * pair[0], pair[1]))
        winners = scores[:strategy["top"]]
        weight = min(strategy["cap_bps"], 10000 // len(winners)) if winners else 0
        targets = {s: weight for _, s in winners}
        for item in audit:
            if item["symbol"] in targets:
                item["status"] = "selected"
        return {"targets": targets, "audit": audit}
