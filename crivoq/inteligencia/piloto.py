"""Recorte local do piloto. Somente o processo do painel escolhe a pasta."""
from pathlib import Path
from threading import Lock

from .. import contratos, fontes
from ..util import arquivo, exigir


class Piloto:
    def __init__(self, pasta):
        self.pasta = Path(pasta).absolute() if pasta else None
        self._base = None
        self._lock = Lock()

    def base(self, esperado=None):
        exigir(self.pasta, "Para usar a base histórica, inicie o painel com --piloto PASTA.")
        with self._lock:
            try:
                if self._base is None:
                    base = fontes.piloto(self.pasta / "COTAHIST_M052024.ZIP", self.pasta)
                    base.conferir()
                    self._base = base
                else:
                    base = self._base
                    # Não confiar na data do arquivo. Inclusive na confirmação, rever os originais.
                    for item in base.origem["brutos"]:
                        if item["nome"].lower().endswith(".zip"):
                            exigir(arquivo(self.pasta / item["nome"]) == item["sha256"],
                                   "Arquivos alterados. Confira os originais de maio de 2024.")
            except OSError:
                raise ValueError("Não foi possível ler os três arquivos locais do piloto B3 e CVM.") from None
            dados = contratos.dados(base)
            exigir(esperado is None or dados["id"] == esperado,
                   "A base diverge da seleção. Confira novamente o piloto B3 e CVM.")
            return base

    def info(self):
        dados = contratos.dados(self.base())
        origem = dados["origem"]
        c = origem["cobertura"]
        return dict(id=dados["id"], universo=dados["universo"], cobertura=dados["cobertura"],
                    sessoes=dados["sessoes"], barras=c["barras"], documentos=c["documentos"],
                    avisos=c["extracao_cvm"]["warnings"], corte=origem["disponibilidade"],
                    nota=origem["nota"], fonte=origem["fonte"])


def cobertura(dados, codigos=()):
    universo = dados["universo"]
    respostas = [f"{s} {'faz parte' if s in universo else 'não faz parte'} do recorte." for s in codigos]
    if dados["origem"]["perfil"] == "mercado":
        return " ".join(respostas + [f'Recorte de {dados["sessoes"]} sessões com {", ".join(universo)}.',
                                     dados["origem"]["nota"]])
    return " ".join(respostas + [
        f'{dados["origem"]["fonte"]} inclui {", ".join(universo)} em {dados["sessoes"]} pregões.',
        "A regra seleciona ações entre esses quatro papéis. Os preços são brutos, sem proventos."
    ])

