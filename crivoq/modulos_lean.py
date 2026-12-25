"""Reuso delimitado de módulos Lean estáticos. Nenhum resultado de instância é guardado."""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import file_digest
from pathlib import Path
import subprocess

from .perfil import etapa
from .util import sha


_modulos = ContextVar("crivo_modulos_lean", default=None)
_OPCOES = ("-DwarningAsError=true",)


@contextmanager
def reutilizar_modelos():
    """Delimita um lote síncrono de conferências com a mesma instalação local de Lean."""
    modulos = {}
    token = _modulos.set(modulos)
    try:
        yield
    finally:
        _modulos.reset(token)
        modulos.clear()


def _chave(nome, codigo, exe, versao):
    caminho = Path(exe).resolve(strict=True)
    with caminho.open("rb") as f:
        digest = file_digest(f, "sha256").hexdigest()
    return (nome, sha(codigo), str(caminho), digest, versao, _OPCOES)


def executar(run, pasta, exe, versao, fonte, namespace):
    """Mesmo arquivo lógico nos dois modos. O módulo não recebe dados da instância."""
    modulos = _modulos.get()
    destino = pasta / "Conferencia.lean"
    cmd = [exe, *_OPCOES, destino.name]
    if modulos is None:
        destino.write_bytes(fonte.encode())
        with etapa("lean.instancia.integral"):
            return run(cmd, pasta)
    if namespace not in ("Mandato", "Execucao"):
        raise ValueError("Módulo Lean desconhecido")
    marcador = "\nnamespace " + namespace + "\nset_option maxRecDepth "
    modelo, separador, instancia = fonte.rpartition(marcador)
    if not separador or not modelo.rstrip().endswith("end " + namespace):
        raise ValueError("Não foi possível separar o modelo Lean da instância")
    codigo = modelo.encode()
    with etapa("lean.instancia.identidade"):
        chave = _chave(namespace, codigo, exe, versao)
    nome = namespace + ".olean"
    if chave not in modulos:
        with etapa("lean.instancia.compilar"):
            src = namespace + ".lean"
            (pasta / src).write_bytes(codigo)
            r = run([exe, *_OPCOES, "-o", nome, src], pasta)
            if r.returncode:
                return r
            modulos[chave] = ((pasta / nome).read_bytes(), r.stdout)
    else:
        with etapa("lean.instancia.reusar"):
            (pasta / nome).write_bytes(modulos[chave][0])
    # Cada chamada usa uma nova pasta e requer uma prova da instância inteira.
    destino.write_bytes(("import " + namespace + separador + instancia).encode())
    with etapa("lean.instancia.conferir"):
        r = run(cmd, pasta)
    return subprocess.CompletedProcess(r.args, r.returncode, modulos[chave][1] + "\n" + r.stdout, r.stderr)
