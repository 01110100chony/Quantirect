"""Reconciliação entre conhecimento no corte e decisões publicadas."""
from bisect import bisect_right
from datetime import date, datetime
import re

from quantb3.cvm import _amount, _metric, _records
from quantb3.data import BRT
from quantb3.signals import Market

from .. import arquivo, contratos, fontes
from ..aplicacao import restaurar
from ..util import exigir
from ..perfil import medir
from .identidade import identidade

_DOCUMENTO = re.compile(r"(ITR|DFP) (\d{4}-\d{2}-\d{2}) v(\d+) doc (\d+)")


def corte_de(valor):
    if type(valor) is not str:
        raise ValueError("Informe uma data ISO ou um horário ISO com fuso.")
    if len(valor) == 10:
        return datetime.combine(date.fromisoformat(valor), datetime.min.time(), BRT).replace(hour=20)
    exigir(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})", valor),
           "Informe horário ISO com fuso e precisão de até microssegundos.")
    return datetime.fromisoformat(valor).astimezone(BRT)


def _acumulado(code, tipo, periodo, versao):
    path = fontes.fixo(f"CrivoLab/cvm/{tipo.lower()}_cia_aberta_DRE_con_{periodo[:4]}.csv")
    rows = [str(_amount(row)) for key, part, row in _records(path, {code})
            if key.period == periodo and key.version == versao
            and _metric(key, part, row, "ttm") == "current"]
    exigir(len(rows) <= 1, "Conta acumulada ambígua no recorte.")
    return next(iter(rows), None)


def _documento(linha, mercado, simbolo, origem):
    campos = dict(fonte=linha["source"], periodo=linha["period"], disponivel_em=linha["ts"].isoformat(),
                  lucro_brl=None if linha["profit"] is None else str(linha["profit"]))
    docs = [d for d in origem.get("documentos", []) if simbolo in d["symbols"] and
            linha["source"] == f"CVM {d['cd_cvm']} {d['filing']['document']} | quarter"
            and campos["disponivel_em"] == d["available_at"]]
    if mercado == "documento":
        exigir(len(docs) == 1, "Linhagem CVM inconclusiva.")
        doc, = docs
        f = doc["filing"]
        tipo, periodo, versao, identificador = _DOCUMENTO.fullmatch(f["document"]).groups()
        exigir(periodo == linha["period"] and campos["lucro_brl"] == doc["profit_brl"],
               "Conta normalizada diverge da linhagem.")
        campos.update(emissor_cvm=doc["cd_cvm"], tipo=tipo, versao=int(versao), documento=identificador,
                      recebido_em=f["received"], convencao=f["evidence"], conta="3.11",
                      demonstracao="DRE consolidada", unidade="BRL", periodo_valor="TRIMESTRAL",
                      acumulado_ano_brl=_acumulado(doc["cd_cvm"], tipo, periodo, int(versao)))
    return campos


def _selecionar(mercado, simbolo, corte):
    stamps = mercado.stamps.get(simbolo, ())
    i = bisect_right(stamps, corte) - 1
    if i < 0:
        return None
    linhas = mercado.snapshots[simbolo]
    linha = linhas[i]
    exigir(i == 0 or (stamps[i - 1], linhas[i - 1]["period"]) != (linha["ts"], linha["period"]),
           "Duas versões sem desempate documentado no mesmo instante.")
    return linha


def _observado(decisao, simbolo, memoria, mercado):
    leitura = next((x for x in decisao["leituras"] if x["symbol"] == simbolo), None)
    if leitura is None:
        return None
    lucro = leitura["inputs"].get("profit")
    if lucro and lucro.get("reading"):
        efetiva = _selecionar(mercado, simbolo, corte_de(lucro["session"]))
        exigir(efetiva is not None and efetiva["source"] == lucro["source"]
               and efetiva["ts"].isoformat() == lucro["available_at"]
               and str(efetiva["profit"]) == lucro["reading"]["exact"], "Leitura publicada diverge no corte.")
    anterior = next((d for d in reversed(memoria["decisoes"]) if d["dia"] < decisao["dia"]), None)
    id_decisao = decisao["registro_id"]
    return dict(dia=decisao["dia"], corte=decisao["corte"], registro_id=id_decisao,
                alvo_anterior_pb=None if anterior is None else anterior["alvos_pb"].get(simbolo, 0),
                alvo_pb=decisao["alvos_pb"].get(simbolo, 0),
                quantidade_planejada=decisao["planejado"].get(simbolo, 0), leitura=leitura,
                execucoes=[n for n in memoria["negocios"] if n["instrumento"] == simbolo
                           and n.get("decisao_id") == id_decisao])


@medir("asof.inspecionar")
def inspecionar(estudo, quando, simbolo, *, base=None):
    """Inspeciona um dossiê conferido sem registrar eventos ou simular."""
    e = arquivo.checar(estudo) if isinstance(estudo, dict) else arquivo.reabrir(estudo)
    corte = corte_de(quando)
    exigir(type(simbolo) is str and simbolo in e["plano"]["dados"]["universo"],
           "Instrumento fora do universo do estudo.")
    p, origem, mem = e["plano"], e["origem"], e["memoria"]
    resposta = dict(formato="crivo.asof.inspecao/1", analisador=identidade(), estudo=e["id"], economia=e["economia"], origem=p["dados"]["id"],
                    classe=origem["classe"], simbolo=simbolo, corte=corte.isoformat(),
                    periodo=p["politicas"]["periodo"], fonte=origem["fonte"],
                    convencao=origem["disponibilidade"], avisos_do_recorte=origem.get("avisos", []))
    if p["mercado"] != "acoes":
        return contratos.selar(dict(resposta, estado="INCONCLUSIVO", motivo="Inspeção documental disponível para ações."))
    try:
        if base is None:
            base = restaurar(p)
        exigir(contratos.dados(base) == p["dados"], "A base disponível diverge do estudo.")
        m = base.dados
        mercado = Market(m.bars, m.fundamentals, m.calendar)
        dia = corte.date().isoformat()
        exigir(m.calendar[0] <= dia <= m.calendar[-1], "Data fora da janela do recorte.")
        linha = _selecionar(mercado, simbolo, corte)
        exigir(linha is not None, "Nenhuma versão utilizável disponível no corte.")
        documento = _documento(linha, origem["perfil"], simbolo, origem)
        decisao = next((d for d in mem["decisoes"] if d["corte"] == corte.isoformat()), None)
        registro = _observado(decisao, simbolo, mem, mercado) if decisao else None
    except (ValueError, OSError) as exc:
        return contratos.selar(dict(resposta, estado="INCONCLUSIVO", motivo=str(exc)))
    return contratos.selar(dict(resposta, estado="CONFERIDO", documento=documento, decisao=registro,
                               sessao=dia in mercado.indices, escopo="Disponibilidade no corte e leitura publicada"))
