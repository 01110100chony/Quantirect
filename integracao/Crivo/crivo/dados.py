"""Snapshot fixado no repositório. Verificação antes de qualquer simulação."""

import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .linguagem import Erro

RAIZ = Path(__file__).resolve().parent.parent
if (Path(__file__).parent / "proofs/Crivo.lean").is_file():
    RAIZ = Path(__file__).parent
BASE = RAIZ / "data/br-2025"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canon(obj):
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


@dataclass(frozen=True)
class Mercado:
    dias: list
    livros: list
    longos: list
    taxas: list
    juros: list
    raiz: str

    nome: str = "tesouro"
    benchmark: str = "Selic"
    divulgado: list | None = None
    volume: dict | None = None
    meta: dict | None = None
    inicio_estudo: str = "2019-01-01"

    def conhecido(self, i):
        if self.divulgado is not None:
            return self.divulgado[i]
        return self.dias[i + 1] if i + 1 < len(self.dias) else "9999-12-31"

    def web(self):
        return [
            [d, livro, self.juros[i]] for i, (d, livro) in enumerate(zip(self.dias, self.livros))
        ]


def carregar(base=BASE):
    manifesto = (base / "manifesto.json").read_bytes()
    arqs = json.loads(manifesto)["arquivos"]

    def ler(nome):
        conteudo = (base / nome).read_bytes()
        if sha(conteudo) != arqs[nome]["sha256"]:
            raise Erro("Arquivo adulterado ou corrompido • " + nome)
        linhas = list(csv.reader(conteudo.decode("utf8").splitlines()))[1:]
        if len(linhas) != arqs[nome]["linhas"]:
            raise Erro("Contagem divergente")
        return linhas

    livros = {}
    for d, v, y, a, b in ler("prefixados.csv"):
        if date.fromisoformat(d) >= date.fromisoformat(v) or not (
            0 < int(b) <= int(a) and 0 < int(y) < 10000
        ):
            raise Erro("Prazo, preço ou taxa inválida")
        livro = livros.setdefault(d, {})
        if v in livro:
            raise Erro("Duplicidade de vencimento")
        livro[v] = [int(y), int(a), int(b)]
    selic = ler("selic.csv")
    sr = {d: int(t) for d, t in selic}
    if (
        len(selic) != len(sr)
        or not set(livros) <= set(sr)
        or any(not 0 <= v <= 1000000 for v in sr.values())
    ):
        raise Erro("Cobertura da Selic inválida")
    if {r[3] for r in ler("cvm.csv")} != {"1408372", "150587", "150615"}:
        raise Erro("Documentos CVM inconsistentes")
    dias = sorted(livros)
    longos = [max(livros[d]) for d in dias]
    taxas = [livros[d][v][0] for d, v in zip(dias, longos)]
    # Intervalo financeiro [pregão anterior, pregão atual), inclusive dias sem PU.
    juros = [[]]
    calendario = sorted(sr)
    j = 0
    for d in dias[1:]:
        bloco = []
        while j < len(calendario) and calendario[j] < d:
            if calendario[j] >= dias[0]:
                bloco.append(sr[calendario[j]])
            j += 1
        juros.append(bloco)
    return Mercado(dias, [livros[d] for d in dias], longos, taxas, juros, sha(manifesto))
