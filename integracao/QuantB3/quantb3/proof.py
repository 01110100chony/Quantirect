"""Geração restrita de Lean 4 e conferência local em um diretório temporário."""

from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

from .dsl import parse

ROOT = Path(__file__).resolve().parents[1]
FORMAL = ROOT / "formal"
_LOCK = threading.Lock()


def ast_hash(spec: dict) -> str:
    return sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def dimension(expr):
    while expr["op"] == "lag":
        expr = expr["arg"]
    op = expr["op"]
    if op in ("close", "sma"):
        return "price"
    if op in ("roe", "momentum", "volatility"):
        return "ratio"
    return "brl"


def _signal(expr, expected=None):
    op = expr["op"]
    if op == "const":
        number = Fraction(expr["value"])
        return f"(.lit .{expected} ({number.numerator}) {number.denominator})"
    if op == "lag":
        return f"(.lag {_signal(expr['arg'])} {expr['n']})"
    if op in ("sma", "momentum", "liquidity", "volatility"):
        return f"(.{op} {expr['n']})"
    if op in ("close", "profit", "roe"):
        return "." + op
    raise ValueError(f"Sinal sem representação em Lean: {op}")


def _rule(expr):
    op = expr["op"]
    if op == "bool":
        return "(.truth " + str(expr["value"]).lower() + ")"
    if op == "not":
        return f"(.neg {_rule(expr['arg'])})"
    if op in ("and", "or"):
        constructor = "both" if op == "and" else "either"
        return f"(.{constructor} {_rule(expr['left'])} {_rule(expr['right'])})"
    if op not in ("gt", "ge", "lt", "le", "eq", "ne"):
        raise ValueError(f"Comparação sem representação em Lean: {op}")
    left, right = expr["left"], expr["right"]
    return f"(.cmp .{op} {_signal(left)} {_signal(right, dimension(left))})"


def generate(source: str) -> str:
    """Só aceita texto da DSL, nunca injeta o texto ou identificador no Lean."""
    s = parse(source)
    cap, top = s["cap_bps"], s["top"]
    desc = str(s["direction"] == "desc").lower()
    return f"""-- QuantB3 / IR SHA-256 {ast_hash(s)}
-- Modelo de sinais e alvos. O simulador de ordens em Python está fora da prova.
import QuantB3
open QuantB3

namespace Generated

def filterRule : Rule := {_rule(s['where'])}
def ranking : Signal .{dimension(s['rank'])} := {_signal(s['rank'])}

theorem filter_ok : CausalRule filterRule := rule_causal filterRule
theorem ranking_ok : CausalSignal ranking := signal_causal ranking
theorem filings_ok : StableFilings filterRule := rule_stable_filings filterRule
theorem filings_rank_ok : StableSignalFilings ranking := signal_stable_filings ranking
theorem filings_basket_ok : StableBasketFilings filterRule ranking {desc} {top} {cap} :=
  basket_stable_filings filterRule ranking {desc} {top} {cap}
theorem index_equivalence_ok : IndexEquivalent filterRule ranking {desc} {top} {cap} :=
  indexed_basket_eq filterRule ranking {desc} {top} {cap}
theorem portfolio_ok : CausalBasket filterRule ranking {desc} {top} {cap} :=
  basket_causal filterRule ranking {desc} {top} {cap}
theorem allocation_ok (xs : List String) (m : Market) (t : Nat) :
    SafeWeights {cap} (basket filterRule ranking {desc} {top} {cap} xs m t) :=
  basket_safe filterRule ranking {desc} {top} {cap} xs m t
theorem size_ok (xs : List String) (m : Market) (t : Nat) :
    (basket filterRule ranking {desc} {top} {cap} xs m t).length ≤ {top} :=
  basket_size filterRule ranking {desc} {top} {cap} xs m t
theorem cash_ok : MaxAffordable {s['fee_bps']} {s['lot']} :=
  affordable_correct {s['fee_bps']} {s['lot']} (by decide)
theorem weights_ok (n : Nat) :
    targetBps {cap} n ≤ {cap} ∧ n * targetBps {cap} n ≤ 10000 :=
  weights_safe {cap} n

#print axioms filter_ok
#print axioms ranking_ok
#print axioms filings_ok
#print axioms filings_rank_ok
#print axioms filings_basket_ok
#print axioms index_equivalence_ok
#print axioms portfolio_ok
#print axioms allocation_ok
#print axioms weights_ok
#print axioms size_ok
#print axioms cash_ok
end Generated
"""


class VerificationError(RuntimeError):
    pass


def available() -> bool:
    return bool(shutil.which("lake") and (FORMAL / "lakefile.toml").is_file())


def _run(*args):
    try:
        p = subprocess.run(args, cwd=FORMAL, capture_output=True, encoding="utf-8",
                           errors="replace", timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise VerificationError(f"Não foi possível executar Lean ou Lake: {e}") from e
    output = (p.stdout + p.stderr).strip()
    if p.returncode or "sorryAx" in output or "declaration uses 'sorry'" in output:
        raise VerificationError(output[-4000:] or "A verificação Lean falhou.")
    return output


from crivoq.atestado import etapa


@etapa('modelo')
def verify(source: str) -> dict:
    """Recompila o modelo e confere a instância gerada. Não usa cache de recibos."""
    if not available():
        raise VerificationError("Lake não encontrado. Instale Elan e Lean 4.19.0 conforme o README.")
    artifact = generate(source)
    lake = shutil.which("lake")
    with _LOCK, tempfile.TemporaryDirectory(prefix="quantb3-") as tmp:
        version = _run(lake, "env", "lean", "--version")
        if "version 4.19.0," not in version:
            raise VerificationError(f"Esperado Lean 4.19.0. Versão encontrada: {version}")
        _run(lake, "build")
        file = Path(tmp) / "Instance.lean"
        file.write_bytes(artifact.encode())
        output = _run(lake, "env", "lean", "-DwarningAsError=true", str(file))
    names = ["filter_ok", "ranking_ok", "filings_ok", "filings_rank_ok",
             "filings_basket_ok", "index_equivalence_ok", "portfolio_ok", "allocation_ok",
             "weights_ok", "size_ok", "cash_ok"]
    _audit_axioms(output, names)
    return {
        "status": "checked", "lean_version": "4.19.0",
        "ast_sha256": ast_hash(parse(source)),
        "instance_sha256": sha256(artifact.encode()).hexdigest(),
        "model_sha256": sha256((FORMAL / "QuantB3.lean").read_bytes()).hexdigest(),
        "theorems": names, "axioms_report": output,
        "scope": "Modelo Lean de sinais, filtros, índice de divulgações, alvos e orçamento de compra. "
                 "A execução do Python é comparada em casos concretos.",
    }


def _audit_axioms(output, names):
    """Fixa a base lógica permitida, inclusive para alterações futuras do modelo."""
    allowed = {"propext", "Quot.sound", "Classical.choice"}
    for name in names:
        pattern = (rf"'Generated\.{re.escape(name)}' (?:does not depend on any axioms"
                   r"|depends on axioms:\s*\[([^\]]*)\])")
        found = re.search(pattern, output)
        if not found:
            raise VerificationError(f"Dependências lógicas ausentes para {name}.")
        dependencies = {a.strip() for a in (found[1] or "").split(",") if a.strip()}
        extra = dependencies - allowed
        if extra:
            raise VerificationError(f"{name} usa axiomas fora da lista permitida: {sorted(extra)}")
