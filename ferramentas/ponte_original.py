"""Comparação de caixa-preta de duas distribuições 0.3.0 específicas. Python 3.11+, sem rede."""
import argparse, copy, hashlib, json, math, os, subprocess, sys, tempfile, zipfile
from pathlib import Path

FIXOS = {
    "a":("CrivoQuant-0.3.0.zip","55ef4506f9366c11d148b3f512194f3b20bf576e56b4dcc3a266336b15a26650"),
    "b":("Crivo_Quant_BR_0.3.0.zip","bc320609e40edca4635b3de3671f523f6c4f0648c99c4bc2a286f8ffeb19fd88")
}
REGRAS=["ciclo","premio","contraria","tesouro","momentum","qualidade","reversao","volatilidade","filtro_liquidez","ltn_personalizada","itr","filtrada"]
LIVRO=("entradas","decisoes","tentativas","negocios","eventos","saldos","metricas")


def exigir(ok,m):
    if not ok:
        raise ValueError(m)


def canon(x):
    return json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))


def digest(x):
    return hashlib.sha256(x if isinstance(x,bytes) else canon(x).encode()).hexdigest()


def save(p,x):
    Path(p).write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,indent=2)+"\n",encoding="utf-8")


def ler(p):
    return json.loads(Path(p).read_bytes())


def raizes(w):
    return w/"a/CrivoQuant-0.3.0/integracao",w/"b/Crivo_0.3.0"


def extrair(w,origem):
    for k,(nome,esperado) in FIXOS.items():
        p=origem/nome
        exigir(p.is_file() and digest(p.read_bytes())==esperado,"Arquivo diferente ou ausente: "+nome)
        with zipfile.ZipFile(p) as z:
            exigir(z.testzip() is None,"ZIP inválido")
            z.extractall(w/k)
    a,b=raizes(w)
    difs={}
    for base in ("QuantB3","Crivo"):
        def files(d):
            return {p.relative_to(d).as_posix():digest(p.read_bytes()) for p in d.rglob("*") if p.is_file()}
        x,y=files(a/base),files(b/"integracao"/base)
        pares=x.keys()|y.keys()
        difs[base]=dict(total=len(pares),identicos=sum(x.get(k)==y.get(k) for k in pares),
                         diferentes=sorted(k for k in pares if x.get(k)!=y.get(k)))
    return difs


def iniciar(w,lado):
    a,b=raizes(w)
    raiz=a if lado=="a" else b
    os.chdir(raiz)
    sys.path.insert(0,str(raiz))
    if lado=="a":
        import crivoq as api
    else:
        import crivo_lab as api
    import crivo, quantb3
    for x in [api,crivo,quantb3]:
        exigir(Path(x.__file__).resolve().is_relative_to(raiz),"Módulo inesperado "+x.__name__)
    return a,b,api


def objeto(x,pares):
    return {k:x[t] for k,t in pares.items()}


def projecao(m,curva=None):
    a="contrato" in m
    perfil=m["perfil" if a else "mercado"]
    papel=perfil=="acoes"
    ref=m["referencia"].lower()
    exigir((perfil,ref) in (("acoes","equiponderada"),("ltn","cdi"),("tesouro","selic")),"Referência desconhecida")
    escala=m["escala_q" if a else "unidade_q"]
    exigir(type(escala) is int and escala==(1 if papel else 100) and m["moeda"]=="BRL","Unidade inválida")
    out={k:[] for k in LIVRO}
    out["perfil"]=[perfil,ref,m["capital_cent"],escala,m["moeda"]]
    def novo(k,row,**campos):
        out[k].append(dict(dia=row["dia"],seq=row["seq"],**campos))
    datas={s["dia"] for s in m["saldos"]}
    data_ref={r[0]:r[2] for r in curva} if curva else {}
    for x in m["entradas"]:
        if x["dia"] not in datas:
            continue
        if papel:
            if a:
                # Mesma convenção pública de hash por linha de quantb3.lab._digest.
                obs=x["observacoes"]
                exigir(all("open_cents" in e for e in obs),"Eventos separados fora desta projeção")
                h=digest(b"".join(json.dumps(v,sort_keys=True,separators=(",",":")).encode()+b"\n" for v in obs))
            else:
                h=x["barras"]
            novo("entradas",x,barras=h)
        else:
            novo("entradas",x,taxa=x["taxa_pb"],titulo=x["vencimento" if a else "titulo"],
                 conhecimento=x["disponivel" if a else "conhecida"],juros=x["juros" if a else "juros_1e8"],
                 livro=x["observacoes_sha256" if a else "livro_sha256"])
    leituras={x["dia"]:x["leituras"] for x in m["entradas"]} if papel and a else {}
    for x in m["decisoes"]:
        if papel:
            novo("decisoes",x,pesos=x["pesos_pb" if a else "alvos_pb"],plano=x["plano" if a else "planejado"],
                 bloqueios=x["bloqueados" if a else "bloqueios"],leituras=leituras[x["dia"]] if a else x["leituras"])
        else:
            novo("decisoes",x,ativo=x["ativo" if a else "instrumento"],fonte=x["observado" if a else "fonte"],
                 alvo=x["alvo_pb"],taxa=x["taxa_pb"],terminal=x["terminal" if a else "liquidacao"])
    for x in m["tentativas"]:
        campos=dict(ativo="symbol",origem="signal_date",pedido="requested_qty",preenchido="filled_qty",
                    situacao="status",lado="side",plano="planned_qty")
        novo("tentativas",x,**objeto(x,{k:k for k in campos} if a else campos))
    for x in m["negocios"]:
        row={k:x[k] for k in ("q","pu_cent","tarifa_cent","caixa_cent")}
        if papel:
            row["sinal"]=x["origem" if a else "sinal"]
        else:
            row["fluxo_cent"]=x["fluxo_cent"]
        novo("negocios",x,ativo=x["ativo" if a else "instrumento"],**row)
    for x in m["eventos"]:
        novo("eventos",x,evento=x["detalhe"] if a else {k:v for k,v in x.items() if k not in ("dia","seq")})
    for x in m["saldos"]:
        row={k:x[k] for k in ("caixa_cent","posicao_cent","receber_cent","nav_cent")}
        row["ref_cent"]=data_ref[x["dia"]] if a and papel else x["referencia_cent"]
        novo("saldos",x,estoque=x["estoque" if a else "posicoes"],**row)
    if not a:
        exigir(len(m["metricas"])==1 and m["metricas"][0]["dia"]==m["saldos"][-1]["dia"],"Data da métrica")
    met=dict(m["metricas"]) if a else {k:v for k,v in m["metricas"][0].items() if k not in ("dia","seq")}
    if not a and perfil=="ltn":
        exigir("cdi_cent" not in met and "retorno_cdi" not in met,"Alias ambíguo")
        exigir(met["selic_cent"]==out["saldos"][-1]["ref_cent"],"Referência incoerente")
        met["cdi_cent"]=met.pop("selic_cent")
        met["retorno_cdi"]=met.pop("retorno_selic")
    out["metricas"]=[met]
    return out


def comparar(a,b):
    exigir(canon(a["perfil"])==canon(b["perfil"]),"Perfis incompatíveis")
    contagens={}
    for k in LIVRO:
        x,y=a[k],b[k]
        n=0; primeiro=None
        for i in range(max(len(x),len(y))):
            u=x[i] if i<len(x) else None
            v=y[i] if i<len(y) else None
            if canon(u)==canon(v):
                continue
            campos=[]
            if u is not None and v is not None:
                for campo in sorted(set(u)|set(v)):
                    if campo not in u or campo not in v:
                        campos.append(campo)
                    elif k=="metricas" and type(u[campo]) is type(v[campo]) is float and math.isclose(
                            u[campo],v[campo],rel_tol=1e-12,abs_tol=1e-12):
                        continue
                    elif canon(u[campo])!=canon(v[campo]):
                        campos.append(campo)
                if not campos:continue
            n+=1
            if not primeiro:
                primeiro=dict(indice=i,dia=(u or v).get("dia"),campos=campos or ["linha"])
        contagens[k]=dict(a=len(x),b=len(y),divergentes=n,primeira=primeiro)
    return contagens


def perguntas(api,lado,textos):
    out=[]
    for txt in textos:
        try:
            p=api.propor(txt)
            valido=bool(p.get("codigo")) and (lado=="a" or p["estado"]=="PRONTA")
            out.append({"estado":"COMPILADA" if valido else p.get("estado","PENDENTE"),
                        "codigo":p.get("codigo") if valido else None,"perfil":p.get("perfil")})
        except ValueError as e:
            out.append(dict(estado="RECUSADA",motivo=str(e)[:240]))
    return out


def executar_lado(lado,w,dados,lean):
    a,b,api=iniciar(w,lado)
    meta={}
    if lado=="b":
        from crivo_lab import fontes
        from crivo_lab.conversa import exemplos
        from crivo_lab.consulta import responder
        ps=[api.propor(x["texto"]) for x in exemplos()]
        ps.append(ps[0])
        if dados:
            ps.append(api.propor((b/"integracao/QuantB3/examples/piloto.qb").read_text(encoding="utf8")))
        save(w/"regras.json",[{"codigo":p["codigo"],"perfil":p["mercado"]} for p in ps])
        save(w/"perguntas-b.json",[x["texto"] for x in exemplos()])
    else:
        from crivoq import demonstracoes
        from crivoq.conversa import EXEMPLOS
        from quantb3.cvm import convert
        ps=ler(w/"regras.json")
        save(w/"perguntas-a.json",list(EXEMPLOS.values()))
    for i,p in enumerate(ps):
        nome=REGRAS[i] if i<len(REGRAS) else "piloto"
        print(lado,nome,flush=True)
        if lado=="b":
            kwargs={}
            if nome=="piloto":
                kwargs["base"]=fontes.piloto(dados/"COTAHIST_M052024.ZIP",dados)
            r=api.estudar(p,lean=lean,filtrar=(nome=="filtrada"),**kwargs)
            m=r["memoria"]
            proj=projecao(m)
            info=dict(lean=r["lean"]["estado"],classe=m["classe"],linhas_entrada=len(m["entradas"]),
                      estatistica=r["estatistica"]["estado"],regra=digest(r["codigo"]),id=r["id"])
            if nome=="ciclo":
                info["consulta"]=responder("O que ocorreu em 29/11/2019?",r)
                info["chaves_referencia"]=sorted(k for k in m["metricas"][0] if 'selic' in k or 'cdi' in k)
            exigir(r["auditoria"]["livro"]=="PASSOU" and r["adversario"]["estado"]=="PASSOU","Revisão B falhou")
        elif nome=="filtrada":
            m=demonstracoes.ltn("ciclo",filtrado=True)
            proj=projecao(m)
            info=dict(lean="RECONTAGEM_PYTHON",classe="CENARIO",linhas_entrada=len(m["entradas"]),
                      estatistica="FORA_DO_ESCOPO",regra=digest(p["codigo"]))
        else:
            kwargs={}
            if nome=="itr":
                fonte=b/"crivo_lab/dados"
                tmp=w/"conversao"
                convert([fonte/"cvm"],fonte/"emissor.csv",tmp,mode="quarter")
                kwargs["dados"]=api.carregar_acoes(fonte/"cotacoes_teste.csv",tmp/"fundamentals.csv")
            if nome=="piloto":
                kwargs["dados"]=dados
            pr=api.formalizar("piloto" if nome=="piloto" else p["perfil"],p["codigo"])
            rr=api.executar(pr,confirmado=pr["id"],lean=lean,**kwargs)
            rr.conferir()
            r,m=rr.relatorio,rr.memoria
            proj=projecao(m,r["curva"])
            info=dict(lean=r["formal"],classe=r["origem"]["classe"],linhas_entrada=len(m["entradas"]),
                      estatistica=r["estatistica"]["estado"],regra=digest(pr["codigo"]),id=r["id"])
            if nome=="ciclo":
                info["chaves_referencia"]=sorted(k for k in m["metricas"] if 'selic' in k or 'cdi' in k)
        exigir(not lean or info["lean"]=="PASSOU" or (nome=="filtrada" and lado=="a"),"Lean pendente")
        info.update(nav_final=proj["saldos"][-1]["nav_cent"],metricas=len(proj["metricas"][0]),hash_projecao=digest(proj))
        meta[nome]=info
        save(w/(lado+"-"+nome+".json"),proj)
    if lado=="b":
        ex=a/"exemplos"
        try:
            fontes.juros_cliente(ex/"cliente_pu.csv",ex/"cliente_cdi.csv",inicio="2025-01-07")
            curto="ACEITO"
        except ValueError as e:
            curto=str(e)
    else:
        ex=a/"exemplos"
        pr=api.formalizar("juros_local",api.exemplo("premio"))
        ar=[ex/"cliente_pu.csv",ex/"cliente_cdi.csv"]
        rr=api.executar(pr,confirmado=pr["id"],lean=lean,dados=api.carregar_juros(*ar),arquivos=ar,inicio="2025-01-07")
        curto=dict(sessoes=rr.relatorio["indicadores"]["sessoes"],parecer=rr.relatorio["parecer_nativo"],
                   estatistica=rr.relatorio["estatistica"]["estado"])
    save(w/(lado+"-metas.json"),dict(casos=meta,curto=curto))


def filho(w,sub,lado,dados=None,lean=False):
    args=[sys.executable,"-IB",str(Path(__file__).resolve()),"--interno",sub,lado,str(w)]
    if dados:args.extend(["--piloto",str(dados)])
    if lean:args.append("--lean")
    subprocess.run(args,check=True,cwd=w,env={**os.environ,"PYTHONUTF8":"1"})


def contraprovas(p):
    x=copy.deepcopy(p)
    x["saldos"][-1]["nav_cent"]+=1
    c=comparar(p,x)["saldos"]
    exigir(c["divergentes"]==1 and c["primeira"]["dia"]=="2025-03-24","Centavo ignorado")
    y=copy.deepcopy(p)
    y["metricas"][0]["volatility_annualized"]=0.0
    v=comparar(p,y)["metricas"]
    exigir(v["divergentes"]==1 and v["primeira"]["campos"]==["volatility_annualized"],"Volatilidade ignorada")
    z=copy.deepcopy(p)
    z["eventos"].append(dict(dia="2025-03-24",seq=1))
    e=comparar(p,z)["eventos"]
    exigir(e["divergentes"]==1,"Evento final não detectado")
    return dict(centavo=c,volatilidade=v,evento=e)


def reunir(w):
    a,b=[ler(w/(l+"-metas.json")) for l in ("a","b")]
    out={"casos":{},"janela_curta":[a["curto"],b["curto"]]}
    for nome,ar in a['casos'].items():
        br=b['casos'][nome]
        x,y=[ler(w/(l+"-"+nome+".json")) for l in ("a","b")]
        camadas=comparar(x,y)
        out['casos'][nome]=dict(a=ar,b=br,camadas=camadas,
            coincide=all(not v["divergentes"] for v in camadas.values()))
        if nome=="momentum":
            out["negativos"]=contraprovas(x)
    textos=ler(w/"perguntas-a.json")+ler(w/"perguntas-b.json")
    save(w/"textos.json",textos)
    for l in ("a","b"):filho(w,"perguntas",l)
    out["pedidos"]=[dict(pedido=t,a=u,b=v) for t,u,v in zip(textos,ler(w/"pt-a.json"),ler(w/"pt-b.json"),strict=True)]
    return out


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zips",type=Path,default=Path("."))
    ap.add_argument("--piloto",type=Path,help="Pasta contendo os três originais identificados do piloto")
    ap.add_argument("--lean",action="store_true")
    ap.add_argument("--saida",type=Path,default=Path("comparacao-local.json"))
    ap.add_argument("--interno",nargs=3,help=argparse.SUPPRESS)
    args=ap.parse_args()
    if args.interno:
        modo,lado,raiz=args.interno
        w=Path(raiz)
        if modo=="ler":
            executar_lado(lado,w,args.piloto,args.lean)
        else:
            _,_,api=iniciar(w,lado)
            save(w/("pt-"+lado+".json"),perguntas(api,lado,ler(w/"textos.json")))
        return
    exigir(not args.saida.exists(),"Use um nome de saída novo")
    with tempfile.TemporaryDirectory(prefix="crivo_uniao_") as tmp:
        w=Path(tmp)
        dif=extrair(w,args.zips.resolve())
        dados=args.piloto.resolve() if args.piloto else None
        for lado in ("b","a"):
            filho(w,"ler",lado,dados,args.lean)
        resultado=reunir(w)
        resultado.update(arquivos=FIXOS,diferencas=dif,python=sys.version,lean_solicitado=args.lean,
                         piloto="REEXECUTADO" if dados else "PENDENTE",contrato="comparacao/0.1")
        save(args.saida,resultado)
        n=sum(x["coincide"] for x in resultado["casos"].values())
        print(n,"de",len(resultado["casos"]),"projeções coincidentes")
        return 0 if n==len(resultado["casos"]) else 3


if __name__=="__main__":
    raise SystemExit(main())
