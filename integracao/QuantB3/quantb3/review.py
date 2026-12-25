"""Revisão determinística do resultado, sem credenciais ou chamadas de rede."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from copy import deepcopy
from datetime import date, datetime, timedelta
from math import isclose

from .data import BRT
from .engine import run


def _ensure(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError(why)


def _round_bps(product: int) -> int:
    whole, remainder = divmod(product, 10000)
    return whole + int(remainder >= 5000)


def _decision_days(days: list[str], frequency: str) -> list[str]:
    def key(day):
        if frequency == "monthly":
            return day[:7]
        if frequency == "weekly":
            d = date.fromisoformat(day)
            return d - timedelta(days=d.weekday())
        return day

    return [d for i, d in enumerate(days) if not i or key(d) != key(days[i - 1])]


def _ledger(s: dict, sessions: dict, days: list[str], result: dict, actions=()) -> None:
    """Reconstrói o razão a partir de barras e negócios, sem chamar o motor."""
    cash = peak = s["cash_cents"]
    holdings, marks, expected_events = {}, {}, []
    fees = divs = slip = paid = proceeds = 0
    claims, tickers, retired = [], {}, set()
    changes = defaultdict(list)
    for a in actions:
        _ensure(a["date"] in sessions, "Evento fora do calendário.")
        changes[a["date"]].append(a)
    worst = 0
    _ensure([p["date"] for p in result["equity"]] == days, "Calendário patrimonial divergente.")
    _ensure([p["date"] for p in result["decisions"]] == _decision_days(days, s["rebalance"]),
            "Calendário de decisões divergente.")
    plans = {}
    for item in result["decisions"]:
        d, w = item["date"], item["targets"]
        plans[d] = item["planned_qty"]
        _ensure(all(type(v) is int and 0 <= v <= s["cap_bps"] for v in w.values())
                and sum(w.values()) <= 10000 and sum(v > 0 for v in w.values()) <= s["top"],
                f"{d}: pesos fora dos limites.")
        for audit in item["audit"]:
            for obs in audit.get("inputs", {}).values():
                t = obs.get("session")
                _ensure(t is None or t <= d, f"{d}: observação de pregão futuro.")
                if obs.get("available_at"):
                    ts = datetime.fromisoformat(obs["available_at"])
                    _ensure(t is not None and ts.tzinfo is not None and
                            ts <= datetime.fromisoformat(t + "T20:00:00").replace(tzinfo=BRT),
                            f"{d}: dado contábil indisponível na data da leitura.")

    grouped = defaultdict(list)
    for t in result["trades"]:
        _ensure(t["date"] in sessions, "Negócio fora da amostra.")
        grouped[t["date"]].append(t)
    _ensure([t for d in days for t in grouped[d]] == result["trades"],
            "Negócios fora de ordem cronológica.")

    tickets = {(o["signal_date"], o["symbol"]): o for o in result["orders"]}
    _ensure(len(tickets) == len(result["orders"]) == sum(len(p) for p in plans.values()),
            "Número de ordens divergente dos planos.")
    _ensure({key for key, o in tickets.items() if o["filled_qty"]} ==
            {(t["signal_date"], t["symbol"]) for t in result["trades"]},
            "Ordens executadas e negócios divergentes.")
    for i, (d, point) in enumerate(zip(days, result["equity"])):
        rows = sessions[d]
        before = cash
        for claim in claims[:]:
            if d >= claim["pay_date"]:
                value = claim["amount_cents"]
                cash += value
                paid += value
                claims.remove(claim)
                expected_events.append(dict(**claim, date=d, kind="PAYMENT", paid_cents=value,
                                            dividend_cents=0))
        for action in changes[d]:
            sym, price = action["symbol"], action.get("delist_cents")
            _ensure(sym not in retired and tickers.get(sym, sym) == action["ticker"],
                    f"{d} {sym}: troca ou deslistagem incompatível com o código vigente.")
            owned = holdings.get(sym, 0)
            value = 0
            if action["kind"] == "DELIST":
                _ensure(price >= 0, "Liquidação negativa.")
                retired.add(sym)
                value = holdings.pop(sym, 0) * price
                cash += value
                proceeds += value
            else:
                _ensure(action["kind"] == "RENAME", "Evento desconhecido.")
                tickers[sym] = action["new_symbol"]
            expected_events.append(dict(**action, old_qty=owned, new_qty=holdings.get(sym, 0),
                                        proceeds_cents=value, dividend_cents=0))
        for sym, bar in rows.items():
            _ensure(sym not in retired and tickers.get(sym, sym) == bar.get("ticker", sym),
                    f"{d} {sym}: cotação após saída ou em código incompatível.")
        for sym in sorted(holdings):
            if sym in rows:
                bar, old = rows[sym], holdings[sym]
                if "dividend_ratio" in bar:
                    num, denom = bar["dividend_ratio"]
                    whole, residual = divmod(old * num, denom)
                    income = whole + int(2 * residual >= denom)
                else:
                    income = old * bar["dividend_cents"]
                shares, rest = divmod(old * bar["split_num"], bar["split_den"])
                _ensure(rest == 0, f"{d} {sym}: posição fracionária.")
                divs += income
                holdings[sym] = shares
                if old != shares or income:
                    date_pay = bar.get("pay_date", d)
                    _ensure(date_pay >= d, f"{d} {sym}: pagamento antecipado.")
                    credit = 0
                    if date_pay == d:
                        cash += income
                        paid += income
                        credit = income
                    elif income:
                        claims.append(dict(symbol=sym, ex_date=d, pay_date=date_pay, amount_cents=income))
                    expected_events.append(dict(date=d, symbol=sym, old_qty=old, kind="ADJUSTMENT",
                                                new_qty=shares, dividend_cents=income, paid_cents=credit,
                                                pay_date=date_pay if income else None))
        _ensure(cash == point["cash_before_orders_cents"] and
                cash - before == point["day_inflow_cents"],
                f"{d}: caixa disponível na abertura divergente.")
        if i:
            for sym, delta in plans.get(days[i - 1], {}).items():
                order = tickets[days[i - 1], sym]
                _ensure(order["date"] == d and order["ticker"] == tickers.get(sym, sym)
                        and order["planned_qty"] == abs(delta)
                        and order["side"] == ("BUY" if delta > 0 else "SELL"),
                        f"{d} {sym}: ordem reapresentada ou sem plano correspondente.")
                if sym not in rows:
                    status = "REJECTED_DELISTED" if sym in retired else "REJECTED_NO_OPEN"
                    _ensure(order["status"] == status and order["filled_qty"] == 0
                            and order["requested_qty"] is None,
                            f"{d} {sym}: ordem sem abertura deveria ser cancelada.")
                    continue
                bar = rows[sym]
                adjusted = abs(delta) * bar["split_num"] // bar["split_den"]
                requested = adjusted - adjusted % s["lot"]
                filled = order["filled_qty"]
                _ensure(order["requested_qty"] == requested and 0 <= filled <= requested
                        and (delta > 0 or filled == requested),
                        f"{d} {sym}: quantidade ajustada ou executada inválida.")
                if not requested:
                    status = "REJECTED_LOT"
                elif not filled:
                    status = "REJECTED_CASH"
                else:
                    status = "PARTIAL_CASH" if filled < requested else "FILLED"
                _ensure(order["status"] == status, f"{d} {sym}: estado de execução divergente.")
        seen = set()
        for t in grouped[d]:
            sym, q, side = t["symbol"], t["qty"], t["side"]
            ctx = f"{d} {sym}"
            _ensure(i > 0 and t["signal_date"] == days[i - 1] and sym in rows and
                    t["ticker"] == tickers.get(sym, sym) and
                    tickets[t["signal_date"], sym]["filled_qty"] == q,
                    f"{ctx}: execução sem sinal na sessão anterior ou sem abertura.")
            _ensure(sym not in seen and side in ("BUY", "SELL") and
                    type(q) is int and q > 0 and q % s["lot"] == 0,
                    f"{ctx}: negócio duplicado, lado ou lote inválido.")
            seen.add(sym)
            sign = 1 if side == "BUY" else -1
            planned = plans.get(t["signal_date"], {}).get(sym, 0)
            bar = rows[sym]
            _ensure(sign * planned * bar["split_num"] >= q * bar["split_den"],
                    f"{ctx}: execução incompatível com o plano.")
            op = bar["open_cents"]
            px = max(1, _round_bps(op * (10000 + sign * s["slippage_bps"])))
            fee = _round_bps(px * q * s["fee_bps"])
            impact = abs(px - op) * q
            _ensure((op, px, fee, q * px, impact) ==
                    (t["open_cents"], t["price_cents"], t["fee_cents"],
                     t["notional_cents"], t["slippage_cents"]),
                    f"{ctx}: preço, volume financeiro ou custo divergente.")
            fees += fee
            slip += impact
            cash -= sign * q * px + fee
            shares = holdings.get(sym, 0) + sign * q
            _ensure(cash >= 0 and shares >= 0 and
                    (cash, shares) == (t["cash_after_cents"], t["position_after"]),
                    f"{ctx}: caixa ou posição incompatível após o negócio.")
            if shares:
                holdings[sym] = shares
            else:
                holdings.pop(sym)

        for sym in holdings.keys() & rows.keys():
            marks[sym] = rows[sym]["close_cents"]
        stock = sum(q * marks[sym] for sym, q in holdings.items())
        outstanding = sum(c["amount_cents"] for c in claims)
        _ensure(outstanding == divs - paid == point["receivables_cents"],
                f"{d}: recebíveis divergentes.")
        total = cash + stock + outstanding
        peak = max(peak, total)
        dd = (total - peak) / peak
        worst = min(dd, worst)
        _ensure(point["positions"] == holdings and point["stale_symbols"] == sorted(holdings.keys() - rows.keys())
                and point["cash_cents"] == cash and point["securities_cents"] == stock
                and point["equity_cents"] == total and isclose(point["drawdown"], dd),
                f"{d}: saldo, marcação ou patrimônio divergente.")

    for sym, delta in plans.get(days[-1], {}).items():
        pending = tickets[days[-1], sym]
        _ensure(pending["status"] == "PENDING_END" and pending["date"] is None
                and pending["filled_qty"] == 0 and pending["requested_qty"] is None
                and pending["planned_qty"] == abs(delta) and pending["ticker"] == tickers.get(sym, sym)
                and pending["side"] == ("BUY" if delta > 0 else "SELL"),
                f"{sym}: divergência no plano sem abertura futura.")
    _ensure(result["events"] == expected_events and result["positions"] == holdings
            and result["pending_payments"] == claims,
            "Eventos ou posições finais divergentes.")
    m = result["metrics"]
    _ensure((m["final_equity_cents"], m["fees_cents"], m["slippage_cents"],
             m["dividends_cents"], m["dividends_paid_cents"], m["receivables_cents"],
             m["delist_proceeds_cents"], m["trade_count"]) ==
            (total, fees, slip, divs, paid, outstanding, proceeds, len(result["trades"])) and
            isclose(m["total_return"], (total - s["cash_cents"]) / s["cash_cents"]) and
            isclose(m["max_drawdown"], worst),
            "Métricas finais divergentes do razão reconstruído.")


def _benchmark(s: dict, bars: list[dict], sessions: dict, actions=()) -> dict:
    def equal(d):
        symbols = sorted(sessions[d])
        if len(symbols) > 100:
            raise ValueError(f"{d}: universo com mais de 100 símbolos no rebalanceamento.")
        weight = 10000 // len(symbols) if symbols else 0
        return {"targets": dict.fromkeys(symbols, weight), "audit": []}

    return run({**s, "top": 100, "cap_bps": 10000}, bars, equal,
               calendar=sorted(sessions), actions=actions)


def review(strategy: dict, bars: list[dict], fundamentals: list[dict],
           baseline: dict, simulate: Callable[..., dict], *, calendar=None, actions=()) -> dict:
    """Verifica a contabilidade, repete o prefixo e calcula cenários descritivos."""
    sessions = defaultdict(dict)
    if calendar is not None:
        sessions.update((day, {}) for day in calendar)
    for b in bars:
        sessions[b["date"]][b["symbol"]] = b
    days = sorted(sessions)
    if not days:
        raise ValueError("A revisão exige pelo menos um pregão.")
    cutoff = days[max(1, len(days) * 2 // 3) - 1]
    costs = {
        "fee_bps": min(500, max(5, 2 * strategy["fee_bps"])),
        "slippage_bps": min(500, max(10, 2 * strategy["slippage_bps"])),
    }
    issues = []
    out = dict(prefix_ok=False, cutoff=cutoff, ledger_ok=False,
               stress_costs=costs, stress_return=None,
               benchmark_return=None, benchmark_equity=[], issues=issues)
    try:
        _ledger(strategy, sessions, days, baseline, actions)
        out["ledger_ok"] = True
    except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
        issues.append(f"Conferência contábil falhou. {exc}")

    kwargs = {}
    if calendar is not None:
        kwargs["calendar"] = days
    if actions:
        kwargs["actions"] = actions
    if len(days) < 2:
        issues.append("Prefixo inconclusivo. São necessários pelo menos dois pregões.")
    else:
        try:
            prefix = {}
            if calendar is not None:
                prefix["calendar"] = [d for d in days if d <= cutoff]
            if actions:
                prefix["actions"] = [a for a in actions if a["date"] <= cutoff]
            short = simulate(deepcopy(strategy),
                             [b for b in bars if b["date"] <= cutoff],
                             [f for f in fundamentals if f["ts"].date().isoformat() <= cutoff],
                             **prefix)
            for key, label in (("decisions", "decisões"), ("trades", "negócios"), ("equity", "patrimônio")):
                expected = [row for row in baseline[key] if row["date"] <= cutoff]
                _ensure(short[key] == expected, f"Divergência em {label} até {cutoff}.")
            for key in ("orders", "events"):
                # O último plano do prefixo pode estar pendente ou já ter sido
                # executado fora da amostra encurtada.
                def happened(rows):
                    return [row for row in rows if row.get("date") and row["date"] <= cutoff]
                _ensure(happened(short[key]) == happened(baseline[key]),
                        f"Divergência em {key} até {cutoff}.")
            out["prefix_ok"] = True
        except Exception as exc:
            issues.append(f"Reexecução do prefixo falhou. {exc}")

    try:
        stressed = simulate({**deepcopy(strategy), **costs}, bars, fundamentals, **kwargs)
        out["stress_return"] = stressed["metrics"]["total_return"]
    except Exception as exc:
        issues.append(f"Cenário de custos indisponível. {exc}")
    try:
        bench = _benchmark(strategy, bars, sessions, actions)
        out["benchmark_return"] = bench["metrics"]["total_return"]
        out["benchmark_equity"] = [row["equity_cents"] for row in bench["equity"]]
        # A referência pode trocar caixa por direitos sem mover o patrimônio.
        # A trilha fica em memória até o confronto independente de cada etapa.
        out["benchmark_ledger"] = bench
        if bench["metrics"]["stale_days"]:
            issues.append("A referência equiponderada teve posições com preços antigos.")
    except (ValueError, ArithmeticError) as exc:
        issues.append(f"Referência equiponderada indisponível. {exc}")
    return out
