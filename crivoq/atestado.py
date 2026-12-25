"""Vínculo de execução local, sem cache de resultados ou confiança em etiquetas do chamador.

Cada adaptador só emite após confrontar as saídas de Lean. A testemunha do consumidor
é calculada antes, sem executar Lean ou aproveitar um resultado devolvido. O registro
transitório impede colar uma resposta antiga, inclusive na reexecução local.
"""
from .perfil import medir
from contextvars import ContextVar
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from tempfile import TemporaryDirectory
from .util import exigir, sha

_SESSAO = ContextVar("crivo_formal", default=None)


@contextmanager
def observar(instancia):
    observados = {}
    token = _SESSAO.set((instancia["id"], observados))
    try:
        yield observados
    finally:
        _SESSAO.reset(token)


def etapa(nome):
    def decorar(func):
        @wraps(func)
        def adapter(*a, **kw):
            resultado = func(*a, **kw)
            sessao = _SESSAO.get()
            if sessao is None or resultado.get("estado") in ("FALHOU", "NAO_EXECUTADO"):
                return resultado
            instancia, vistos = sessao
            exigir(nome not in vistos, "Etapa Lean duplicada " + nome)
            prova = dict(resultado, instancia=instancia, etapa=nome)
            vistos[nome] = sha(prova)
            return prova
        return adapter
    return decorar


def _acoes(m, r, ir, codigo):
    from quantb3 import proof, replay, settlement
    from . import livro, metricas_lean, ordens
    from .verificador_lean import _wire
    exigir(r["strategy"] == ir and r["source"] == codigo, "Instância divergente da DSL")
    with TemporaryDirectory() as tmp:
        inputs = replay._inputs(Path(tmp), m.bars, m.fundamentals, m.calendar,
                                {d:i for i,d in enumerate(m.calendar)})
        sinais = [sha(p.read_bytes()) for p in inputs]
    driver = replay._driver(codigo, ir, replay._probes(ir))
    wire, esperado, *_ = settlement._prepare(ir, m.bars, m.calendar, m.actions, r)
    mercado, memoria, codigos, dias = livro.fitas(m,r)
    indices = {d:i for i,d in enumerate(m.calendar)}
    alvos = [str(indices[d["date"]]) + "".join(f",{k}={v}" for k,v in d["targets"].items())
             for d in r["decisions"]]
    return dict(
        modelo=dict(instance_sha256=sha(proof.generate(codigo).encode()),
                    ast_sha256=proof.ast_hash(ir),model_sha256=sha((proof.FORMAL/"QuantB3.lean").read_bytes())),
        sinais=dict(inputs_sha256=sinais, driver_sha256=sha(driver.encode()),
                    replay_sha256=sha((proof.FORMAL/"Replay.lean").read_bytes()),
                    targets_sha256=sha("\n".join(alvos).encode())),
        liquidacao=dict(input_sha256=sha(wire), model_sha256=sha((proof.FORMAL/"Settlement.lean").read_bytes()),
                        output_sha256=sha("".join(v+"\n" for _,v in esperado).encode())),
        livro=dict(mercado_sha256=sha(mercado),memoria_sha256=sha(memoria),codigos=codigos,
                   modelo_sha256=sha(livro.MODELO.read_bytes()),sessoes=dias),
        ordens=dict(trilha_sha256=ordens.auditar_acoes(r,m,False)["lean"]["trilha_sha256"]),
        metricas=dict(entrada_sha256=sha(_wire(metricas_lean._source(r))),
                      testemunho_sha256=sha(_wire(metricas_lean._report(r["metrics"])))))


def _juros(m,r):
    from crivo import formal
    from . import ordens,juros_lean
    from .verificador_lean import _wire
    p=r["programa"]
    met=dict(r["resumo"])
    if m.benchmark=="CDI" and "selic_cent" in met:
        met["cdi_cent"]=met.pop("selic_cent")
        met["retorno_cdi"]=met.pop("retorno_selic")
    return dict(
        juros=dict(codigo=sha(formal.emitir(p).encode()),
                   testemunho=sha(formal.testemunho(m,r,p.fita).encode()), teoremas=15),
        ordens=dict(trilha_sha256=ordens.auditar_juros(r,m,p,False)["lean"]["trilha_sha256"]),
        metricas=dict(entrada_sha256=sha(_wire(juros_lean._movimentos(m,p,r))),
                      testemunho_sha256=sha(_wire(juros_lean._alegacoes(m,met)))))


@medir("atestado.instancia")
def preparar(p, base, r, fita, formal):
    from . import memoria, PACOTE
    from .contratos import selar
    a=base.mercado=="acoes"
    codigo=p["proposta"]["codigo"]
    # Projeção do nativo conservada separadamente da saída pública interceptável.
    nativa=memoria.construir(base,r,codigo,p["ir"],fita)
    etapas={}
    if formal:
        etapas=_acoes(base.dados,r,p["ir"],codigo) if a else _juros(base.dados,r)
        for nome,arquivo in (("ordens","Ordens"),("metricas","Metricas" if a else "Juros")):
            etapas[nome]["modelo_sha256"]=sha((PACOTE/"formal"/(arquivo+".lean")).read_bytes())
    return selar(dict(formato="crivo.instancia/1",plano=p["id"],motor=p["motor"],
                      mercado=p["mercado"],dados=p["dados"]["id"],politicas=sha(p["politicas"]),
                      projecao=sha(nativa),etapas=etapas))


def _validar(nome, passo, instancia, vistos):
    exigir(passo.get("instancia")==instancia["id"] and passo.get("etapa")==nome,
           "Atestado de outra instância ou incompleto em "+nome)
    exigir(nome in vistos and vistos[nome]==sha(passo), "Atestado Lean alheio ou alterado em "+nome)
    for k,v in instancia["etapas"][nome].items():
        exigir(k in passo and sha(passo[k])==sha(v),"Testemunho Lean divergente em "+nome+"."+k)


@medir("atestado.nativo")
def nativa(prova, instancia, vistos):
    if prova["estado"]!="PASSOU":
        return
    a=instancia["mercado"]=="acoes"
    nomes={"modelo","sinais","liquidacao","livro"} if a else {"juros"}
    passos=prova.get("passos",{}) if a else {"juros":prova}
    exigir(set(passos)==nomes,"Atestado Lean incompleto ou de outro mercado")
    for k in sorted(nomes):
        if a:
            _validar(k,passos[k],instancia,vistos)
        else:
            # O adaptador de juros devolve seu próprio estado nativo, sem a legenda do painel.
            etapa={**passos[k],"estado":"verificado"}
            etapa.pop("detalhe",None)
            _validar(k,etapa,instancia,vistos)


@medir("atestado.complemento")
def complemento(g, instancia, vistos):
    if g["estado"]=="PASSOU":
        _validar("ordens",g["ordens"]["lean"],instancia,vistos)
        _validar("metricas",g["metricas"],instancia,vistos)


def vinculo(instancia, prova, g, mem, vistos):
    from .contratos import selar
    return selar(dict(formato="crivo.vinculo/1",instancia=instancia,etapas=dict(vistos),
                 nativa=sha(prova),complemento=sha(g),publicacao=sha(mem)))


def checar(e):
    from .contratos import validar,motor
    v=validar(e["vinculo"],"crivo.vinculo/1")
    i=validar(v["instancia"],"crivo.instancia/1")
    p=e["plano"]
    exigir(i["plano"]==p["id"] and i["motor"]==p["motor"]==motor() and
           i["mercado"]==p["mercado"] and i["dados"]==p["dados"]["id"] and
           i["politicas"]==sha(p["politicas"]), "Instância formal incompatível com plano ou motor")
    prova,g=e["lean"],e["garantias"]
    exigir(v==vinculo(i,prova,g,e["memoria"],v["etapas"]), "Vínculo do atestado com publicação divergente")
    if g["estado"]!="FALHOU":
        exigir(i["projecao"]==e["economia"],"Divergência na memória publicada")
    nativa(prova,i,v["etapas"])
    complemento(g,i,v["etapas"])
    if g["estado"]=="PASSOU":
        chaves={"ordens","metricas"} | ({"modelo","sinais","liquidacao","livro"} if i["mercado"]=="acoes" else {"juros"})
        exigir(set(v["etapas"])==set(i["etapas"])==chaves and all(i["etapas"].values()),
               "Etapas formais incompletas")
