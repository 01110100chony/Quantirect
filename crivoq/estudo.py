"""Uma chamada para os dois domínios. Artefatos verificáveis ficam separados do julgamento."""

from .perfil import medir, etapa
from decimal import Context, Decimal, ROUND_HALF_EVEN
import random
import shutil
from statistics import mean
from threading import Lock

from crivo import agentes, formal
from crivo.auditoria import avaliar_livro
from crivo.motor import executar
from crivo.estatistica import resumo
from quantb3 import proof, replay, settlement
from quantb3.lab import experiment, simulate

from . import __version__
from . import fontes, livro
from .memoria import construir
from .util import exigir, sha
from .conversa import confirmar

_LEAN = Lock()


@medir("estatistica.intervalo")
def _intervalo(rows):
    """Bootstrap circular dos log-retornos relativos. Um resultado descritivo na amostra."""
    n = len(rows) - 1
    if n < 42 or any(not x["nav_cent"] or not x["referencia_cent"] for x in rows):
        return dict(
            estado="INCONCLUSIVO",
            n=max(0, n),
            motivo="Exige 42 retornos pareados e patrimônios positivos.",
        )
    # ln/exp do libm podem divergir por 1 ulp entre plataformas. Ambos
    # entram no ID do estudo. Use o mesmo arredondamento nos dois extremos
    # e preserve o algoritmo de amostragem em binário de dupla precisão.
    ctx = Context(prec=34, rounding=ROUND_HALF_EVEN)
    def expm1(x):
        return float(ctx.subtract(ctx.exp(Decimal.from_float(x)), Decimal(1)))
    valores = [float(ctx.ln(ctx.divide(Decimal(x["nav_cent"]), Decimal(x["referencia_cent"])))) for x in rows]
    dif = [y - x for x, y in zip(valores, valores[1:])]
    rng = random.Random(1729)
    replicas = 1000
    longo = dif * 2
    sims = []
    for _ in range(replicas):
        total = 0
        for offset in range(0, n, 21):
            i = rng.randrange(n)
            total += sum(longo[i : i + min(n - offset, 21)])
        sims.append(total * 252 / n)  # exp monotônica, basta transformar os quantis
    sims.sort()
    return dict(
        estado="DESCRITIVO",
        n=n,
        bloco=21,
        replicas=replicas,
        semente=1729,
        relativo_anual=expm1(252 * mean(dif)),
        p025=expm1(sims[25]),
        p975=expm1(sims[974]),
        motivo="Razão anualizada entre carteira e referência. Reamostragem circular em blocos de 21 pregões. Sem correção por seleção da regra.",
    )


@medir("controles.lean")
def _lean(mercado, m, r, pedido):
    if not pedido or not shutil.which("lean") or mercado == "acoes" and not proof.available():
        return dict(
            estado="NAO_EXECUTADO",
            detalhe="Exploração sem Lean."
            if not pedido
            else "Lean ou Lake indisponível. Conferência formal pendente.",
        )
    passos = {}
    try:
        with _LEAN:
            if mercado != "acoes":
                with etapa("lean.juros"):
                    res = formal.verificar(r["programa"], m, r)
                return dict(
                    **{**res, "estado": "PASSOU"},
                    detalhe=f"{res['teoremas']} teoremas e {res['sessoes']} fechamentos conferidos em Lean.",
                )
            s = r["source"]
            with etapa("lean.modelo"):
                passos["modelo"] = proof.verify(s)
            with etapa("lean.sinais"):
                passos["sinais"] = replay.compare(
                    s, m.bars, m.fundamentals, r["decisions"], calendar=m.calendar
                )
            with etapa("lean.liquidacao"):
                passos["liquidacao"] = settlement.compare(r["strategy"], m.bars, m.calendar, m.actions, r)
            with etapa("lean.livro"):
                passos["livro"] = livro.verificar(m, r)
            exigir(
                passos["modelo"]["status"] == "checked"
                and all(passos[k]["status"] == "matched" for k in ("sinais", "liquidacao")),
                "Conferência formal incompleta",
            )
            return dict(
                estado=passos["livro"]["estado"], detalhe=passos["livro"]["detalhe"], passos=passos
            )
    except Exception as exc:
        return dict(estado="FALHOU", detalhe=str(exc)[:1400], passos=passos)


def _sinal(mem):
    a = mem["mercado"] == "acoes"
    ds = [d for d in mem["decisoes"] if not d.get("liquidacao")]
    if not ds:
        return None
    x = ds[-1]
    if a:
        texto = " · ".join(f"{k} {v / 100:.2f}%" for k, v in sorted(x["alvos_pb"].items())) or "Caixa"
        nota = "Pesos no último fechamento de decisão. Verifique o plano, tentativas e pendências."
    else:
        texto = (
            f"{x['alvo_pb'] / 100:g}% no vencimento {x['instrumento']}"
            if x["alvo_pb"]
            else "Manter caixa"
        )
        nota = f"Taxa observada em {x['fonte']}. A simulação liquida a carteira no encerramento."
    return dict(dia=x["dia"], texto=texto.replace(".", ","), nota=nota, tipo="HISTORICO")


def _resumo(mem):
    rows = mem["saldos"]
    cap = mem["capital_cent"]
    final = rows[-1]["nav_cent"]
    ref = rows[-1]["referencia_cent"]
    pico = cap
    dd = 0
    for x in rows:
        pico = max(pico, x["nav_cent"])
        dd = min(dd, x["nav_cent"] / pico - 1)
    return dict(
        primeiro=rows[0]["dia"],
        ultimo=rows[-1]["dia"],
        sessoes=len(rows),
        capital_cent=cap,
        final_cent=final,
        referencia_cent=ref,
        referencia=mem["referencia"],
        retorno=final / cap - 1,
        retorno_ref=ref / cap - 1 if ref is not None else None,
        excesso_pp=100 * (final - ref) / cap if ref is not None else None,
        drawdown=dd,
        negocios=len(mem["negocios"]),
        decisoes=len(mem["decisoes"]),
        tarifas_cent=sum(x["tarifa_cent"] for x in mem["negocios"]),
        pendentes=sum(x.get("status") == "PENDING_END" for x in mem["tentativas"])
        if mem["mercado"] == "acoes"
        else None,
    )


@medir("estudo.simular")
def _simular(
    proposta,
    *,
    base=None,
    lean=True,
    filtrar=False,
    comparar_python=None,
    parametros=None,
    fita_externa=None,
    progresso=None,
    confirmado=None,
    gravacao=None,
    modo_python="declarado",
):
    """Executar equivale à confirmação explícita da hipótese pela API."""
    from .adversario import auditar
    from .sdk import conferir_python

    informar = progresso or (lambda msg: None)
    confirmar(proposta)
    mercado = proposta["mercado"]
    codigo = proposta["codigo"]
    exigir(
        not filtrar or (base is None and mercado == "ltn"),
        "Filtro de calendário apenas na LTN de referência",
    )
    informar("Conferindo fontes e calendários")
    if base is None:
        base = (
            fontes.documento()
            if proposta["perfil"] == "documento"
            else fontes.padrao(mercado, filtrar=filtrar)
        )
    exigir(mercado == base.mercado, "O mercado da regra difere da base fornecida")
    base.conferir()
    m = base.dados
    a = mercado == "acoes"
    ext = None
    exigir(not a or fita_externa is None, "Para ações use comparar_python com alvos por código")
    informar("Construindo sinais e carteira")
    if a:
        with etapa("motor.acoes"):
            r = experiment(codigo, m)
        ir = r["strategy"]
        py = r["review"]
        livro_ok = py["ledger_ok"]
        with etapa("reexecucao.acoes"):
            refeito = simulate(ir, m.bars, m.fundamentals, m.calendar, m.actions)
        repetiu = all(
            refeito[k] == r[k]
            for k in (
                "decisions",
                "orders",
                "trades",
                "equity",
                "events",
                "metrics",
                "pending_payments",
                "positions",
            )
        )
        problemas = py["issues"] + r["warnings"]
        nativo = None
    else:
        ext = fita_externa
        with etapa("juros.compilar"):
            plano = agentes.preparar(codigo, m, ext)
        with etapa("motor.juros"):
            r = executar(plano, m)
        ir = plano.ir()
        with etapa("juros.livro"):
            livro_ok = avaliar_livro(plano, m, r)["divergencias"] == 0
        with etapa("reexecucao.juros"):
            repetiu = executar(plano, m) == r
        r.update(programa=plano, resumo=resumo(r), sinal_externo=bool(ext))
        problemas = ["A origem do sinal Python fica fora da prova."] if ext else []
        nativo = next(
            (
                row["nativo"]["parecer"]
                for row in fontes.inventario()
                if row["dados"]["perfil"] == mercado
                and row["regra"]["texto_sha256"] == sha(codigo.encode())
                and row["regra"]["sinal"] == "dsl"
                and row["nativo"]["parecer"]
                and base.origem["perfil"] == mercado
            ),
            None,
        )
        if m.nome == "cliente":
            nativo = "RETER"
    exigir(
        proposta["ir_sha256"] == sha(ir), "Divergência entre regra proposta e árvore compilada"
    )
    from . import atestado, contratos, sdk
    if confirmado is None:
        confirmado = contratos.plano(proposta,base)
    python = None
    if gravacao is not None:
        python = sdk.reconferir(gravacao,base,r)
    elif comparar_python is not None:
        python = conferir_python(comparar_python,base,r,parametros,modo=modo_python)
    informar("Testando custos, limites e adulterações")
    with etapa("controles.adversario"):
        risco = auditar(mercado, m, r)
    instancia = atestado.preparar(confirmado,base,r,ext,lean)
    mem = construir(base, r, codigo, ir, ext)
    informar("Conferindo as transições em Lean" if lean else "Conferindo a memória da simulação")
    from .garantias import verificar as garantia
    with atestado.observar(instancia) as vistos:
        prova = _lean(mercado,m,r,lean)
        try:
            exigir(lean or prova["estado"]=="NAO_EXECUTADO","Verificação não solicitada")
            atestado.nativa(prova,instancia,vistos)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            prova = dict(estado="FALHOU",detalhe="Recusa do atestado Lean • "+str(exc),motivo="INSTANCIA")
        try:
            garantias = garantia(base,r,mem,prova,lean)
            if garantias["estado"]!="FALHOU":
                exigir(instancia["projecao"]==sha(mem),"Memória publicada distinta da trilha nativa")
            atestado.complemento(garantias,instancia,vistos)
        except (KeyError,TypeError,AttributeError,ValueError) as exc:
            garantias = dict(estado="FALHOU",detalhe="Recusa do complemento • "+str(exc)[:800])
    vinculo=atestado.vinculo(instancia,prova,garantias,mem,vistos)
    from .contestacao import contestar
    formal_aux,criticas=contestar(base,r,mem,risco,prova)
    ref=formal_aux["referencia"]
    if ref["estado"]!="PASSOU":
        problemas.append(ref["detalhe"])
        risco.update(estado="FALHOU",detalhe=ref["detalhe"])
    if garantias["estado"]!="PASSOU":
        problemas.append(garantias["detalhe"])

    base.conferir()
    stats = _intervalo(mem["saldos"])
    sintetica = base.origem["classe"] in ("SINTETICO", "MISTO")
    if sintetica:
        stats = dict(
            estado="INCONCLUSIVO",
            n=stats["n"],
            motivo="Há dados fictícios. Este caso demonstra o funcionamento do modelo.",
        )
    if ref["estado"]!="PASSOU":
        stats=dict(estado="INCONCLUSIVO",n=0,motivo="Referência divergente. Investigue a série antes de interpretar o excesso.")
    sm = _resumo(mem)
    sm["deslizamento_cent"]=sum(x.get("deslizamento_cent",0) for x in mem["negocios"])
    sm["spread_cent"]=sum(x.get("spread_cent",0) for x in mem["negocios"])
    alertas = list(dict.fromkeys(problemas + risco["alertas"]))
    if base.origem["perfil"] in ("cliente", "piloto"):
        alertas.insert(
            0,
            "A base fornecida substitui a demonstração da proposta. Fonte efetiva — "
            + base.origem["fonte"],
        )
    if r.get("sinal_externo"):
        alertas.insert(
            0,
            "A entrada Python e o mandato externo substituíram o sinal e os parâmetros da hipótese. Confira o código efetivo.",
        )
    if (
        ref["estado"]=="PASSOU" and sm["excesso_pp"] is not None
        and sm["excesso_pp"] <= 0
        and not any("não superou" in msg for msg in alertas)
    ):
        alertas.append("A estratégia não superou a referência no período.")
    if stats.get("p025", 1) <= 0:
        alertas.append("O intervalo descritivo não sustenta uma vantagem positiva em todo o intervalo.")
    if not sm["negocios"]:
        alertas.append("A regra não gerou negócios neste período.")
    if python and python["divergencias"]:
        alertas.append("A estratégia em Python diverge da regra compilada.")
    if risco["estado"] != "PASSOU":
        alertas.append(risco["detalhe"])
    if a and not py["prefix_ok"]:
        alertas.append("A comparação do prefixo de decisões não foi confirmada.")
    if prova["estado"] != "PASSOU":
        alertas.append(prova["detalhe"])
    auditoria = dict(
        livro="PASSOU" if livro_ok else "FALHOU",
        reexecucao="PASSOU" if repetiu else "FALHOU",
        prefixo=("PASSOU" if py["prefix_ok"] else "INCONCLUSIVO") if a else "CORTE_DA_REGRA",
        origem="CONFERIDA" if base.origem["classe"] == "HISTORICO_DOCUMENTADO" else "REVISAR",
        parecer_referencia=nativo,
        aceite_humano=None,
        envio_ordens=False,
        promocao=False,
        monitoramento=False,
    )
    conclusao = classificar(auditoria, risco, prova, garantias, python, sintetica, alertas, stats, a)
    info = dict(
        formato="crivo.estudo/0.3",
        versao=__version__,
        proposta=proposta,
        codigo=codigo,
        ir=ir,
        origem=base.origem,
        memoria=mem,
        resumo=sm,
        estatistica=stats,
        lean=prova, vinculo=vinculo, garantias=garantias, critica=criticas, controles=formal_aux,
        adversario=risco,
        auditoria=auditoria,
        alertas=alertas,
        sinal=_sinal(mem),
        conclusao=conclusao,
        comparacao_python=python,
        entrada_python=ext,
    )
    from .situacao import apresentar
    info["apresentacao"]=apresentar(info)
    return {**info, "id": sha(info)}


def classificar(auditoria,risco,prova,garantias,python,sintetica,alertas,stats,a):
    """A mesma regra vale na geração e na leitura de uma conclusão."""
    livro_ok=auditoria["livro"]=="PASSOU"
    repetiu=auditoria["reexecucao"]=="PASSOU"
    nativo=auditoria["parecer_referencia"]
    bloqueio = (
        not livro_ok
        or not repetiu
        or risco["estado"] == "FALHOU"
        or prova["estado"] == "FALHOU"
        or garantias["estado"] == "FALHOU"
        or (python and python["divergencias"])
        or (a and auditoria["prefixo"]!="PASSOU")
    )
    return (
        "DIVERGENTE"
        if bloqueio
        else "EXEMPLO"
        if sintetica
        else "RETER"
        if alertas
        or nativo == "RETER"
        or auditoria["origem"] == "REVISAR"
        or stats["estado"] == "INCONCLUSIVO"
        else "REVISAR"
    )
