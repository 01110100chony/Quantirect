"""Controles de compromisso, sequência contábil e exposição. Somente simulação."""
from __future__ import annotations

from collections import defaultdict

from .ordens_lean import Trilha

VERSAO = "ordens/0.4.0a2"
BPS = 10000


def _exigir(ok, mensagem):
    if not ok:
        raise ValueError(mensagem)


def _conferir(linha, **esperado):
    _exigir(isinstance(linha, dict), f"Ausência de registro {esperado}")
    for campo, valor in esperado.items():
        if campo not in linha or type(linha[campo]) is not type(valor) or linha[campo] != valor:
            dia = linha.get("date") or linha.get("dia") or linha.get("sessao")
            raise ValueError(f"{dia} • {campo} esperado {valor}, recebido {linha.get(campo)}")


def _risco(teto):
    return dict(escopo="INSTRUMENTO", teto_pb=teto, maior_pb=0, sessoes_acima=0,
                primeiro_excesso=None, primeira_abertura_acima=None)


def _exposicao(risco, wire, dia, etapa, valores, nav, alvos):
    acima = False
    for a, valor in valores.items():
        if not nav:
            _exigir(valor == 0, f"{dia} • exposição sem patrimônio")
            continue
        pb = valor * BPS // nav
        excesso = valor * BPS > nav * risco["teto_pb"]
        wire.registrar(dia, 11, valor, nav, risco["teto_pb"], int(excesso))
        if etapa == "fechamento":
            risco["maior_pb"] = max(pb, risco["maior_pb"])
        if excesso:
            acima = True
            campo = "primeiro_excesso" if etapa == "fechamento" else "primeira_abertura_acima"
            if risco[campo] is None:
                risco[campo] = dict(sessao=dia, instrumento=a, etapa=etapa, alvo_pb=alvos.get(a, 0),
                                    valor_cent=valor, nav_cent=nav, realizado_pb=pb)
    if etapa == "fechamento" and acima:
        risco["sessoes_acima"] += 1
    return acima


def auditar_juros(trilha, mercado, plano, lean=False):
    """Reconta a sequência histórica sem inferir hora ou ordem enviada pelo analista."""
    CAPITAL = 10_000_000  # contrato fixo LTN / Tesouro

    dias, ordens = trilha["dias"], iter(trilha["ordens"])
    _exigir(dias, "Livro vazio")
    i0 = mercado.dias.index(dias[0]["dia"])
    _exigir([r["dia"] for r in dias] == mercado.dias[i0:i0+len(dias)], "Calendário de juros")
    decisoes = {x["dia"]: x for x in trilha["decisoes"]}
    _exigir(len(decisoes) == len(trilha["decisoes"]), "Decisão duplicada")
    caixa, estoque, titulo = CAPITAL, 0, None
    wire = Trilha(caixa)
    risco = _risco(plano.limite)
    ordem = next(ordens, None)
    vinculos = []
    alvos = {}
    for i, dia in enumerate(dias, i0):
        d = dia["dia"]
        if i > i0:
            for taxa in mercado.juros[i]:
                caixa += (caixa * taxa + 50_000_000) // 100_000_000
                wire.registrar(d, 8, taxa)
        seq = 0
        if d in decisoes:
            dec = decisoes[d]
            alvos = {dec["titulo"]: dec["alvo"]}
            _exigir(dec["i"] == i and dec["fonte"] == mercado.dias[i - plano.atraso],
                    f"{d} • origem temporal")
            _exigir(mercado.conhecido(i - plano.atraso) < d, f"{d} • sinal futuro")
        while ordem is not None and ordem["dia"] == d:
            _exigir(d in decisoes, f"{d} • negócio fora da agenda")
            seq += 1
            a, q = ordem["vencimento"], ordem["q"]
            _exigir(type(q) is int and q and a in mercado.livros[i], f"{d} • quantidade ou ativo")
            _, compra, venda = mercado.livros[i][a]
            preco = compra if q > 0 else venda
            fluxo_bruto = (-q * preco) // 100
            taxa = (abs(fluxo_bruto) * plano.custo + BPS - 1) // BPS
            fluxo = fluxo_bruto - taxa
            caixa += fluxo
            _exigir(caixa >= 0, f"{d} • caixa negativo {caixa} centavos, negócio {seq}")
            _exigir(not titulo or titulo == a, f"{d} • rotação antes da venda")
            _exigir(q < 0 or alvos.get(a, 0) > 0, f"{d} • compra sem alvo")
            estoque += q
            _exigir(estoque >= 0, f"{d} • venda sem cobertura")
            titulo = a if estoque else None
            _conferir(ordem, pu=preco, tarifa=taxa, fluxo=fluxo, caixa=caixa)
            wire.registrar(d, 4, wire.ativo(a), int(q > 0), abs(q), preco, taxa, caixa, estoque)
            vinculos.append(dict(sessao=d, seq=seq, instrumento=a, horario=None, compromisso_id=None,
                                 fonte_sinal=decisoes[d]["fonte"], fluxo_cent=fluxo, caixa_cent=caixa))
            ordem = next(ordens, None)
        pos = estoque * mercado.livros[i][titulo][2] // 100 if estoque else 0
        nav = caixa + pos
        _conferir(dia, caixa=caixa, q=estoque, titulo=titulo, nav=nav, posicao=pos)
        wire.registrar(d, 7, caixa)
        excesso = _exposicao(risco, wire, d, "fechamento", {titulo: pos} if titulo else {}, nav, alvos)
        _conferir(dia, acima=excesso)
        _exigir(not excesso or d not in decisoes, f"{d} • teto de rebalanceamento")
    _exigir(ordem is None, "Negócio de juros excedente ou fora de sequência")
    _exigir(not estoque, "Liquidação final pendente")
    return dict(contrato=VERSAO, estado="PASSOU", modo="RECONSTRUCAO_HISTORICA",
                negocios=len(vinculos), vinculos=vinculos, exposicao=risco,
                lean=wire.concluir(caixa, lean), hora_de_envio=None)


def _tentativa(ativo, planejada, compra, lote, barra, excluidos, s, caixa):
    if ativo in excluidos:
        return None, 0, 0, "REJECTED_DELISTED"
    if not barra:
        return None, 0, 0, "REJECTED_NO_OPEN"
    pedida = planejada * barra["split_num"] // (barra["split_den"] * lote) * lote
    if not pedida:
        return 0, 0, 0, "REJECTED_LOT"
    fator = BPS + s["slippage_bps"] * (1 if compra else -1)
    preco = max(1, (barra["open_cents"] * fator + BPS // 2) // BPS)
    if not compra:
        return pedida, pedida, preco, "FILLED"
    # Busca inteira independente da expressão fechada de QuantB3.
    lo, hi = 0, pedida // lote
    while lo < hi:
        meio = (lo + hi + 1) // 2
        bruto = meio*lote*preco
        if bruto + (bruto*s["fee_bps"] + 5000)//BPS <= caixa:
            lo = meio
        else:
            hi = meio-1
    q = lo*lote
    return pedida, q, preco, "FILLED" if q == pedida else ("PARTIAL_CASH" if q else "REJECTED_CASH")


def auditar_acoes(resultado, dataset, lean=False):
    """Liga a fila do fechamento às tentativas da abertura e preserva cada posição efetiva."""
    s = resultado["strategy"]
    calendario = dataset.calendar or sorted({r["date"] for r in dataset.bars})
    _exigir([r["date"] for r in resultado["equity"]] == calendario, "Calendário das ordens")
    calendario_dec = [r["date"] for r in resultado["decisions"]]
    _exigir(calendario_dec == sorted(set(calendario_dec)) and set(calendario_dec) <= set(calendario),
            "Ordem ou data de decisões")
    decisoes = {r["date"]: r for r in resultado["decisions"]}
    barras, eventos = defaultdict(dict), defaultdict(list)
    for b in dataset.bars:
        barras[b["date"]][b["symbol"]] = b
    for ev in dataset.actions:
        eventos[ev["date"]].append(ev)
    negocios, ordens = iter(resultado["trades"]), iter(resultado["orders"])
    lote, caixa = s["lot"], s["cash_cents"]
    wire = Trilha(caixa)
    risco = _risco(s["cap_bps"])
    ativos, excluidos, ultimas, direitos, nomes = {}, set(), {}, [], {}
    planos, vinculos, alvos = [], [], {}
    for d, ponto in zip(calendario, resultado["equity"], strict=True):
        precos = barras[d]
        credito = sum(v for t,v in direitos if t <= d)
        direitos = [(t,v) for t,v in direitos if t > d]
        for e in eventos[d]:
            a = e["symbol"]
            if e["kind"] == "RENAME":
                nomes[a] = e["new_symbol"]
            elif e["kind"] == "DELIST":
                excluidos.add(a)
                credito += ativos.pop(a, 0) * e["delist_cents"]
                wire.registrar(d, 6, wire.ativo(a), 0, 1)
        for a in list(ativos):
            b = precos.get(a)
            if not b:
                continue
            original = ativos[a]
            num, den = b.get("dividend_ratio", (b["dividend_cents"], 1))
            div = (2 * original * num + den) // (2 * den)
            if div:
                pag = b.get("pay_date", d)
                if pag == d:
                    credito += div
                else:
                    _exigir(pag > d, f"{d} • pagamento indevido")
                    direitos.append((pag, div))
            if b["split_num"] != b["split_den"]:
                ativos[a], resto = divmod(original * b["split_num"], b["split_den"])
                _exigir(not resto, f"{d} • fração não representável")
                wire.registrar(d, 6, wire.ativo(a), b["split_num"], b["split_den"])
        if credito:
            wire.registrar(d, 5, credito)
            caixa += credito
        _conferir(ponto, cash_before_orders_cents=caixa, day_inflow_cents=credito)
        nfilas = 0
        for v in planos:
            a, lado, q, pid = v["instrumento"], v["lado"], v["planejada"], v["plano"]
            compra = lado == "BUY"
            bar = precos.get(a)
            pedida, qty, px, situacao = _tentativa(a, q, compra, lote, bar, excluidos, s, caixa)
            ordem = next(ordens, None)
            chave = dict(symbol=a, ticker=nomes.get(a, a), date=d, signal_date=v["decisao"], side=lado)
            _conferir(ordem, **chave, planned_qty=q, requested_qty=pedida, status=situacao, filled_qty=qty)
            v.update(tentativa=pid, sessao=d, situacao=situacao, solicitada=pedida, preenchida=qty)
            if bar and bar["split_num"] != bar["split_den"]:
                wire.registrar(d, 12, pid, bar["split_num"], bar["split_den"])
            wire.registrar(d, 2, pid, wire.ativo(a), pid)
            if not qty:
                continue
            nfilas += 1
            t = next(negocios, None)
            bruto = qty * px
            tarifa = (bruto*s["fee_bps"] + BPS//2)//BPS
            caixa += (-bruto if compra else bruto) - tarifa
            pos = ativos.get(a, 0) + (qty if compra else -qty)
            _exigir(pos >= 0 and caixa >= 0, f"{d} • negócio sem cobertura")
            _conferir(t, **chave, qty=qty, price_cents=px, open_cents=bar["open_cents"],
                      position_after=pos, fee_cents=tarifa, cash_after_cents=caixa, notional_cents=bruto)
            if pos:
                ativos[a] = pos
            else:
                ativos.pop(a, None)
            wire.registrar(d, 3, pid, wire.ativo(a), pid, int(compra), qty, px, tarifa, caixa, pos)
            v.update(seq=nfilas, negocio=wire.negocios, caixa_cent=caixa)
        receber = sum(v for _,v in direitos)
        if nfilas:
            abertura = {a: q*(precos[a]["open_cents"] if a in precos else ultimas[a])
                        for a,q in ativos.items()}
            _exposicao(risco, wire, d, "abertura", abertura, caixa+receber+sum(abertura.values()), alvos)
        ultimas.update({a:b["close_cents"] for a,b in precos.items()})
        marcacoes = {a:q*ultimas[a] for a,q in ativos.items()}
        nav = caixa + receber + sum(marcacoes.values())
        _conferir(ponto, cash_cents=caixa, positions=ativos, securities_cents=sum(marcacoes.values()),
                  receivables_cents=receber, equity_cents=nav)
        wire.registrar(d, 7, caixa)
        _exposicao(risco, wire, d, "fechamento", marcacoes, nav, alvos)
        planos = []
        if d in decisoes:
            alvos = decisoes[d]["targets"]
            _exigir(all(type(q) is int and 0 <= q <= s["cap_bps"] for q in alvos.values())
                    and sum(alvos.values()) <= BPS, f"{d} • peso-alvo")
            # Ordem definida pelo contrato do motor, nunca reordenar o extrato recebido.
            for a, delta in sorted(decisoes[d]["planned_qty"].items(), key=lambda kv: (kv[1] > 0, kv[0])):
                _exigir(type(delta) is int and delta and delta % lote == 0, f"{d} • plano fora do lote")
                pid = len(vinculos) + 1
                v = dict(plano=pid, decisao=d, instrumento=a, lado="BUY" if delta > 0 else "SELL",
                         planejada=abs(delta), alvo_pb=alvos.get(a, 0), tentativa=None, negocio=None)
                planos.append(v)
                vinculos.append(v)
                wire.registrar(d, 1, pid, wire.ativo(a), int(delta>0), lote, 1, 0, abs(delta))
    for v in planos:
        a = v["instrumento"]
        _conferir(next(ordens, None), symbol=a, side=v["lado"], ticker=nomes.get(a, a),
                  signal_date=v["decisao"], planned_qty=v["planejada"],
                  date=None, requested_qty=None, status="PENDING_END", filled_qty=0)
        v.update(situacao="PENDING_END", sessao=None)
    _exigir(next(negocios, None) is None and next(ordens, None) is None,
            "Negócio ou ordem excedente sem plano anterior")
    return dict(contrato=VERSAO, estado="PASSOU", modo="SIMULACAO_PROXIMA_ABERTURA",
                exposicao=risco, negocios=wire.negocios, pendentes=len(planos),
                vinculos=vinculos, lean=wire.concluir(caixa, lean))
