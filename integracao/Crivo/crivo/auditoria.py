"""Revisor independente do livro de caixa. Não chama a contabilidade do motor."""

from collections import defaultdict
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from decimal import Decimal as D

from .linguagem import Erro
from .motor import CAPITAL, INICIO


def exigir(ok, msg):
    if not ok:
        raise Erro("Auditoria recusou • " + msg)


def lotes_esperados(p, m, i, dinheiro, lotes, ativo, ultimo):
    """Oráculo Decimal por busca descendente. Sem chamadas ao motor."""
    t = i - p.atraso
    alvo = 0 if ultimo else p.sinal(m.taxas, i)
    v = m.longos[t]
    esperadas = []

    def arred(x, modo):
        return x.quantize(D(1), modo)

    def saldo(caixa, delta, titulo):
        _, a, b = m.livros[i][titulo]
        bruto = arred(
            D(abs(delta) * (a if delta > 0 else b)) / 100,
            ROUND_CEILING if delta > 0 else ROUND_FLOOR,
        )
        return (
            caixa + (-bruto if delta > 0 else bruto) - arred(bruto * p.custo / 10000, ROUND_CEILING)
        )

    if ativo and (not alvo or ativo != v):
        esperadas.append((ativo, -lotes))
        dinheiro = saldo(dinheiro, -lotes, ativo)
        lotes = 0
    if alvo:
        _, a, b = m.livros[i][v]
        montante = dinheiro + arred(D(lotes * b) / 100, ROUND_FLOOR)
        topo = int(arred(montante * alvo / (100 * a), ROUND_FLOOR))
        for n in range(topo, -1, -1):
            novo = saldo(dinheiro, n - lotes, v)
            mark = arred(D(n * b) / 100, ROUND_FLOOR)
            if novo >= 0 and mark * 10000 <= p.limite * (novo + mark):
                if n != lotes:
                    esperadas.append((v, n - lotes))
                break
        else:
            raise Erro("Sem lote elegível")
    return esperadas


def avaliar_livro(p, m, r):
    ordens = defaultdict(list)
    for o in r["ordens"]:
        ordens[o["dia"]].append(o)
    eventos = {s["dia"]: s for s in r["decisoes"]}
    datas = [d for d in m.dias if d >= m.inicio_estudo]
    i0 = len(m.dias) - len(datas)
    exigir([d["dia"] for d in r["dias"]] == datas, "calendário")
    agenda = sorted(set(datas[:: p.passo] + [datas[-1]]))
    exigir([e["dia"] for e in r["decisoes"]] == agenda, "agenda")
    exigir(
        [o["dia"] for o in r["ordens"]] == sorted(o["dia"] for o in r["ordens"]), "ordem de eventos"
    )
    exigir(set(ordens) <= set(agenda), "operação fora da agenda")
    dinheiro = ref = D(CAPITAL)
    lotes = 0
    ativo = None
    for k, d in enumerate(r["dias"]):
        dia = d["dia"]
        i = k + i0
        if k:
            for taxa in m.juros[i]:
                fator = 1 + D(taxa) / 100000000
                dinheiro = (dinheiro * fator).quantize(D(1), ROUND_HALF_UP)
                ref = (ref * fator).quantize(D(1), ROUND_HALF_UP)
        if dia in eventos:
            exigir(all(m.conhecido(j) < dia for j in range(i - p.atraso + 1)), "dado tardio " + dia)
            esperado_lotes = lotes_esperados(p, m, i, dinheiro, lotes, ativo, dia == datas[-1])
            observados = [(o["vencimento"], o["q"]) for o in ordens[dia]]
            exigir(
                esperado_lotes == observados,
                f"lote em {dia}, esperado {esperado_lotes}, recebido {observados}",
            )
        for o in ordens[dia]:
            v, q = o["vencimento"], o["q"]
            exigir(q != 0 and (not ativo or v == ativo), "inventário " + dia)
            a, b = m.livros[i][v][1:]
            preco = a if q > 0 else b
            if q > 0:
                exigir(v == m.longos[i - p.atraso] and eventos[dia]["alvo"] > 0, "compra sem sinal")
            valor = (D(abs(q) * preco) / 100).quantize(
                D(1), ROUND_CEILING if q > 0 else ROUND_FLOOR
            )
            custo = (valor * p.custo / 10000).quantize(D(1), ROUND_CEILING)
            spread = (D(max(0, q) * (a - b)) / 100).quantize(D(1), ROUND_CEILING)
            delta = (-valor if q > 0 else valor) - custo
            dinheiro += delta
            lotes += q
            ativo = v if lotes else None
            exigir(
                (o["pu"], o["fluxo"], o["tarifa"], o["caixa"], o["spread"])
                == (preco, delta, custo, dinheiro, spread)
                and lotes >= 0
                and dinheiro >= 0,
                "liquidação " + dia,
            )
        aplicado = lotes * m.livros[i][ativo][2] // 100 if ativo else 0
        total = dinheiro + aplicado
        exigir(
            (d["caixa"], d["q"], d["titulo"], d["nav"], d["posicao"], d["selic"], d["acima"])
            == (dinheiro, lotes, ativo, total, aplicado, ref, aplicado * 10000 > total * p.limite),
            "marcação " + dia,
        )
        if dia in eventos:
            s = eventos[dia]
            t = i - p.atraso
            esperado = 0 if dia == datas[-1] else p.sinal(m.taxas, i)
            exigir(
                (
                    s["nav"],
                    s["posicao"],
                    s["alvo"],
                    s["fonte"],
                    s["i"],
                    s["taxa"],
                    s["titulo"],
                    s["final"],
                )
                == (
                    total,
                    aplicado,
                    esperado,
                    m.dias[t],
                    i,
                    m.taxas[t],
                    m.longos[t],
                    dia == datas[-1],
                ),
                "sinal " + dia,
            )
            exigir(
                not d["acima"]
                and ((esperado > 0 and ativo == s["titulo"]) or (not esperado and lotes == 0)),
                "posição " + dia,
            )
    exigir(lotes == 0, "posição terminal")
    return dict(saldos=len(datas), ordens=len(r["ordens"]), agenda=len(agenda), divergencias=0)


def embraer():
    # Os carimbos são proxies documentais transcritos, não tempo de ingestão do feed.
    versoes = [("07:30:00", -53400000), ("21:23:46", 675000000)]
    saida = []
    for corte in ("07:00:00", "09:00:00", "22:00:00"):
        elegiveis = [v for t, v in versoes if t <= corte]
        valor = elegiveis[-1] if elegiveis else None
        saida.append(
            dict(
                corte=corte,
                ajustado=valor,
                sinal=None if valor is None else valor > 0,
                sobrescrito=versoes[-1][1] > 0,
            )
        )
    return saida
