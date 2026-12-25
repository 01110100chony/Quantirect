import hashlib
import json
import math
from pathlib import Path


def exigir(ok, motivo):
    if not ok:
        raise ValueError(motivo)


def _unico(pares):
    obj = {}
    for k, v in pares:
        exigir(k not in obj, "Chave JSON duplicada: " + k[:80])
        obj[k] = v
    return obj


def _finito(v):
    x = float(v)
    exigir(math.isfinite(x), "Valor numérico inválido")
    return x


def ler(b):
    return json.loads(b, object_pairs_hook=_unico, parse_float=_finito, parse_constant=_finito)


def abrir(p):
    return ler(Path(p).read_bytes())


def bytes_json(x):
    return json.dumps(
        x, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def sha(x):
    return hashlib.sha256(x if isinstance(x, bytes) else bytes_json(x)).hexdigest()


def arquivo(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
