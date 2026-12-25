"""Demonstração com identidades efêmeras. Não guarda chaves privadas ou encaminha ordens."""

from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from crivo.dados import RAIZ
from crivo.governanca import Comite, publica
from crivo.linguagem import Erro


def demonstrar():
    papeis = {"pessoa1": "pesquisa", "pessoa2": "risco", "pessoa3": "comite"}
    chaves = {n: Ed25519PrivateKey.generate() for n in papeis}
    equipe = {n: dict(papel=p, publica=publica(chaves[n])) for n, p in papeis.items()}
    with TemporaryDirectory() as d:
        c = Comite(Path(d) / "equipe.sqlite3", equipe, "laboratorio")
        pasta = RAIZ / "evidence/secundario/premio"
        ancora = c.conferir()["ancora"]
        saida = []
        for acao, n, motivo in [
            ("submeter", "pessoa1", "Revisar a hipótese da taxa de 12%"),
            ("reproduzir", "pessoa2", "Conferir saldos em duas implementações"),
            ("acompanhar", "pessoa3", "Testar o bloqueio de hipótese frágil"),
            ("arquivar", "pessoa3", "Calendários instáveis, conservar evidências"),
        ]:
            try:
                reg = c.registrar(pasta, acao, n, chaves[n], motivo, ancora=ancora)
            except Erro as e:
                if acao != "acompanhar" or "retida" not in str(e):
                    raise
                saida.append([acao, str(e)])
                continue
            ancora = reg["ancora"]
            saida.append([acao, list(reg["estados"].values())[0]])
        assert c.conferir(ancora)["ancora"]["seq"] == 3
        return saida


if __name__ == "__main__":
    print(demonstrar())
