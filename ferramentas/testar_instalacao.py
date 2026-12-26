"""Instala a roda local em ambiente temporário sem dependências. Nunca usa o diretório de fontes."""
import argparse,hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
from time import sleep


class PastaTeste(tempfile.TemporaryDirectory):
    def cleanup(self):
        try:
            super().cleanup()
        except PermissionError as erro:
            # No Windows o último processo pode manter a pasta raiz vazia aberta.
            raiz = Path(self.name)
            if getattr(erro,"winerror",None)!=32 or erro.filename!=self.name:
                raise
            for atraso in (.1,.2,.4,.8,1.6):
                sleep(atraso)
                try:
                    raiz.rmdir()
                    return
                except PermissionError as tentativa:
                    if getattr(tentativa,"winerror",None)!=32:
                        raise
            raise


R=Path(__file__).resolve().parents[1]
def conferir_somas():
    for linha in (R/"SHA256SUMS").read_text(encoding="utf-8").splitlines():
        h,n=linha.split("  ",1)
        with (R/n).open("rb") as entrada:
            if hashlib.file_digest(entrada,"sha256").hexdigest()!=h:
                raise ValueError("Arquivo alterado "+n)
    print("Manifesto íntegro",flush=True)

def principal():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean",action="store_true")
    parser.add_argument("--suite",action="store_true")
    parser.add_argument("--piloto",type=Path)
    parser.add_argument("--tetos",action="store_true")
    opt=parser.parse_args()
    if (R/"SHA256SUMS").is_file():
        conferir_somas()
    (wheel,)=(R/"dist").glob("*.whl")
    print("Roda",wheel.name,hashlib.sha256(wheel.read_bytes()).hexdigest(),flush=True)
    with PastaTeste(prefix="crivo teste ") as tmp:
        d=Path(tmp)
        v=d/"ambiente"
        exe=v/("Scripts" if os.name=="nt" else "bin")
        py=exe/("python.exe" if os.name=="nt" else "python")
        cli=exe/("quantirect.exe" if os.name=="nt" else "quantirect")
        anterior=exe/("crivo.exe" if os.name=="nt" else "crivo")
        env={k:v for k,v in os.environ.items() if k not in {"PYTHONPATH","PYTHONHOME","CRIVO_TESTAR_LEAN","CRIVO_PILOTO"}}
        env.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",PIP_NO_INDEX="1")
        if opt.piloto:env["CRIVO_PILOTO"]=str(opt.piloto.resolve())
        if opt.lean:env["CRIVO_TESTAR_LEAN"]="1"
        def chamar(*cmd):
            a=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,encoding="utf-8")
            if a.returncode!=0:
                raise RuntimeError("Processo falhou. "+str(cmd[0])+" "+a.stdout[-900:])
            return a.stdout.strip()
        chamar(sys.executable,"-m","venv","--without-pip",v)
        chamar(sys.executable,"-m","pip","--python",py,"install","--no-index","--no-deps",wheel)
        assert chamar(cli,"--versao")==chamar(anterior,"--versao")=="0.6.1"
        assert chamar(py,"-IB","-m","quantirect","--versao")=="0.6.1"
        print(chamar(py,"-IB","-X","utf8","-c",'''
from pathlib import Path
import sys, crivoq as c, crivo, quantb3
import quantirect as q
assert q.Auditor is c.Auditor and q.__version__ == q.asoflab.VERSAO
for m in (q,c,crivo,quantb3):
    assert Path(m.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
assert not any("referencias/" in i.replace(chr(92),"/") for i in sys.path)
assert not (c.CR/"crivo/registro.py").exists() and not (c.QB/"quantb3/server.py").exists()
print("Python",sys.version.split()[0],"Quantirect",c.__version__,"módulos exclusivos da roda")
'''),flush=True)
        def crivo(*args):
            return json.loads(chamar(cli,*args))
        ex=crivo("exemplos")
        flags=["--lean"] if opt.lean else []
        casos=[("ciclo",0,19172109),("momentum",4,10815914)]
        if opt.tetos:
            casos.extend([("dois35",11,9345613),("dois40",11,9232718),("oito35",11,9222031),("oito40",11,9222031)])
        ref=R/"goldens/031.json"
        for nome,i,esperado in casos:
            p=crivo("propor",ex[i]["texto"])
            if i==11:
                assert p["estado"]=="ESCLARECER"
                p=crivo("propor",nome[-2:]+"% e saldo em caixa","--contexto",p["id"],
                        *(["--dois"] if nome.startswith("dois") else []))
            e=crivo("executar",p["confirmar_plano"],*flags)
            assert e["resumo"]["final_cent"]==esperado and e["conclusao"]!="DIVERGENTE"
            arq=nome+".zip"
            crivo("exportar",e["id"],arq)
            r=crivo("--pasta","outro","reproduzir",arq,*flags,*(["--estrito"] if opt.lean else []))
            assert r["estado"]=="COINCIDE" and r["escopo"]==("ESTRITO" if opt.lean else "MEMORIA_E_RESUMO")
            assert not r["aceite_herdado"] and r["mesmo_id"] and r["recibos_identicos"]
            if opt.lean:assert r["integral"] and not r["motivos"] and r["lean"]==r["garantias"]=="PASSOU"
            if ref.exists():assert r["economia"]==json.loads(ref.read_bytes())[nome]["economia"]
            print(nome,esperado,r["estado"],r["escopo"],"Lean",r["lean"],"ID e recibo idênticos",r["estudo"],flush=True)
        assert not crivo("--pasta","outro","historico")
        if opt.suite:
            subprocess.run([py,"-IB","-X","utf8","-m","unittest","discover","-s",R/"tests","-v"],env=env,cwd=d,check=True)
    print("Instalação limpa, exportação e reprodução em processos distintos concluídas.",flush=True)
if __name__=="__main__":
    principal()
