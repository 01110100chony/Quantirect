"""Ciclo de compras hipotéticas em ações. Nenhuma comunicação com uma corretora."""
from copy import deepcopy

from . import compromisso_lean as lean
from .mandato import _nat, dimensionar_compras, identificar, versao_no_corte
from .perfil import medir
from .util import exigir, sha

_ACOES = {
    "NEGOCIO": ("compra", "tentativa", "negocio", "q", "pu_cent"),
    "CANCELAR": ("cancelar", "tentativa"),
    "REENVIAR": ("reenviar", "tentativa"),
    "MARCA": ("marcar", "pu_cent"),
}


def _campos(d, campos):
    exigir(type(d) is dict and set(d) == set(campos), "campos ausentes ou desconhecidos")


def _balanco(s, plano):
    exposicao = {}
    bloqueado = 0
    for p in s["papeis"]:
        if p["ativa"]:
            bloqueado += p["verba_cent"]
        k = p["emissor"]
        exposicao[k] = exposicao.get(k, 0) + p["pos"] * p["marca_cent"]
    nav = s["caixa_cent"] + sum(exposicao.values())
    acima = sorted(k for k, v in exposicao.items() if v * 10000 > nav * plano["teto_pb"])
    s.update(nav_cent=nav, reservado_cent=bloqueado, livre_cent=s["caixa_cent"] - bloqueado,
             exposicao_cent=exposicao, acima_do_teto=acima)
    exigir(s["livre_cent"] >= 0, "caixa insuficiente para as reservas")
    exigir(s["caixa_cent"] + s["gasto_cent"] == plano["caixa_cent"], "caixa divergente")
    exigir(nav + s["tarifas_cent"] + s["perdas_cent"] == plano["caixa_cent"] + s["ganhos_cent"],
           "patrimônio divergente")


def _inicio(plano):
    _campos(plano, ("corte_em", "pedidos", "caixa_cent", "teto_pb", "tarifa_pb"))
    xs = plano["pedidos"]
    exigir(type(xs) is list and 1 <= len(xs) <= 8, "Use de 1 a 8 pedidos")
    pedidos, escolhidas, indices = [], [], {}
    for i, x in enumerate(xs):
        _campos(x, ("instrumento", "emissor", "q", "lote", "versoes"))
        nome = x["instrumento"]
        exigir(type(nome) is str and nome not in indices, "Instrumento inválido ou repetido")
        indices[nome] = i
        exigir(type(x["versoes"]) is list and 1 <= len(x["versoes"]) <= 32, "Use de 1 a 32 versões")
        for v in x["versoes"]:
            obrigatorios = {"instrumento", "metrica", "versao", "pu_cent", "conhecido_em", "observado_em"}
            exigir(type(v) is dict and obrigatorios <= v.keys() <= obrigatorios | {"id", "retifica"},
                   "Versão de PU inválida")
            _nat(v["versao"], "Versão", 1)
            _nat(v["pu_cent"], "PU", 1)
        v = versao_no_corte(x["versoes"], plano["corte_em"])
        exigir(v["instrumento"] == nome, "PU de outro instrumento")
        escolhidas.append(v)
        pedidos.append(dict(instrumento=nome, emissor=x["emissor"], lote=x["lote"],
                            q=x["q"], pu_cent=v["pu_cent"]))
    caixa = plano["caixa_cent"]
    limites = dict(nav_cent=caixa, caixa_cent=caixa, tarifa_pb=plano["tarifa_pb"], teto_pb=plano["teto_pb"])
    reserva = dimensionar_compras(pedidos, **limites)
    papeis = []
    for x, r in zip(pedidos, reserva["reservas"], strict=True):
        verba = r["q"] * x["pu_cent"] + r["tarifa_cent"]
        papeis.append(dict(instrumento=x["instrumento"], emissor=x["emissor"], lote=x["lote"],
                           restante=r["q"], verba_cent=verba, pos=0, marca_cent=x["pu_cent"],
                           tentativa=1, ativa=r["q"] > 0))
    s = dict(caixa_cent=caixa, papeis=papeis, gasto_cent=0, tarifas_cent=0, ganhos_cent=0,
             perdas_cent=0, negocios=[], seq=0, ocorrido_em=plano["corte_em"])
    _balanco(s, plano)
    exigir(s["livre_cent"] == reserva["caixa_cent"], "Divergência na reserva inicial")
    congelado = dict(plano, pedidos=[dict(x, versao_pu=v) for x, v in zip(pedidos, escolhidas, strict=True)])
    return congelado, pedidos, limites, reserva, indices, s


def _passo(s, e, plano, indices):
    exigir(type(e) is dict and type(e.get("tipo")) is str and e["tipo"] in _ACOES, "tipo inválido")
    tipo = e["tipo"]
    campos = _ACOES[tipo][1:]
    _campos(e, ("tipo", "seq", "ocorrido_em", "instrumento", *campos))
    exigir(_nat(e["seq"], "sequência", 1) == s["seq"] + 1, "sequência descontínua")
    exigir(lean._instante(e["ocorrido_em"]) >= lean._instante(s["ocorrido_em"]), "cronologia inválida")
    exigir(type(e["instrumento"]) is str and e["instrumento"] in indices, "instrumento fora do plano")
    for campo in campos:
        _nat(e[campo], campo, 1)
    p = s["papeis"][indices[e["instrumento"]]]
    delta = 0
    if tipo == "MARCA":
        delta = p["pos"] * (e["pu_cent"] - p["marca_cent"])
        p["marca_cent"] = e["pu_cent"]
    elif tipo == "REENVIAR":
        exigir(not p["ativa"] and p["restante"] > 0 and p["verba_cent"] > 0
               and e["tentativa"] == p["tentativa"] + 1, "reenvio sem saldo ou tentativa inválida")
        p.update(ativa=True, tentativa=e["tentativa"])
    else:
        exigir(p["ativa"] and e["tentativa"] == p["tentativa"], "tentativa encerrada ou divergente")
        if tipo == "CANCELAR":
            p["ativa"] = False
        else:
            q = e["q"]
            exigir(e["negocio"] not in s["negocios"], "negócio duplicado")
            exigir(q <= p["restante"], "quantidade excede a reserva")
            exigir(q % p["lote"] == 0, "fora do lote")
            bruto = q * e["pu_cent"]
            taxa = (bruto * plano["tarifa_pb"] + 5000) // 10000
            custo = bruto + taxa
            exigir(custo <= p["verba_cent"], "orçamento residual insuficiente")
            delta = q * (p["marca_cent"] - e["pu_cent"])
            p["verba_cent"] -= custo
            p["restante"] -= q
            p["pos"] += q
            p["ativa"] = p["restante"] > 0
            s["negocios"].insert(0, e["negocio"])
            s["caixa_cent"] -= custo
            s["gasto_cent"] += custo
            s["tarifas_cent"] += taxa
    s["ganhos_cent"] += max(delta, 0)
    s["perdas_cent"] += max(-delta, 0)
    s.update(seq=e["seq"], ocorrido_em=e["ocorrido_em"])
    _balanco(s, plano)
    if tipo in ("NEGOCIO", "REENVIAR"):
        exigir(not s["acima_do_teto"], "teto por emissor excedido")


@medir("ciclo.simular")
def simular(plano, eventos):
    """Congela o PU no corte e conserva uma fotografia após cada evento aceito."""
    exigir(type(eventos) is list and 1 <= len(eventos) <= 32, "Use de 1 a 32 eventos")
    congelado, _, _, reserva, indices, s = _inicio(plano)
    inicial, prefixos = deepcopy(s), []
    for i, e in enumerate(eventos, 1):
        try:
            _passo(s, e, plano, indices)
        except (ValueError, OverflowError) as erro:
            raise ValueError(f"Evento {i} • {erro}") from erro
        prefixos.append(deepcopy(s))
    return identificar(dict(formato="crivo.ciclo-ordens/1", plano=congelado, reserva=reserva,
                            inicial=inicial, eventos=deepcopy(eventos), prefixos=prefixos, envio_ordens=False))


def verificar(plano, eventos, resultado):
    """Reproduz o conteúdo e confronta o corte, as reservas e os prefixos com Lean."""
    return _verificar(plano, eventos, resultado)


@medir("ciclo.verificar")
def _verificar(plano, eventos, resultado, diario=None):
    from . import ciclo_lean

    esperado = simular(plano, eventos)
    exigir(type(resultado) is dict and type(resultado.get("prefixos")) is list
           and len(resultado["prefixos"]) == len(eventos), "Número de prefixos divergente")
    for i, (v, x) in enumerate(zip(resultado["prefixos"], esperado["prefixos"], strict=True), 1):
        exigir(sha(v) == sha(x), f"Divergência no prefixo {i}")
    exigir(sha(resultado) == sha(esperado), "Ciclo de ordens divergente")
    congelado, pedidos, limites, reserva, indices, inicial = _inicio(plano)
    for k, v in (("reserva", reserva), ("inicial", inicial), ("plano", congelado), ("eventos", eventos)):
        exigir(sha(resultado[k]) == sha(v), f"Divergência em {k}")
    parecer = lean.verificar_reservas(pedidos, reserva, **limites, corte_em=plano["corte_em"],
                                      series=[x["versoes"] for x in plano["pedidos"]])
    if parecer["estado"] != "PASSOU":
        return dict(estado=parecer["estado"], detalhe=parecer["detalhe"], ciclo=resultado["id"],
                    prefixos=0, reserva=parecer)
    return ciclo_lean.conferir(pedidos, indices, limites, inicial, eventos, resultado, parecer, diario)
