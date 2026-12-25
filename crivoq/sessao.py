"""Auditoria independente das primeiras compras de uma sessão QuantB3."""
from quantb3.lab import experiment

from . import arquivo, contratos, memoria
from . import ciclo_ordens as co
from .aplicacao import restaurar
from .perfil import medir
from .util import exigir, sha


def _igual(local, obtido, esperado):
    if sha(obtido) != sha(esperado):
        raise ValueError(f"{local} divergente • esperado {esperado!r}, recebido {obtido!r}")


@medir("sessao.reexecutar")
def _reexecutar(e, base):
    """Reconstitui a regra e compara na ordem física, inclusive os identificadores."""
    bruto = experiment(e["codigo"], base.dados)
    exigir(bruto["review"]["ledger_ok"], "Livro diário inconsistente")
    nova = memoria.construir(base, bruto, e["codigo"], bruto["strategy"])
    m = e["memoria"]
    for camada in memoria.CAMADAS:
        atual, esperado = m[camada], nova[camada]
        _igual(camada + ".quantidade", len(atual), len(esperado))
        for i, (a, b) in enumerate(zip(atual, esperado, strict=True), 1):
            if sha(a) != sha(b):
                exigir(type(a) is dict and a.keys() == b.keys(), f"{camada} registro {i} incompleto")
                for k in sorted(b):
                    _igual(f"{camada} {b['dia']} registro {i} campo {k}", a[k], b[k])
    exigir(sha(nova) == sha(m), "Memória divergente na reexecução diária")


def _custo(q, pu, tarifa):
    bruto = q * pu
    return bruto + (bruto * tarifa + 5000) // 10000


def _preco(pu, desl):
    return (pu * (10000 + desl) + 5000) // 10000


def _dia(m, nome, dia):
    return [x for x in m[nome] if x["dia"] == dia]


def _confrontar(ciclo, vinculos, saldo):
    n = len(vinculos)
    xs = ciclo["prefixos"]
    _igual("Número de eventos", len(xs), 2*n)
    caixa = ciclo["inicial"]["caixa_cent"]
    taxas = posicao = 0
    posicoes = {}
    for i, (x, v) in enumerate(zip(xs[:n], vinculos, strict=True), 1):
        nome = v["instrumento"]
        caixa += v["fluxo_cent"]
        taxas += v["tarifa_cent"]
        posicoes[nome] = v["q"]
        posicao += v["q"] * v["previsto_cent"]
        _igual(f"Evento {i} caixa_cent", x["caixa_cent"], v["caixa_cent"])
        _igual(f"Evento {i} fluxo acumulado", x["caixa_cent"], caixa)
        _igual(f"Evento {i} tarifas_cent", x["tarifas_cent"], taxas)
        _igual(f"Evento {i} posição", x["papeis"][i-1]["pos"], v["q"])
        _igual(f"Evento {i} patrimônio", x["nav_cent"], caixa + posicao)
    for j, (x, v) in enumerate(zip(xs[n:], vinculos, strict=True), n+1):
        posicao += v["q"] * (v["fechamento_cent"] - v["previsto_cent"])
        _igual(f"Evento {j} patrimônio", x["nav_cent"], caixa + posicao)
        _igual(f"Evento {j} caixa_cent", x["caixa_cent"], caixa)
        _igual(f"Evento {j} reserva", x["reservado_cent"], 0)
    _igual("Fechamento posicoes", posicoes, saldo["posicoes"])
    _igual("Fechamento posicao_cent", posicao, saldo["posicao_cent"])
    _igual("Fechamento nav_cent", xs[-1]["nav_cent"], saldo["nav_cent"])
    _igual("Fechamento caixa_cent", xs[-1]["caixa_cent"], saldo["caixa_cent"])


@medir("sessao.conferir")
def conferir_sessao(estudo, dia, *, base=None, lean=False):
    """Audita uma sessão a partir do corte anterior, sem gravar ou dar aceite.

    O teto diário é por instrumento. O adaptador usa um grupo por papel.
    Horários de abertura e fechamento são convenções de ordenação de barras.
    """
    exigir(type(lean) is bool, "Informe lean como booleano")
    e = arquivo.checar(estudo)
    p, m, ir = e["plano"], e["memoria"], e["ir"]
    exigir(p["mercado"] == "acoes" and p["mandato"]["tipo"] == "DSL",
           "A conferência diária exige um estudo de ações pela DSL")
    if base is None:
        base = restaurar(p)
    contratos.checar_plano(p, base, p["id"])
    calendario = base.dados.calendar
    exigir(dia in calendario and calendario.index(dia) > 0, "Sessão sem corte anterior no calendário")
    anterior = calendario[calendario.index(dia)-1]
    _reexecutar(e, base)
    origem = dict(formato="crivo.sessao-compras/1", estudo=e["id"], economia=e["economia"],
                  dados=p["dados"]["id"], dia=dia, anterior=anterior, escopo="INSTRUMENTO",
                  envio_ordens=False, aceite_humano=None)
    pendente = dict(estado="NAO_EXECUTADO")

    def fora(motivo, **dados):
        return contratos.selar(dict(**origem, estado="FORA_DO_MODELO", motivo=motivo, formal=pendente, **dados))

    ini, fim = (_dia(m, "saldos", d)[0] for d in (anterior, dia))
    if ini["posicoes"] or ini["receber_cent"] or fim["receber_cent"] or _dia(m, "eventos", dia):
        return fora("POSICAO_DIREITO_OU_EVENTO")
    decisoes = _dia(m, "decisoes", anterior)
    ts = [t for t in _dia(m, "tentativas", dia) if t["date"] == dia]
    ns = _dia(m, "negocios", dia)
    if not ts or not ns or len(decisoes) != 1:
        return fora("SEM_COMPRAS")
    if len(ts) > 8 or len(ts) != len(ns) or any(t["status"] != "FILLED" or t["side"] != "BUY" for t in ts):
        return fora("REQUER_COMPRAS_INTEGRAIS")
    dec = decisoes[0]
    if dec["bloqueios"] or len(dec["planejado"]) != len(ts):
        return fora("PLANO_INCOMPLETO")
    corte = dec["corte"]
    origem.update(corte_em=corte, decisao_id=dec["registro_id"], saldo_id=fim["registro_id"])
    barras = {(b["date"], b["symbol"]): b for b in base.dados.bars if b["date"] in (dia, anterior)}
    lote, desl, tarifa = ir["lot"], ir["slippage_bps"], ir["fee_bps"]
    pedidos, negocios, marcas, vinculos = [], [], [], []
    for i, (t, x) in enumerate(zip(ts, ns, strict=True), 1):
        a = t["symbol"]
        _igual(f"Evento {i} decisão", t["decisao_id"], dec["registro_id"])
        _igual(f"Evento {i} tentativa", x["tentativa_id"], t["registro_id"])
        _igual(f"Evento {i} instrumento", x["instrumento"], a)
        if (anterior, a) not in barras or (dia, a) not in barras:
            return fora("BARRA_AUSENTE", instrumento=a)
        b = barras[dia, a]
        if b["split_num"] != b["split_den"] or t["ticker"] != a:
            return fora("AJUSTE_DE_PAPEL", instrumento=a)
        q = dec["planejado"][a]
        _igual(f"Evento {i} quantidade", x["q"], q)
        anterior_cent = barras[anterior, a]["close_cents"]
        previsto, realizado = _preco(anterior_cent, desl), _preco(b["open_cents"], desl)
        alvo = dec["alvos_pb"][a]
        limite = ini["nav_cent"] * alvo // 10000
        verba = _custo(q, previsto, tarifa)
        exigir(q > 0 and q % lote == 0 and verba <= limite < _custo(q+lote, previsto, tarifa),
               f"Evento {i} quantidade fora do alvo ou lote")
        custo = _custo(q, realizado, tarifa)
        _igual(f"Evento {i} preço", x["pu_cent"], realizado)
        _igual(f"Evento {i} fluxo", x["fluxo_cent"], -custo)
        _igual(f"Evento {i} taxa", x["tarifa_cent"], custo - q*realizado)
        _igual(f"Evento {i} deslizamento", x["deslizamento_cent"], q*(realizado-b["open_cents"]))
        if custo > verba:
            return fora("VERBA_INDIVIDUAL", instrumento=a, evento=i, verba_cent=verba,
                        custo_cent=custo, excesso_cent=custo-verba, negocio_id=x["registro_id"])
        v = dict(instrumento=a, metrica="PU", observado_em=corte, conhecido_em=corte,
                 pu_cent=previsto, versao=1)
        pedidos.append(dict(instrumento=a, emissor=a, lote=lote, q=q, versoes=[v]))
        negocios.append(dict(seq=i, tipo="NEGOCIO", instrumento=a, ocorrido_em=dia+"T10:00:00-03:00",
                             tentativa=1, negocio=i, q=q, pu_cent=realizado))
        marcas.append(dict(seq=len(ns)+i, tipo="MARCA", instrumento=a, ocorrido_em=dia+"T20:00:00-03:00",
                           pu_cent=b["close_cents"]))
        vinculos.append(dict(instrumento=a, tentativa_id=t["registro_id"], negocio_id=x["registro_id"],
                             anterior_cent=anterior_cent, previsto_cent=previsto, abertura_cent=b["open_cents"],
                             fechamento_cent=b["close_cents"], alvo_pb=alvo, deslizamento_pb=desl,
                             q=q, caixa_cent=x["caixa_cent"], fluxo_cent=x["fluxo_cent"],
                             tarifa_cent=x["tarifa_cent"]))
    plano = dict(corte_em=corte, pedidos=pedidos, caixa_cent=ini["caixa_cent"],
                 teto_pb=ir["cap_bps"], tarifa_pb=tarifa)
    eventos = negocios + marcas
    if any(r["q"] != r["solicitada"] for r in co._inicio(plano)[3]["reservas"]):
        return fora("REDUCAO_NA_RESERVA")
    ciclo = co.simular(plano, eventos)
    _confrontar(ciclo, vinculos, fim)
    formal = co._verificar(plano, eventos, ciclo, vinculos) if lean else pendente
    estado = "COINCIDE" if not lean or formal["estado"] == "PASSOU" else formal["estado"]
    return contratos.selar(dict(**origem, estado=estado, comparacao="COINCIDE", vinculos=vinculos,
                                ciclo=ciclo, formal=formal))
