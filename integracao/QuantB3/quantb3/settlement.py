"""Compara ordens reconstituídas dos planos com uma segunda execução em Lean."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from . import proof


def _audit(ok, msg):
    if not ok:
        raise proof.VerificationError("Execução divergente. " + msg)


def _orders(decision):
    plans = decision.get("planned_qty", {})
    return sorted(plans.items(), key=lambda kv: (kv[1] > 0, kv[0]))


def _prepare(strategy, bars, days, actions, base):
    """As posições e o patrimônio do fechamento, entradas de caixa por eventos e os dados de mercado são premissas."""
    quotes = {(b["date"], b["symbol"]): b for b in bars}
    exits = {(a["date"], a["symbol"]) for a in actions if a["kind"] == "DELIST"}
    signals = {d["date"]: d for d in base["decisions"]}
    _audit(days == [p["date"] for p in base["equity"]], "Calendário de saldos.")
    config = [strategy[k] for k in ("cash_cents", "fee_bps", "slippage_bps", "lot")]
    payload = [",".join(map(str, config))]
    expected = []
    orders, trades = iter(base["orders"]), iter(base["trades"])
    prev = None
    checked, pending, plans = 0, 0, 0

    def next_order(symbol, qty, day):
        row = next(orders, None)
        side = "BUY" if qty > 0 else "SELL"
        key = day, prev, symbol, side, abs(qty)
        _audit(row and tuple(row.get(k) for k in ("date", "signal_date", "symbol", "side",
                                                  "planned_qty")) == key,
               f"Ordem de {prev} em {symbol}.")
        return row

    for point in base["equity"]:
        day = point["date"]
        cash = point["cash_before_orders_cents"]
        payload.append(f"0,{point['day_inflow_cents']}")
        expected.append((day, f"D,{cash}"))
        for sym, delta in _orders(signals.get(prev, {})):
            row = next_order(sym, delta, day)
            checked += 1
            bar = quotes.get((day, sym), {})
            opening = bar.get("open_cents", 0)
            num, den = bar.get("split_num", 1), bar.get("split_den", 1)
            payload.append(f"1,{int(delta > 0)},{abs(delta)},{opening},{num},{den},{int((day,sym) in exits)}")
            requested, filled = row["requested_qty"], row["filled_qty"]
            px = fee = 0
            if filled:
                trade = next(trades, {})
                _audit(all(trade.get(k) == row.get(k) for k in ("date", "signal_date", "side", "symbol"))
                       and trade.get("qty") == filled and trade.get("open_cents") == opening,
                       f"Negócio de {day} em {sym}.")
                px, fee, cash = (trade[k] for k in ("price_cents", "fee_cents", "cash_after_cents"))
                _audit(trade["notional_cents"] == px * filled and
                       trade["slippage_cents"] == abs(px - opening) * filled,
                       f"Financeiro do negócio de {day} em {sym}.")
            req = "x" if requested is None else requested
            expected.append((f"{day} {sym}", f"O,{row['status']},{req},{filled},{px},{fee},{cash}"))
        payload.append("2")
        expected.append((day, f"C,{point['cash_cents']}"))
        if day in signals:
            decision = signals[day]
            owned, nav = point["positions"], point["equity_cents"]
            choices, planned = decision["targets"], decision["planned_qty"]
            eligible = set(owned) | set(choices)
            blocked = sorted(sym for sym in eligible if (day, sym) not in quotes)
            _audit(blocked == decision["blocked_symbols"] and set(planned) <= eligible - set(blocked)
                   and all(type(q) is int and q for q in planned.values()), f"Universo do plano de {day}.")
            for sym in sorted(eligible - set(blocked)):
                close = quotes[day, sym]["close_cents"]
                payload.append(f"3,{nav},{owned.get(sym,0)},{close},{choices.get(sym,0)}")
                expected.append((f"Plano de {day} em {sym}", f"P,{planned.get(sym,0)}"))
                plans += 1
        prev = day
    for sym, delta in _orders(signals.get(prev, {})):
        row = next_order(sym, delta, None)
        _audit(row["status"] == "PENDING_END" and row["filled_qty"] == 0 and row["requested_qty"] is None,
               f"Pendência de {sym} no fim da amostra.")
        pending += 1
    sentinel = object()
    _audit(next(orders, sentinel) is sentinel and next(trades, sentinel) is sentinel,
           "Há ordens ou negócios excedentes.")
    wire = ("\n".join(payload) + "\n").encode("ascii")
    return wire, expected, plans, checked, pending


from crivoq.atestado import etapa


@etapa('liquidacao')
def compare(strategy, bars, days, actions, base):
    wire, expected, plans, checked, pending = _prepare(strategy,bars,days,actions,base)
    model = proof.FORMAL / "Settlement.lean"
    with proof._LOCK, TemporaryDirectory(prefix="quantb3-settlement-") as folder:
        path = Path(folder) / "orders.csv"
        path.write_bytes(wire)
        actual = proof._run("lake", "env", "lean", "-DwarningAsError=true",
                            "--run", model.name, str(path))
    rows = actual.splitlines()
    _audit(len(rows) == len(expected), "Número de linhas na resposta de Lean.")
    for (where, expected_row), received in zip(expected, rows):
        _audit(expected_row == received, f"{where}. Python {expected_row}, Lean {received}.")
    return {
        "status": "matched", "sessions": len(days), "plan_checks": plans, "order_checks": checked,
        "trades": len(base["trades"]), "pending_python": pending,
        "input_sha256": sha256(wire).hexdigest(), "model_sha256": sha256(model.read_bytes()).hexdigest(),
        "output_sha256": sha256(("\n".join(rows) + "\n").encode()).hexdigest(),
        "scope": "Planos, lotes, preços executados, custos e caixa em Lean. Posições, patrimônio e créditos de eventos em Python.",
    }
