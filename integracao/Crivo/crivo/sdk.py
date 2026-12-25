"""Integração Python local. Os callbacks são código confiável do analista."""

import inspect
from bisect import bisect_left
from dataclasses import dataclass
from .dados import canon, sha
from .linguagem import Erro


@dataclass(frozen=True, slots=True)
class Janela:
    dia: str
    vencimento: str
    taxas_pb: tuple[int, ...]

    @property
    def taxa_pb(self):
        return self.taxas_pb[-1]


@dataclass(frozen=True)
class Mandato:
    peso: int = 40
    limite: int = 50
    periodo: int = 21
    atraso: int = 2
    custo_pb: int = 4

    def externo(self):
        return (
            f"estrategia PythonLocal\nativo PREFIXADO_LONGO\nquando externo\n"
            f"alocar {self.peso}%\nlimite {self.limite}%\na_cada {self.periodo}\n"
            f"atraso {self.atraso}\ncusto {self.custo_pb}pb\n"
        )


def _entrada(estrategia, params, m, comparar):
    inicio = max(0, bisect_left(m.dias, m.inicio_estudo) - 20)
    indices = range(inicio, len(m.dias) - 2)
    datas = m.dias[inicio:-2]
    fonte = None
    if callable(estrategia):
        try:
            fonte = sha(inspect.getsource(estrategia).encode())
        except (TypeError, OSError):
            pass

        def calcular(t):
            return estrategia(Janela(m.dias[t], m.longos[t], tuple(m.taxas[: t + 1])), **params)

        valores = [calcular(i) for i in indices]
        if valores != [calcular(i) for i in indices]:
            raise Erro("Callback instável em duas execuções")
    else:
        if params:
            raise Erro("Parâmetros exigem callback")
        if hasattr(estrategia, "columns"):
            if set(estrategia.columns) != {"dia", "sinal"} or len(estrategia.columns) != 2:
                raise Erro("DataFrame deve conter dia e sinal")
            itens = zip(estrategia["dia"].tolist(), estrategia["sinal"].tolist())
        elif isinstance(estrategia, dict) or hasattr(estrategia, "items"):
            itens = estrategia.items()
        else:
            raise Erro("Use uma função, DSL, Series ou DataFrame")
        mapeado = {}
        for d, v in itens:
            if hasattr(d, "isoformat"):
                if hasattr(d, "hour") and (
                    d.hour or d.minute or d.second or d.microsecond or d.tzinfo
                ):
                    raise Erro("Datas de sinal exigem dia civil sem horário")
                d = d.isoformat()[:10]
            if d in mapeado:
                raise Erro("Data repetida " + str(d))
            mapeado[d] = v
        if set(mapeado) != set(datas):
            raise Erro("Fita fora do calendário efetivo dos sinais")
        valores = [mapeado[d] for d in datas]
    sinais = []
    for d, v in zip(datas, valores):
        if type(v).__module__ == "numpy" and type(v).__name__ in ("bool", "bool_"):
            v = bool(v)
        if type(v) is not bool:
            raise Erro(f"Sinal em {d} precisa ser booleano")
        sinais.append([d, v])
    return dict(
        modo="comparado" if comparar else "externo",
        sinais=sinais,
        fonte_sha256=fonte,
        parametros_sha256=sha(canon(params).encode()),
    )
