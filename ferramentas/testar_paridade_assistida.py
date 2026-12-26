"""Compara Ciclo antes e depois da assistência e reabre tudo sem extras.

Use o Python com a roda [azure] e passe em --basico o executável do
ambiente com a mesma roda sem dependências. A rede é proibida nos dois.
"""
import argparse
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

# Estudos da linha de base 137599a, mesma regra e Lean desativado.
ESTUDOS = (
    "b8a1667238d82650dc91e4c1f5d48b0f242b93a5a9a91b3ed7622b88b00803ba",
    "e43f8c24e4fdeb3013b0f160032e56c86f8351301da4780ff8666ae2e877bd8b",
)


def confirmar_ambiente(basico):
    import crivoq
    import quantirect
    for modulo in (crivoq, quantirect):
        assert Path(modulo.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert quantirect.__version__ == "0.6.1"
    if basico:
        for nome in ("httpx", "azure"):
            assert find_spec(nome) is None and nome not in sys.modules
    else:
        import azure.identity
        import httpx
        print("Extras instalados", httpx.__version__, azure.identity.__version__, flush=True)


def gerar(pasta):
    from crivoq import Auditor, exemplos
    from crivoq.inteligencia.sessao import Assistencia
    from crivoq.util import sha
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
    try:
        from simulador import Simulador
    finally:
        sys.path.pop(0)
    nativo = Auditor(pasta / "nativo", lean=False)
    assistido = Auditor(pasta / "assistido", lean=False)
    sessao = Assistencia(assistido, Simulador()).abrir()
    texto = exemplos()[0]["texto"]
    for recorte, esperado in zip((False, True), ESTUDOS, strict=True):
        plano = nativo.preparar(texto, filtrar=recorte)
        identificador = plano["id"]
        controle = nativo.executar(identificador, confirmado=identificador, lean=False)
        assert controle["id"] == esperado
        r = sessao.iniciar(dict(texto=texto, filtrar=recorte))
        while "consentimento" in r:
            assert sessao.plano is None and "plano" not in r
            r = sessao.autorizar(r["consentimento"])
        assert r["recibo"]["simulado"] and r["recibo"]["estado"] == "CONCLUIDA"
        assert r["plano"] == plano
        sessao.consumir(identificador)
        try:
            sessao.consumir(identificador)
        except ValueError:
            pass
        else:
            raise AssertionError("Reutilização de confirmação")
        estudo = assistido.executar(identificador, confirmado=identificador, lean=False)
        assert controle == estudo
        assert sha(estudo["memoria"]) == controle["economia"]
        arquivo = assistido.exportar(esperado)
        assert arquivo == nativo.exportar(esperado)
        (pasta / (esperado + ".zip")).write_bytes(arquivo)
        print("Plano, estudo, memória e ZIP idênticos", esperado, controle["economia"], flush=True)


def reabrir(pasta):
    from crivoq import Auditor, reabrir as abrir_zip
    for esperado in ESTUDOS:
        arq = (pasta / (esperado + ".zip")).read_bytes()
        estudo = abrir_zip(arq)
        assert estudo["id"] == esperado
        app = Auditor(pasta / ("reproducao-" + esperado[:8]), lean=False)
        recibo = app.reproduzir(estudo, lean=False)
        assert recibo["estado"] == "COINCIDE" and recibo["mesmo_id"] and recibo["recibos_identicos"]
        print("Reproduzido sem provedor", esperado, flush=True)


def verificar(funcao, pasta, basico):
    erro = AssertionError("Tentativa de conexão externa")
    with patch("socket.getaddrinfo", side_effect=erro) as dns, \
            patch("socket.socket.connect", side_effect=erro) as conexao:
        confirmar_ambiente(basico)
        funcao(pasta)
        if basico:
            confirmar_ambiente(True)
        dns.assert_not_called()
        conexao.assert_not_called()


def principal():
    parser = argparse.ArgumentParser(description=__doc__)
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--basico", type=Path, help="Python do ambiente sem extras")
    modo.add_argument("--reabrir", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.reabrir:
        verificar(reabrir, args.reabrir, True)
        return
    with TemporaryDirectory() as tmp:
        pasta = Path(tmp)
        verificar(gerar, pasta, False)
        subprocess.run([args.basico.absolute(), "-IB", "-X", "utf8", Path(__file__).resolve(),
                        "--reabrir", pasta], cwd=pasta, check=True)


if __name__ == "__main__":
    principal()
