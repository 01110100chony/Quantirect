"""Empacotamento determinístico. Confere a roda contra fontes, manifestos e artefatos fixados."""
from pathlib import Path
import hashlib,zipfile,sys,io
R=Path(__file__).resolve().parents[1]
NOME="Quantirect-0.6.1"
ARQS={".gitattributes",".gitignore","README.md","DESIGN.md","AGENTS.md","Iniciar-Windows.cmd","Iniciar.sh","lean-toolchain",
      "LICENSE","NOTICE.md","MANIFEST.in","setup.py","pyproject.toml","Quantirect-0.4.0a2.html"}
PASTAS={"quantirect","docs","crivoq","dist","evidencias","exemplos","ferramentas","goldens","integracao","referencias","tests"}
IGNORAR={".lake","__pycache__",".git",".ipynb_checkpoints",".crivo","build",".venv"}
def sha(dados):return hashlib.sha256(dados).hexdigest()
def arquivos():
    for p in sorted(R.rglob("*")):
        rel=p.relative_to(R)
        if any(x in IGNORAR or x.endswith(".egg-info") for x in rel.parts):continue
        if rel.parts[0] not in PASTAS and str(rel) not in ARQS: continue
        if p.is_symlink():raise ValueError("Link simbólico "+str(rel))
        if not p.is_file() or p.suffix in (".pyc",".olean",".ilean"):continue
        if p.suffix in (".db",".sqlite3",".pem",".key") or p.name.startswith(".env"):
            raise ValueError("Conteúdo privado potencial "+str(rel))
        yield rel.as_posix(),p

def conferir_roda(itens):
    (f,)=(R/"dist").glob("*.whl")
    with zipfile.ZipFile(f) as z:
        if z.testzip(): raise ValueError("Roda inválida")
        internos={k for k in z.namelist() if k.startswith(("crivoq/","quantirect/")) and not k.endswith("/")}
        for k,p in itens.items():
            if k.startswith(("crivoq/","quantirect/","integracao/")):
                nome="crivoq/_nativos/"+k.removeprefix("integracao/") if k.startswith("integracao/") else k
                if nome not in internos or z.read(nome)!=p.read_bytes():
                    raise ValueError("Reconstrua o wheel, diferença em "+nome)
                internos.remove(nome)
        if internos:raise ValueError("Arquivos inesperados no wheel "+repr(internos))
    print("Fontes e recursos do wheel idênticos aos do projeto",sha(f.read_bytes()))

def pacote(dest):
    out=dest/(NOME+".zip")
    if out.exists():raise FileExistsError(out)
    itens=dict(arquivos())
    for nome in ("LICENSE","NOTICE.md","integracao/Crivo/NOTICE.md",
                 "crivoq/assets/dm-sans-OFL.txt","crivoq/assets/fraunces-OFL.txt"):
        if nome not in itens or not itens[nome].read_bytes().strip():
            raise ValueError("Aviso legal ausente ou vazio: "+nome)
    conferir_roda(itens)
    proibidos=("Crivo_Repasse","COTAHIST_M052024","dfp_cia_aberta_2023.zip","itr_cia_aberta_2024.zip","gabarito.json")
    if any(any(t in k for t in proibidos) for k in itens):
        raise ValueError("Remova repasses e originais restritos da árvore de distribuição")
    dest.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"x") as z:
        def inserir(k,b):
            f=zipfile.ZipInfo(NOME+"/"+k,(2026,12,24,12,0,0))
            f.create_system=3
            f.external_attr=(0o100755 if k.endswith(".sh") else 0o100644)<<16
            z.writestr(f,b,compress_type=zipfile.ZIP_STORED if k.endswith((".zip",".gz",".whl")) else zipfile.ZIP_DEFLATED)
        sums=[]
        for k,p in itens.items():
            raw=p.read_bytes()
            inserir(k,raw)
            sums.append(sha(raw)+"  "+k+"\n")
        inserir("SHA256SUMS","".join(sums).encode())
    with zipfile.ZipFile(out) as z:
        if z.testzip():raise ValueError("Arquivo final corrompido")
        print(out.name,len(z.namelist()),"arquivos",out.stat().st_size,"bytes",sha(out.read_bytes()))
if __name__=="__main__":pacote(Path(sys.argv[1]))
