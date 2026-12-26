"""Montagem local do painel e da edição portátil, com os mesmos recursos."""
from base64 import b64encode
from decimal import Decimal
from pathlib import Path

from .asoflab.identidade import VERSAO
from .conversa import exemplos
from .util import bytes_json


def leitura_comparacao(relatorio):
    """Diferenças entre valores já publicados. Não modifica o relatório nem o diário."""
    vinculo = relatorio.get("vinculo") or {}
    if (relatorio.get("modo") != "CENARIOS" or not relatorio.get("explicacao")
            or vinculo.get("metodo") != "CENARIOS_DE_AGENDA_E_SINAL/1"):
        return {}
    grades = vinculo["grades"]
    base = grades["completo"]
    return {nome: dict(
        impacto_cent=g["fim_cent"] - base["fim_cent"],
        variacao_pp=float(Decimal(str(g["excesso_pp"])) - Decimal(str(base["excesso_pp"])))
    ) for nome, g in grades.items()}


def html(demo=None, token=""):
    assets = Path(__file__).parent / "assets"

    def ler(arq):
        return (assets / arq).read_text(encoding="utf8")

    def embutir(arq):
        return b64encode((assets / arq).read_bytes()).decode("ascii")

    cfg = dict(offline=demo is not None, exemplos=exemplos())
    if demo is None:
        cfg["token"] = token
    else:
        registros = dict(demo)
        if "estudos" in registros:
            estudos = registros.pop("estudos")
            # O JavaScript pode arredondar inteiros ou perder a representação de 1.0.
            registros["canonicos"] = {k: bytes_json(v).decode("utf8") for k, v in estudos.items()}
            registros["tetos"] = {
                k: estudos[k+"35"]["resumo"]["final_cent"] - estudos[k+"40"]["resumo"]["final_cent"]
                for k in ("dois", "oito") if k+"35" in estudos and k+"40" in estudos
            }
        registros["leitura"] = leitura_comparacao(registros.get("comparacao") or {})
        cfg["registros"] = registros
    modulos = ("ui", "serra", "grafico", "analise", "asof", "inteligencia", "caderno", "radar", "mercado", "integracoes", "app")
    codigo = "\n".join(ler(nome + ".js") for nome in modulos)
    estilo = ler("app.css")
    for arq in ("DMSans_400Regular.woff2", "DMSans_700Bold.woff2", "Fraunces_400Regular.woff2", "Serra.webp",
                "numerais-400.woff2", "numerais-700.woff2"):
        estilo = estilo.replace("@" + arq + "@", embutir(arq))
    # Última substituição, inclusive se o pedido contiver marcadores ou fechamento de script.
    carga = bytes_json(cfg).decode("utf8").replace("<", r"\u003c")
    return (ler("index.html")
            .replace("<!--VERSAO-->", VERSAO)
            .replace("<!--LICENCAS-->", ler("dm-sans-OFL.txt") + "\n" + ler("fraunces-OFL.txt"))
            .replace("/*ESTILO*/", estilo)
            .replace("/*APLICATIVO*/", codigo)
            .replace("/*REDE*/", "'none'" if demo is not None else "'self'")
            .replace("/*ENTRADA*/", carga))
