"""Confronta relógio, versões, sinais, filtros, ranking e alvos de Python e Lean."""

from datetime import date
from hashlib import sha256
from pathlib import Path
import shutil
import tempfile

from .data import BRT
from .dsl import parse
from .proof import _run, _LOCK, _signal, dimension, generate, VerificationError, FORMAL
from .signals import Market, label


def _q(x):
    return ("x", 1) if x is None else (x.numerator, x.denominator)


def _stamp(ts):
    """Microssegundos locais desde 01/01/0001. Evita timestamp() em float."""
    if ts.tzinfo is None:
        raise VerificationError("Divulgação sem fuso horário.")
    ts = ts.astimezone(BRT)
    seconds = ((ts.toordinal() - 1) * 24 + ts.hour) * 3600 + ts.minute * 60 + ts.second
    return seconds * 1_000_000 + ts.microsecond


def _identity(f):
    # A fonte pode conter pontuação, vírgulas, aspas e quebras de linha.
    return (date.fromisoformat(f["period"]).toordinal(), _stamp(f["ts"]),
            sha256(f["source"].encode("utf-8")).hexdigest())


def _write_rows(path, rows):
    with path.open("w", encoding="ascii", newline="\n") as out:
        for fields in rows:
            out.write(",".join(map(str, fields)) + "\n")


def _inputs(folder, bars, fundamentals, days, indices):
    """Entradas brutas normalizadas. Nenhuma contém versões resolvidas ou alvos."""
    prices, calendar, filings = (folder / name for name in ("bars.csv", "days.csv", "filings.csv"))
    _write_rows(prices, (
        (indices[b["date"]], b["symbol"], b["close_cents"], b["volume_cents"],
         b["split_num"], b["split_den"]) for b in bars))
    _write_rows(calendar, ((d.toordinal(), d.year * 100 + d.month)
                           for d in map(date.fromisoformat, days)))
    _write_rows(filings, (
        (f["symbol"], *_identity(f), *_q(f["profit"]), *_q(f["roe"])) for f in fundamentals))
    return prices, calendar, filings


def _probes(s):
    """Sinais distintos, inclusive defasagens, na ordem do texto canônico."""
    probes = {}

    def visit(x):
        if x["op"] in ("const", "bool"):
            return
        if "left" in x:
            visit(x["left"])
            visit(x["right"])
        elif x["op"] == "not":
            visit(x["arg"])
        else:
            probes[label(x)] = x

    visit(s["where"])
    visit(s["rank"])
    return probes


def _driver(source, s, probes):
    desc = str(s["direction"] == "desc").lower()
    views = ", ".join(f"⟨.{dimension(x)}, {_signal(x)}⟩" for x in probes.values())
    body = generate(source).split("#print axioms", 1)[0] + "end Generated\n"
    return "import Replay\n" + body + f"""
def main (args : List String) : IO Unit :=
  QuantB3.replay Generated.filterRule Generated.ranking [{views}]
    {desc} {s['top']} {s['cap_bps']} "{s['rebalance']}" args
"""


def _expect(lines, expected, context, digest):
    got = next(lines, None)
    if got != expected:
        raise VerificationError(f"{context}. Python {expected}, Lean {got}.")
    digest.update((expected + "\n").encode())


def _version_lines(lines, market, names):
    """Confronta o relógio e todas as versões, inclusive em sessões sem preços."""
    digest = sha256()
    count = 0
    for i, cutoff in enumerate(market.cutoffs):
        _expect(lines, f"C,{i},{_stamp(cutoff)}", f"Corte divergente em {market.days[i]}", digest)
    for sym in names:
        last = None
        for i, day in enumerate(market.days):
            row = market.asof(sym, i)
            if row is not None:
                count += 1
            if i == 0 or row != last:
                version = "x" if row is None else ",".join(map(str, (
                    *_identity(row), *("x" if v is None else v for v in (row["profit"], row["roe"])))))
                _expect(lines, f"F,{sym},{i},{version}", f"Versão divergente de {sym} em {day}", digest)
                last = row
    return count, digest.hexdigest()


def _reading(item):
    return "x" if item is None else item["exact"]


def _observed(market, probes, audit, i):
    """Confronta também a proveniência da leitura que o motor realmente registrou."""
    sym = audit["symbol"]
    inputs = audit["inputs"]
    if set(inputs) != set(probes):
        raise VerificationError(f"Leituras divergentes de {sym} em {market.days[i]}.")
    for tag, expr in probes.items():
        t = i
        while expr["op"] == "lag":
            t -= expr["n"]
            expr = expr["arg"]
        actual = inputs[tag]
        if actual["session"] != (market.days[t] if t >= 0 else None):
            raise VerificationError(f"Sessão divergente de {sym} para {tag} em {market.days[i]}.")
        if expr["op"] in ("profit", "roe"):
            row = market.asof(sym, t)
            expected = ((row["period"], row["ts"].isoformat(), row["source"])
                        if row else (None, None, None))
            if tuple(actual.get(k) for k in ("period", "available_at", "source")) != expected:
                raise VerificationError(f"Versão divergente de {sym} para {tag} em {market.days[i]}.")
        yield _reading(actual["reading"])


from crivoq.atestado import etapa


@etapa('sinais')
def compare(source: str, bars: list, fundamentals: list, decisions: list, calendar=None) -> dict:
    """Exige modelo compilado. A primeira divergência interrompe a conferência."""
    s = parse(source)
    lake = shutil.which("lake")
    if not lake:
        raise VerificationError("Lake não encontrado.")
    probes = _probes(s)
    body = _driver(source, s, probes)
    market = Market(bars, fundamentals, calendar)
    with _LOCK, tempfile.TemporaryDirectory(prefix="quantb3-replay-") as tmp:
        folder = Path(tmp)
        driver = folder / "Run.lean"
        driver.write_bytes(body.encode())
        inputs = _inputs(folder, bars, fundamentals, market.days, market.indices)
        input_hashes = [sha256(p.read_bytes()).hexdigest() for p in inputs]
        lines = iter(_run(lake, "env", "lean", "-DwarningAsError=true", "--run", str(driver),
                          *map(str, inputs)).splitlines())
    names = sorted({b["symbol"] for b in bars})
    matches, versions_sha = _version_lines(lines, market, names)
    digest = sha256()
    quotes = 0
    targets = []
    for d in decisions:
        day = d["date"]
        i = market.indices.get(day)
        if i is None:
            raise VerificationError(f"Decisão fora do calendário em {day}.")
        for item in d["audit"]:
            passed = "x" if item["filter"] is None else str(item["filter"]).lower()
            quote = ",".join(["Q", str(i), item["symbol"], passed, _reading(item["score"]),
                              *_observed(market, probes, item, i)])
            _expect(lines, quote, f"Sinal divergente de {item['symbol']} em {day}", digest)
            quotes += 1
        targets.append(str(i) + "".join(f",{k}={v}" for k, v in d["targets"].items()))
    for row, want in zip(decisions, targets):
        got = next(lines, None)
        if want != got:
            raise VerificationError(f"Carteira divergente em {row['date']}. Python {want}, Lean {got}.")
    if next(lines, None) is not None:
        raise VerificationError("Replay Lean produziu linhas adicionais.")
    return {"status": "matched", "inputs_sha256": input_hashes, "rebalance_count": len(targets),
            "nonempty": sum(bool(d["targets"]) for d in decisions),
            "clock_checks": len(market.days), "filings_count": len(fundamentals),
            "version_checks": len(market.days) * len(names), "version_matches": matches,
            "quote_checks": quotes, "reading_checks": quotes * len(probes), "signals": list(probes),
            "versions_sha256": versions_sha, "quotes_sha256": digest.hexdigest(),
            "targets_sha256": sha256("\n".join(targets).encode()).hexdigest(),
            "replay_sha256": sha256((FORMAL / "Replay.lean").read_bytes()).hexdigest(),
            "driver_sha256": sha256(body.encode()).hexdigest(),
            "scope": "Calendário de decisões, cortes, versões, leituras, filtros, notas e alvos "
                     "recalculados em Lean sobre pregões, cotações e divulgações normalizados."}
