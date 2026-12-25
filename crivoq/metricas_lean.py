"""Métricas do QuantB3. Recálculo independente em Lean sobre a trilha do livro."""
from __future__ import annotations

from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from .verificador_lean import _check, _model, _row, _run, _sha, _wire


_FIELDS = (
    "initial_equity_cents", "final_equity_cents", "total_return", "max_drawdown",
    "volatility_annualized", "turnover", "fees_cents", "slippage_cents",
    "dividends_cents", "dividends_paid_cents", "receivables_cents",
    "delist_proceeds_cents", "trade_count", "pending_order_count", "stale_days",
)
_RATIO = {"total_return", "max_drawdown", "volatility_annualized", "turnover"}


def _report(metrics):
    _check(type(metrics) is dict, "metrics ausente ou inválido")
    _check(not set(metrics).difference(_FIELDS),
           "métricas sem verificador " + repr(list(set(metrics).difference(_FIELDS))))
    for name in _FIELDS:
        _check(name in metrics, name + " ausente")
        x = metrics[name]
        if name == "volatility_annualized" and x is None:
            a, b = 0, 0
        elif name in _RATIO:
            _check(type(x) is int or type(x) is float and isfinite(x), name + " não é número finito")
            a, b = x.as_integer_ratio()
        else:
            _check(type(x) is int, name + " exige inteiro exato")
            a, b = x, 1
        yield f"{name},{a},{b}"


def _source(result):
    from quantb3.dsl import parse

    rule = parse(result["source"])
    _check(rule == result["strategy"], "estratégia divergente da fonte")
    equity, trades = result["equity"], result["trades"]
    orders, events = result["orders"], result["events"]
    yield _row(rule["cash_cents"], rule["fee_bps"], len(equity), len(trades), len(events), len(orders))
    for point in equity:
        _check(type(point["stale_symbols"]) is list, "stale_symbols inválido")
        yield _row(point["equity_cents"], len(point["stale_symbols"]))
    for trade in trades:
        yield _row(trade["qty"], trade["price_cents"], trade["open_cents"])
    for event in events:
        yield _row(event["dividend_cents"], event.get("paid_cents", 0), event.get("proceeds_cents", 0))
    for order in orders:
        yield _row(order["status"])


from crivoq.atestado import etapa
from .perfil import medir


@medir("lean.metricas")
@etapa('metricas')
def verificar(resultado):
    """Confere os 15 campos nativos de um experiment do QuantB3.

    O estado PASSOU significa que a publicação está coerente com a trilha,
    inclusive quando a volatilidade precisa ser nula por falta de observações.
    A validade dos dados e do livro deve ser examinada separadamente.
    """
    try:
        inputs = _wire(_source(resultado))
        claims = _wire(_report(resultado["metrics"]))
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError(f"Métricas Lean · trilha inválida ou incompleta em {exc}") from exc
    cmd, base, env, proof = _model("Metricas")
    with TemporaryDirectory(prefix="crivo-metricas-") as folder:
        data, report = Path(folder) / "trilha.csv", Path(folder) / "metricas.csv"
        data.write_bytes(inputs)
        report.write_bytes(claims)
        out = _run([*cmd, str(data), str(report)], base, env, modelo='Metricas')
    fields = {}
    for name, line in zip(_FIELDS, out.splitlines(), strict=True):
        kind, code, n, d = line.split(",")
        _check(kind == "M" and code == name, "saída incompleta em " + name)
        n, d = int(n), int(d)
        fields[name] = {
            "estado": "PASSOU" if d else "INCONCLUSIVO",
            "numerador": n if d else None,
            "denominador": d if d else None,
            "unidade": "centavo BRL" if name.endswith("_cents") else
                       "razão" if name in _RATIO else "contagem",
            "controle": "absoluto e relativo 1e-12" if name in _RATIO else "inteiro exato",
        }
    return dict(estado="PASSOU", tipo="REPLAY_FINITO", campos=fields,
                tolerancia=1e-12, escala_raiz=10**18, sessoes=len(resultado["equity"]),
                premissas=["regra", "trilha de ações e marcações verificáveis por Livro.lean"],
                entrada_sha256=_sha(inputs), testemunho_sha256=_sha(claims),
                saida_sha256=_sha(out.encode("utf8")), **proof)
