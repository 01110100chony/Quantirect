"""Contratos estáveis 0.4.0a2. JSON UTF-8 estrito e ordenado, identificador sem autor ou relógio."""
from .perfil import medir
from .util import sha, exigir, ler, bytes_json
from . import __version__, CR, QB, PACOTE
from .conversa import confirmar
from crivo.linguagem import compilar
from quantb3.dsl import parse

@medir("motor.identidade")
def motor():
    """Identidade relativa por conteúdo. Adaptação de planos.motor (X), sem cache por data."""
    fontes = {}
    for nome, pasta in (("api", PACOTE), ("juros", CR/"crivo"), ("acoes", QB/"quantb3"),
                        ("lean", PACOTE/"formal"), ("formal", QB/"formal"), ("proofs", CR/"proofs")):
        for f in pasta.iterdir():
            if not f.is_file() or f.name in ("pagina.py","__main__.py","servidor.py","consulta.py"):
                continue
            if f.name.endswith((".py",".lean",".lean.in")) or f.name in ("lean-toolchain","lakefile.toml"):
                fontes[nome+"/"+f.name]=sha(f.read_bytes())
    return dict(contrato="crivo.motor/1", versao=__version__, lean="4.19.0", fontes_sha256=sha(fontes))

def copia(x):
    return ler(bytes_json(x))

def selar(obj):
    novo = copia({k:v for k,v in obj.items() if k!="id"})
    return {**novo,"id":sha(novo)}

def validar(obj, formato):
    exigir(isinstance(obj,dict) and obj.get("formato")==formato,"Formato inesperado, esperado "+formato)
    exigir(obj.get("id")==sha({k:v for k,v in obj.items() if k!="id"}),"Conteúdo alterado em "+formato)
    return obj

@medir("dados.projetar")
def dados(base):
    base.conferir()
    m=base.dados
    a=base.mercado=="acoes"
    cal=m.calendar if a else m.dias
    ativos=sorted({x["symbol"] for x in m.bars}) if a else sorted({v for livro in m.livros for v in livro})
    return selar(dict(formato="crivo.dados/1",mercado=base.mercado,origem=base.origem,
                      identidade=base.identidade,universo=ativos,calendario_sha256=sha(cal),
                      cobertura=[cal[0],cal[-1]],sessoes=len(cal)))

@medir("plano.criar")
def plano(proposta,base,*,mandato=None):
    confirmar(proposta)
    mercado=proposta["mercado"]
    exigir(mercado==base.mercado,"Perfil de dados incompatível")
    d=dados(base)
    a=mercado=="acoes"
    m=base.dados
    mandato = {"tipo":"DSL"} if mandato is None else copia(mandato)
    if mandato != {"tipo":"DSL"}:
        from crivo.agentes import preparar
        from crivo.sdk import Mandato
        exigir(not a and mandato.get("tipo")=="SINAL_EXTERNO" and mandato["fita"]["modo"]=="externo",
               "Mandato desconhecido ou sem fita de sinais")
        exigir(proposta["codigo"]==Mandato(**mandato["parametros"]).externo(),"Mandato divergente")
        ir=preparar(proposta["codigo"],m,mandato["fita"]).ir()
    else:
        ir=parse(proposta["codigo"]) if a else compilar(proposta["codigo"]).ir()
    exigir(sha(ir)==proposta["ir_sha256"],"Regra e árvore divergentes")
    inicio=d["cobertura"][0] if a else next(t for t in m.dias if t>=m.inicio_estudo)
    encerramento="MARCAR_E_MANTER_PENDENCIAS" if a else "LIQUIDAR"
    politicas=dict(referencia="Equiponderada" if a else m.benchmark, periodo=[inicio,d["cobertura"][1]],
        calendario=base.origem["perfil"],universo=d["universo"],agenda=ir["rebalance"] if a else ir["passo"],
        capital_cent=ir["cash_cents"] if a else 10_000_000,moeda="BRL",escala_q=1 if a else 100,
        custo_pb=ir["fee_bps"] if a else ir["custo"],deslizamento_pb=ir["slippage_bps"] if a else None,
        limite_pb=ir["cap_bps"] if a else ir["limite"],caixa="RESIDUAL" if a else m.benchmark,
        execucao=ir["execution"] if a else "PU_DA_SESSAO",encerramento=encerramento,
        corte=base.origem["disponibilidade"],aquecimento=0 if a else m.dias.index(inicio))
    from . import fontes
    politicas["janela"]=fontes.janela(base,ir)
    return selar(dict(formato="crivo.plano/2",versao=__version__,proposta=proposta,dados=d,
                      mercado=mercado,ir=ir,politicas=politicas,mandato=mandato,motor=motor()))

@medir("plano.conferir")
def checar_plano(p,base,confirmado):
    validar(p,"crivo.plano/2")
    exigir(p["id"]==confirmado,"A confirmação pertence a outro plano. Confirme a revisão atual.")
    validar(p["dados"],"crivo.dados/1")
    exigir(plano(p["proposta"],base,mandato=p["mandato"])["id"]==confirmado,
           "Os dados ou o plano efetivo mudaram. Confirme uma nova revisão.")

@medir("estudo.selar")
def estudo(plano, bruto):
    m=bruto["memoria"]
    exigir(m["origem"]==plano["dados"]["identidade"] and m["regra"]==sha(plano["ir"]),
           "Memória incompatível com o plano")
    return selar({**bruto,"plano":plano,"formato":"crivo.estudo/2",
                  "economia":sha(m),"versao":__version__})
