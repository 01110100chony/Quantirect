"""Motor diário de ações. Dinheiro em centavos, percentuais em pontos-base."""

from __future__ import annotations

import copy
import math
import statistics
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

BPS = 10_000


def _period(day: str, frequency: str):
    parsed = date.fromisoformat(day)
    if frequency == "weekly":
        return parsed.isocalendar()[:2]  # ano e semana ISO, sem consultar o futuro
    if frequency == "monthly":
        return parsed.year, parsed.month
    return parsed


def _price(quote: int, slip: int, buy: bool) -> int:
    multiplier = BPS + slip if buy else BPS - slip
    return max(1, (quote * multiplier + BPS // 2) // BPS)


def _fee(notional: int, fee_bps: int) -> int:
    return (notional * fee_bps + BPS // 2) // BPS


def _affordable(budget: int, price: int, fee_bps: int, lot: int) -> int:
    """Maior múltiplo do lote que cabe, incluindo a tarifa arredondada."""
    # floor((q * preço * (BPS + taxa) + BPS/2) / BPS) <= orçamento
    upper = (budget * BPS + BPS // 2 - 1) // (price * (BPS + fee_bps))
    return upper // lot * lot


def _validate_strategy(s: dict) -> None:
    if s["rebalance"] not in ("daily", "weekly", "monthly"):
        raise ValueError("Frequência de rebalanceamento inválida.")
    if s["execution"] != "next_open":
        raise ValueError("A execução suportada é next_open.")
    if type(s["lot"]) is not int or s["lot"] not in (1, 100):
        raise ValueError("O lote deve ser 1 ou 100.")
    if type(s["cash_cents"]) is not int or s["cash_cents"] <= 0:
        raise ValueError("O capital inicial deve ser positivo em centavos.")
    for key, lo, hi in (("top", 1, 100), ("cap_bps", 1, BPS),
                        ("fee_bps", 0, 500), ("slippage_bps", 0, 500)):
        if type(s[key]) is not int or not lo <= s[key] <= hi:
            raise ValueError(f"Parâmetro inválido: {key}.")


def _check_targets(targets: dict, s: dict) -> None:
    if not isinstance(targets, dict):
        raise ValueError("Os pesos-alvo devem ser um dicionário.")
    for symbol, w in targets.items():
        if not isinstance(symbol, str) or not symbol or type(w) is not int or not 0 <= w <= s["cap_bps"]:
            raise ValueError(f"Ativo ou peso-alvo inválido para {symbol}.")
    if sum(w > 0 for w in targets.values()) > s["top"]:
        raise ValueError("Mais ativos que o limite top.")
    if sum(targets.values()) > BPS:
        raise ValueError("Os pesos-alvo excedem 100%.")


@dataclass
class _Book:
    cash: int
    positions: dict[str, int] = field(default_factory=dict)
    marks: dict[str, int] = field(default_factory=dict)
    stale: set[str] = field(default_factory=set)
    trades: list[dict] = field(default_factory=list)
    orders: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    tickers: dict[str, str] = field(default_factory=dict)
    retired: set[str] = field(default_factory=set)
    due: list[dict] = field(default_factory=list)

    def before_open(self, day: str, quotes: dict, actions: list) -> None:
        # O crédito pertence à carteira da véspera da data ex, mesmo se a
        # posição tiver sido vendida ou deslistada até a data de pagamento.
        for claim in self.due:
            if claim["pay_date"] <= day:
                self.cash += claim["amount_cents"]
                self.events.append({
                    **claim, "date": day, "kind": "PAYMENT",
                    "paid_cents": claim["amount_cents"], "dividend_cents": 0,
                })
        self.due = [c for c in self.due if c["pay_date"] > day]

        for a in actions:
            symbol = a["symbol"]
            if symbol in self.retired or a["ticker"] != self.tickers.get(symbol, symbol):
                raise ValueError(f"{day} {symbol}: evento incompatível com a vigência do código.")
            held = self.positions.get(symbol, 0)
            proceeds, new = 0, held
            if a["kind"] == "RENAME":
                self.tickers[symbol] = a["new_symbol"]
            elif a["kind"] == "DELIST" and a["delist_cents"] >= 0:
                self.retired.add(symbol)
                self.positions.pop(symbol, None)
                proceeds, new = held * a["delist_cents"], 0
                self.cash += proceeds
            else:
                raise ValueError(f"{day} {symbol}: tipo ou valor de evento inválido.")
            self.events.append({**a, "old_qty": held, "new_qty": new,
                                "proceeds_cents": proceeds, "dividend_cents": 0})
        for symbol, row in quotes.items():
            if (symbol in self.retired or
                    row.get("ticker", symbol) != self.tickers.get(symbol, symbol)):
                raise ValueError(f"{day} {symbol}: cotação fora da vigência do código.")

        for symbol in sorted(self.positions):
            bar = quotes.get(symbol)
            if bar is None:
                continue
            old = self.positions[symbol]
            new, remainder = divmod(old * bar["split_num"], bar["split_den"])
            if remainder:
                raise ValueError(
                    f"{day} {symbol}: evento gera fração de ação. "
                    "A liquidação de frações não está disponível."
                )
            numerator, denominator = bar.get("dividend_ratio", (bar["dividend_cents"], 1))
            dividend = (old * numerator * 2 + denominator) // (2 * denominator)
            if dividend or old != new:
                pay = bar.get("pay_date", day)
                paid = dividend if pay == day else 0
                if pay < day:
                    raise ValueError(f"{day} {symbol}: pagamento anterior à data ex.")
                if dividend and not paid:
                    self.due.append({"symbol": symbol, "ex_date": day, "pay_date": pay,
                                     "amount_cents": dividend})
                self.cash += paid
                self.positions[symbol] = new
                self.events.append({
                    "date": day, "symbol": symbol, "old_qty": old, "kind": "ADJUSTMENT",
                    "new_qty": new, "dividend_cents": dividend, "paid_cents": paid,
                    "pay_date": pay if dividend else None,
                })

    def fill(self, order: dict, day: str, bar: dict | None, s: dict) -> None:
        """Uma tentativa na abertura seguinte, sem reapresentar o saldo."""
        symbol = order["symbol"]
        buy = order["side"] == "BUY"
        order.update(date=day, filled_qty=0, ticker=self.tickers.get(symbol, symbol))
        self.orders.append(order)
        if symbol in self.retired:
            order.update(status="REJECTED_DELISTED", requested_qty=None)
            self.warnings.append(f"{day} {symbol}: ordem cancelada por deslistagem.")
            return
        if bar is None:
            order.update(status="REJECTED_NO_OPEN", requested_qty=None)
            self.warnings.append(f"{day} {symbol}: sem abertura. Ordem cancelada.")
            return
        lot = s["lot"]
        # A ordem foi expressa em ações antigas. O lote vale na data do negócio.
        raw = order["planned_qty"] * bar["split_num"]
        requested = raw // (bar["split_den"] * lot) * lot
        order["requested_qty"] = requested
        if raw != requested * bar["split_den"]:
            self.warnings.append(f"{day} {symbol}: ordem ajustada ao lote após evento.")
        if requested == 0:
            order["status"] = "REJECTED_LOT"
            return
        px = _price(bar["open_cents"], s["slippage_bps"], buy)
        qty = requested
        held = self.positions.get(symbol, 0)
        if buy:
            qty = min(qty, _affordable(self.cash, px, s["fee_bps"], lot))
            if qty == 0:
                order["status"] = "REJECTED_CASH"
                return
        elif qty > held:
            raise ValueError(f"{day} {symbol}: venda superior à posição.")
        gross = px * qty
        fee = _fee(gross, s["fee_bps"])
        self.cash += (-gross if buy else gross) - fee
        after = held + (qty if buy else -qty)
        if after:
            self.positions[symbol] = after
        else:
            self.positions.pop(symbol)
        order.update(status="FILLED" if qty == requested else "PARTIAL_CASH", filled_qty=qty)
        self.trades.append({
            "date": day, "signal_date": order["signal_date"], "symbol": symbol,
            "ticker": order["ticker"], "side": order["side"], "qty": qty, "price_cents": px, "fee_cents": fee,
            "open_cents": bar["open_cents"], "notional_cents": gross,
            "slippage_cents": abs(px - bar["open_cents"]) * qty,
            "cash_after_cents": self.cash, "position_after": after,
        })

    def mark(self, day: str, quotes: dict) -> int:
        missing = self.positions.keys() - quotes.keys()
        for symbol in sorted(missing - self.stale):
            self.warnings.append(f"{day} {symbol}: sem cotação. Mantido o último fechamento.")
        self.stale = missing
        for symbol in self.positions.keys() - missing:
            self.marks[symbol] = quotes[symbol]["close_cents"]
        return sum(q * self.marks[k] for k, q in self.positions.items())

    def plan(self, day: str, quotes: dict, nav: int, targets: dict, s: dict) -> tuple[dict, list]:
        lot = s["lot"]
        planned = {}
        blocked = []
        for symbol in sorted(self.positions.keys() | targets.keys()):
            if symbol not in quotes:
                blocked.append(symbol)
                if symbol not in self.stale:
                    self.warnings.append(f"{day} {symbol}: alvo sem fechamento. Ordem bloqueada.")
                continue
            close = quotes[symbol]["close_cents"]
            held = self.positions.get(symbol, 0)
            budget = nav * targets.get(symbol, 0) // BPS
            if budget >= held * close:
                expected = _price(close, s["slippage_bps"], True)
                delta = _affordable(budget - held * close, expected, s["fee_bps"], lot)
            else:
                delta = -((held - budget // close) // lot * lot)
                if targets.get(symbol, 0) == 0 and held + delta:
                    self.warnings.append(f"{day} {symbol}: saldo inferior ao lote após venda planejada.")
            if delta:
                planned[symbol] = delta
        return planned, blocked


def _metrics(book: _Book, equity: list[dict], initial: int) -> dict:
    values = [point["equity_cents"] for point in equity]
    daily = [(b - a) / a for a, b in zip(values, values[1:]) if a]
    return {
        "initial_equity_cents": initial,
        "final_equity_cents": values[-1],
        "total_return": (values[-1] - initial) / initial,
        "max_drawdown": min(point["drawdown"] for point in equity),
        "volatility_annualized": statistics.stdev(daily) * math.sqrt(252)
                                 if len(daily) > 1 and len(daily) == len(values) - 1 else None,
        "turnover": sum(t["notional_cents"] for t in book.trades) * len(values) / sum(values),
        "fees_cents": sum(t["fee_cents"] for t in book.trades),
        "slippage_cents": sum(t["slippage_cents"] for t in book.trades),
        "dividends_cents": sum(e["dividend_cents"] for e in book.events),
        "dividends_paid_cents": sum(e.get("paid_cents", 0) for e in book.events),
        "receivables_cents": equity[-1]["receivables_cents"],
        "delist_proceeds_cents": sum(e.get("proceeds_cents", 0) for e in book.events),
        "trade_count": len(book.trades),
        "pending_order_count": sum(o["status"] == "PENDING_END" for o in book.orders),
        "stale_days": sum(bool(p["stale_symbols"]) for p in equity),
    }


def run(strategy: dict, bars: list[dict], decide: Callable[[str], dict], *,
        calendar=None, actions=()) -> dict:
    """Simula sessões em ordem. O chamador fornece dados validados e sinais causais."""
    _validate_strategy(strategy)
    sessions: dict[str, dict[str, dict]] = {}
    if calendar is not None:
        if list(calendar) != sorted(set(calendar)):
            raise ValueError("Calendário fora de ordem ou repetido.")
        sessions = {day: {} for day in calendar}
    for bar in bars:
        day, symbol = bar["date"], bar["symbol"]
        if calendar is not None and day not in sessions:
            raise ValueError(f"{day} {symbol}: cotação fora do calendário.")
        rows = sessions.setdefault(day, {})
        if symbol in rows:
            raise ValueError(f"{day} {symbol}: cotação duplicada.")
        rows[symbol] = bar
    if not sessions:
        raise ValueError("O backtest exige pelo menos um pregão.")

    changes = defaultdict(list)
    for action in actions:
        if action["date"] not in sessions:
            raise ValueError(f"{action['date']}: evento fora do calendário.")
        changes[action["date"]].append(action)
    book = _Book(strategy["cash_cents"])
    peak = book.cash
    decisions, equity, pending = [], [], []
    previous_period = None
    for day in sorted(sessions):
        quotes = sessions[day]
        opening_cash = book.cash
        book.before_open(day, quotes, changes[day])
        available = book.cash
        for order in pending:
            book.fill(order, day, quotes.get(order["symbol"]), strategy)
        pending = []

        securities = book.mark(day, quotes)
        receivables = sum(c["amount_cents"] for c in book.due)
        nav = book.cash + securities + receivables
        peak = max(peak, nav)
        equity.append({
            "date": day, "equity_cents": nav, "cash_cents": book.cash,
            "cash_before_orders_cents": available, "day_inflow_cents": available - opening_cash,
            "securities_cents": securities, "receivables_cents": receivables,
            "drawdown": (nav - peak) / peak,
            "stale_symbols": sorted(book.stale), "positions": dict(book.positions),
        })
        period = _period(day, strategy["rebalance"])
        if period != previous_period:
            raw = copy.deepcopy(decide(day))
            targets = raw["targets"]
            _check_targets(targets, strategy)
            planned, blocked = book.plan(day, quotes, nav, targets, strategy)
            decisions.append({
                "date": day, "targets": targets, "audit": raw["audit"],
                "planned_qty": planned, "blocked_symbols": blocked,
            })
            # Vendas primeiro, depois compras. Desempate estável pelo código.
            for symbol, delta in sorted(planned.items(), key=lambda kv: (kv[1] > 0, kv[0])):
                pending.append({
                    "signal_date": day, "symbol": symbol,
                    "side": "BUY" if delta > 0 else "SELL", "planned_qty": abs(delta),
                })
            previous_period = period
    if pending:
        book.warnings.append(
            f"{len(pending)} ordem(ns) do último fechamento sem pregão seguinte na amostra."
        )
        for order in pending:
            symbol = order["symbol"]
            order.update(date=None, requested_qty=None, filled_qty=0, status="PENDING_END",
                         ticker=book.tickers.get(symbol, symbol))
            book.orders.append(order)
    if book.due:
        book.warnings.append(f"{len(book.due)} provento(s) a receber após o último pregão.")
    if book.stale:
        book.warnings.append("Patrimônio final com preços antigos: " + ", ".join(sorted(book.stale)) + ".")
    return {
        "equity": equity, "decisions": decisions, "trades": book.trades,
        "orders": book.orders, "events": book.events,
        "positions": dict(book.positions), "warnings": book.warnings,
        "pending_payments": book.due,
        "metrics": _metrics(book, equity, strategy["cash_cents"]),
    }
