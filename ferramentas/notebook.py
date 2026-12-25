"""Reconstrói o notebook e executa as próprias células Python em ordem, sem servidor Jupyter."""
import io,json,contextlib,platform
from pathlib import Path
root=Path(__file__).resolve().parents[1]
cells=[]
env={}
def add(text,code=False):
    i=len(cells)+1
    c=dict(cell_type="code" if code else "markdown",id=f"quantirect-{i:02d}",metadata={},
           source=text.strip().splitlines(keepends=True))
    if code:
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(compile(text.strip(),f"celula-{i}","exec"),env,env)
        s=buf.getvalue()
        c.update(execution_count=sum(x["cell_type"]=="code" for x in cells)+1,
                 outputs=[dict(output_type="stream",name="stdout",text=s.splitlines(keepends=True))] if s else [])
        print("Célula",i,"OK",s[:170])
    cells.append(c)
add("""# Quantirect · uma revisão em Python

Instale a roda incluída no ZIP no ambiente do kernel. A tabela em pandas é opcional. Usamos uma carteira sintética e um diário temporário. As células executam uma sequência de teste predefinida. Numa pesquisa nova, leia os parâmetros antes de executar a célula de confirmação. Para o replay formal, instale Lean e Lake 4.19.0 e troque `lean=False` para `lean=True`.""")
add("""
import quantirect as c
from tempfile import TemporaryDirectory
from copy import deepcopy
pasta = TemporaryDirectory()
a = c.Auditor(pasta.name, lean=False)
q = a.propor(c.exemplos()[11]["texto"])
print(c.__version__, q["estado"], q["resposta"])
""",True)
add("## 1 · Resolver o teto e verificar a base")
add("""
proposta = a.propor("35% e saldo em caixa", q)
plano = a.preparar(proposta, simbolos=("SIMA3", "SIMB3"))
print(proposta["codigo"])
print(plano["dados"]["origem"]["classe"], plano["politicas"]["universo"], plano["id"])
""",True)
add("## 2 · Confirmar a execução e conferir uma decisão")
add("""
estudo = a.executar(plano, confirmado=plano["id"])
assert estudo["resumo"]["final_cent"] == 9345613
print(estudo["conclusao"], estudo["lean"]["estado"], estudo["resumo"]["final_cent"], "centavos")
print(a.consultar(estudo["id"], "Por que em 04/03/2024?")["resposta"])
try:
    tabela = c.tabela(estudo, "negocios")
    print(tabela[["dia", "instrumento", "q", "tarifa_cent"]].head(3).to_string(index=False))
except ImportError:
    print("pandas opcional. A memória em JSON continua acessível.")
""",True)
add("## 3 · Comparar outro teto e capturar o primeiro desvio")
add("""
p40 = a.preparar(a.propor("40% e saldo em caixa", q), simbolos=("SIMA3", "SIMB3"))
print(p40["politicas"]["limite_pb"], "pb", p40["id"])
""",True)
add("""
outro = a.executar(p40, confirmado=p40["id"])
comparacao = a.comparar(estudo["id"], outro["id"])
print(comparacao["primeiro_nav"])
print(comparacao["final"])
assert comparacao["final"]["impacto_cent"] == -112895
""",True)
add("""## 4 · Um erro que só a comparação detalhada identifica

A fita abaixo é uma cópia alterada para controle negativo. Na conciliação real, forneça a fita do pesquisador independente.""")
add("""
p = a.preparar(c.exemplos()[4]["texto"])
print(p["proposta"]["titulo"], p["id"], p["dados"]["origem"]["classe"])
""",True)
add("""
m = a.executar(p, confirmado=p["id"])
fita = c.sinais(m)
fita["2024-02-01"]["notas"]["SIMA3"] = "999"
for modo in ("pesos", "detalhado"):
    r = c.comparar_sinais(m, fita, modo=modo)
    print(modo, r["estado"], r["cortes"], r["escopo"], r["primeira"])
assert r["estado"] == "DIVERGENTE"
""",True)
add("## 5 · Reabrir e repetir sem transferir aceite")
add("""
pacote = a.exportar(estudo["id"])
assert c.reabrir(pacote) == estudo
with TemporaryDirectory() as outra_pasta:
    resultado = c.Auditor(outra_pasta, lean=a.lean).reproduzir(pacote)
print(resultado)
assert resultado["mesmo_id"] and not resultado["aceite_herdado"]
pasta.cleanup()
""",True)
out=dict(cells=cells,metadata={"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},
    "language_info":{"name":"python","version":platform.python_version()}},nbformat=4,nbformat_minor=5)
(root/"exemplos/Quantirect.ipynb").write_text(json.dumps(out,ensure_ascii=False,indent=1)+"\n",encoding="utf8",newline="\n")
