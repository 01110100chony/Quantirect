"""Reserva de pesquisa. Recálculo limitado ao corte, inspirado em pesquisa.py de X.

O trecho assinado se limita à trajetória e às entradas elegíveis. A reserva liga
a assinatura ao plano completo e à base. Uma edição do futuro exige outro plano,
mesmo que continue produzindo a mesma assinatura econômica até o corte.
"""
from dataclasses import replace
from datetime import datetime

from crivo import agentes, motor
from crivo.estatistica import resumo
from quantb3.lab import _digest, simulate
from quantb3.review import review

from . import memoria
from .util import exigir, sha


def _documentos(base, corte):
    limite = datetime.fromisoformat(corte + "T20:00:00-03:00")
    return [f for f in base.dados.fundamentals if f["ts"] <= limite]


def _recorte(plano, base, corte):
    codigo = plano["proposta"]["codigo"]
    ir = plano["ir"]
    m = base.dados
    if base.mercado == "acoes":
        m = replace(m, bars=[b for b in m.bars if b["date"] <= corte],
                    fundamentals=_documentos(base, corte),
                    calendar=[d for d in m.calendar if d <= corte],
                    actions=[a for a in m.actions if a["date"] <= corte])
        # Um prefixo pode terminar antes da primeira entrega de fundamentos.
        # A decisão vê leituras ausentes, sem obter documentos de uma data futura.
        contexto = dict(calendar=m.calendar, actions=m.actions)
        n = simulate(ir, m.bars, m.fundamentals, **contexto)
        revisao = review(ir, m.bars, m.fundamentals, n, simulate, **contexto)
        exigir(revisao["ledger_ok"] and len(revisao["benchmark_equity"]) == len(m.calendar),
               "Livro ou referência incompleta no prefixo")
        n.update(strategy=ir, review=revisao)
    else:
        # Mantém os índices absolutos do aquecimento e da publicação retrospectiva.
        # O motor nunca vê taxa ou livro de sessão posterior ao corte.
        k = m.dias.index(corte) + 1
        m = replace(m, dias=m.dias[:k], livros=m.livros[:k], longos=m.longos[:k],
                    taxas=m.taxas[:k], juros=m.juros[:k], divulgado=[m.conhecido(i) for i in range(k)],
                    volume={kv: n for kv, n in m.volume.items() if kv[0] <= corte} if m.volume else None,
                    meta=None)
        fita = plano["mandato"].get("fita")
        if fita is not None:
            # Mesmo atraso mínimo de duas sessões do importador de fita externa.
            fita = dict(fita, sinais=[x for x in fita["sinais"] if x[0] < m.dias[-2]])
        programa = agentes.preparar(codigo, m, fita)
        n = motor.executar(programa, m, fim=corte, liquidar=False)
        n.update(programa=programa, resumo=resumo(n))
    return memoria.construir(replace(base, dados=m), n, codigo, ir)


def _assinatura(m, corte, base):
    camadas = {}
    for k in ("entradas", "decisoes", "negocios", "saldos", "eventos"):
        camadas[k] = [x for x in m[k] if x["dia"] <= corte]
    if m["mercado"] == "acoes":
        # A memória completa agrega documentos por dia civil. Na última sessão
        # use apenas os divulgados até o corte inclusivo das 20h.
        efetivos = _digest(f for f in _documentos(base, corte)
                           if f["ts"].date().isoformat() == corte)
        camadas["entradas"] = [
            dict(x, documentos=efetivos) if x["dia"] == corte else x
            for x in camadas["entradas"]
        ]
    saldo = camadas["saldos"][-1]
    exigir(saldo["dia"] == corte, "Último saldo do prefixo fora do corte")
    direitos = [v for v in camadas["eventos"]
                if v["kind"] == "ADJUSTMENT" and v.get("pay_date") and v["pay_date"] > corte]
    exigir(sum(x["dividend_cents"] for x in direitos) == saldo["receber_cent"],
           "Direitos a receber divergentes no prefixo")
    camadas["tentativas"] = [o for o in m["tentativas"] if o["date"] and o["date"] <= corte]
    # Uma ordem do último sinal é conhecida em termos de ações antigas. A data
    # de tentativa, o ajuste por evento, o preço e o status ainda não o são.
    fila = [dict(dia=o["signal_date"], instrumento=o["symbol"], decisao_id=o["decisao_id"],
                 q=o["planned_qty"] if o["side"] == "BUY" else -o["planned_qty"])
            for o in m["tentativas"] if o["signal_date"] == corte]
    plano = next((d["planejado"] for d in camadas["decisoes"]
                  if d["dia"] == corte and "planejado" in d), {})
    esperado = sorted(plano.items(), key=lambda item: (item[1] > 0, item[0]))
    exigir([(v["instrumento"], v["q"]) for v in fila] == esperado,
           "Fila de compromissos divergente no prefixo")
    camadas["compromissos"] = fila
    digests = {k: sha(v) for k, v in camadas.items()}
    return dict(formato="crivo.prefixo/1", corte=corte, sha256=sha(digests),
                camadas=digests, sessoes=len(camadas["saldos"]), saldo_corte=saldo,
                compromissos=fila, direitos=direitos)


def congelar(plano, base, corte):
    """Usa os mesmos motores, restringindo as sessões antes de qualquer execução."""
    return _assinatura(_recorte(plano, base, corte), corte, base)


def conferir(registro, estudo, corte, *, base=None):
    """O resultado completo deve preservar o trecho já calculado, inclusive o estado na virada."""
    if base is None:
        from .aplicacao import restaurar
        base = restaurar(estudo["plano"])
    atual = _assinatura(estudo["memoria"], corte, base)
    for k, digest in atual["camadas"].items():
        exigir(registro["camadas"].get(k) == digest, f"Divergência no prefixo em {k} até {corte}")
    exigir(sha(registro) == sha(atual), "Estado do prefixo alterado")
    return atual["sha256"]
