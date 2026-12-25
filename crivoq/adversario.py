"""Revisor adversarial determinístico. Atua sobre cópias de resultados locais.

Uma adulteração testa a capacidade do controle. Um cenário é outra simulação.
Nenhum dos dois altera o estudo original ou autoriza execução de ordens.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import groupby

from .mandato import caixa_rotacao, dimensionar_compras, exigir
from .risco_metricas import barras_por_data, comparar, recalcular

_FALHAS = (ValueError, KeyError, IndexError, TypeError, ArithmeticError)


def _livro_acoes(dados, r, barras):
    from quantb3.review import _ledger

    dias = list(barras)
    exigir(
        [x["date"] for x in r["equity"]] == dias,
        "Calendário de posições incompleto ou em ordem incorreta",
    )
    proxima = dict(zip(dias, dias[1:] + [None]))
    # A identidade é (pregão do sinal, símbolo). QuantB3 tenta uma única vez.
    esperadas = []
    for decisao in r["decisions"]:
        d = decisao["date"]
        for s, q in sorted(decisao["planned_qty"].items(), key=lambda x: (x[1] > 0, x[0])):
            esperadas.append((d, s, "BUY" if q > 0 else "SELL", abs(q), proxima[d]))
    exigir(
        esperadas
        == [
            (o["signal_date"], o["symbol"], o["side"], o["planned_qty"], o["date"]) for o in r["orders"]
        ],
        "Vínculo ou sequência entre plano e tentativa divergente",
    )
    concretas = [
        (o["signal_date"], o["symbol"], o["side"], o["filled_qty"], o["date"])
        for o in r["orders"]
        if o["filled_qty"]
    ]
    exigir(
        concretas
        == [(t["signal_date"], t["symbol"], t["side"], t["qty"], t["date"]) for t in r["trades"]],
        "Vínculo ou sequência entre tentativa e negócio divergente",
    )
    for t in r["trades"]:
        exigir(
            t["cash_after_cents"] >= 0 and t["qty"] > 0 and t["qty"] % r["strategy"]["lot"] == 0,
            f"{t['date']} • Cobertura ou lote inválido",
        )
    # O razão do QuantB3 0.2.0 é um segundo controle, independente de engine.run.
    _ledger(r["strategy"], barras, dias, r, dados.actions)
    return {
        "modo": "PLANO_NO_FECHAMENTO",
        "decisoes": len(r["decisions"]),
        "tentativas": sum(o["date"] is not None for o in r["orders"]),
        "pendentes": sum(o["date"] is None for o in r["orders"]),
        "negocios": len(r["trades"]),
        "sessoes": len(dias),
        "tratamento": "REGISTRAR",
        "regra": "Tentativa única na sessão seguinte, vendas antes de compras",
        "emissor": "NAO_EXECUTADO",
    }


def _livro_juros(dados, r):
    from crivo.auditoria import avaliar_livro

    conferir = avaliar_livro(r["programa"], dados, r)
    return {
        "modo": "RECONSTRUCAO_HISTORICA",
        "decisoes": conferir["agenda"],
        "tentativas": None,
        "pendentes": None,
        "negocios": conferir["ordens"],
        "sessoes": conferir["saldos"],
        "comprometido_em": None,
        "regra": "Ordem da fonte e saldo após cada fluxo. Horário de compromisso desconhecido.",
    }


def _abertura(r, barras):
    """Verifica cada papel após o conjunto de negócios da abertura.

    O QuantB3 negocia apenas na abertura. Reprecificamos as posições finais
    com as aberturas, sem usar o preço de fechamento como substituto.
    """
    teto = r["strategy"]["cap_bps"]
    operacoes = {dia: list(itens) for dia, itens in groupby(r["trades"], lambda t: t["date"])}
    decisoes = {x["date"]: x for x in r["decisions"]}
    divergencias = []
    faltantes = 0
    for p in r["equity"]:
        dia = p["date"]
        if dia not in operacoes:
            continue
        linhas = operacoes[dia]
        cotacoes = barras[dia]
        if any(s not in cotacoes for s in p["positions"]):
            faltantes += 1
            continue
        valores = {s: q * cotacoes[s]["open_cents"] for s, q in p["positions"].items()}
        nav = sum(valores.values()) + p["cash_cents"] + p["receivables_cents"]
        for s, valor in valores.items():
            if valor * 10000 <= teto * nav:
                continue
            t = next((t for t in linhas if t["symbol"] == s), None)
            d = decisoes[t["signal_date"]] if t else None
            detalhe = {
                "dia": dia,
                "papel": s,
                "valor_cent": valor,
                "nav_cent": nav,
                "teto_pb": teto,
                "alvo_pb": d["targets"].get(s, 0) if d else None,
                "q": p["positions"][s],
                "realizado_pb": round(valor * 10000 / nav, 6),
                "tratamento": "REGISTRAR",
                "alternativa_anterior_ao_compromisso": None,
            }
            # Cálculo isolado se há somente uma compra e preço igual à marca.
            # Identidade do emissor não inferida. Só a restrição por ativo se aplica.
            if (
                t
                and t["side"] == "BUY"
                and t["qty"] == p["positions"][s]
                and t["price_cents"] == t["open_cents"]
                and len(linhas) == 1
                and len(valores) == 1
            ):
                sim = dimensionar_compras(
                    [
                        {
                            "instrumento": s,
                            "emissor": None,
                            "q": t["qty"],
                            "pu_cent": t["open_cents"],
                            "lote": r["strategy"]["lot"],
                        }
                    ],
                    nav_cent=nav + t["fee_cents"],
                    caixa_cent=p["cash_before_orders_cents"],
                    teto_pb=teto,
                    escopo="INSTRUMENTO",
                    tarifa_pb=r["strategy"]["fee_bps"],
                )
                detalhe["alternativa_anterior_ao_compromisso"] = sim["reservas"][0]
            divergencias.append(detalhe)
    return {
        "sessoes_com_negocio": len(operacoes),
        "sessoes_sem_marca": faltantes,
        "ocorrencias_papel_dia": len(divergencias),
        "primeira": divergencias[0] if divergencias else None,
        "escopo": "INSTRUMENTO",
        "emissor": "NAO_EXECUTADO",
    }


def _mutar_metricas(acoes, publicado, esperado, n):
    campos = (
        (
            ("volatility_annualized", "Trocar a volatilidade"),
            ("turnover", "Alterar o giro bruto"),
            ("initial_equity_cents", "Alterar o capital inicial"),
            ("stale_days", "Alterar dias com preço antigo"),
            ("pending_order_count", "Acrescentar uma pendência"),
        )
        if acoes
        else (
            ("final_cent", "Acrescentar R$ 0,01 ao patrimônio final"),
            ("tarifa_cent", "Acrescentar R$ 0,01 às tarifas"),
            ("ordens", "Acrescentar uma operação"),
            ("drawdown", "Alterar a pior queda"),
        )
    )
    saida = []
    for k, nome in campos:
        original = publicado[k]
        trocado = (
            0.0
            if k == "volatility_annualized" and original not in (0, None)
            else 1.0
            if original is None
            else original + 1
        )
        fake = {**publicado, k: trocado}
        detectados = [m["campo"] for m in comparar(fake, esperado, n) if m["estado"] == "FALHOU"]
        ok = detectados == [k]
        saida.append(
            {
                "nome": nome,
                "campo": k,
                "antes": original,
                "depois": trocado,
                "controle": "RECALCULO_INDEPENDENTE",
                "estado": "DETECTADA" if ok else "ESCAPOU",
                "detalhe": "Divergência isolada no recálculo da métrica."
                if ok
                else "Verificar controle de métricas.",
            }
        )
    return saida


def _centavo(acoes, r):
    itens = r["equity"] if acoes else r["dias"]
    k = "equity_cents" if acoes else "nav"
    data = "date" if acoes else "dia"
    ocupados = (
        {x[data] for chave in ("trades", "orders", "decisions", "events") for x in r[chave]}
        if acoes
        else {x[data] for chave in ("ordens", "decisoes") for x in r[chave]}
    )

    # Recalcula cada linha. A mutação altera apenas a cópia da linha indicada.
    def erro(linhas):
        for x in linhas:
            total = (
                x["cash_cents"] + x["securities_cents"] + x["receivables_cents"]
                if acoes
                else x["caixa"] + x["posicao"]
            )
            if total != x[k]:
                return x[data]
        return None

    livres = [x for x in itens if x[data] not in ocupados]
    mantidas = [x for x in livres if x["positions" if acoes else "q"]]
    alvo = (mantidas or livres or itens)[-1]
    mutante = [{**x, k: x[k] + 1} if x is alvo else x for x in itens]
    ok = erro(itens) is None and erro(mutante) == alvo[data]
    nome = "Acrescentar R$ 0,01 em dia sem operação" if livres else "Acrescentar R$ 0,01 ao fechamento"
    return {
        "nome": nome,
        "controle": "SOMA_DO_PATRIMONIO",
        "campo": k,
        "dia": alvo[data],
        "estado": "DETECTADA" if ok else "ESCAPOU",
        "antes": alvo[k],
        "depois": alvo[k] + 1,
        "detalhe": f"{alvo[data]} • A soma de caixa, posição e direitos difere do patrimônio declarado.",
    }


def _rotacao(r):
    # A inversão deliberada mantém fluxos e não recalcula tamanhos.
    for dia, bloco in groupby(r["ordens"], lambda o: o["dia"]):
        linhas = list(bloco)
        if len(linhas) < 2:
            continue
        inicial = linhas[0]["caixa"] - linhas[0]["fluxo"]
        base = caixa_rotacao(linhas, inicial)
        teste = caixa_rotacao(list(reversed(linhas)), inicial)
        if teste["primeira_falha"] is None:
            continue
        ok = base["estado"] == "PASSOU" and base["saldos_cent"][-1] == teste["saldos_cent"][-1]
        return {
            "nome": "Inverter a sequência de negócios",
            "campo": "caixa",
            "controle": "CAIXA_INTERMEDIARIO",
            "estado": "DETECTADA" if ok else "ESCAPOU",
            "dia": dia,
            "antes": base,
            "depois": teste,
            "detalhe": f"{dia} • A inversão causa saldo negativo intermediário e mantém o mesmo fechamento.",
        }
    return {
        "nome": "Inverter a sequência de negócios",
        "campo": "caixa",
        "controle": "CAIXA_INTERMEDIARIO",
        "estado": "NAO_EXECUTADO",
        "detalhe": "Nenhuma rotação gera déficit com a inversão dos fluxos.",
    }


def _pagamentos(dados, r, barras):
    """Somente a linha de pagamento muda. O saldo de encerramento fica intacto."""
    original = r["events"]
    indice = next((i for i,e in enumerate(original) if e["kind"] == "PAYMENT"), None)
    if indice is None:
        return []
    pagamento = original[indice]
    dias = list(barras)
    data = pagamento["date"]
    anterior = dias[dias.index(data)-1]
    alteracoes = [
        ("Duplicar", [*original[:indice], pagamento, *original[indice:]]),
        ("Adiantar", [*original[:indice], {**pagamento,"date":anterior}, *original[indice+1:]]),
        ("Omitir", [*original[:indice], *original[indice+1:]]),
    ]
    observacoes = []
    for nome, lista in alteracoes:
        try:
            _livro_acoes(dados,{**r,"events":lista},barras)
        except ValueError as erro:
            ok = "Eventos ou posições finais divergentes" in str(erro)
            motivo = str(erro)
        else:
            ok = False
            motivo = "O revisor aceitou o evento inconsistente."
        observacoes.append(dict(nome=nome+" pagamento", campo="events", dia=data,
                                controle="DIREITO_A_RECEBER", estado="DETECTADA" if ok else "ESCAPOU",
                                papel=pagamento["symbol"], data_ex=pagamento["ex_date"],
                                pago_cent=pagamento["paid_cents"], detalhe=motivo))
    return observacoes


def _futuro(acoes, dados, r):
    """Teste metamórfico. Retirar documentos futuros ou alterar apenas taxas futuras.

    O valor de referência é o prefixo original do estudo. Esta etapa não verifica
    a fórmula do motor e fica separada da recontagem do livro.
    """
    from datetime import datetime
    from .util import sha
    if r.get("sinal_externo"):
        return dict(estado="NAO_EXECUTADO", detalhe="O sinal externo não permite testar a sua origem.")
    try:
        if acoes:
            from quantb3.lab import simulate
            dias = [x["date"] for x in r["equity"]]
            if len(dias) < 2:
                return dict(estado="NAO_EXECUTADO", detalhe="Exige duas sessões.")
            # Preferir o instante anterior à última revisão durante a janela.
            datas = [datetime.fromisoformat(d + "T20:00:00-03:00") for d in dias]
            revisoes = [f["ts"] for f in dados.fundamentals if datas[0] < f["ts"] <= datas[-1]]
            idx = next(i for i,t in enumerate(datas) if t >= max(revisoes))-1 if revisoes else (len(dias)-1)//2
            corte = dias[idx]
            if revisoes:
                fatos = [f for f in dados.fundamentals if f["ts"] <= datas[idx]]
                barras = dados.bars
                n = len(dados.fundamentals)-len(fatos)
                metodo = "Remover toda publicação posterior ao corte"
            else:
                fatos = dados.fundamentals
                barras = [dict(b, close_cents=b["close_cents"]+1) if b["date"]>corte else b
                          for b in dados.bars]
                n = sum(b["date"]>corte for b in dados.bars)
                metodo = "Somar um centavo aos fechamentos futuros"
            outro = simulate(r["strategy"], barras, fatos, dados.calendar, dados.actions)
            campos = ("decisions","trades","events","equity")
            chave = "date"
        else:
            from crivo.motor import executar
            dias = [x["dia"] for x in r["dias"]]
            corte = dias[(len(dias)-1)//2]
            taxas = [v + int(d > corte) for d,v in zip(dados.dias,dados.taxas,strict=True)]
            n = sum(d > corte for d in dados.dias)
            metodo = "Elevar um pb na série de sinal após o corte, mantendo os PUs"
            outro = executar(r["programa"], replace(dados,taxas=taxas),
                             inicio=dias[0],fim=dias[-1])
            campos = ("decisoes","ordens","dias")
            chave = "dia"
        def prefixo(trilha):
            return {k:[x for x in trilha[k] if x[chave] <= corte] for k in campos}
        a,b = map(prefixo,(r,outro))
        divergencia = next((k for k in campos if a[k]!=b[k]),None)
        return dict(estado="DIVERGENTE" if divergencia else "PASSOU" if n else "NAO_EXECUTADO",
                    corte=corte, alterados=n, detalhe=metodo, primeira_camada=divergencia,
                    prefixo_sha256=sha(a), contrafactual_sha256=sha(b))
    except _FALHAS as e:
        return dict(estado="INCONCLUSIVO", detalhe=f"Perturbação inviável. {e}")


def _cenarios(acoes, dados, r):
    """Uma alteração por vez. Perturbações descritivas, com a mesma janela."""
    saida = []
    if acoes:
        from quantb3.lab import simulate

        s = r["strategy"]
        capital = s["cash_cents"]
        fim = r["equity"][-1]["equity_cents"]

        def simular(*, barras=None, **opcoes):
            outra = simulate(
                {**s, **opcoes},
                dados.bars if barras is None else barras,
                dados.fundamentals,
                calendar=dados.calendar,
                actions=dados.actions,
            )
            return outra["equity"][-1]["equity_cents"]
    else:
        from crivo.motor import CAPITAL, executar

        capital = CAPITAL
        p = r["programa"]
        fim = r["dias"][-1]["nav"]

        def simular(*, fase=0, **opcoes):
            outra = executar(
                replace(p, **opcoes),
                dados,
                inicio=r["dias"][0]["dia"],
                fim=r["dias"][-1]["dia"],
                fase=fase,
            )
            return outra["dias"][-1]["nav"]

    def medir(nome, detalhe, **opcoes):
        try:
            final = simular(**opcoes)
        except _FALHAS as exc:
            saida.append(
                {
                    "nome": nome,
                    "estado": "NAO_EXECUTADO",
                    "detalhe": str(exc),
                    "valor_final_cent": None,
                    "impacto_cent": None,
                    "retorno": None,
                }
            )
        else:
            saida.append(
                {
                    "nome": nome,
                    "estado": "SIMULADO",
                    "detalhe": detalhe,
                    "valor_final_cent": final,
                    "impacto_cent": final - fim,
                    "retorno": (final - capital) / capital,
                }
            )

    if acoes and r.get("sinal_externo"):
        return [
            {
                "nome": "Sensibilidade da carteira",
                "estado": "NAO_EXECUTADO",
                "detalhe": "Sinal externo sem autorização para recalcular a hipótese.",
                "valor_final_cent": None,
                "impacto_cent": None,
                "retorno": None,
            }
        ]
    custo = s["fee_bps"] if acoes else p.custo
    limite = 500 if acoes else 100
    novo = min(limite, custo + 10) if custo < limite else custo - 10
    medir(
        f"Tarifa de {novo} pb",
        f"A tarifa passa de {custo} para {novo} pontos-base por lado.",
        **{"fee_bps" if acoes else "custo": novo},
    )
    if acoes:
        slip = s["slippage_bps"]
        novo = min(500, slip + 10) if slip < 500 else slip - 10
        medir(
            f"Deslizamento de {novo} pb",
            f"O deslizamento passa de {slip} para {novo} pontos-base.",
            slippage_bps=novo,
        )
        primeira = next((t for t in r["trades"] if t["side"] == "BUY"), None)
        if primeira:
            ativo, dia = primeira["symbol"], primeira["date"]
            barras = [
                {**b, "open_cents": max(b["open_cents"] + 1, (b["open_cents"] * 103 + 50) // 100)}
                if (b["symbol"], b["date"]) == (ativo, dia)
                else b
                for b in dados.bars
            ]
            medir(
                "Primeira compra mais cara",
                f"{dia} • Abertura de {ativo} elevada em 3%, com aumento mínimo de um centavo. Fechamento preservado.",
                barras=barras,
            )
    else:
        if p.passo > 1:
            medir(
                "Agenda deslocada",
                "A primeira decisão passa para a sessão seguinte. As observações são preservadas.",
                fase=1,
            )
        atraso = p.atraso + 1 if p.atraso < 20 else 19
        medir(
            f"Sinal com atraso de {atraso} sessões",
            f"A defasagem passa de {p.atraso} para {atraso}. A agenda é mantida.",
            atraso=atraso,
        )
    return saida


def _alertas(acoes, exposicao, abertura, cenarios, dados, r):
    alertas = []
    if exposicao["dias_acima"]:
        tipo = "limite do alvo por papel" if acoes else "limite entre rebalanceamentos"
        pico = f"{exposicao['pico_pb'] / 100:.2f}".replace(".", ",")
        alertas.append(
            f"Exposição superior ao {tipo} em {exposicao['dias_acima']} fechamentos. "
            f"Pico de {pico}% em {exposicao['dia_pico']}."
        )
    if acoes:
        if abertura["primeira"]:
            a = abertura["primeira"]
            alertas.append(
                f"{a['dia']} • Posição em {a['papel']} acima do teto de alvo na abertura. "
                "A execução original foi preservada."
            )
        if abertura["sessoes_sem_marca"]:
            alertas.append(
                f"{abertura['sessoes_sem_marca']} aberturas com negócio sem preço para toda a carteira."
            )
        if exposicao["dias_marca_antiga"]:
            alertas.append(f"{exposicao['dias_marca_antiga']} fechamentos com marca antiga na carteira.")
        if r["metrics"]["pending_order_count"]:
            alertas.append("O estudo terminou com planos de ordens pendentes.")
        if len(r["equity"]) < 30:
            alertas.append("Menos de 30 sessões. Amostra curta para discutir estabilidade.")
        base = r["strategy"]["cash_cents"]
        ref = r.get("review", {}).get("benchmark_return")
        retorno = (r["equity"][-1]["equity_cents"] - base) / base
    else:
        from crivo.motor import CAPITAL

        base = CAPITAL
        ref = (r["dias"][-1]["selic"] - base) / base
        retorno = (r["dias"][-1]["nav"] - base) / base
        if dados.volume and r["ordens"]:
            excessos = [
                o["dia"] for o in r["ordens"] if abs(o["q"]) > dados.volume[o["dia"], o["vencimento"]]
            ]
            if excessos:
                alertas.append(
                    f"Quantidade acima de 1% do volume diário em {len(excessos)} negócios. Primeiro em {excessos[0]}."
                )
    if ref is None:
        alertas.append("Referência de desempenho indisponível.")
    elif retorno <= ref:
        alertas.append("O retorno do estudo não superou o da referência na amostra.")
    elif any(x["estado"] == "SIMULADO" and x["retorno"] <= ref for x in cenarios):
        alertas.append("Ao menos um cenário elimina a vantagem sobre a referência original.")
    return alertas


def auditar(mercado, dados, resultado):
    """Confronta métricas, aplica mutações isoladas e executa cenários descritivos.

    A situação deste revisor não diz se uma regra é lucrativa ou se tem prova formal.
    """
    exigir(mercado in {"acoes", "ltn", "tesouro"}, "Mercado desconhecido")
    acoes = mercado == "acoes"
    r = resultado
    saida = {
        "estado": "FALHOU",
        "detalhe": "",
        "metricas": [],
        "mutacoes": [],
        "alertas": [],
        "cenarios": [],
        "exposicao": {"teto_pb": None, "pico_pb": None, "dias_acima": None, "primeira_data": None},
        "abertura": None,
        "vinculos": None,
        "agente": "Crivo adversarial 0.4.0a2",
        "envio_ordens": False,
    }
    try:
        if acoes:
            barras = barras_por_data(dados)
            publicado = r.get("metrics", {})
            n = len(r["equity"])
        else:
            from crivo.estatistica import resumo

            barras = None
            publicado = r["resumo"] if "resumo" in r else resumo(r)
            n = len(r["dias"])
        exigir(isinstance(publicado, dict), "Conjunto de métricas ausente")
        esperado, exposicao = recalcular(mercado, dados, r, barras=barras)
        metricas = comparar(publicado, esperado, n)
        if not acoes and dados.benchmark=="CDI":
            for item in metricas:
                item["campo"] = {"selic_cent":"cdi_cent","retorno_selic":"retorno_cdi"}.get(
                    item["campo"],item["campo"])
        saida.update(metricas=metricas, exposicao=exposicao)
        divergentes = [x["campo"] for x in metricas if x["estado"] == "FALHOU"]
        exigir(not divergentes, "Métricas divergentes ou ausentes • " + ", ".join(divergentes))
        vinculos = _livro_acoes(dados, r, barras) if acoes else _livro_juros(dados, r)
        abertura = _abertura(r, barras) if acoes else None
        saida.update(vinculos=vinculos, abertura=abertura)
        mutacoes = _mutar_metricas(acoes, publicado, esperado, n)
        mutacoes.append(_centavo(acoes, r))
        if acoes:
            mutacoes.extend(_pagamentos(dados,r,barras))
        else:
            mutacoes.append(_rotacao(r))
        saida["mutacoes"] = mutacoes
        exigir(
            not any(m["estado"] == "ESCAPOU" for m in mutacoes),
            "Uma mutação escapou ao controle previsto",
        )
        futuro = _futuro(acoes, dados, r)
        saida["causalidade"] = futuro
        exigir(futuro["estado"]!="DIVERGENTE", "O prefixo muda quando somente o futuro é alterado")
        cenarios = _cenarios(acoes, dados, r)
        alertas = _alertas(acoes, exposicao, abertura, cenarios, dados, r)
        if futuro["estado"]!="PASSOU":
            alertas.append("Causalidade não testada por perturbação. "+futuro["detalhe"])
        if acoes:
            from . import equiponderada
            ref = equiponderada.auditar(dados,r)
            saida["referencia"]=ref
            exigir(ref["estado"]=="PASSOU",ref["detalhe"])
        feitas = sum(m["estado"] == "DETECTADA" for m in mutacoes)
        conferidas = sum(m["estado"] == "PASSOU" for m in metricas)
        detalhe = (
            f"{conferidas} de {len(metricas)} métricas conferidas e {feitas} alterações detectadas. "
            "A avaliação econômica é separada."
        )
        saida.update(
            estado="PASSOU" if conferidas == len(metricas) else "INCONCLUSIVO",
            detalhe=detalhe,
            alertas=alertas,
            cenarios=cenarios,
        )
    except _FALHAS as exc:
        saida["detalhe"] = str(exc) or type(exc).__name__
    return saida
