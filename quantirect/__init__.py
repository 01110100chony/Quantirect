"""API pública do Quantirect. Os contratos e tipos são compartilhados com crivoq."""

from crivoq import (
    Auditor, Diario, Janela, JanelaAcoes, Mandato, Reescritor, Selecao,
    checar, comparar, comparar_saldos, comparar_sinais,
    conferir_sessao, exemplos, exportar, fontes, ler_legado, migrar,
    perfilar, propor, reabrir, recibo, reutilizar_modelos, sinais, tabela,
)

from crivoq import asoflab
from crivoq.mercado import Mercado
from crivoq.mercado.analise import comparar_ativos, radar
from crivoq.integracao import Integracao
from crivoq.asoflab.identidade import VERSAO as __version__

__all__ = [
    "Auditor", "Diario", "Janela", "JanelaAcoes", "Mandato", "Reescritor", "Selecao",
    "__version__", "comparar_ativos", "radar", "Integracao", "Mercado", "asoflab", "checar", "comparar", "comparar_saldos", "comparar_sinais",
    "conferir_sessao", "exemplos", "exportar", "fontes", "ler_legado", "migrar",
    "perfilar", "propor", "reabrir", "recibo", "reutilizar_modelos", "sinais", "tabela",
]
