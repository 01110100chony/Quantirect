"""Na raiz do projeto execute python -m examples.auditar runs/meu_estudo"""

import argparse
from pathlib import Path

from crivo import Auditor


def meu_modelo(janela, piso_pb):
    return janela.taxa_pb >= piso_pb


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    args = parser.parse_args()
    a = Auditor(mercado="secundario")
    resultado = a.analisar(
        estrategia=meu_modelo,
        parametros={"piso_pb": 1200},
        politica=Path(__file__).with_name("premio.crivo"),
        benchmark="CDI",
    )
    print(resultado.ficha["formal"])
    print(resultado.ficha["parecer"], *resultado.ficha["alertas"], sep="\n")
    resultado.salvar(args.destino)
    print(resultado.exportar_relatorio(args.destino.with_suffix(".html")))
