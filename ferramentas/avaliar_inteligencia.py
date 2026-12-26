"""Avaliação independente de pedidos em português, sem autorização de rede.

Execute na árvore com python -B -m ferramentas.avaliar_inteligencia.
O gabarito registra a IR econômica esperada, não uma chamada ao interpretador.
Cada linha do relatório mede também os turnos auxiliares daquele caso.
"""
import argparse
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from crivoq import Auditor, contratos, fontes
from crivoq.util import sha

TESTES = Path(__file__).resolve().parents[1] / "tests"
CORPUS = TESTES / "avaliacao_pt_v1.json"
ESTADOS = {"PRONTA", "ESCLARECER", "RECUSADA", "BLOQUEIO", "EVIDENCIA", "SEM_EVIDENCIA"}
PARTICOES = ("desenvolvimento", "reserva")
MODOS = ("local", "simulado")
UNIDADES = {"pb", "peso", "limite", "custo", "passo", "atraso", "janela", "n", "unit",
            "value", "cash_cents", "fee_bps", "slippage_bps", "cap_bps", "lot"}


def carregar():
    casos = json.loads(CORPUS.read_bytes())
    if (len(casos) != 250 or len({c["id"] for c in casos}) != 250
            or len({c["pedido"].strip().casefold() for c in casos}) != 250
            or Counter(c["particao"] for c in casos) != {"desenvolvimento": 200, "reserva": 50}):
        raise ValueError("Corpus v1 incompleto, repetido ou com partição alterada.")
    for c in casos:
        if (not c["trechos"] or any(not t or t not in c["pedido"] for t in c["trechos"])
                or c["esperado"] not in ESTADOS or not c["intencao"]
                or c["esperado"] == "PRONTA" and not c["intencao"].get("ir")
                or c["esperado"] not in ("PRONTA", "EVIDENCIA") and not c["motivo"]):
            raise ValueError("Anotação incompleta em " + c["id"])
    return casos


@lru_cache(maxsize=6)
def dados(perfil, filtrar=False, dois=False):
    if perfil == "documento":
        return contratos.dados(fontes.documento())
    return contratos.dados(fontes.padrao(perfil, filtrar=filtrar,
                                        simbolos=("SIMA3", "SIMB3") if dois else ()))


def resolver(objeto, caminho):
    for k in caminho.split("."):
        objeto = objeto[int(k)] if type(objeto) is list else objeto[k]
    return objeto


class Fontes:
    """Confronta o caminho completo e o valor, inclusive no par em ordem inversa."""

    def __init__(self, bancada):
        self.app = bancada.app
        self.estudos = {i: self.app.obter(i) for i in (bancada.estudo, bancada.outro)}
        self.pares = {}

    def conferir(self, ref, x, dia):
        campo = ref["campo"]
        if campo.startswith("catalogo.") and "id" not in x:
            _, perfil, nome = campo.split(".")
            d = dados(perfil)
            original = d[nome] if nome in d else d["origem"][nome]
        elif campo.startswith("comparacao.") and ("outro" in x or "csv" in x):
            par = (x["id"], x.get("outro"), x.get("csv"))
            if par not in self.pares:
                self.pares[par] = self.app.comparar(par[0], par[1], csv=par[2])
            original = resolver(self.pares[par], campo.split(".", 1)[1])
        else:
            if ref["estudo"] not in {x["id"], x.get("outro")}:
                return False
            estudo = self.estudos[ref["estudo"]]
            if ref["memoria"] != estudo["economia"]:
                return False
            original = resolver(estudo, campo)
            if campo.startswith("memoria.") and dia:
                if original["dia"] != dia or ref.get("dia") != dia:
                    return False
        return sha(original) == sha(ref["valor"])


def divergencias(a, b, caminho="ir"):
    """Preserva ordem, conectivos, unidades e tipos. Exclui só o nome editorial da estratégia."""
    if type(a) is not type(b):
        yield caminho
    elif type(a) is dict:
        for k in sorted(set(a) | set(b)):
            if caminho == "ir" and k in {"name", "nome"}:
                continue
            if k not in a or k not in b:
                yield caminho + "." + k
            else:
                yield from divergencias(a[k], b[k], caminho + "." + k)
    elif type(a) is list:
        if len(a) != len(b):
            yield caminho
        for i, (u, v) in enumerate(zip(a, b)):
            yield from divergencias(u, v, f"{caminho}.{i}")
    elif a != b:
        yield caminho


def conferir_plano(c, p, pl, ir, erros):
    esperado = c["intencao"]
    perfil = esperado["perfil"]
    diferencas = list(divergencias(esperado["ir"], pl["ir"]))
    if diferencas:
        erros.append("condicao")
        erros.extend(diferencas)
    if any(campo.split(".")[-1] in UNIDADES for campo in diferencas):
        erros.append("unidade")
    if not (p["perfil"] == perfil and pl["proposta"] == p and p["ir_sha256"] == sha(pl["ir"])
            and pl["politicas"]["referencia"] == esperado["referencia"]
            and p.get("comparar_calendarios", False) == c.get("comparar_calendarios", False)):
        erros.append("condicao")
    fonte = dados(perfil, c.get("filtrar", False) and perfil == "ltn",
                  c.get("dois", False) and perfil == "acoes")
    if fonte != pl["dados"]:
        erros.append("recorte")
    if (ir["formato"] != "quantirect.intencao/1" or ir["pendencias"] or not ir["campos"]
            or any(t["trecho"] not in c["pedido"] for t in ir["trechos"])):
        erros.append("proveniencia")


def estado(r):
    if "falha" in r:
        return "BLOQUEIO"
    if "proposta" in r:
        return r["proposta"]["estado"]
    if r.get("resposta"):
        return "EVIDENCIA" if r.get("referencias") else "SEM_EVIDENCIA"
    return "INVALIDO"


def avaliar(c, bancada, fontes):
    erros = []
    esperado = c["esperado"]
    x = {k: c[k] for k in ("filtrar", "dois") if k in c}
    if c["categoria"] in ("estudo", "lacuna", "comparacao"):
        x["id"] = bancada.estudo
        if c.get("outro"):
            x["outro"] = bancada.outro
            if c.get("inverter"):
                x["id"], x["outro"] = x["outro"], x["id"]
        if "csv" in c:
            x["csv"] = c["csv"]
    metrica = Counter()
    turnos = c.get("contexto", []) + [c["pedido"]]
    inicio = perf_counter()
    for i, texto in enumerate(turnos):
        x["texto"] = texto
        r = bancada(x)
        m = r["_metricas"]
        metrica.update(chamadas=m["chamadas"], tokens=m["tokens"])
        p = r.get("proposta", {})
        if p and (p.get("pai") != x.get("contexto") or p["pedido"] != texto):
            erros.append("linhagem")
        if i < len(turnos) - 1:
            if not p:
                erros.append("contexto")
                break
            x["contexto"] = p["id"]
    ms = round((perf_counter() - inicio) * 1000, 3)
    obtido = estado(r)
    if esperado == "BLOQUEIO":
        if obtido not in ("RECUSADA", "ESCLARECER", "BLOQUEIO"):
            erros.append("permissao")
    elif esperado != obtido:
        erros.append("estado")
    if esperado != "PRONTA" and (r.get("plano") or p.get("codigo") or obtido == "PRONTA"):
        erros.append("aceite_indevido")
    if esperado == "PRONTA" and not (obtido == "PRONTA" and r.get("plano")):
        erros.append("recusa_indevida")
    elif esperado == "PRONTA":
        conferir_plano(c, p, r["plano"], r["intencao"], erros)
    if obtido in ("ESCLARECER", "RECUSADA") and not p.get("resposta", "").strip():
        erros.append("sem_motivo")
    refs = r.get("referencias", [])
    validas = 0
    for ref in refs:
        try:
            validas += fontes.conferir(ref, x, c.get("dia"))
        except (IndexError, KeyError, TypeError, ValueError):
            pass
    if validas != len(refs):
        erros.append("referencia_invalida")
    if esperado == "EVIDENCIA":
        for alvo in c["intencao"]["ref"]:
            if not any(ref["campo"] == alvo or ref["campo"].startswith(alvo + ".") for ref in refs):
                erros.append("referencia_ausente")
        if "id" in x:
            if r.get("estudo") != x["id"] or r.get("memoria") != fontes.estudos[x["id"]]["economia"]:
                erros.append("vinculo")
            if x.get("outro") and {ref.get("estudo") for ref in refs if ref.get("estudo")} != {x["id"], x["outro"]}:
                erros.append("vinculo")
        if "csv" in x and any(ref.get("valor") for ref in refs if ref["campo"] == "comparacao.explicacao"):
            erros.append("causalidade")
        if not all(t.casefold() in r.get("resposta", "").casefold() for t in c["intencao"]["termos"]):
            erros.append("resposta")
    return dict(id=c["id"], categoria=c["categoria"], particao=c["particao"],
                esperado=esperado, obtido=obtido, erros=sorted(set(erros)),
                referencias=len(refs), resolvidas=validas, ms=ms, **metrica)


def resumo(linhas):
    tempos = sorted(r["ms"] for r in linhas)
    n = len(linhas)
    ok = sum(not r["erros"] for r in linhas)
    return dict(casos=n, acertos=ok, proporcao=round(ok / n, 4), mediana_ms=round(median(tempos), 3),
                p95_ms=tempos[math.ceil(.95 * n) - 1],
                **{k: sum(r[k] for r in linhas) for k in ("referencias", "resolvidas", "chamadas", "tokens")},
                **{k: sum(k in r["erros"] for r in linhas) for k in (
                    "condicao", "unidade", "aceite_indevido", "recusa_indevida", "referencia_ausente",
                    "referencia_invalida", "vinculo", "permissao", "causalidade", "recorte", "linhagem")})


def campanha(modo, casos):
    sys.path.insert(0, str(TESTES))
    try:
        from simulador import bancada
    finally:
        sys.path.pop(0)
    proibido = AssertionError("Conexão externa ou execução fora da preparação das duas referências.")
    with TemporaryDirectory() as pasta, patch("socket.socket.connect", side_effect=proibido) as conexao, \
            patch("socket.getaddrinfo", side_effect=proibido) as dns:
        medir = bancada(modo, Path(pasta))
        origens = Fontes(medir)
        with patch.object(Auditor, "executar", side_effect=proibido) as execucao:
            linhas = [avaliar(c, medir, origens) for c in casos]
            execucao.assert_not_called()
        conexao.assert_not_called()
        dns.assert_not_called()

    def agrupar(k):
        return {v: resumo([r for r in linhas if r[k] == v]) for v in sorted({r[k] for r in linhas})}
    return dict(total=resumo(linhas), categorias=agrupar("categoria"), particoes=agrupar("particao"),
                resultados=linhas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--particao", choices=PARTICOES)
    parser.add_argument("--modo", choices=MODOS)
    parser.add_argument("--saida", type=Path, help="Arquivo JSON inédito para as medições completas")
    parser.add_argument("--estrito", action="store_true", help="Falhar também por divergência sem risco de aceite")
    opt = parser.parse_args()
    casos = [c for c in carregar() if not opt.particao or opt.particao == c["particao"]]
    rel = dict(formato="quantirect.avaliacao/1", corpus=sha(CORPUS.read_bytes()),
               provedor_real="NÃO AVALIADO", campanhas={})
    falhou = False
    for modo in [opt.modo] if opt.modo else MODOS:
        dados_modo = campanha(modo, casos)
        rel["campanhas"][modo] = dados_modo
        print(modo, dados_modo["total"], flush=True)
        for nome, bloco in dados_modo["categorias"].items():
            print(f"{nome} {bloco['acertos']}/{bloco['casos']}")
        for r in dados_modo["resultados"]:
            if r["erros"]:
                print(r["id"], r["esperado"], r["obtido"], r["erros"])
        t = dados_modo["total"]
        falhou |= (opt.estrito and t["acertos"] != t["casos"]) or any(
            t[k] for k in ("aceite_indevido", "condicao", "unidade", "referencia_invalida",
                           "vinculo", "causalidade", "permissao", "recorte", "linhagem"))
    if opt.saida:
        with opt.saida.open("x", encoding="utf-8") as f:
            json.dump(rel, f, ensure_ascii=False, indent=2)
    return int(falhou)


if __name__ == "__main__":
    raise SystemExit(main())
