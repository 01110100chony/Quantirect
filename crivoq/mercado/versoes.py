"""Eventos e referências versionados. Datas de efeito e de conhecimento são distintas."""
from collections import defaultdict
import csv
from datetime import datetime
from decimal import Decimal
import re

from quantb3.data import _date, _symbol, _money, _number, BRT
from ..util import abrir, arquivo, exigir


def instante(texto):
    exigir(isinstance(texto, str) and re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)", texto),
        "Informe conhecido_em como data e hora ISO com fuso.")
    return datetime.fromisoformat(texto).astimezone(BRT).isoformat(timespec="microseconds")


def _ordenar(itens, chave):
    grupos = defaultdict(list)
    for r in itens:
        r["conhecido_em"] = instante(r["conhecido_em"])
        exigir(type(r["versao"]) is int and r["versao"] >= 1, "Versão inválida.")
        grupos[r[chave]].append(r)
    for grupo in grupos.values():
        grupo.sort(key=lambda x: x["versao"])
        for a, b in zip(grupo, grupo[1:]):
            exigir(a["versao"] < b["versao"] and a["conhecido_em"] < b["conhecido_em"],
                   "Versão duplicada ou conhecimento fora de ordem.")
    return grupos


def eventos(path):
    if not path:
        return {}
    itens = abrir(path)
    exigir(type(itens) is list, "O arquivo de eventos deve ser uma lista.")
    comuns = {"id","codigo","data","tipo","versao","conhecido_em"}
    campos = {"DIVIDENDO":{"valor","pagamento"}, "JCP":{"valor","pagamento"},
              "DESDOBRAMENTO":{"num","den"}, "GRUPAMENTO":{"num","den"},
              "SAIDA":{"valor"}, "TROCA":{"destino"}, "CANCELADO":set()}
    for r in itens:
        exigir(type(r) is dict and comuns <= set(r) and type(r["tipo"]) is str and r["tipo"] in campos
               and set(r) == comuns | campos[r["tipo"]]
               and type(r["id"]) is str and re.fullmatch(r"[A-Za-z0-9._-]{1,80}", r["id"]),
               "Evento inválido. Confira os campos de eventos.json.")
        _date(r["data"])
        _symbol(r["codigo"])
        if "pagamento" in r:
            exigir(_number(r["valor"]) > 0 and _date(r["pagamento"]) >= r["data"], "Provento inconsistente.")
        if r["tipo"] == "SAIDA":
            _money(r["valor"])
        if "destino" in r:
            exigir(_symbol(r["destino"]) != r["codigo"], "Troca sem mudança de código.")
        if "num" in r:
            exigir(all(type(r[k]) is int and 0 < r[k] < 10**6 for k in ("num","den"))
                   and r["num"] != r["den"] and (r["num"] > r["den"]) == (r["tipo"] == "DESDOBRAMENTO"),
                   "Fator societário inválido.")
    grupos = _ordenar(itens, "id")
    for grupo in grupos.values():
        exigir(len({r["codigo"] for r in grupo}) == 1 and grupo[0]["tipo"] != "CANCELADO"
               and len({r["tipo"] for r in grupo if r["tipo"] != "CANCELADO"}) == 1,
               "Revisões devem identificar o mesmo evento e código.")
    return grupos


def conhecidos(grupos, corte, codigos):
    for grupo in grupos.values():
        if grupo[0]["codigo"] in codigos:
            visiveis = [r for r in grupo if r["conhecido_em"] <= corte]
            if visiveis:
                yield visiveis


def aplicar(grupos, corte, codigos, dias):
    """Converter apenas a revisão causal. Não reapresentar o passado com informação nova."""
    saida = []
    for grupo in conhecidos(grupos, corte, codigos):
        if not any(dias[0] <= r["data"] <= dias[-1] for r in grupo):
            continue
        v = grupo[-1]
        exigir(v["conhecido_em"][:10] < min(r["data"] for r in grupo),
               "Revisão posterior ao limite pré-evento. Confira " + v["id"] + " antes de simular.")
        if v["tipo"] == "CANCELADO" or not dias[0] <= v["data"] <= dias[-1]:
            continue
        exigir(v["data"] in dias, "Evento fora do calendário da carteira.")
        linha = dict(date=v["data"], symbol=v["codigo"])
        if "pagamento" in v:
            linha.update(dividend=v["valor"], pay_date=v["pagamento"])
        elif v["tipo"] == "SAIDA":
            linha.update(delist_price=v["valor"])
        elif v["tipo"] == "TROCA":
            exigir(v["destino"] in codigos, "Inclua também o código de destino da troca.")
            linha.update(new_symbol=v["destino"])
        else:
            linha.update(split_num=v["num"], split_den=v["den"])
        saida.append(linha)
    return sorted(saida, key=lambda x: (x["date"], x["symbol"]))


def indice(serie, comprovante):
    if not serie and not comprovante:
        return None
    exigir(serie and comprovante, "A referência requer referencia.csv e licenca.json juntos.")
    meta = abrir(comprovante)
    exigir(type(meta) is dict and set(meta) == {"nome","provedor","autorizacao","sha256","uso"}
           and all(type(v) is str and 0 < len(v.strip()) <= 160 for v in meta.values())
           and meta["uso"] == "consulta_local" and meta["sha256"] == arquivo(serie),
           "Autorização da referência ausente ou divergente.")
    with serie.open(encoding="utf-8-sig", newline="") as f:
        leitor = csv.DictReader(f, strict=True)
        exigir(leitor.fieldnames == ["data","nivel","conhecido_em","versao"], "Colunas da referência inválidas.")
        linhas = list(leitor)
    exigir(linhas, "Referência vazia.")
    for r in linhas:
        exigir(None not in r and None not in r.values() and _number(r["nivel"]) > 0
               and _date(r["data"]) <= instante(r["conhecido_em"])[:10], "Ponto de referência inválido.")
        r["versao"] = int(r["versao"])
    return meta, _ordenar(linhas, "data")


def comparar(indice_local, dias, corte, completa):
    if not indice_local:
        return None
    meta, series = indice_local
    pontos = [next((r for r in reversed(series.get(dia, [])) if r["conhecido_em"] <= corte), None)
              for dia in dias]
    faltas = [d for d, p in zip(dias, pontos) if not p]
    variacao = None
    if completa and not faltas and len(dias) > 1:
        variacao = float(Decimal(pontos[-1]["nivel"]) / Decimal(pontos[0]["nivel"]) - 1)
    return dict(nome=meta["nome"], provedor=meta["provedor"], homologada=False,
                sha256=meta["sha256"], variacao=variacao, faltas=faltas, pontos=pontos)
