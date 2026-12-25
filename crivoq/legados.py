"""Leitura das referências A/B. Cada adaptador reporta as omissões do formato antigo."""
from copy import deepcopy

from quantb3.lab import _digest
from .util import exigir, sha

A = "memoria/0.3"
B = "crivo.memoria/1"


def identidade_original(m, nome, distribuicao):
    return dict(contrato=nome, distribuicao=distribuicao, sha256=sha(m),
                aceite_herdado=False, escopo="Por camada. Nenhuma ordem global foi inferida.",
                ausencias=[], conversoes=[])


def adaptar_a(antigo):
    """Preserva todas as observações de A e converte apenas as chaves conhecidas."""
    m = deepcopy(antigo)
    acao = m["perfil"] == "acoes"
    rel = identidade_original(antigo, A, "CrivoQuant-0.3.0")
    rel["metadados"] = {k: m[k] for k in ("perfil","execucao","fim")}
    rel["ausencias"] = (["entradas.documentos", "decisoes.corte", "negocios.deslizamento_cent",
                         "negocios.fluxo_cent", "saldos.referencia_cent", "saldos.defasados",
                         "tentativas.ticker", "tentativas.date"] if acao else
                        ["entradas.aquecimento", "entradas.volume", "decisoes.disponivel",
                         "negocios.spread_cent"])
    rel["ausencias"].extend(["origem", "classe", "regra", "texto", "sinal_externo"])
    for k in ("execucao", "fim", "contrato"):
        m.pop(k)
    m["mercado"] = {"juros_local":"ltn"}.get(m["perfil"], m["perfil"])
    m.pop("perfil")
    m["unidade_q"] = m.pop("escala_q")
    if acao:
        exigir(m["referencia"].casefold() == "equiponderada", "Referência legada desconhecida")
        m["referencia"] = "Equiponderada"
    m["metricas"] = [dict(dia=m["saldos"][-1]["dia"], seq=1, **m["metricas"])]
    nomes = {
        "entradas": {} if acao else {"disponivel":"conhecida","vencimento":"titulo",
                                     "juros":"juros_1e8","observacoes_sha256":"livro_sha256"},
        "decisoes": ({"pesos_pb":"alvos_pb","plano":"planejado","bloqueados":"bloqueios"} if acao
                     else {"ativo":"instrumento","observado":"fonte","terminal":"liquidacao"}),
        "tentativas": {"ativo":"symbol","origem":"signal_date","pedido":"requested_qty",
                       "preenchido":"filled_qty","situacao":"status","lado":"side","plano":"planned_qty"},
        "negocios": {"ativo":"instrumento", "origem":"sinal"},
        "saldos": {"estoque":"posicoes"},
    }
    for camada, campos in nomes.items():
        for row in m[camada]:
            for k, destino in campos.items():
                if k in row:
                    exigir(destino not in row, f"Chaves ambíguas em {camada}.{destino}")
                    row[destino] = row.pop(k)
    if acao:
        lidos = {}
        for row in m["entradas"]:
            obs = row["observacoes"]
            lidos[row["dia"]] = row["leituras"]
            row["barras"] = _digest(b for b in obs if "open_cents" in b)
            row["eventos"] = _digest(e for e in obs if "open_cents" not in e)
            row["sessao"] = True
        for x in m["decisoes"]:
            if x["dia"] in lidos:
                x["leituras"] = lidos[x["dia"]]
        for e in m["eventos"]:
            det = e.pop("detalhe")
            exigir(not e.keys() & det.keys(), "Campos de evento em conflito")
            e.update(det)
    rel["conversoes"].append("Renomeação de campos de A, métricas datadas no último saldo")
    m["migracao"] = rel
    return m


def adaptar_b(antigo):
    m = deepcopy(antigo)
    m["migracao"] = identidade_original(antigo, B, "Crivo_Quant_BR_0.3.0")
    m["migracao"]["conversoes"].append("Vínculos de eventos derivados das chaves nativas por camada")
    return m
