"""Tempos de parede do caminho síncrono. Nenhum parâmetro ou resultado é registrado."""
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from functools import wraps
from time import perf_counter_ns

_ativo = ContextVar("crivo_perfil", default=None)


class _Perfil:
    def __init__(self):
        self._pilha = []
        self._etapas = {}
        self._inicio = perf_counter_ns()
        self._total = None

    @contextmanager
    def medir(self, nome):
        linha = self._etapas.setdefault(nome, dict(chamadas=0, excecoes=0, inclusivo_ns=0, proprio_ns=0))
        self._pilha.append(0)
        inicio = perf_counter_ns()
        try:
            yield
        except BaseException:
            linha["excecoes"] += 1
            raise
        finally:
            duracao = perf_counter_ns() - inicio
            filhos = self._pilha.pop()
            if self._pilha:
                self._pilha[-1] += duracao
            linha["chamadas"] += 1
            linha["inclusivo_ns"] += duracao
            linha["proprio_ns"] += duracao - filhos

    def relatorio(self):
        if self._total is None:
            raise RuntimeError("Encerre a medição antes de ler os tempos")
        etapas = {nome: dict(r) for nome, r in self._etapas.items()}
        fora = self._total - sum(r["proprio_ns"] for r in etapas.values())
        return dict(formato="crivo.perfil/1", relogio="perf_counter_ns", total_ns=self._total,
                    fora_ns=fora, etapas=etapas)


@contextmanager
def perfilar():
    """Cria um perfil por bloco síncrono. Em tarefas concorrentes, abra um bloco por tarefa."""
    p = _Perfil()
    token = _ativo.set(p)
    try:
        yield p
    finally:
        _ativo.reset(token)
        p._total = perf_counter_ns() - p._inicio


def etapa(nome):
    p = _ativo.get()
    return nullcontext() if p is None else p.medir(nome)


def medir(nome):
    def decorar(func):
        @wraps(func)
        def medir_chamada(*args, **kwargs):
            p = _ativo.get()
            if p is None:
                return func(*args, **kwargs)
            with p.medir(nome):
                return func(*args, **kwargs)
        return medir_chamada
    return decorar
