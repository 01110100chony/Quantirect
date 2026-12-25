"""Células de notebook confiáveis. Nenhum callback é aceito pelo servidor HTTP."""

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from datetime import datetime
from types import MappingProxyType
from collections.abc import Mapping
from .util import exigir, sha
from .fontes import acoes, juros_cliente, padrao, documento, piloto
from crivo.sdk import Janela, Mandato, _entrada


@dataclass(frozen=True)
class JanelaAcoes:
    corte: str
    barras: tuple
    documentos: tuple


@dataclass(frozen=True)
class Selecao:
    """Pesos em pb. Declare também notas, deltas assinados e corte para a fita integral."""

    pesos_pb: Mapping[str, int]
    notas: Mapping[str, str | Fraction | float] | None = None
    planejado: Mapping[str, int] | None = None
    corte: str | None = None


_CAMPOS = {"pesos_pb", "notas", "planejado", "corte"}


def _modelo_acoes(alvos, plano, leituras, corte):
    return dict(corte=corte, pesos_pb=alvos, planejado=plano,
                notas={x["symbol"]: x["score"]["exact"] for x in leituras
                       if x["symbol"] in alvos and x.get("score")})


def _modelo_nativo(resultado):
    return {d["date"]: _modelo_acoes(d["targets"], d["planned_qty"],
                                     d["audit"], d["date"] + "T20:00:00-03:00")
            for d in resultado["decisions"]}


def _modelo_publicado(mem):
    return {d["dia"]: _modelo_acoes(d["alvos_pb"], d["planejado"],
                                    d["leituras"], d["corte"])
            for d in mem["decisoes"]}


def _registro(obj, dia):
    """Aceita o objeto do SDK, um mapa de pesos ou uma linha detalhada de sinais()."""
    if isinstance(obj, Selecao):
        obj = {k: getattr(obj, k) for k in _CAMPOS if getattr(obj, k) is not None}
    exigir(isinstance(obj, Mapping), "Seleção inválida em " + dia)
    if "pesos_pb" not in obj:
        obj = {"pesos_pb": obj}
    exigir(obj.keys() <= _CAMPOS, "Campo de sinal desconhecido em " + dia)
    v = {}
    for campo, valor in obj.items():
        if campo == "corte":
            exigir(type(valor) is str, "Corte inválido em " + dia)
            v[campo] = valor
            continue
        exigir(isinstance(valor, Mapping) and all(type(k) is str and k for k in valor),
               f"Mapa inválido de {campo} em {dia}")
        if campo == "notas":
            # Texto é exato. Um float declarado só permite confronto na precisão binária.
            exigir(all(type(x) in (str, int, Fraction) or type(x) is float and isfinite(x)
                       for x in valor.values()), "Nota inválida em " + dia)
            v[campo] = {k: x if type(x) is float else str(x) for k, x in valor.items()}
        else:
            exigir(all(type(n) is int for n in valor.values()), f"{campo} exige inteiros em {dia}")
            v[campo] = dict(valor)
    pesos = v["pesos_pb"]
    exigir(all(0 < n <= 10000 for n in pesos.values()) and sum(pesos.values()) <= 10000,
           "Pesos inválidos em " + dia)
    return v


def _calendario(fita, modelo):
    exigir(isinstance(fita, Mapping) and all(type(d) is str for d in fita),
           "Use uma fita indexada por data")
    diferentes = sorted(set(fita) ^ set(modelo))
    if diferentes:
        raise ValueError("Fita fora do calendário em " + diferentes[0] +
                         ". Envie todas as decisões, inclusive as datas em caixa.")


def _capturar(regra, dados, modelo, parametros, modo):
    # A captura segue a interface Selecao de X, usando a nomenclatura da memória Y.
    if not callable(regra):
        exigir(not parametros, "Parâmetros exigem callback")
        _calendario(regra, modelo)
    barras = tuple(MappingProxyType(dict(b)) for b in dados.bars)
    fatos = tuple(MappingProxyType(dict(f)) for f in dados.fundamentals)
    fita = {}
    for dia, previsto in modelo.items():
        corte = previsto["corte"]
        limite = datetime.fromisoformat(corte)
        j = JanelaAcoes(corte, tuple(b for b in barras if b["date"] <= dia),
                        tuple(f for f in fatos if f["ts"] <= limite))
        if callable(regra):
            v = _registro(regra(j, **parametros), dia)
            exigir(sha(v) == sha(_registro(regra(j, **parametros), dia)),
                   "Função Python instável em " + dia)
        else:
            v = _registro(regra[dia], dia)
        exigir(v["pesos_pb"].keys() <= {b["symbol"] for b in j.barras},
               "Ativo desconhecido em " + dia)
        if modo == "detalhado":
            exigir(v.keys() == _CAMPOS, "Fita detalhada incompleta em " + dia)
        fita[dia] = {"pesos_pb": v["pesos_pb"]} if modo == "pesos" else v
    return fita


def _comparar_acoes(fita, modelo):
    from .memoria import _dif
    _calendario(fita, modelo)
    comuns, declarados, erros = _CAMPOS.copy(), set(), []
    aproximadas = False
    for dia, modelo_dia in modelo.items():
        v = _registro(fita[dia], dia)
        exigir(sha(v) == sha(fita[dia]), "Fita fora do formato canônico em " + dia)
        comuns.intersection_update(v)
        declarados.update(v)
        esperado = {k: modelo_dia[k] for k in v}
        if "notas" in v:
            notas = dict(esperado["notas"])
            for k, nota in v["notas"].items():
                if type(nota) is float and k in notas:
                    aproximadas = True
                    notas[k] = float(Fraction(notas[k]))
            esperado["notas"] = notas
        dif = _dif(esperado, v)
        if dif:
            erros.append(dict(dia=dia, campo=dif[0], modelo=dif[1], python=dif[2]))
    if declarados == {"pesos_pb"}:
        modo = "pesos"
        escopo = "Somente pesos. Nota, corte declarado e plano não conferidos."
    elif comuns == _CAMPOS:
        modo = "detalhado"
        escopo = "Corte, pesos em pb, notas dos selecionados e plano com vendas negativas."
    else:
        modo = "declarado"
        escopo = "Campos declarados em cada data. Em todos os cortes, " + ", ".join(sorted(comuns)) + "."
    if aproximadas:
        escopo += " Notas em ponto flutuante comparadas na precisão declarada."
    return _relatorio(fita, erros, len(modelo), modo, sorted(comuns), escopo,
                      sum(not d["pesos_pb"] for d in modelo.values()))


def _comparar_juros(fita, dias, inicio, decisoes):
    from bisect import bisect_left
    from re import fullmatch
    exigir(isinstance(fita, dict) and set(fita) == {"modo", "sinais", "fonte_sha256", "parametros_sha256"}
           and fita["modo"] == "comparado", "Fita de juros inválida")
    for k in ("fonte_sha256", "parametros_sha256"):
        if k == "fonte_sha256" and fita[k] is None:
            continue
        exigir(type(fita[k]) is str and fullmatch("[0-9a-f]{64}", fita[k]), "Digest da fita inválido")
    esperado = dias[max(0, bisect_left(dias, inicio) - 20):-2]
    linhas = fita["sinais"]
    exigir(type(linhas) is list and len(linhas) == len(esperado) and all(
        type(x) is list and len(x) == 2 and x[0] == d and type(x[1]) is bool
        for d, x in zip(esperado, linhas)), "Fita fora do calendário dos juros")
    leitura = dict(linhas)
    erros = [dict(dia=d, campo="sinal", modelo=alvo, python=leitura[fonte])
             for d, fonte, alvo in decisoes if alvo != leitura[fonte]]
    return _relatorio(fita, erros, len(decisoes), "sinal", ["sinal"],
                      "Sinal booleano por data de decisão, excluída a liquidação.",
                      sum(not alvo for _, _, alvo in decisoes))


def _relatorio(fita, erros, cortes, modo, campos, escopo, caixa):
    return dict(formato="crivo.comparacao_python/2", estado="DIVERGENTE" if erros else "COINCIDE",
                primeira=erros[0] if erros else None, divergencias=len(erros), cortes=cortes,
                datas_caixa=caixa, modo=modo, campos_conferidos=campos, fita_sha256=sha(fita),
                fita=fita, escopo=escopo + " A reprodução confere a fita. A lógica externa fica fora da prova.")


def _juros_nativos(fita, m, resultado):
    dias = [(d["dia"], d["fonte"], bool(d["alvo"])) for d in resultado["decisoes"] if not d["final"]]
    return _comparar_juros(fita, m.dias, m.inicio_estudo, dias)


def conferir_python(regra, base, resultado, parametros=None, *, modo="declarado"):
    """Captura duas leituras por janela e compara sem substituir as decisões da DSL."""
    exigir(modo in ("pesos", "detalhado", "declarado"), "Modo de comparação inválido")
    if base.mercado != "acoes":
        exigir(modo == "declarado", "A fita de juros compara sinais booleanos")
        fita = _entrada(regra, parametros or {}, base.dados, True)
        return _juros_nativos(fita, base.dados, resultado)
    modelo = _modelo_nativo(resultado)
    fita = _capturar(regra, base.dados, modelo, parametros or {}, modo)
    return _comparar_acoes(fita, modelo)


def reconferir(comparacao, base, resultado):
    """Reprodução a partir de dados JSON. Nenhum callback ou objeto executável é importado."""
    from .contratos import copia
    fita = copia(comparacao["fita"])
    if base.mercado == "acoes":
        novo = _comparar_acoes(fita, _modelo_nativo(resultado))
    else:
        novo = _juros_nativos(fita, base.dados, resultado)
    exigir(sha(comparacao) == sha(novo), "Reprodução divergente da fita Python")
    return novo


def checar_comparacao(comparacao, memoria):
    """Confronta a gravação com a publicação, inclusive ao reabrir com o ID recalculado."""
    if comparacao is None:
        return
    fita = comparacao["fita"]
    if memoria["mercado"] == "acoes":
        novo = _comparar_acoes(fita, _modelo_publicado(memoria))
    else:
        dias = [x["dia"] for x in memoria["entradas"]]
        decisoes = [(d["dia"], d["fonte"], bool(d["alvo_pb"])) for d in memoria["decisoes"]
                    if not d["liquidacao"]]
        novo = _comparar_juros(fita, dias, memoria["saldos"][0]["dia"], decisoes)
    exigir(sha(novo) == sha(comparacao), "Resultado divergente da fita Python publicada")


def tabela(estudo, camada="saldos"):
    from .arquivo import checar
    checar(estudo)
    import pandas as pd
    from .memoria import CAMADAS

    exigir(camada in CAMADAS, "Camada desconhecida")
    return pd.DataFrame.from_records(estudo["memoria"][camada])



def sinais(estudo):
    """Fita detalhada por corte, inclusive datas sem posições. Frações como texto exato."""
    from .contratos import copia
    from .arquivo import checar
    checar(estudo)
    m=estudo["memoria"]
    if m["mercado"]!="acoes":
        return {d["dia"]:dict(fonte=d["fonte"],alvo_pb=d["alvo_pb"],instrumento=d["instrumento"],
                              taxa_pb=d["taxa_pb"]) for d in m["decisoes"] if not d["liquidacao"]}
    return copia(_modelo_publicado(m))

def comparar_sinais(estudo,fita,*,modo="detalhado"):
    """A comparação de uma fita não troca o sinal da estratégia."""
    from .memoria import _dif
    from .contratos import copia
    exigir(modo in ("detalhado","pesos"),"Modo de comparação inválido")
    esperado=sinais(estudo)
    exigir(estudo["memoria"]["mercado"]=="acoes" or modo=="detalhado","Use sinais detalhados em juros")
    if hasattr(fita,"to_dict"):
        fita=fita.to_dict(orient="index")
    exigir(isinstance(fita,Mapping) and all(type(k) is str for k in fita),"Use fita indexada por dia ISO")
    recebida={}
    for d,x in fita.items():
        if isinstance(x,Selecao):
            x = _registro(x, d)
            exigir(modo == "pesos" or x.keys() == _CAMPOS,
                   "O modo detalhado exige notas, plano e corte")
        exigir(isinstance(x,Mapping),"Registro de sinal inválido")
        v=x.get("pesos_pb",x) if modo=="pesos" else x
        recebida[d]=copia(dict(v))
    if modo=="pesos":esperado={d:x["pesos_pb"] for d,x in esperado.items()}
    erros=[]
    for d in sorted(set(esperado)|set(recebida)):
        dif=_dif(esperado.get(d),recebida.get(d))
        if dif:
            erros.append(dict(dia=d,campo=dif[0] or "corte",modelo=dif[1],python=dif[2]))
    return dict(estado="DIVERGENTE" if erros else "COINCIDE",modo=modo,cortes=len(esperado),
                datas_caixa=sum(not x.get("alvos_pb",x.get("alvo_pb")) for x in estudo["memoria"]["decisoes"]
                                if not x.get("liquidacao")),
                divergencias=len(erros),primeira=erros[0] if erros else None,fita_sha256=sha(recebida),
                estudo=estudo["id"],escopo=("Somente pesos. Nota, corte intradiário e quantidades não conferidos."
                if modo=="pesos" else "Campos exatos de cada decisão. O código do produtor da fita não é provado."))

def preparar_externo(estrategia,mandato,base,parametros=None):
    from dataclasses import asdict
    from crivo.agentes import preparar
    from .contratos import selar
    exigir(base.mercado in ("ltn","tesouro") and isinstance(mandato,Mandato),"Mandato de juros obrigatório")
    exigir(sum(d<base.dados.inicio_estudo for d in base.dados.dias)>=20,"Fita externa exige 20 sessões anteriores")
    entrada=_entrada(estrategia,parametros or {},base.dados,False)
    codigo=mandato.externo()
    ir=preparar(codigo,base.dados,entrada).ir()
    p=selar(dict(estado="PRONTA",mercado=base.mercado,perfil=base.mercado,titulo="Regra externa Python",
        origem="python",pedido="Usar fita de sinais congelada",premissas=["Confirme o mandato e a fita. O código Python é externo."],
        codigo=codigo,ir_sha256=sha(ir),pai=None))
    return p,dict(tipo="SINAL_EXTERNO",fita=entrada,parametros=asdict(mandato))

__all__=["Janela","Mandato","JanelaAcoes","Selecao","tabela","padrao","acoes","juros_cliente",
         "documento","piloto","conferir_python","sinais","comparar_sinais"]
