"""Vincula a publicação à trilha verificada, por campo, sem chamar simuladores.

O verificador de ordens consome os dados e as ordens originais na sequência
econômica. O verificador de métricas confronta a publicação com a trilha.
A classificação de origem e as decisões do revisor são controles separados.
"""
from .perfil import medir
from collections import defaultdict
from datetime import datetime
from . import juros_lean, metricas_lean, ordens
from .util import exigir, sha, bytes_json


def _conferir(linha, **esperado):
    for campo, valor in esperado.items():
        if campo not in linha or bytes_json(linha[campo]) != bytes_json(valor):
            raise ValueError(f"{linha.get('dia','?')} • {campo} diverge da trilha conferida")


def _pares(mem, camada, trilha):
    linhas = mem[camada]
    exigir(len(linhas) == len(trilha), f"{camada} • quantidade de registros divergente")
    anterior = ""
    seq = 0
    for linha, registro in zip(linhas, trilha, strict=True):
        dia = linha["dia"]
        exigir(dia >= anterior, f"{dia} • {camada} fora da ordem econômica")
        seq = seq + 1 if dia == anterior else 1
        _conferir(linha, seq=seq)
        anterior = dia
        yield linha, registro


def _acoes(m, r, mem):
    from quantb3.lab import _digest

    barras, fatos, eventos = defaultdict(list), defaultdict(list), defaultdict(list)
    for b in m.bars:
        barras[b["date"]].append(b)
    for f in m.fundamentals:
        fatos[f["ts"].date().isoformat()].append(f)
    for ev in m.actions:
        eventos[ev["date"]].append(ev)
    sessao = set(m.calendar)
    dias = sorted(sessao | fatos.keys() | eventos.keys())
    for linha, d in _pares(mem, "entradas", dias):
        _conferir(linha, dia=d, sessao=d in sessao, barras=_digest(barras[d]),
                  eventos=_digest(eventos[d]), documentos=_digest(fatos[d]))
    for linha, d in _pares(mem, "decisoes", r["decisions"]):
        dia = d["date"]
        corte = dia+"T20:00:00-03:00"
        _conferir(linha, dia=dia, corte=corte, alvos_pb=d["targets"], planejado=d["planned_qty"],
                  bloqueios=d["blocked_symbols"], leituras=d["audit"])
        for leitura in d["audit"]:
            for entrada in leitura.get("inputs", {}).values():
                sessao_leitura = entrada.get("session")
                if sessao_leitura is None:
                    exigir(entrada.get("reading") is None and not entrada.get("available_at"),
                           f"{dia} • leitura material sem sessão")
                    continue
                exigir(sessao_leitura <= dia, f"{dia} • sessão futura no sinal")
                instante = entrada.get("available_at")
                if instante:
                    limite = datetime.fromisoformat(sessao_leitura+"T20:00:00-03:00")
                    exigir(datetime.fromisoformat(instante) <= limite,
                           f"{dia} • documento ainda indisponível no corte")
    for linha, o in _pares(mem, "tentativas", r["orders"]):
        _conferir(linha, dia=o["date"] or o["signal_date"], **o)
    for linha, e in _pares(mem, "eventos", r["events"]):
        _conferir(linha, dia=e["date"], **e)
    for linha, t in _pares(mem, "negocios", r["trades"]):
        q = t["qty"] * (1 if t["side"]=="BUY" else -1)
        _conferir(linha, dia=t["date"], sinal=t["signal_date"], instrumento=t["symbol"],
                  q=q, pu_cent=t["price_cents"], tarifa_cent=t["fee_cents"],
                  caixa_cent=t["cash_after_cents"], fluxo_cent=-q*t["price_cents"]-t["fee_cents"],
                  deslizamento_cent=t["slippage_cents"])
    ref = r["review"].get("benchmark_equity", [])
    for i, (linha, s) in enumerate(_pares(mem, "saldos", r["equity"])):
        _conferir(linha, dia=s["date"], caixa_cent=s["cash_cents"], posicoes=s["positions"],
                  posicao_cent=s["securities_cents"], receber_cent=s["receivables_cents"],
                  nav_cent=s["equity_cents"], referencia_cent=ref[i] if i < len(ref) else None,
                  defasados=s["stale_symbols"])
    return r["metrics"]


def _juros(m, r, mem):
    p = r["programa"]
    exigir(not mem["tentativas"] and not mem["eventos"], "Evento de juros sem cobertura")
    for i, (linha, d) in enumerate(_pares(mem, "entradas", m.dias)):
        volumes = {v:m.volume.get((d,v)) for v in m.livros[i]} if m.volume else None
        _conferir(linha, dia=d, titulo=m.longos[i], taxa_pb=m.taxas[i], conhecida=m.conhecido(i),
                  livro_sha256=sha(m.livros[i]), juros_1e8=m.juros[i], volume=volumes)
    for linha, d in _pares(mem, "decisoes", r["decisoes"]):
        j = d["i"] - p.atraso
        exigir(j >= max(x.janela for x in p.regras), "Aquecimento insuficiente no corte")
        _conferir(linha, dia=d["dia"], fonte=m.dias[j], disponivel=m.conhecido(j), taxa_pb=m.taxas[j],
                  instrumento=d["titulo"], alvo_pb=d["alvo"], liquidacao=d["final"])
    for linha, t in _pares(mem, "negocios", r["ordens"]):
        _conferir(linha, dia=t["dia"], instrumento=t["vencimento"], q=t["q"], pu_cent=t["pu"],
                  tarifa_cent=t["tarifa"], caixa_cent=t["caixa"], fluxo_cent=t["fluxo"],
                  spread_cent=t["spread"])
    for linha, s in _pares(mem, "saldos", r["dias"]):
        _conferir(linha, dia=s["dia"], caixa_cent=s["caixa"], posicao_cent=s["posicao"],
                  receber_cent=0, nav_cent=s["nav"], referencia_cent=s["selic"],
                  posicoes={s["titulo"]:s["q"]} if s["titulo"] else {})
    publicado = dict(r["resumo"])
    if m.benchmark == "CDI" and "selic_cent" in publicado:
        publicado["cdi_cent"] = publicado.pop("selic_cent")
        publicado["retorno_cdi"] = publicado.pop("retorno_selic")
    return publicado


@medir("publicacao.confrontar")
def confrontar(base, r, mem):
    """Confere os campos econômicos comuns, sem inferir o significado de extensões."""
    a = base.mercado == "acoes"
    ir = r["strategy"] if a else r["programa"].ir()
    _conferir(mem, formato="crivo.memoria/2", mercado=base.mercado, origem=base.identidade,
              regra=sha(ir), classe=base.origem["classe"], unidade_q=1 if a else 100,
              moeda="BRL", capital_cent=ir["cash_cents"] if a else 10_000_000,
              referencia="Equiponderada" if a else base.dados.benchmark)
    publicados = (_acoes if a else _juros)(base.dados, r, mem)
    exigir(len(mem["metricas"])==1, "O resumo requer uma publicação")
    _conferir(mem["metricas"][0], dia=mem["saldos"][-1]["dia"], seq=1, **publicados)
    return publicados


@medir("controles.complemento")
def verificar(base, r, mem, prova, lean):
    """Conserva pendência de ferramenta, divergência observada e êxito como estados distintos."""
    a = base.mercado=="acoes"
    saida = dict(estado="NAO_EXECUTADO", detalhe="", tipo="CONFERENCIA_FINITA",
                 premissas=["ingestão e procedência", "calendário e corte",
                            "vínculo de símbolos e eventos", "decisões externas, quando presentes"],
                 limites=["equivalência universal Python e Lean", "autenticidade externa",
                          "intenção do solicitante", "eficácia econômica"])
    try:
        executar = bool(lean and prova["estado"]=="PASSOU")
        publicados = confrontar(base, r, mem)
        saida["vinculo"] = dict(estado="PASSOU", memoria_sha256=sha(mem), sessoes=len(mem["saldos"]))
        auditoria = ordens.auditar_acoes(r, base.dados, executar) if a else ordens.auditar_juros(
            r, base.dados, r["programa"], executar)
        saida["ordens"] = auditoria
        if prova["estado"]=="FALHOU":
            raise ValueError("O replay nativo recusou a execução")
        if not executar:
            saida["detalhe"] = "Trilha conferida em Python. Verificação Lean pendente."
            return saida
        met = metricas_lean.verificar(r) if a else juros_lean.verificar(
            base.dados, r["programa"], r, publicados)
        saida["metricas"] = met
        exigir(met["estado"]==auditoria["lean"]["estado"]=="PASSOU","Conferência Lean incompleta")
        saida["indefinidas"] = [k for k,v in met["campos"].items() if v["estado"]!="PASSOU"]
        saida.update(estado="PASSOU", detalhe=f"{len(mem['saldos'])} fechamentos, "
                     f"{auditoria['negocios']} negócios e {len(met['campos'])} campos de métricas conferidos.")
    except (OSError, KeyError, ValueError, IndexError, TypeError, ArithmeticError, AttributeError) as erro:
        saida.update(estado="FALHOU", detalhe=f"Recusa do verificador complementar • {erro}")
    return saida
