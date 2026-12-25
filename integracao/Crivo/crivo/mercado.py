"""Dados NegT (BCB) e importação temporal com corte fixo por sessão."""

import csv
import gzip
import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from .dados import RAIZ, Mercado, canon, carregar, sha
from .linguagem import Erro

BASE = RAIZ / "data/secundario"
BRT = timezone(timedelta(hours=-3))


def _dados(base=BASE):
    meta = (base / "manifesto.json").read_bytes()
    info = json.loads(meta)
    b = gzip.decompress((base / "titulos.csv.gz").read_bytes())
    j = (base / "juros.csv").read_bytes()
    if sha(b) != info["titulos"] or sha(j) != info["juros"]:
        raise Erro("Base secundária divergente")
    juros = {d: (int(c), int(m)) for d, c, m in csv.reader(j.decode().splitlines()[1:])}
    if len(juros) != info["dias"] or len(b.splitlines()) != info["linhas"] + 1:
        raise Erro("Cobertura incompleta")
    return sha(meta), juros, csv.DictReader(b.decode().splitlines())


def painel(dia, tipo=None):
    """Preserva as cotações do arquivo, sem tratar taxa ausente como zero."""
    _, j, rows = _dados()
    if dia not in j:
        raise Erro("Data sem registro")
    return [r for r in rows if r["dia"] == dia and (tipo is None or r["tipo"] == tipo)]


def _montar(livros, juros, assinatura, origem, volume, divulgado=None, meta=None, inicio="2019-01-01"):
    if date.fromisoformat(inicio).isoformat()!=inicio:
        raise Erro("Início do estudo inválido")
    dias = sorted(juros)
    if set(dias) != set(livros):
        raise Erro("Calendário divergente entre PUs e CDI")
    anteriores = sum(d < inicio for d in dias)
    if len(dias) - anteriores < 2:
        raise Erro("Cobertura insuficiente. O intervalo da carteira exige ao menos duas sessões")
    if origem != "cliente" and anteriores < 200:
        raise Erro("Aquecimento incompleto do calendário de referência")
    if origem == "cliente" and inicio not in livros:
        raise Erro("Início da carteira ausente no calendário privado")
    # Para o cliente, a janela depende da regra e do atraso. O compilador e
    # o replay verificam as duas grandezas antes da primeira leitura.
    if any(type(x) is not int or not 0 <= x <= 1000000 for x in juros.values()):
        raise Erro("Taxa diária inválida")
    longos = [max(livros[d]) for d in dias]
    y = [livros[d][v][0] for d, v in zip(dias, longos)]
    return Mercado(
        dias,
        [livros[d] for d in dias],
        longos,
        y,
        [[]] + [[juros[d]] for d in dias[:-1]],
        assinatura,
        origem,
        "CDI",
        divulgado,
        volume,
        meta,
        inicio,
    )


def secundario(base=BASE):
    raiz, j, rows = _dados(base)
    livros, volume = {}, {}
    for r in rows:
        if r["tipo"] != "LTN":
            continue
        d, v = r["dia"], r["vencimento"]
        # Filtro declarado de idade da emissão. Nenhum critério de cobertura futura.
        if (date.fromisoformat(d) - date.fromisoformat(r["emissao"])).days < 180:
            continue
        y, pu, vol = map(int, (r["taxa_pb"], r["pu_cent"], r["quantidade"]))
        if not (v > d and y > 0 and pu > 0 and vol > 0) or (d, v) in volume:
            raise Erro("LTN inválida ou duplicada em " + d)
        livros.setdefault(d, {})[v] = [y, pu, pu]
        volume[d, v] = vol
    return _montar(
        livros,
        {d: t[0] for d, t in j.items()},
        raiz,
        "secundario",
        volume,
        meta={d: t[1] for d, t in j.items()},
    )


def mercado(nome):
    if nome == "secundario":
        return secundario()
    if nome == "tesouro":
        return carregar()
    raise Erro("Mercado desconhecido")


def _tempo(s):
    t = datetime.fromisoformat(s)
    if t.tzinfo is None:
        raise Erro("Fuso obrigatório")
    return t.astimezone(timezone.utc)


def versao(registros, corte):
    """Última versão recebida até o corte inclusivo de uma chave de negócio."""
    limite = _tempo(corte)
    vistos = set()
    selecao = None
    for r in registros:
        k = (_tempo(r["conhecido_em"]), int(r["versao"]))
        if k in vistos:
            raise Erro("Versão ambígua")
        vistos.add(k)
        if k[0] <= limite and (selecao is None or k > selecao[0]):
            selecao = (k, r)
    return None if selecao is None else selecao[1]


def importar(cotacoes, juros, *, inicio="2019-01-01"):
    """CSV ou DataFrames. A série CDI é a fonte externa do calendário."""

    def linhas(x):
        if hasattr(x, "to_dict"):
            return x.to_dict("records")
        with Path(x).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def int_exato(x):
        if isinstance(x, bool) or str(int(x)) != str(x):
            raise Erro("Exigido inteiro exato")
        return int(x)

    taxas = {}
    for r in linhas(juros):
        d = date.fromisoformat(r["dia"]).isoformat()
        if d in taxas:
            raise Erro("Dia repetido")
        taxas[d] = int_exato(r["cdi_1e8"])
    dias = sorted(taxas)
    prazos = {d: (dias[i + 1] if i + 1 < len(dias) else d) for i, d in enumerate(dias)}
    livros, vols, historico, conhecido = {}, {}, {}, {}
    todos = linhas(cotacoes)
    for r in todos:
        d, v = r["dia"], r["vencimento"]
        if (
            d not in prazos
            or date.fromisoformat(v) <= date.fromisoformat(d)
            or int_exato(r["versao"]) < 1
        ):
            raise Erro("Data ou versão inválida")
        if _tempo(r["conhecido_em"]).astimezone(BRT).date() < date.fromisoformat(d):
            raise Erro("Publicação anterior à observação")
        historico.setdefault((d, v), []).append(r)
    for (d, v), rs in historico.items():
        corte = datetime.combine(date.fromisoformat(prazos[d]), time.max, BRT).isoformat()
        r = versao(rs, corte)
        if r is None:
            raise Erro("Cotação indisponível no corte " + d)
        instante = _tempo(r["conhecido_em"]).astimezone(BRT).date().isoformat()
        conhecido[d] = max(conhecido.get(d, d), instante)
        y, a, b, n = (
            int_exato(r[k]) for k in ["taxa_pb", "compra_cent", "venda_cent", "quantidade"]
        )
        if not (0 < y and 0 < b <= a and n > 0):
            raise Erro("Preço ou volume inválido")
        livros.setdefault(d, {})[v] = [y, a, b]
        vols[d, v] = n
    assinatura = sha(canon([todos, taxas]).encode())
    return _montar(livros, taxas, assinatura, "cliente", vols, [conhecido.get(d, d) for d in dias], inicio=inicio)
