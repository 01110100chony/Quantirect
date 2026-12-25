"""Demonstração repetível em um diário temporário. As confirmações são automáticas apenas para estes casos de teste."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import crivoq as c

def demonstrar(pasta,lean=False):
    a=c.Auditor(pasta,lean=lean)
    texto=c.exemplos()[11]["texto"]
    pergunta=a.propor(texto)
    print(texto,"\n",pergunta["resposta"])
    assert pergunta["estado"]=="ESCLARECER"
    estudos=[]
    for teto in (35,40):
        prop=a.propor(f"{teto}% e saldo em caixa",pergunta)
        p=a.preparar(prop,simbolos=("SIMA3","SIMB3"))
        print(prop["resposta"],"•",p["dados"]["origem"]["classe"],"•",p["id"])
        assert p["politicas"]["limite_pb"]==teto*100
        e=a.executar(p,confirmado=p["id"])
        if lean:assert e["garantias"]["estado"]=="PASSOU"
        estudos.append(e)
        print(e["conclusao"],e["resumo"]["final_cent"],"centavos",e["sinal"])
    print(a.consultar(estudos[0]["id"],"Por que em 04/03/2024?")["resposta"])
    dif=a.comparar(estudos[0]["id"],estudos[1]["id"])
    assert dif["final"]["impacto_cent"]==-112895
    print("Comparação • 40% menos 35%",dif["final"])
    arquivo=a.exportar(estudos[0]["id"])
    assert c.reabrir(arquivo)==estudos[0]
    print("Reprodução",a.reproduzir(arquivo))
    print("Último elo",a.diario.verificar())

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean",action="store_true")
    opt=parser.parse_args()
    with TemporaryDirectory() as d:demonstrar(Path(d),opt.lean)
