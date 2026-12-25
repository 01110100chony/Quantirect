"""Painel integrado. A edição portátil só lê estudos pré-calculados no próprio HTML."""
from pathlib import Path

from .asoflab.identidade import VERSAO
from .conversa import exemplos
from .util import bytes_json


def html(demo=None, token=""):
    assets = Path(__file__).parent / "assets"

    def ler(arq):
        return (assets / arq).read_text(encoding="utf8")

    cfg = dict(offline=demo is not None, exemplos=exemplos())
    if demo is None:
        cfg["token"] = token
    else:
        # O navegador pode arredondar inteiros e converter 1.0 em 1. Na exportação,
        # devolvemos o texto canônico de cada estudo, sem serializar números em JS.
        registros=dict(demo)
        if "estudos" in registros:
            registros["canonicos"]={k:bytes_json(v).decode("utf8") for k,v in registros.pop("estudos").items()}
        cfg["registros"] = registros
    # Última substituição. Um texto fornecido pelo usuário permanece dentro do JSON,
    # mesmo que contenha um fechamento de tag script ou marcadores do modelo HTML.
    carga = bytes_json(cfg).decode("utf8").replace("<", r"\u003c")
    return (
        ler("index.html")
        .replace("<!--VERSAO-->", VERSAO)
        .replace("/*ESTILO*/", ler("app.css"))
        .replace("/*APLICATIVO*/", ler("app.js"))
        .replace("/*REDE*/", "'none'" if demo is not None else "'self'")
        .replace("/*ENTRADA*/", carga)
    )
