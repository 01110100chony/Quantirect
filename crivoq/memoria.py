"""Memória portátil. Uma sequência por sessão e camada, preservando a ordem de execução."""

from .perfil import medir
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext
import io
from pathlib import Path
from math import isclose
from quantb3.lab import _digest
from .util import exigir, sha, abrir

TIPO = "crivo.memoria/2"
CAMADAS = ("entradas", "decisoes", "tentativas", "negocios", "eventos", "saldos", "metricas")


def _seq(itens):
    ns = defaultdict(int)
    for e in itens:
        ns[e["dia"]] += 1
        e["seq"] = ns[e["dia"]]
    return itens


@medir("memoria.construir")
def construir(base, r, codigo, ir, externo=None):
    m = base.dados
    a = base.mercado == "acoes"
    out = {k: [] for k in CAMADAS}
    if a:
        dias = m.calendar
        barras, versoes, eventos = defaultdict(list), defaultdict(list), defaultdict(list)
        for b in m.bars:
            barras[b["date"]].append(b)
        for f in m.fundamentals:
            versoes[f["ts"].isoformat()[:10]].append(f)
        for e in m.actions:
            eventos[e["date"]].append(e)
        pregoes = set(dias)
        for d in sorted(pregoes | set(versoes) | set(eventos)):
            out["entradas"].append(
                dict(
                    dia=d,
                    barras=_digest(barras[d]),
                    documentos=_digest(versoes[d]),
                    eventos=_digest(eventos[d]),
                    sessao=d in pregoes,
                )
            )
        for x in r["decisions"]:
            out["decisoes"].append(
                dict(
                    dia=x["date"],
                    corte=x["date"] + "T20:00:00-03:00",
                    alvos_pb=x["targets"],
                    planejado=x["planned_qty"],
                    bloqueios=x["blocked_symbols"],
                    leituras=x["audit"],
                )
            )
        for x in r["orders"]:
            out["tentativas"].append(dict(dia=x["date"] or x["signal_date"], **x))
        for x in r["trades"]:
            q = x["qty"] * (1 if x["side"] == "BUY" else -1)
            out["negocios"].append(
                dict(
                    dia=x["date"],
                    sinal=x["signal_date"],
                    instrumento=x["symbol"],
                    q=q,
                    pu_cent=x["price_cents"],
                    tarifa_cent=x["fee_cents"],
                    caixa_cent=x["cash_after_cents"],
                    fluxo_cent=-q * x["price_cents"] - x["fee_cents"],
                    deslizamento_cent=x["slippage_cents"],
                )
            )
        for x in r["events"]:
            out["eventos"].append(dict(dia=x["date"], **x))
        ref = r["review"].get("benchmark_equity", [])
        for i, x in enumerate(r["equity"]):
            out["saldos"].append(
                dict(
                    dia=x["date"],
                    caixa_cent=x["cash_cents"],
                    posicao_cent=x["securities_cents"],
                    receber_cent=x["receivables_cents"],
                    nav_cent=x["equity_cents"],
                    referencia_cent=ref[i] if i < len(ref) else None,
                    posicoes=x["positions"],
                    defasados=x["stale_symbols"],
                )
            )
        met = r["metrics"]
        capital = r["strategy"]["cash_cents"]
        nome = "Equiponderada"
    else:
        for i, d in enumerate(m.dias):
            out["entradas"].append(
                dict(
                    dia=d,
                    taxa_pb=m.taxas[i],
                    titulo=m.longos[i],
                    conhecida=m.conhecido(i),
                    livro_sha256=sha(m.livros[i]),
                    volume={v: m.volume.get((d, v)) for v in m.livros[i]} if m.volume else None,
                    juros_1e8=m.juros[i],
                )
            )
        for x in r["decisoes"]:
            out["decisoes"].append(
                dict(
                    dia=x["dia"],
                    fonte=x["fonte"],
                    disponivel=m.conhecido(x["i"] - r["programa"].atraso),
                    taxa_pb=x["taxa"],
                    instrumento=x["titulo"],
                    alvo_pb=x["alvo"],
                    liquidacao=x["final"],
                )
            )
        for x in r["ordens"]:
            out["negocios"].append(
                dict(
                    dia=x["dia"],
                    instrumento=x["vencimento"],
                    q=x["q"],
                    pu_cent=x["pu"],
                    fluxo_cent=x["fluxo"],
                    tarifa_cent=x["tarifa"],
                    caixa_cent=x["caixa"],
                    spread_cent=x["spread"],
                )
            )
        for x in r["dias"]:
            out["saldos"].append(
                dict(
                    dia=x["dia"],
                    caixa_cent=x["caixa"],
                    posicao_cent=x["posicao"],
                    receber_cent=0,
                    nav_cent=x["nav"],
                    referencia_cent=x["selic"],
                    posicoes={x["titulo"]: x["q"]} if x["titulo"] else {},
                )
            )
        met = r["resumo"]
        capital = 10_000_000
        nome = m.benchmark
    out["metricas"] = [dict(dia=out["saldos"][-1]["dia"], **met)]
    mem = dict(
        formato=TIPO,
        mercado=base.mercado,
        moeda="BRL",
        unidade_q=1 if a else 100,
        capital_cent=capital,
        referencia=nome,
        origem=base.identidade,
        classe=base.origem["classe"],
        regra=sha(ir),
        texto=sha(codigo.encode()),
        sinal_externo=sha(externo) if externo else None,
        **{k: _seq(rows) for k, rows in out.items()},
    )


    if not a:
        conferir_referencia(mem)
        _aliases(mem)
    _vincular(mem)
    return mem


def csv_saldos(mem):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(
        buf,
        fieldnames=["dia", "nav_cent", "caixa_cent", "posicao_cent", "receber_cent"],
        extrasaction="ignore",
        lineterminator="\n",
    )
    w.writeheader()
    w.writerows(mem["saldos"])
    return buf.getvalue()


def comparar_saldos(a, csv_texto):
    """CSV externo, mesma escala declarada. Limita a comparação às colunas informadas."""
    a = migrar(a)
    f = csv.DictReader(io.StringIO(csv_texto.lstrip("\ufeff"), newline=""), strict=True)
    cols = f.fieldnames or []
    exigir(
        len(set(cols)) == len(cols)
        and {"dia", "nav_cent"}
        <= set(cols)
        <= {"dia", "nav_cent", "caixa_cent", "posicao_cent", "receber_cent"},
        "CSV exige dia,nav_cent e valores inteiros em centavos",
    )
    rows = []
    for r in f:
        exigir(None not in r and None not in r.values(), "Colunas de saldo divergentes")
        rows.append(dict(seq=1, **{c: int(v) if c != "dia" else v for c, v in r.items()}))
    exigir(bool(rows), "Memória de saldos vazia")
    origem = [{k: r[k] for k in cols + ["seq"]} for r in a["saldos"]]
    resp = _comparar({"saldos": origem}, {"saldos": rows}, ["saldos"], "SOMENTE_SALDOS", {})
    resp.update(parcial=True, colunas=cols, causalidade="INDETERMINADA",
                nota="Somente saldos. A causa exige a memória de operações.")
    return resp


@medir("referencia.juros")
def conferir_referencia(mem):
    """Reconstrói toda a curva do CDI ou Selic, inclusive o primeiro saldo e juros entre datas."""
    if mem["mercado"] == "acoes":
        return dict(estado="NAO_APLICAVEL", referencia=mem["referencia"])
    ref = {"ltn": "CDI", "tesouro": "Selic"}.get(mem["mercado"])
    exigir(ref and mem["referencia"] == ref, "Mercado e referência de juros incompatíveis")
    exigir(type(mem["capital_cent"]) is int and mem["capital_cent"] > 0, "Capital inválido")
    saldos = mem["saldos"]
    exigir(saldos and len(mem["metricas"]) == 1, "Faltam saldos ou métricas")
    e = mem["entradas"]
    exigir(all(x["dia"] < y["dia"] for x,y in zip(e,e[1:])), "Entradas fora de ordem")
    tramo = [x for x in e if x["dia"] >= saldos[0]["dia"]]
    exigir([x["dia"] for x in tramo] == [x["dia"] for x in saldos], "Calendário da referência incompleto")
    n = 0
    with localcontext() as ctx:
        ctx.prec = 50
        v = Decimal(mem["capital_cent"])
        for i, (entrada,saldo) in enumerate(zip(tramo,saldos,strict=True)):
            if i:
                bloco = entrada["juros_1e8"]
                exigir(type(bloco) is list, "Bloco de taxas ausente")
                for taxa in bloco:
                    exigir(type(taxa) is int and 0 <= taxa <= 1000000, "Escala de taxa inválida")
                    v = (v * (1 + Decimal(taxa) / 100000000)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
                    n += 1
            valor = saldo.get("referencia_cent")
            exigir(type(valor) is int and v == valor,
                   f"{ref} saldos.referencia_cent em {saldo['dia']}, esperado {int(v)}, recebido {valor}")
    met = mem["metricas"][0]
    exigir(met["dia"] == saldos[-1]["dia"], "Métrica da referência fora da janela")
    nomes = set(met) & {"cdi_cent","retorno_cdi","selic_cent","retorno_selic"}
    sigla = "cdi" if "cdi_cent" in nomes else "selic"
    exigir((sigla == "selic" or ref == "CDI") and nomes == {sigla+"_cent", "retorno_"+sigla},
           "Campos ambíguos de CDI e Selic")
    tic = met[sigla+"_cent"]
    exigir(type(tic) is int and tic == int(v), "Saldo final da referência incoerente")
    retorno = met["retorno_"+sigla]
    exigir(type(retorno) in (float, int) and retorno == round(int(v)/mem["capital_cent"] - 1, 9),
           "Retorno da referência incoerente")
    return dict(estado="PASSOU", referencia=ref, fechamentos=len(saldos), taxas=n, final_cent=int(v))


def _aliases(mem):
    if mem["mercado"] == "ltn" and mem["referencia"] == "CDI":
        met = mem["metricas"][0]
        if "selic_cent" in met:
            met["cdi_cent"] = met.pop("selic_cent")
            met["retorno_cdi"] = met.pop("retorno_selic")
            if "migracao" in mem:
                mem["migracao"]["conversoes"].append(
                    "LTN com curva conferida. selic_cent e retorno_selic convertidos em cdi_cent e retorno_cdi")


def _vincular(mem):
    """Identidades locais à memória. Não derivar identificadores a partir de valores financeiros."""
    decisoes, tentativas = {}, {}
    for camada in CAMADAS[:-1]:
        repeticoes = defaultdict(int)
        for r in mem[camada]:
            exigir("registro_id" not in r, "ID de registro ambíguo")
            k = [r["dia"], r.get("instrumento") or r.get("symbol"), r.get("sinal") or r.get("signal_date"),
                 r.get("kind"), r.get("side"), r.get("ex_date")]
            if camada in ("entradas", "decisoes", "saldos"):
                k = [r["dia"]]
            key = tuple(k)
            repeticoes[key] += 1
            r["registro_id"] = sha([camada,k,repeticoes[key]])
            if camada == "decisoes":
                decisoes[r["dia"]] = r["registro_id"]
            elif camada == "tentativas":
                r["decisao_id"] = decisoes.get(r["signal_date"])
                tentativas[r["dia"], r["signal_date"], r["symbol"]] = r["registro_id"]
            elif camada == "negocios":
                r["decisao_id"] = decisoes.get(r.get("sinal",r["dia"]))
                if mem["mercado"] == "acoes":
                    r["tentativa_id"] = tentativas.get((r["dia"], r["sinal"], r["instrumento"]))
            elif camada == "eventos" and r.get("pay_date"):
                r["direito_id"] = sha(["direito", r["symbol"], r.get("ex_date",r["dia"]), r["pay_date"]])


def _extrair(x):
    if isinstance(x, (str,Path)):
        x = abrir(x)
    exigir(type(x) is dict, "Memória esperada")
    if "memoria" in x:
        if "relatorio" in x:
            r = x["relatorio"]
            exigir(r.get("id") == sha({k:v for k,v in r.items() if k != "id"})
                   and r["memoria_sha256"] == sha(x["memoria"]), "Relatório legado alterado")
        elif "id" in x or "formato" in x:
            exigir(x.get("id") == sha({k:v for k,v in x.items() if k != "id"}),
                   "ID de estudo incompatível com a memória")
        return x["memoria"]
    return x


def migrar(mem):
    """Leitura de JSON v2, v1 e A 0.3. A migração conserva o digest e exclui o aceite."""
    from . import legados
    m = _extrair(mem)
    formato = m.get("formato",m.get("contrato"))
    if formato == TIPO:
        return m
    exigir(formato in (legados.A, legados.B), "Contrato de memória desconhecido")
    out = legados.adaptar_a(m) if formato == legados.A else legados.adaptar_b(m)
    out["formato"] = TIPO
    if out["mercado"] != "acoes":
        try:
            conferir_referencia(out)
        except (KeyError, ValueError) as erro:
            # Manter a evidência bruta para confrontar inclusive uma mutação.
            # Uma migração sem recálculo válido não autoriza converter Selic para CDI.
            out["migracao"]["referencia_pendente"] = str(erro)
        else:
            _aliases(out)
    _vincular(out)
    return out


def _index(rows, nome, usar_id):
    """Inspecionar a ordem física antes de alinhar por chave. Nunca ordenar a entrada."""
    exigir(type(rows) is list, "Camada inválida")
    indice, alertas = {}, []
    ultimo = None
    vistos = set()
    for r in rows:
        exigir(type(r) is dict and type(r.get("dia")) is str and type(r.get("seq")) is int
               and r["seq"] > 0 and date.fromisoformat(r["dia"]).isoformat() == r["dia"],
               "Data ou sequência inválida em "+nome)
        pos = r["dia"],r["seq"]
        k = (r["dia"], r["registro_id"]) if usar_id else pos
        if k in indice or pos in vistos:
            alertas.append((r,"DUPLICADA"))
        elif ultimo is not None and pos < ultimo:
            alertas.append((r,"REORDENADA"))
        if k not in indice:
            indice[k] = r
        ultimo = pos
        vistos.add(pos)
    return indice, alertas


def _diferencas(a,b,path="",metrica=False):
    if type(a) is dict and type(b) is dict:
        for k in sorted(a.keys() | b.keys()):
            campo = (path + "." if path else "") + k
            if k not in a or k not in b:
                yield campo,a.get(k),b.get(k),"AUSENTE_ANTES" if k not in a else "AUSENTE_DEPOIS"
            else:
                yield from _diferencas(a[k],b[k],campo,metrica)
    elif type(a) is list and type(b) is list:
        if len(a) != len(b):
            yield path+".quantidade",len(a),len(b),"ALTERADA"
        for i,(x,y) in enumerate(zip(a,b)):
            yield from _diferencas(x,y,path+f"[{i}]",metrica)
    elif metrica and type(a) is float and type(b) is float and isclose(a,b,abs_tol=1e-12,rel_tol=1e-12):
        return
    elif type(a) != type(b) or a != b:
        yield path,a,b,"ALTERADA"


def _dif(a, b, path=""):
    """Primeiro desvio, mantendo o contrato de comparação da fita externa."""
    item = next(_diferencas(a,b,path),None)
    return item[:3] if item else None


def comparar(a,b):
    if isinstance(b,(str,Path)) and str(b).lower().endswith(".csv"):
        return comparar_saldos(a,Path(b).read_text(encoding="utf-8-sig"))
    a,b = migrar(a),migrar(b)
    for k in ("mercado","moeda","unidade_q","capital_cent","referencia"):
        exigir(k in a and k in b and type(a[k]) == type(b[k]) and a[k] == b[k],
               f"Perfis incompatíveis em {k}. Comparação financeira recusada.")
    exigir(a["mercado"] in ("acoes","ltn","tesouro") and a["moeda"] == "BRL"
           and type(a["unidade_q"]) is int and a["unidade_q"] == (1 if a["mercado"]=="acoes" else 100)
           and type(a["capital_cent"]) is int and a["capital_cent"] > 0,
           "Escala de posição ou de capital inválida")
    mudancas = {}
    for k in sorted((set(a)|set(b))-set(CAMADAS)-{"migracao"}):
        if k not in a or k not in b or sha(a[k]) != sha(b[k]):
            mudancas[k] = dict(antes=a.get(k), depois=b.get(k))
    modo = "CENARIOS" if mudancas else "RECONCILIACAO"
    if "migracao" in a or "migracao" in b:
        modo = "LEGADO"
    return _comparar(a,b,CAMADAS,modo,mudancas)


def _comparar(a,b,camadas,perfil,mudancas):
    res, lacunas = {},set()
    # Campos comuns (inspirado na conciliação de X). Nunca apagar uma posição
    # ou alvo divergente como se o símbolo fosse uma coluna opcional.
    locais=[]
    def falta(camada,item,campo,lado):
        lacunas.add(camada+"."+campo)
        locais.append(dict(camada=camada,dia=item["dia"],seq=item["seq"],campo=campo,lado=lado))
    estrutural=economica=0
    for m in (a,b):
        lacunas.update(m.get("migracao",{}).get("ausencias",[]))
        if "referencia_pendente" in m.get("migracao",{}):
            lacunas.add("referencia.recálculo")
    for nome in camadas:
        if nome not in a or nome not in b:
            lacunas.add(nome)
        l,r = a.get(nome,[]), b.get(nome,[])
        usa_id = nome != "metricas" and all(isinstance(t.get("registro_id"),str) for t in [*l,*r])
        if not usa_id and nome!="metricas" and (l or r) and perfil!="SOMENTE_SALDOS":
            lacunas.add(nome+".registro_id")
        x, ax = _index(l,nome,usa_id)
        y, ay = _index(r,nome,usa_id)
        total, primeira, tipos = 0, None, defaultdict(int)
        estruturais=economicas=0
        comuns_campos=set()
        primeira_economica=None
        def registrar(item,tipo,campo,v,w):
            nonlocal total, primeira, estruturais, economicas, primeira_economica
            material = tipo=="ALTERADA" and not campo.endswith("_id")
            if material:
                economicas += 1
            else:
                estruturais += 1
            total += 1
            tipos[tipo] += 1
            if primeira is None or (material and primeira_economica is None):
                un = "centavos" if campo.endswith(("_cent","_cents")) else "pb" if "_pb" in campo else "unidade nativa"
                atual = dict(dia=item["dia"],seq=item["seq"],campo=campo,antes=v,depois=w,
                                unidade=un,motivo=tipo,registro_id=item.get("registro_id"))
                if primeira is None:
                    primeira=atual
                if material and primeira_economica is None:
                    primeira_economica=atual
        for alertas,lado in ((ax,"antes"),(ay,"depois")):
            for item,tipo in alertas:
                if perfil=="SOMENTE_SALDOS":
                    raise ValueError(f"CSV fora de ordem ou duplicado em {item['dia']}")
                registrar(item,tipo,"seq",lado,None)
        chaves = sorted(x.keys()|y.keys(),key=lambda k:(k[0],(x.get(k) or y[k])["seq"],k[1]))
        for k in chaves:
            if k not in x or k not in y:
                falta(nome,x.get(k) or y[k],"registro","antes" if k in y else "depois")
                registrar(x.get(k) or y[k],"INCLUIDA" if k in y else "REMOVIDA","registro",x.get(k),y.get(k))
                continue
            comuns_campos.update(x[k].keys() & y[k].keys())
            if x[k]==y[k] and sha(x[k]) == sha(y[k]):
                continue
            difs = list(_diferencas(x[k],y[k],metrica=nome=="metricas"))
            if difs:
                grupos={}
                for campo,v,w,tipo in difs:
                    if tipo.startswith("AUSENTE"):
                        if campo.split(".")[0] in {"posicoes","alvos_pb","planejado"} and "." in campo:
                            tipo="ALTERADA"
                        else:
                            falta(nome,x[k],campo,tipo.split("_")[1].lower())
                    if campo=="seq": tipo="REORDENADA"
                    grupos.setdefault(tipo=="ALTERADA" and not campo.endswith("_id"),(tipo,campo,v,w))
                for ch in (True,False):
                    if ch in grupos: registrar(x[k],*grupos[ch])
        estrutural+=estruturais
        economica+=economicas
        res[nome] = dict(divergentes=total,primeira=primeira,tipos=dict(tipos),
                         campos_comuns=sorted(comuns_campos),economicas=economicas,
                         estruturais=estruturais,primeira_economica=primeira_economica)
        if nome=="saldos":
            sx,sy = x,y
    exigir(sx and sy,"Faltam fechamentos")
    comuns = sorted(sx.keys() & sy.keys())
    exigir(comuns,"Nenhuma sessão comum")
    for row in [*sx.values(),*sy.values()]:
        if "nav_cent" not in row:
            lacunas.add("saldos.nav_cent")
        else:
            exigir(type(row["nav_cent"]) is int, "Patrimônio exige centavos inteiros")
    visiveis = [k for k in comuns if "nav_cent" in sx[k] and "nav_cent" in sy[k]]
    difs = [k for k in visiveis if sy[k]["nav_cent"] != sx[k]["nav_cent"]]
    def nav(k):
        return dict(dia=k[0],antes_cent=sx[k]["nav_cent"],depois_cent=sy[k]["nav_cent"],
                    impacto_cent=sy[k]["nav_cent"] - sx[k]["nav_cent"])
    final = nav(comuns[-1]) if max(sx)==max(sy) and comuns[-1] in visiveis else None
    integral=perfil=="RECONCILIACAO" and not (lacunas or mudancas or estrutural or economica)
    return dict(modo=perfil,parcial=bool(lacunas) or perfil in ("LEGADO","SOMENTE_SALDOS"),fora_escopo=sorted(lacunas),
                equivalencia_integral=integral, comuns_iguais=not economica, lacunas=locais,
                estruturais=estrutural, economicas=economica,
                coincide=not lacunas and not mudancas and all(not x["divergentes"] for x in res.values()),
                mudancas=mudancas,camadas=res,comuns=len(comuns),
                primeiro_nav=nav(difs[0]) if difs else None,final=final,
                nota="Diferenças do segundo arquivo em relação ao primeiro. Um desvio não identifica sua causa.")
