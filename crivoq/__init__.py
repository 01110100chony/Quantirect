"""Crivo 0.4 • pesquisa histórica e auditoria local."""

from pathlib import Path
import sys

__version__ = "0.4.0a2"
PACOTE = Path(__file__).resolve().parent
FONTES = PACOTE / "_nativos" if (PACOTE / "_nativos").is_dir() else PACOTE.parent / "integracao"
CR, QB = FONTES / "Crivo", FONTES / "QuantB3"
for nome, pasta in (("crivo", CR), ("quantb3", QB)):
    if nome in sys.modules and Path(sys.modules[nome].__file__).resolve().parent != pasta / nome:
        raise ImportError(f"Já há outra versão de {nome} carregada. Use uma sessão limpa.")
    if str(pasta) not in sys.path:
        sys.path.insert(0, str(pasta))

from .perfil import perfilar
from .modulos_lean import reutilizar_modelos
from .aplicacao import Auditor
from .sessao import conferir_sessao
from .arquivo import ler_legado, reabrir, exportar, checar, recibo
from .conversa import exemplos, propor
from .sdk import comparar_sinais, sinais, tabela, Janela, JanelaAcoes, Selecao, Mandato
from .memoria import comparar, comparar_saldos, migrar
from .diario import Diario

from .nl_local import Reescritor
