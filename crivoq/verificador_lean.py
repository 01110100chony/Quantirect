"""Compilação local dos verificadores complementares com auditoria das dependências lógicas."""
from __future__ import annotations

import atexit
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from threading import RLock

from .perfil import etapa
from . import PACOTE as ROOT, __version__


_MODELS = {
    "Juros": {"exact_scaled","half_unit"},
    "Metricas": {"root_interval", "exact_ratio", "unit_error"},
    "Ordens": {"empate", "desempate", "selecao_estavel", "congelamento", "conservacao",
               "contrato", "sem_tentativa", "elegibilidade", "versao_maxima", "lote_maximo"},
}
_LOCK = RLock()
_CACHE = {}
_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


def _sha(data):
    return sha256(data).hexdigest()


def _check(ok, message):
    if not ok:
        raise ValueError("Livro Lean · " + message)


def _lean():
    executable = shutil.which("lean")
    _check(executable, "Lean 4.19.0 ausente no PATH")
    env = dict(os.environ, ELAN_TOOLCHAIN="leanprover/lean4:v4.19.0")
    env.pop("LEAN_PATH", None)
    try:
        run = subprocess.run([executable, "--version"], cwd=ROOT, env=env, timeout=45,
                             capture_output=True, text=True, encoding="utf8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Livro Lean · não foi possível consultar a ferramenta. {exc}") from exc
    version = run.stdout.strip()
    _check(not run.returncode and "version 4.19.0," in version,
           "requer Lean 4.19.0. " + version + run.stderr[-250:])
    return executable, env, version


def _run(argv, cwd, env, *, reject=None, modelo=None):
    try:
        fase = "compilar" if "-o" in argv else "executar"
        with etapa("lean." + (modelo if modelo in _MODELS else "complemento").lower() + "." + fase):
            run = subprocess.run(argv, cwd=cwd, env=env, timeout=120, capture_output=True,
                                 text=True, encoding="utf8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Livro Lean · ferramenta indisponível. {exc}") from exc
    if reject is not None:
        _check(run.returncode and reject in run.stderr + run.stdout,
               "mutação não recusada pelo motivo " + reject)
    elif run.returncode:
        error = run.stderr.strip() or run.stdout.strip()
        error = error.removeprefix("uncaught exception: ")
        error = re.sub(r"^([a-z_ ]+ )(\d{4})(\d\d)(\d\d)\b", r"\1\2-\3-\4", error)
        raise ValueError("Livro Lean · " + error[-900:])
    return run.stdout


def _model(name):
    """Reusa só código compilado no próprio processo. Nenhum resultado é reutilizado."""
    with etapa("lean." + name.lower() + ".versao"):
        exe, env, version = _lean()
    src = (ROOT / "formal" / (name + ".lean")).read_bytes()
    key = (name, _sha(src), exe, version)
    with _LOCK:
        if key not in _CACHE:
            folder = tempfile.TemporaryDirectory(prefix="crivo-" + name.lower() + "-")
            base = Path(folder.name)
            (base / (name + ".lean")).write_bytes(src)
            (base / "Check.lean").write_text("import " + name + "\n", encoding="utf8")
            output = _run([exe, "-DwarningAsError=true", "-o", name + ".olean",
                           name + ".lean"], base, env, modelo=name)
            matches = re.findall(
                rf"'{name}\.([a-zA-Z0-9_]+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)",
                output)
            proofs = {theorem: axioms.split(", ") if axioms else [] for theorem, axioms in matches}
            _check(set(proofs) == _MODELS[name] and len(matches) == len(proofs), "auditoria incompleta")
            _check(all(set(xs) <= _AXIOMS for xs in proofs.values()), "axioma fora da política")
            witness = {"arquivo": "crivoq/formal/" + name + ".lean", "modelo_sha256": key[1],
                       "lean": "4.19.0", "versao": __version__, "teoremas": proofs}
            atexit.register(folder.cleanup)
            _CACHE[key] = (folder, witness)
        directory, witness = _CACHE[key]
    env["LEAN_PATH"] = directory.name
    return [exe, "-DwarningAsError=true", "--run", "Check.lean"], directory.name, env, {
        **witness, "teoremas": {k: list(v) for k, v in witness["teoremas"].items()}}


def _row(*xs):
    for x in xs:
        _check(type(x) is int and x >= 0 or type(x) is str and re.fullmatch(r"[A-Z0-9_]+", x),
               f"campo inválido {x!r}")
    return ",".join(map(str, xs))


def _wire(lines):
    return "".join(row + "\n" for row in lines).encode("ascii")


