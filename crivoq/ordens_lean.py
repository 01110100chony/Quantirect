"""Verificador de preenchimentos e exposições. A ordem do extrato é preservada."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .verificador_lean import _model, _run, _sha, _check


from crivoq.atestado import etapa
from .perfil import medir


@medir("lean.ordens")
@etapa('ordens')
def _executar(dados, registros, negocios, caixa):
    comando, pasta, ambiente, provas = _model("Ordens")
    with TemporaryDirectory() as tmp:
        teste = Path(tmp) / "ordens.csv"
        teste.write_bytes(dados)
        log = _run([*comando, str(teste)], pasta, ambiente, modelo='Ordens')
    _check(log.strip() == f"ORDENS_OK {registros} {negocios} {caixa}", "ordens incompletas")
    return dict(estado="PASSOU", **provas, registros=registros, negocios=negocios, caixa_cent=caixa,
                trilha_sha256=_sha(dados), saida_sha256=_sha(log.encode("utf8")))


class Trilha:
    """Ordem das linhas é econômica. Os códigos inteiros são locais à trilha."""

    def __init__(self, caixa):
        self.linhas = [str(caixa)]
        self.ativos = {}
        self.dia = 0
        self.seq = 0
        self.negocios = 0

    def ativo(self, nome):
        return self.ativos.setdefault(nome, len(self.ativos) + 1)

    def registrar(self, dia, op, *valores):
        d = int(dia.replace("-", "")) if dia else 0
        if d < self.dia or any(type(v) is not int or v < 0 for v in valores):
            raise ValueError(f"{dia} • linha de ordem inválida ou fora de sequência")
        self.seq = self.seq + 1 if d == self.dia else 1
        self.dia = d
        self.linhas.append(",".join(map(str, (d, self.seq, op, *valores))))
        self.negocios += int(op in (3, 4))

    def concluir(self, caixa, lean):
        dados = ("\n".join(self.linhas) + "\n").encode()
        if not lean:
            return {"estado": "NAO_EXECUTADO", "trilha_sha256": _sha(dados)}
        return _executar(dados, len(self.linhas) - 1, self.negocios, caixa)
