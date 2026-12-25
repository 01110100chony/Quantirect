"""Contraprova da carteira equiponderada de ações, sem dependência do simulador.

recontar() só conhece a política, barras, calendário e eventos normalizados.
A trilha nativa, a série publicada e o retorno alegado só entram no confronto.
A leitura offline verifica a coerência do registro. Reproduzir exige as fontes.
"""

from .perfil import medir
from collections import defaultdict
from datetime import date, timedelta
from itertools import pairwise, zip_longest
from math import fsum, isclose

from .util import exigir, sha


def _arredondar(n, d):
    inteiro, resto = divmod(n, d)
    return inteiro + int(2 * resto >= d)


def _preco(marca, deslizamento, sinal):
    return max(1, _arredondar(marca * (10_000 + sinal * deslizamento), 10_000))


def _compra(verba, preco, lote, taxa):
    """Busca o último lote viável, sem a fórmula fechada do executor."""
    inferior = 0
    superior = verba // (preco * lote) + 1
    while superior - inferior > 1:
        meio = (superior + inferior) // 2
        bruto = meio * lote * preco
        if bruto + _arredondar(bruto * taxa, 10_000) <= verba:
            inferior = meio
        else:
            superior = meio
    return inferior * lote


def _agenda(dias, frequencia):
    exigir(frequencia in ("daily", "weekly", "monthly"), "Frequência não coberta")
    periodos = {}
    for dia in dias:
        d = date.fromisoformat(dia)
        if frequencia == "monthly":
            d = d.replace(day=1)
        elif frequencia == "weekly":
            d -= timedelta(days=d.weekday())
        periodos.setdefault(d, dia)
    return set(periodos.values())


def _plano(cotadas, posicao, nav, lote, taxa, desl):
    n = len(cotadas)
    exigir(n <= 100, "Mais de 100 símbolos na cesta")
    peso = 10_000 // n if n else 0
    alvo = nav * peso // 10_000
    plano = {}
    for papel, barra in cotadas.items():
        preco = barra["close_cents"]
        diferenca = alvo - posicao.get(papel, 0) * preco
        if diferenca >= 0:
            q = _compra(diferenca, _preco(preco, desl, 1), lote, taxa)
        else:
            # Primeiro arredondar as ações que excedem a verba para cima.
            # Depois vender somente lotes completos.
            excesso = (-diferenca + preco - 1) // preco
            q = -(excesso // lote) * lote
        if q:
            plano[papel] = q
    return dict.fromkeys(cotadas, peso), plano


def _eventos(dia, cotadas, mudancas, posicao, codigos, direitos, eventos):
    """Credita direitos vencidos mesmo sem ações e reconhece novos pela posição ex."""
    entradas = 0
    for chave, direito in list(direitos.items()):
        if direito["pay_date"] <= dia:
            pago = direito["amount_cents"]
            entradas += pago
            eventos.append(dict(**direito, date=dia, kind="PAYMENT", paid_cents=pago, dividend_cents=0))
            del direitos[chave]

    for evento in mudancas:
        papel = evento["symbol"]
        vigente = codigos.get(papel, papel)
        exigir(vigente and vigente == evento["ticker"], f"{dia} • código fora da vigência")
        antes = posicao.get(papel, 0)
        resgate = 0
        if evento["kind"] == "RENAME":
            codigos[papel] = evento["new_symbol"]
        elif evento["kind"] == "DELIST":
            exigir(evento["delist_cents"] >= 0, f"{dia} • saída com valor negativo")
            codigos[papel] = None
            resgate = posicao.pop(papel, 0) * evento["delist_cents"]
            entradas += resgate
        else:
            raise ValueError(f"{dia} • evento desconhecido {evento['kind']}")
        eventos.append(dict(**evento, old_qty=antes, new_qty=posicao.get(papel, 0),
                            proceeds_cents=resgate, dividend_cents=0))

    for papel in sorted(cotadas):
        b = cotadas[papel]
        vigente = codigos.get(papel, papel)
        exigir(vigente and vigente == b.get("ticker", papel), f"{dia} • cotação fora da vigência")
        if papel not in posicao:
            continue
        antes = posicao[papel]
        posicao[papel], fracao = divmod(antes * b["split_num"], b["split_den"])
        exigir(not fracao, f"{dia} • fração de ação em {papel}")
        num, den = b["dividend_ratio"] if "dividend_ratio" in b else (b["dividend_cents"], 1)
        provento = _arredondar(antes * num, den)
        if not provento and antes == posicao[papel]:
            continue
        vencimento = b.get("pay_date", dia)
        exigir(vencimento >= dia, f"{dia} • pagamento anterior ao direito")
        pago = provento if vencimento == dia else 0
        entradas += pago
        if provento > pago:
            direitos[papel, dia] = dict(symbol=papel, ex_date=dia, pay_date=vencimento,
                                        amount_cents=provento)
        eventos.append(dict(date=dia, symbol=papel, old_qty=antes, new_qty=posicao[papel],
                            kind="ADJUSTMENT", dividend_cents=provento, paid_cents=pago,
                            pay_date=vencimento if provento else None))
    return entradas


def _liquidar(sinal, plano, dia, cotadas, posicao, codigos, caixa, trilha, politica):
    lote, taxa = politica["lot"], politica["fee_bps"]
    # Ordem cronológica preservada. Os nomes estáveis desempatam em cada lado.
    for papel in sorted(plano, key=lambda k: (plano[k] > 0, k)):
        q = plano[papel]
        lado = 1 if q > 0 else -1
        codigo = codigos.get(papel, papel)
        ordem = dict(signal_date=sinal, date=dia, symbol=papel, ticker=codigo or papel,
                     side="BUY" if q > 0 else "SELL", planned_qty=abs(q),
                     requested_qty=None, filled_qty=0)
        trilha["orders"].append(ordem)
        if dia is None:
            ordem["status"] = "PENDING_END"
            continue
        if papel not in cotadas:
            ordem["status"] = "REJECTED_NO_OPEN" if codigo else "REJECTED_DELISTED"
            continue
        b = cotadas[papel]
        ajustado = abs(q) * b["split_num"] // b["split_den"]
        pedido = ajustado - ajustado % lote
        ordem["requested_qty"] = pedido
        if not pedido:
            ordem["status"] = "REJECTED_LOT"
            continue
        abertura = b["open_cents"]
        preco = _preco(abertura, politica["slippage_bps"], lado)
        feito = min(pedido, _compra(caixa, preco, lote, taxa)) if q > 0 else pedido
        if not feito:
            ordem["status"] = "REJECTED_CASH"
            continue
        bruto = feito * preco
        tarifa = _arredondar(bruto * taxa, 10_000)
        caixa -= lado * bruto + tarifa
        saldo = posicao.get(papel, 0) + lado * feito
        exigir(min(caixa, saldo) >= 0, f"{dia} • caixa ou posição negativa em {papel}")
        if saldo:
            posicao[papel] = saldo
        else:
            posicao.pop(papel)
        ordem.update(filled_qty=feito, status="PARTIAL_CASH" if feito < pedido else "FILLED")
        trilha["trades"].append(dict(
            date=dia, signal_date=sinal, symbol=papel, ticker=codigo, side=ordem["side"],
            qty=feito, price_cents=preco, fee_cents=tarifa, open_cents=abertura,
            notional_cents=bruto, slippage_cents=abs(preco - abertura)*feito,
            cash_after_cents=caixa, position_after=saldo))
    return caixa


def recontar(dados, politica):
    """Produz testemunho local para confronto. Nenhum valor alegado é entrada."""
    dias = dados.calendar
    exigir(dias and list(dias) == sorted(set(dias)), "Calendário inválido")
    agenda = _agenda(dias, politica["rebalance"])
    lote, taxa, desl = (politica[k] for k in ("lot", "fee_bps", "slippage_bps"))
    capital = politica["cash_cents"]
    exigir(type(capital) is int and capital > 0 and politica["execution"] == "next_open"
           and type(lote) is int and lote in (1, 100)
           and all(type(k) is int and 0 <= k <= 500 for k in (taxa, desl)), "Política não coberta")
    pregoes = {d: {} for d in dias}
    mudancas = defaultdict(list)
    for b in dados.bars:
        dia, papel = b["date"], b["symbol"]
        exigir(dia in pregoes and papel not in pregoes[dia], f"{dia} • barra repetida ou fora da agenda")
        pregoes[dia][papel] = b
    for evento in dados.actions:
        exigir(evento["date"] in pregoes, f"{evento['date']} • evento fora do calendário")
        mudancas[evento["date"]].append(evento)

    trilha = dict(equity=[], decisions=[], orders=[], trades=[], events=[])
    posicao, codigos, marcas, direitos = {}, {}, {}, {}
    sinal, plano = None, {}
    caixa = pico = capital
    for dia, cotadas in pregoes.items():
        fluxo = _eventos(dia, cotadas, mudancas[dia], posicao, codigos, direitos, trilha["events"])
        disponivel = caixa + fluxo
        caixa = _liquidar(sinal, plano, dia, cotadas, posicao, codigos, disponivel, trilha, politica)
        plano = {}
        marcas.update((papel, b["close_cents"]) for papel, b in cotadas.items())
        ativos = sum(q * marcas[papel] for papel, q in posicao.items())
        receber = sum(x["amount_cents"] for x in direitos.values())
        nav = caixa + ativos + receber
        pico = max(pico, nav)
        ausentes = sorted(posicao.keys() - cotadas.keys())
        trilha["equity"].append(dict(
            date=dia, positions=posicao.copy(), stale_symbols=ausentes, cash_cents=caixa,
            cash_before_orders_cents=disponivel, day_inflow_cents=fluxo, securities_cents=ativos,
            receivables_cents=receber, equity_cents=nav, drawdown=(nav-pico)/pico))
        if dia in agenda:
            sinal = dia
            alvos, plano = _plano(cotadas, posicao, nav, lote, taxa, desl)
            trilha["decisions"].append(dict(date=dia, targets=alvos, planned_qty=plano,
                                             blocked_symbols=ausentes, audit=[]))
    _liquidar(sinal, plano, None, {}, posicao, codigos, caixa, trilha, politica)
    trilha.update(positions=posicao, pending_payments=list(direitos.values()))
    trilha["metrics"] = dict(
        initial_equity_cents=capital, final_equity_cents=nav, total_return=(nav-capital)/capital,
        fees_cents=sum(t["fee_cents"] for t in trilha["trades"]),
        slippage_cents=sum(t["slippage_cents"] for t in trilha["trades"]),
        trade_count=len(trilha["trades"]), pending_order_count=len(plano),
        dividends_cents=sum(e["dividend_cents"] for e in trilha["events"]),
        dividends_paid_cents=sum(e.get("paid_cents", 0) for e in trilha["events"]),
        delist_proceeds_cents=sum(e.get("proceeds_cents", 0) for e in trilha["events"]),
        receivables_cents=receber, stale_days=sum(bool(x["stale_symbols"]) for x in trilha["equity"]))
    return trilha


def _unidade(campo):
    k = campo.split(".")[-1]
    if k.endswith(("_cent", "_cents")) or k == "benchmark_equity":
        return "centavos"
    if k in ("benchmark_return", "retorno_ref", "total_return", "drawdown"):
        return "razão"
    if k == "excesso_pp":
        return "pontos percentuais"
    if k.endswith("_qty") or k in ("qty", "positions", "position_after"):
        return "ações"
    if k == "targets":
        return "pb"
    if "date" in k or k == "dia":
        return "data ISO"
    return "valor do campo"


def _diferenca(dia, lado, campo, esperado, recebido, seq=1):
    return dict(dia=dia, seq=seq, lado=lado, campo=campo, unidade=_unidade(campo),
                esperado=esperado, recebido=recebido)


def _igual(x, y):
    if type(x) is float:
        return type(y) in (float, int) and isclose(x, y, rel_tol=1e-12, abs_tol=1e-12)
    if isinstance(x, (dict, list)):
        return sha(x) == sha(y)
    return type(x) is type(y) and x == y


def _primeira(*falhas):
    return min((x for x in falhas if x), key=lambda x: x["dia"] or "", default=None)


def _dia(linha, fim):
    return linha.get("date") or linha.get("signal_date") or fim


def _ver_linhas(camada, esperado, observado, inicio, fim):
    """Compara a ordem física. Uma linha repetida nunca sobrescreve outra."""
    if type(observado) is not list:
        return _diferenca(inicio, "motor", camada, "lista", type(observado).__name__)
    seq = defaultdict(int)
    for x, y in zip_longest(esperado, observado):
        dia = min((_dia(linha, fim) for linha in (x, y) if isinstance(linha, dict)), default=fim)
        seq[dia] += 1
        if type(x) is not dict or type(y) is not dict:
            return _diferenca(dia, "motor", camada, x, y, seq[dia])
        for k in sorted(x.keys() | y.keys()):
            if k not in x or k not in y or not _igual(x[k], y[k]):
                return _diferenca(dia, "motor", camada + "." + k, x.get(k), y.get(k), seq[dia])
    return None


def _ver_livro(trilha, motor):
    inicio, fim = trilha["equity"][0]["date"], trilha["equity"][-1]["date"]
    if type(motor) is not dict:
        return _diferenca(inicio, "motor", "benchmark_ledger", "trilha", None)
    erros = [_ver_linhas(k, trilha[k], motor.get(k), inicio, fim)
             for k in ("events", "orders", "trades", "equity", "decisions", "pending_payments")]
    if not _igual(trilha["positions"], motor.get("positions")):
        erros.append(_diferenca(fim, "motor", "positions", trilha["positions"], motor.get("positions")))
    for k, v in trilha["metrics"].items():
        recebido = motor.get("metrics", {}).get(k)
        if not _igual(v, recebido):
            erros.append(_diferenca(fim, "motor", "metrics." + k, v, recebido))
    return _primeira(*erros)


def _testemunho(dados, r):
    """A leitura das alegações começa após a última decisão independente."""
    trilha = recontar(dados, r["strategy"])
    curva = [dict(dia=x["date"], referencia_cent=x["equity_cents"]) for x in trilha["equity"]]
    revisao = r["review"]
    livro = revisao.get("benchmark_ledger")
    return dict(
        regra=sha(r["strategy"]), curva=curva, metricas=trilha["metrics"],
        livro_sha256=sha(trilha), primeira_livro=_ver_livro(trilha, livro),
        serie_nativa=revisao.get("benchmark_equity"),
        retorno_nativo=revisao.get("benchmark_return"))


def _ver_serie(t):
    curva, serie = t["curva"], t["serie_nativa"]
    if type(serie) is not list:
        return _diferenca(curva[0]["dia"], "motor", "benchmark_equity", "lista", type(serie).__name__)
    for x, y in zip_longest(curva, serie):
        if x is None:
            return _diferenca(curva[-1]["dia"], "motor", "benchmark_equity", None, y)
        if not _igual(x["referencia_cent"], y):
            return _diferenca(x["dia"], "motor", "benchmark_equity", x["referencia_cent"], y)
    retorno = t["metricas"]["total_return"]
    if not _igual(retorno, t["retorno_nativo"]):
        return _diferenca(curva[-1]["dia"], "motor", "benchmark_return", retorno, t["retorno_nativo"])
    return None


def _ver_publicacao(curva, mem, resumo, agregados):
    for x, linha in zip_longest(curva, mem["saldos"]):
        if x is None or linha is None:
            return _diferenca((x or linha)["dia"], "memoria", "saldos.dia",
                              x and x["dia"], linha and linha["dia"])
        for k in ("dia", "referencia_cent"):
            if not _igual(x[k], linha.get(k)):
                return _diferenca(x["dia"], "memoria", "saldos." + k, x[k], linha.get(k))
    for k, v in agregados.items():
        if not _igual(v, resumo.get(k)):
            return _diferenca(curva[-1]["dia"], "resumo", k, v, resumo.get(k))
    return None


def _indicadores(curva, saldos):
    """Confronta o desempenho comum usando o livro da carteira e a cesta recalculada."""
    navs = [x["nav_cent"] for x in saldos]
    refs = [x["referencia_cent"] for x in curva]
    if len(navs) != len(refs):
        return dict(n=0)
    pares = [(p1-p0)/p0 - (r1-r0)/r0 for (p0, p1), (r0, r1)
             in zip(pairwise(navs), pairwise(refs)) if p0 and r0]
    n = len(pares)
    if n != len(refs) - 1 or not n:
        return dict(n=n)
    razao = navs[-1] * refs[0] / (navs[0] * refs[-1]) if refs[-1] else None
    anual = razao**(252/n) - 1 if n >= 42 and all(navs) and all(refs) else None
    return dict(n=n, media_diaria_pb=fsum(pares)*10_000/n,
                acumulado_relativo=razao-1 if razao is not None else None, relativo_anual=anual)


def _resultado(t, mem=None, resumo=None):
    curva, met = t["curva"], t["metricas"]
    falha = _primeira(_ver_serie(t), t["primeira_livro"])
    saida = dict(referencia="Equiponderada", fechamentos=len(curva),
                 negocios=met["trade_count"], pendentes=met["pending_order_count"],
                 final_cent=met["final_equity_cents"], retorno_ref=met["total_return"])
    if mem is not None:
        capital = met["initial_equity_cents"]
        excesso = (mem["saldos"][-1]["nav_cent"] - saida["final_cent"]) * 100 / capital
        esperado = dict(referencia_cent=saida["final_cent"], retorno_ref=saida["retorno_ref"],
                        excesso_pp=excesso)
        falha = _primeira(falha, _ver_publicacao(curva, mem, resumo, esperado))
        saida.update(excesso_pp=excesso, indicadores=_indicadores(curva, mem["saldos"]),
                     curva=curva, evidencia={k: v for k, v in t.items() if k != "curva"})
    if falha:
        detalhe = (f"Referência equiponderada divergente em {falha['dia']}, sequência {falha['seq']}. "
                   f"{falha['lado']} • {falha['campo']} ({falha['unidade']}) "
                   f"esperado {falha['esperado']}, recebido {falha['recebido']}.")
    else:
        detalhe = (f"Referência equiponderada conferida de forma independente em {len(curva)} "
                   f"pregões, com {saida['negocios']} negócios e {saida['pendentes']} pendências.")
    saida.update(estado="FALHOU" if falha else "PASSOU", detalhe=detalhe, primeira=falha)
    return saida


def _lacuna(erro):
    motivo = str(erro)
    try:
        dia = date.fromisoformat(motivo[:10]).isoformat()
    except ValueError:
        dia = None
    return dict(estado="FALHOU", referencia="Equiponderada",
                detalhe=f"Referência equiponderada sem cobertura integral. {motivo}",
                primeira=_diferenca(dia, "base", "cobertura", "integral", motivo),
                fechamentos=0, curva=[], evidencia=None)


_FALHAS = (ValueError, TypeError, KeyError, ArithmeticError, AttributeError, IndexError)


def auditar(dados, r):
    """Controle adversarial apenas da trilha produzida, antes da publicação."""
    try:
        return _resultado(_testemunho(dados, r))
    except _FALHAS as erro:
        return _lacuna(erro)


def _selar(saida, mem, resumo):
    publicacao = [[l.get("dia"), l.get("nav_cent"), l.get("referencia_cent")] for l in mem["saldos"]]
    campos = [resumo.get(k) for k in ("referencia_cent", "retorno_ref", "excesso_pp")]
    return dict(saida, formato="crivo.equiponderada/1",
                vinculo=sha([mem["origem"], mem["regra"], publicacao, campos, saida]))


@medir("referencia.acoes")
def conferir(base, r, mem, resumo):
    """Compara a referência nativa, a projeção publicada e os agregados do relatório."""
    try:
        exigir(base.mercado == "acoes" and base.identidade == mem["origem"], "Origem incompatível")
        testemunho = _testemunho(base.dados, r)
        exigir(testemunho["regra"] == mem["regra"], "Regra da cesta divergente")
        saida = _resultado(testemunho, mem, resumo)
    except _FALHAS as erro:
        saida = _lacuna(erro)
    return _selar(saida, mem, resumo)


def checar(mem, resumo, controle):
    """Valida o laudo offline sem conceder poderes de reprodução ou de revisão."""
    try:
        e = controle["evidencia"]
        if e is None:
            saida = _lacuna(controle["primeira"]["recebido"])
        else:
            curva, met = controle["curva"], e["metricas"]
            calendario = [x["dia"] for x in mem["entradas"] if x["sessao"]]
            exigir(curva and [x["dia"] for x in curva] == calendario and
                   all(type(x["referencia_cent"]) is int and x["referencia_cent"] >= 0 for x in curva),
                   "Curva da referência incompleta")
            capital, final = curva[0]["referencia_cent"], curva[-1]["referencia_cent"]
            exigir(capital == met["initial_equity_cents"] == mem["capital_cent"]
                   and final == met["final_equity_cents"] and e["regra"] == mem["regra"]
                   and _igual((final-capital)/capital, met["total_return"])
                   and len(bytes.fromhex(e["livro_sha256"])) == 32,
                   "Agregados da referência divergentes")
            saida = _resultado(dict(e, curva=curva), mem, resumo)
        exigir(sha(controle) == sha(_selar(saida, mem, resumo)), "Laudo da referência divergente")
        return True
    except _FALHAS as erro:
        raise ValueError(f"Controle da referência equiponderada inválido. {erro}") from erro


def checar_estatisticas(controle, estatisticas):
    """Confronta as estimativas pontuais. A reamostragem não integra o laudo."""
    try:
        indicadores = controle["indicadores"]
        exigir(controle["estado"] == "PASSOU" and estatisticas["n"] == indicadores["n"],
               "Referência sem cobertura ou contagem divergente")
        for grupo, chave in (("aritmetica", "media_diaria_pb"), ("composta", "acumulado_relativo"),
                             ("composta", "relativo_anual")):
            esperado, observado = indicadores.get(chave), estatisticas[grupo].get(chave)
            exigir(esperado is observado is None or (
                esperado is not None and type(observado) in (float, int) and
                isclose(esperado, observado, abs_tol=1e-8, rel_tol=1e-12)),
                f"Indicador divergente em {grupo}.{chave}")
        return True
    except _FALHAS as erro:
        raise ValueError(f"Estatística da referência equiponderada inválida. {erro}") from erro

