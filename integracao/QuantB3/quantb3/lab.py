"""Fachada compartilhada pelo terminal, agentes locais e interface web."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from . import __version__, engine, proof, replay, settlement
from .data import load_market, load_fundamentals, map_fundamentals
from .dsl import parse
from .review import review
from .signals import Market

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def encoded(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _digest(items):
    h = sha256()
    for item in items:
        h.update(json.dumps(item, default=str, sort_keys=True,
                            separators=(",", ":")).encode() + b"\n")
    return h.hexdigest()


@dataclass
class Dataset:
    bars: list[dict]
    fundamentals: list[dict]
    meta: dict
    calendar: list[str] | None = None
    actions: tuple | list = ()

    @classmethod
    def load(cls, paths=None, fundamentals=None, symbols=(), events=None, calendar=None):
        if not paths:
            paths = [EXAMPLES / "prices.csv"]
            if fundamentals is None:
                fundamentals = EXAMPLES / "fundamentals.csv"
        if isinstance(paths, (str, Path)):
            paths = [paths]
        ingest = {}
        bars, days, actions = load_market(paths, symbols=symbols, events=events,
                                          calendar=calendar, stats=ingest)
        facts = map_fundamentals(load_fundamentals(fundamentals), actions)
        names = {row["symbol"] for row in bars}
        facts = [f for f in facts if f["symbol"] in names]
        synthetic = any(p.name.lower() in {"prices.csv", "cotahist_demo.txt"}
                        and p.resolve().parent == EXAMPLES for p in map(Path, paths))
        meta = {"files": [Path(p).name for p in paths], "synthetic": synthetic,
                "first": days[0], "last": days[-1], "sessions": len(days),
                "calendar": "provided" if calendar else "observed",
                "calendar_sha256": _digest(days), "actions_sha256": _digest(actions),
                "actions": len(actions), "ingest": ingest, "symbols": len(names),
                "bars": len(bars), "filings": len(facts),
                "bars_sha256": _digest(bars), "filings_sha256": _digest(facts)}
        return cls(bars, facts, meta, days, actions)


def simulate(strategy: dict, bars: list, fundamentals: list, calendar=None, actions=()):
    market = Market(bars, fundamentals, calendar=calendar)
    return engine.run(strategy, bars, lambda day: market.decide(strategy, day),
                      calendar=calendar, actions=actions)


def _uses_facts(expr):
    return expr.get("op") in ("profit", "roe") or any(
        _uses_facts(sub) for sub in expr.values() if isinstance(sub, dict))


def experiment(source: str, data: Dataset, *, verify=False, replay_lean=False):
    s = parse(source)
    if not data.fundamentals and (_uses_facts(s["where"]) or _uses_facts(s["rank"])):
        raise ValueError("Regra usa profit ou roe. Forneça fundamentos compatíveis via --fundamentals.")
    formal = proof.verify(source) if verify or replay_lean else {"status": "not_checked"}
    days = data.calendar or sorted({b["date"] for b in data.bars})
    context = dict(calendar=days, actions=data.actions)
    base = simulate(s, data.bars, data.fundamentals, **context)
    if replay_lean:
        formal["replay"] = replay.compare(source, data.bars, data.fundamentals, base["decisions"],
                                          calendar=days)
        formal["settlement"] = settlement.compare(s, data.bars, days, data.actions, base)
    report = review(s, data.bars, data.fundamentals, base, simulate, **context)
    if not base["trades"]:
        base["warnings"].append("Sem negócios. Confira o período de aquecimento, filtros e lotes.")
    base["warnings"].extend(data.meta.get("cvm", {}).get("warnings", []))
    if data.meta.get("preset") == "maio2024":
        base["warnings"].append("Teste de integração com preços brutos. Sem arquivo de proventos ou ajuste de retorno total.")
    if not data.meta["synthetic"]:
        base["warnings"].append("Dados locais. Valide universo, calendários, proventos e desdobramentos.")
    return {"version": __version__, "source": source, "strategy": s,
            "ast_sha256": proof.ast_hash(s), "data": data.meta,
            "lean_source": proof.generate(source), "formal": formal,
            "review": report, **base}
