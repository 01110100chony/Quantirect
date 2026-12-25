"""Compara a candidata instalada com os resultados anteriores. Não executa código dos dois pacotes."""
import argparse
import json
from pathlib import Path
import time
import traceback
import copy
import sys
import crivoq as c
from crivoq.util import exigir,sha,bytes_json
from crivoq import fontes
import ponte_original as ponte

ROOT=Path(__file__).resolve().parents[1]
TETOS=["dois35","dois40","oito35","oito40"]
CASOS=ponte.REGRAS+["piloto"]+TETOS

def preparar(app,nome,pasta):
    n=CASOS.index(nome)
    base=None
    if nome=="piloto":
        base=fontes.piloto(pasta/"COTAHIST_M052024.ZIP",pasta)
        prop=app.propor((c.QB/"examples/piloto.qb").read_text(encoding="utf-8"))
    elif nome in TETOS:
        pend=app.propor(c.exemplos()[11]["texto"])
        exigir(pend["estado"]=="ESCLARECER","Teto ausente não bloqueado")
        prop=app.propor(nome[-2:]+"% e saldo em caixa",pend)
    else:
        prop=app.propor(c.exemplos()[n if n!=11 else 0]["texto"])
    plano=app.preparar(prop,base=base,filtrar=nome=="filtrada",
                     simbolos=("SIMA3","SIMB3") if nome.startswith("dois") else ())
    return plano,base

def projetar(mem):
    # Adaptador SOMENTE para conferir o hash do recorte legado. O comparador de produção usa a memória inteira.
    m=copy.deepcopy(mem)
    for camada in ponte.LIVRO:
        for linha in m[camada]:
            for k in ("registro_id","decisao_id","tentativa_id","direito_id"):
                linha.pop(k,None)
    if m["mercado"]=="ltn":
        met=m["metricas"][0]
        met["selic_cent"]=met.pop("cdi_cent")
        met["retorno_selic"]=met.pop("retorno_cdi")
    return ponte.digest(ponte.projecao(m))

def principal():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("destino",type=Path)
    ap.add_argument("--lean",action="store_true")
    ap.add_argument("--piloto",type=Path)
    ap.add_argument("--casos",nargs="+",choices=CASOS,default=CASOS)
    args=ap.parse_args()
    dest=args.destino
    dest.mkdir(exist_ok=True,parents=True)
    app=c.Auditor(dest/"diario",lean=args.lean)
    ref=json.load((ROOT/"goldens/paridade.json").open(encoding="utf8"))["casos"]
    out={}
    for nome in args.casos:
        t=time.perf_counter()
        if nome=="piloto" and not args.piloto:
            out[nome]={"estado":"PENDENTE","motivo":"Sem originais autorizados"};continue
        try:
            plano,base=preparar(app,nome,args.piloto)
            e=app.executar(plano,confirmado=plano["id"],base=base)
            m=e["memoria"]
            x=projetar(m)
            dados=app.exportar(e["id"])
            exigir(c.reabrir(dados)==e,"Mudança ao reabrir o dossiê")
            (dest/(nome+".zip")).write_bytes(dados)
            info=dict(id=e["id"],economia=e["economia"],projecao=x,dossie_sha256=sha(dados),
                plano=plano["id"],dados=plano["dados"]["id"],resumo=e["resumo"],lean=e["lean"]["estado"],
                garantias=e["garantias"]["estado"],classe=e["origem"]["classe"],
                adversario=e["adversario"]["estado"],auditoria=e["auditoria"],controles=e["controles"],
                registros={k:len(m[k]) for k in ponte.LIVRO})
            out[nome]=info
            if nome in ref:
                exigir(x==ref[nome]["b"]["hash_projecao"],"Projeção divergente "+x)
            else:
                exigir(e["resumo"]["final_cent"]==dict(dois35=9345613,dois40=9232718,oito35=9222031,oito40=9222031)[nome],"Teto divergente")
            if args.lean:
                exigir(info["lean"]=="PASSOU",e["lean"]["detalhe"])
                exigir(info["garantias"]=="PASSOU",e["garantias"]["detalhe"])
            exigir(info["adversario"]!="FALHOU",e["adversario"]["detalhe"])
            contrato=ROOT/"goldens/031.json"
            if contrato.exists():
                esperado=json.loads(contrato.read_bytes())[nome]
                for chave,valor in esperado.items():
                    if chave=="plano": continue  # plano/2 vincula também o motor
                    exigir(info[chave]==valor,"Regressão 0.3.1 em "+nome+" / "+chave)
            exigir(e["auditoria"]["livro"]==e["auditoria"]["reexecucao"]=="PASSOU","Livro")
            info["estado"]="PASSOU"
        except Exception as e:
            traceback.print_exc()
            out.setdefault(nome,{}).update(estado="FALHOU",motivo=str(e)[:500])
        out[nome]["segundos"]=round(time.perf_counter()-t,3)
        print(nome,out[nome]["estado"],out[nome].get("motivo",""),out[nome]["segundos"],flush=True)
        (dest/"resultados.json").write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
    app.diario.verificar()
    return int(any(v["estado"]=="FALHOU" for v in out.values()))

if __name__=="__main__":
    raise SystemExit(principal())
