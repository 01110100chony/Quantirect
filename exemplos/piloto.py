"""O piloto exige os três originais documentados. Revise o ID exibido antes de repetir com --confirmar."""
import argparse
from pathlib import Path
import crivoq as c

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("dados",type=Path)
parser.add_argument("--confirmar")
parser.add_argument("--pasta",type=Path,default=Path("piloto-local"))
parser.add_argument("--lean",action="store_true")
opt=parser.parse_args()
a=c.Auditor(opt.pasta,lean=opt.lean)
b=c.fontes.piloto(opt.dados/"COTAHIST_M052024.ZIP",opt.dados)
p=a.preparar((c.QB/"examples/piloto.qb").read_text(encoding="utf8"),base=b)
print(p["proposta"]["codigo"],p["politicas"],p["dados"]["origem"]["cobertura"])
print("Confirme o plano com --confirmar",p["id"])
if opt.confirmar:
    e=a.executar(p,confirmado=opt.confirmar,base=b)
    print(e["resumo"],e["alertas"])
    if opt.lean:assert e["garantias"]["estado"]=="PASSOU"
    saida=opt.pasta/("maio-"+e["id"][:12]+".zip")
    if not saida.exists():a.exportar(e["id"],saida)
    assert c.reabrir(saida)==e
    print(saida,a.reproduzir(saida,base=b))
