"""Gera a demonstração autocontida a partir de validar_casos.py. Sem executar hipóteses novas."""
import argparse
from pathlib import Path
import crivoq as c
from crivoq.pagina import html

def gerar(pasta,saida):
    chaves="ciclo filtrada premio momentum itr piloto dois35 dois40 oito35 oito40".split()
    a=c.Auditor(pasta/"diario",lean=False)
    estudos={}
    respostas={}
    for k in chaves:
        f=pasta/(k+".zip")
        if k=="piloto" and not f.exists():
            continue
        e=c.reabrir(f)
        if a.obter(e["id"])!=e:
            raise ValueError("Diário e arquivo diferentes em "+k)
        if e["garantias"]["estado"]!="PASSOU":
            raise ValueError("A demonstração oficial exige a conferência formal de "+k)
        estudos[k]=e
        dia={"ciclo":"29/11/2019","itr":"08/08/2025"}.get(k,e["resumo"]["ultimo"])
        respostas[k]=a.consultar(e["id"],"Por que em "+dia+"?")["resposta"]
    comparacao=a.comparar(estudos["ciclo"]["id"],estudos["filtrada"]["id"])
    if not comparacao["explicacao"]:
        raise ValueError("Par sem evidência da agenda")
    saida.write_bytes(html(dict(estudos=estudos,comparacao=comparacao,consultas=respostas)).encode())
    print(len(estudos),"estudos •",saida.name,saida.stat().st_size,"bytes")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("casos",type=Path)
    ap.add_argument("saida",type=Path)
    args=ap.parse_args()
    gerar(args.casos,args.saida)
