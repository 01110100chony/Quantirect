"""Valida as duas campanhas preservadas e cada dossiê distribuído sem precisar de Lean."""
from pathlib import Path
import io,json,zipfile,hashlib
import crivoq as c

p=Path(__file__).resolve().parents[1]
def ler(nome):
    return json.loads((p/nome).read_bytes())
a,b=ler("evidencias/casos.json"),ler("evidencias/repeticao.json")
esperado=ler("goldens/031.json")
controles=ler("evidencias/adversario.json")
ref=ler("goldens/paridade.json")["casos"]
assert len(a)==17 and len(ref)==13 and a.keys()==b.keys()==esperado.keys()==controles.keys()
for k,x in a.items():
    assert x["estado"]==x["lean"]==x["garantias"]=="PASSOU"
    assert all(x[h]==b[k][h] for h in ("id","economia","dossie_sha256"))
    assert all(x[h]==v for h,v in esperado[k].items() if h!="plano")
    if k in ref:assert x["projecao"]==ref[k]["b"]["hash_projecao"]
    assert controles[k]["estudo"]==x["id"] and controles[k]["vinculo"]["memoria_sha256"]==x["economia"]
    assert all(t["evidencia"] and t["detalhe"] for t in controles[k]["critica"])
print(len(a),"estudos, duas campanhas idênticas em hash do ZIP, estudo e memória.")
print(len(ref),"projeções anteriores comparadas.")
pastas=sorted((p/"exemplos/dossies").glob("*.zip"))
assert len(pastas)==10
for f in pastas:
    raw=f.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==a[f.stem]["dossie_sha256"]
    e=c.reabrir(raw)
    assert e["id"]==a[f.stem]["id"] and e["economia"]==a[f.stem]["economia"]
    assert e["auditoria"]["aceite_humano"] is None
    print(f.name,e["origem"]["classe"],e["lean"]["estado"],e["conclusao"],e["resumo"]["final_cent"])
    if f.stem=="itr":
        for tirar in ("recibo.json","memoria.json","verificacao.json","decisoes.jsonl","SHA256SUMS"):
            alterado=io.BytesIO()
            with zipfile.ZipFile(io.BytesIO(raw)) as antigo,zipfile.ZipFile(alterado,"w") as novo:
                for chave in antigo.namelist():
                    if chave!=tirar:novo.writestr(chave,antigo.read(chave))
            try:c.reabrir(alterado.getvalue())
            except ValueError as erro:print("Recusa por ausência de",tirar,str(erro))
            else:raise AssertionError("Dossiê parcial reaberto "+tirar)
print("Dossiês íntegros e cinco importações incompletas recusadas.")
