"""Compilação vinculada à fita externa de juros, quando fornecida."""
from bisect import bisect_left
from .linguagem import compilar, Erro


def preparar(texto, m, entrada=None):
    if entrada is None:
        return compilar(texto)
    if entrada.get("modo") not in ("comparado", "externo"):
        raise Erro("Modo de entrada inválido")
    datas = m.dias[max(0, bisect_left(m.dias, m.inicio_estudo) - 20) : -2]
    linhas = entrada["sinais"]
    if [x[0] for x in linhas] != datas or any(
        len(x) != 2 or type(x[1]) is not bool for x in linhas
    ):
        raise Erro("Fita fora do calendário ou com lacunas")
    if entrada["modo"] == "externo":
        sinais = dict(linhas)
        return compilar(texto, fita=tuple(sinais.get(d, False) for d in m.dias))
    p = compilar(texto)
    for t, (d, valor) in enumerate(linhas, max(0, bisect_left(m.dias, m.inicio_estudo) - 20)):
        esperado = bool(p.sinal(m.taxas, t + p.atraso))
        if valor != esperado:
            raise Erro(f"Sinal Python divergente em {d}, DSL={esperado}, Python={valor}")
    return p
