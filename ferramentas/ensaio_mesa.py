"""Ensaio cego de conciliação de saldos. A custódia do gabarito é do coordenador."""
import argparse,csv,hashlib,io,json,secrets,tempfile
from pathlib import Path
import crivoq as c

def sha(b):return hashlib.sha256(b).hexdigest()
def escrever(arquivo,data):
    with arquivo.open("x",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,indent=2)

def preparar(arquivo,base,pasta):
    e=c.reabrir(arquivo)
    texto=base.read_text(encoding="utf-8-sig")
    confronto=c.comparar_saldos(e["memoria"],texto)
    if not confronto["coincide"]:
        raise ValueError("Primeiro concilie a memória original e registre a diferença real à parte.")
    fonte=csv.DictReader(io.StringIO(texto))
    saldos=[dict(dia=x["dia"],nav_cent=int(x["nav_cent"])) for x in fonte]
    if len(saldos)<5:raise ValueError("Forneça pelo menos cinco fechamentos.")
    i=1+secrets.randbelow(len(saldos)-2)
    delta=secrets.choice((-1,1))*secrets.choice((1,137,2117,4050))
    alterado=secrets.choice(("A","B"))
    pasta.mkdir(parents=True,exist_ok=False)
    mesa=pasta/"entregar"
    mesa.mkdir()
    chave=dict(estudo=e["id"],original=sha(base.read_bytes()),alterado=alterado,
               dia=saldos[i]["dia"],delta_cent=delta,arquivos={})
    for nome in ("A","B"):
        buf=io.StringIO()
        writer=csv.writer(buf,lineterminator="\n")
        writer.writerow(["dia","nav_cent"])
        for j,x in enumerate(saldos):
            writer.writerow([x["dia"],x["nav_cent"]+(delta if nome==alterado and j==i else 0)])
        raw=buf.getvalue().encode()
        (mesa/(nome+".csv")).write_bytes(raw)
        chave["arquivos"][nome]=sha(raw)
    escrever(pasta/"gabarito.json",chave)
    escrever(mesa/"resposta.json",dict(estudo=e["id"],responsavel="",segundos=None,
             alertas=[],explicacao="",causa_comprovada_pelo_csv=None,estudo_reproduzido=""))
    return chave

def corrigir(pasta):
    g=json.loads((pasta/"gabarito.json").read_bytes())
    mesa=pasta/"entregar"
    r=json.loads((mesa/"resposta.json").read_bytes())
    if any(sha((mesa/(k+".csv")).read_bytes())!=v for k,v in g["arquivos"].items()):
        raise ValueError("CSV modificado após preparação.")
    if not (r["estudo"]==g["estudo"] and type(r["segundos"]) in (int,float) and r["segundos"]>0
            and r["responsavel"].strip() and r["explicacao"].strip() and type(r["causa_comprovada_pelo_csv"]) is bool
            and isinstance(r["alertas"],list)):
        raise ValueError("Preencha o formulário da sessão.")
    certo=dict(arquivo=g["alterado"],dia=g["dia"],delta_cent=g["delta_cent"])
    acerto=certo in r["alertas"]
    return dict(tempo_s=r["segundos"],detectou_erro=acerto,falsos_alertas=len(r["alertas"])-int(acerto),
                limitou_inferencia_ao_saldo=not r["causa_comprovada_pelo_csv"],
                id_reproduzido_declarado=r["estudo_reproduzido"]==g["estudo"],
                revisao_da_explicacao="PENDENTE_DE_LEITURA_HUMANA",explicacao=r["explicacao"])

def autoteste():
    from crivoq.memoria import csv_saldos
    f=Path(__file__).resolve().parents[1]/"exemplos/dossies/ciclo.zip"
    e=c.reabrir(f)
    with tempfile.TemporaryDirectory() as d:
        b=Path(d)/"base.csv"
        b.write_bytes(csv_saldos(e["memoria"]).encode())
        pasta=Path(d)/"controle"
        preparar(f,b,pasta)
        m=pasta/"entregar"
        alertas=[]
        for k in ("A","B"):
            r=c.comparar_saldos(e["memoria"],(m/(k+".csv")).read_text())
            if r["primeiro_nav"]:
                p=r["primeiro_nav"]
                alertas.append(dict(arquivo=k,dia=p["dia"],delta_cent=p["impacto_cent"]))
        assert len(alertas)==1
        x=json.loads((m/"resposta.json").read_bytes())
        x.update(responsavel="Controle automatizado",segundos=1,alertas=alertas,
                 causa_comprovada_pelo_csv=False,explicacao="Sem causa identificável.",estudo_reproduzido=e["id"])
        (m/"resposta.json").write_text(json.dumps(x),encoding="utf8")
        q=corrigir(pasta)
        assert q["detectou_erro"] and not q["falsos_alertas"] and q["limitou_inferencia_ao_saldo"]
        x["alertas"]=[dict(arquivo="C",dia="2000-01-01",delta_cent=12)]
        (m/"resposta.json").write_text(json.dumps(x),encoding="utf8")
        q=corrigir(pasta)
        assert not q["detectou_erro"] and q["falsos_alertas"]==1
        print("Controle automatizado OK. Dois CSVs, uma mutação, um falso alerta induzido. Sem medição com pessoa ou memória de terceiros.")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="acao",required=True)
    a=sub.add_parser("preparar")
    for campo in ("dossie","base","pasta"):a.add_argument(campo,type=Path)
    sub.add_parser("corrigir").add_argument("pasta",type=Path)
    sub.add_parser("autoteste")
    x=p.parse_args()
    if x.acao=="preparar":
        preparar(x.dossie,x.base,x.pasta)
        print("O coordenador deve preservar o gabarito e fornecer apenas a pasta entregar ao participante.")
    elif x.acao=="corrigir":print(json.dumps(corrigir(x.pasta),ensure_ascii=False,indent=2))
    else:autoteste()
