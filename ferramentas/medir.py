"""Latências em série do mesmo processo Python. Sem incluir importação ou o tempo do usuário."""
import argparse,hashlib,json,math,os,platform,statistics,tempfile,time
from pathlib import Path

import crivoq as c
from crivo import agentes,motor
from quantb3.lab import simulate
from crivoq.util import bytes_json,sha

def pico():
    try:
        import resource
        return {k:round(resource.getrusage(i).ru_maxrss/(1024**(2 if platform.system()=="Darwin" else 1)),2)
                for k,i in [("python_mib",resource.RUSAGE_SELF),("maior_filho_mib",resource.RUSAGE_CHILDREN)]}
    except (ImportError,AttributeError):
        return None

def medir(fn,n,validar,*,aquecer=True):
    if aquecer:
        validar(fn())
    amostras=[]
    for _ in range(n):
        t=time.perf_counter_ns()
        x=fn()
        dt=(time.perf_counter_ns()-t)/1e6
        validar(x)
        amostras.append(round(dt,4))
    return dict(n=n,ms=amostras,mediana_ms=statistics.median(amostras),
                p95_ms=sorted(amostras)[math.ceil(.95*n)-1] if n>=20 else None,
                por_segundo=round(1000*n/sum(amostras),4),pico_acumulado=pico())

def principal():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida",type=Path)
    parser.add_argument("--lean",action="store_true")
    args=parser.parse_args()
    resultado=dict(versao=c.__version__,python=platform.python_version(),sistema=platform.system(),
                   maquina=platform.machine(),cpus_visiveis=os.cpu_count(),relogio="perf_counter_ns",
                   lean=args.lean,estudos={})
    with tempfile.TemporaryDirectory() as d:
        for nome,i,fim in [("ciclo",0,19172109),("momentum",4,10815914)]:
            a=c.Auditor(Path(d)/nome,lean=False)
            p=a.preparar(c.exemplos()[i]["texto"])
            b=c.fontes.padrao(p["mercado"])
            m=b.dados
            def validar(v):
                if v!=fim:raise ValueError(f"{nome} divergente {v}")
            if i:
                def rodar():
                    return simulate(p["ir"],m.bars,m.fundamentals,m.calendar,m.actions)["equity"][-1]["equity_cents"]
            else:
                ir=agentes.preparar(p["proposta"]["codigo"],m)
                def rodar():
                    return motor.executar(ir,m)["dias"][-1]["nav"]
            r=dict(plano=p["id"],final_cent=fim,motor=medir(rodar,30,validar))
            def execucao(lean=False):
                return a.executar(p,confirmado=p["id"],base=b,lean=lean)
            e=execucao()
            def conferir(x):
                validar(x["resumo"]["final_cent"])
                if x["economia"]!=e["economia"] or x["conclusao"]=="DIVERGENTE":
                    raise ValueError("Memória divergente")
            r["api_sem_lean"]=medir(execucao,5,conferir,aquecer=False)
            r["economia"]=e["economia"]
            mem=e["memoria"]
            bloco=bytes_json(mem)
            r["memoria_bytes"]=len(bloco)
            r["serializar_json"]=medir(lambda:bytes_json(mem),20,lambda v:exigir(v==bloco))
            pacote=c.exportar(e)
            r["dossie_bytes"]=len(pacote)
            r["exportar_zip"]=medir(lambda:c.exportar(e),5,lambda v:exigir(v==pacote),aquecer=False)
            if args.lean:
                def com_provas(x):
                    conferir(x)
                    exigir(x["garantias"]["estado"]==x["lean"]["estado"]=="PASSOU")
                r["api_com_lean"]=medir(lambda:execucao(True),3,com_provas)
            resultado["estudos"][nome]=r
            print(nome,[(k,round(v["mediana_ms"],2)) for k,v in r.items() if isinstance(v,dict)],flush=True)
            args.saida.write_text(json.dumps(resultado,indent=2,ensure_ascii=False)+"\n",encoding="utf8")

def exigir(ok):
    if not ok:raise ValueError("Resultado ou verificação divergente")

if __name__=="__main__":principal()
