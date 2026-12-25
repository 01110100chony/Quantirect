"""Versão da distribuição e identidade do analisador."""
from pathlib import Path

from .. import CR, PACOTE
from ..contratos import motor
from ..util import sha

VERSAO = "0.4.0a3"


def identidade():
    pasta = Path(__file__).resolve().parent
    fontes = {p.name: sha(p.read_bytes()) for p in pasta.glob("*.py")}
    caminhos = {"calendarios.json": PACOTE / "dados" / "calendarios.json"}
    for regra in ("ciclo", "premio", "contraria"):
        nome = regra + ".crivo"
        caminhos[nome] = CR / "examples" / nome
    fontes.update({nome: sha(path.read_bytes()) for nome, path in caminhos.items()})
    return dict(algoritmo="crivo.asof/1", fontes_sha256=sha(fontes), motor=motor())
