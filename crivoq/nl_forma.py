"""Formas legíveis e de edição sempre derivadas da árvore que o motor compilou."""

from decimal import Decimal
from . import FONTES

from crivo.linguagem import compilar
from quantb3.dsl import parse


JUROS = {"ciclo", "premio", "contraria"}
BOLSA = {"momentum", "reversao", "volatilidade", "qualidade"}
FREQ = {"daily": "diário", "weekly": "semanal", "monthly": "mensal"}
SINAIS = {
    "momentum": "momentum",
    "sma": "média móvel",
    "liquidity": "liquidez",
    "volatility": "volatilidade",
    "close": "fechamento",
    "roe": "ROE",
    "profit": "lucro",
}
DFS = {"and": "and", "or": "or", "ge": ">=", "gt": ">", "le": "<=", "lt": "<", "ne": "!=", "eq": "=="}
PT = {"and": "e", "or": "ou", "ge": "≥", "gt": ">", "le": "≤", "lt": "<", "ne": "≠", "eq": "="}


def arquivo(nome):
    """Lista fechada. Nenhum caminho arbitrário vem de um prompt."""
    if nome in JUROS:
        perfil, ext = "Crivo", ".crivo"
    elif nome in BOLSA:
        perfil, ext = "QuantB3", ".qb"
    else:
        raise ValueError("Modelo de estratégia desconhecido.")
    return (FONTES / perfil / "examples" / (nome + ext)).read_text(encoding="utf-8")


def numero(n, pt=False):
    s = format(Decimal(n), "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",") if pt else s


def expressao(n, pt=False):
    """Reemitir a DSL de ações conserva precedência e unidades."""
    op = n["op"]

    def filho(chave):
        return expressao(n[chave], pt)

    if op == "const":
        if n["unit"] == "ratio":
            return numero(Decimal(n["value"]) * 100, pt) + "%"
        return ("R$ " if pt else "") + numero(n["value"], pt)
    if op == "bool":
        if pt:
            return "sem filtro" if n["value"] else "ninguém passa pelo filtro"
        return str(n["value"]).lower()
    if op == "not":
        return ("não " if pt else "not ") + f"({filho('arg')})"
    if op == "lag":
        if pt:
            return f"{filho('arg')} com defasagem de {n['n']} " + (
                "pregão" if n["n"] == 1 else "pregões"
            )
        return f"lag({filho('arg')}, {n['n']})"
    if op in DFS:
        valor = f"{filho('left')} {(PT if pt else DFS)[op]} {filho('right')}"
        return f"({valor})" if op in {"and", "or"} else valor
    nome = SINAIS[op] if pt else op
    if "n" not in n:
        return nome
    if pt:
        return f"{nome} de {n['n']} pregões"
    return f"{op}({n['n']})"


def predicado(r, pt=False):
    n, b = r.janela, r.pb
    t = r.tipo
    if t in {"abaixo", "acima"}:
        simbolo = "<" if t == "abaixo" else ">"
        return f"taxa {simbolo} média de {n} pregões" if pt else f"taxa {simbolo} media({n})"
    if t in {"queda", "alta"}:
        return f"{t} de pelo menos {b} pb em {n} pregões" if pt else f"{t}({n}) >= {b}pb"
    if pt:
        return f"taxa {'≥' if t == 'piso' else '≤'} {numero(Decimal(b) / 100, True)}% ao ano"
    return f"taxa {'>=' if t == 'piso' else '<='} {b}pb"


def campos(texto, mercado):
    """Edição via cláusulas tipadas, sem procurar campos em comentários da DSL."""
    if mercado == "acoes":
        a = parse(texto)
        return dict(
            name=a["name"],
            where=expressao(a["where"]),
            rank=expressao(a["rank"]),
            direction=a["direction"],
            top=a["top"],
            rebalance=a["rebalance"],
            cap=numero(Decimal(a["cap_bps"]) / 100),
            fee=a["fee_bps"],
            lot=a["lot"],
            slippage=a["slippage_bps"],
            cash=numero(Decimal(a["cash_cents"]) / 100),
        )
    a = compilar(texto)
    return dict(
        name=a.nome,
        when=(" ou " if a.qualquer else " e ").join(map(predicado, a.regras)),
        weight=a.peso // 100,
        cap=a.limite // 100,
        step=a.passo,
        lag=a.atraso,
        fee=a.custo,
    )


def emitir(c, mercado):
    if mercado == "acoes":
        return f"""strategy {c["name"]} {{
  universe B3;
  rebalance {c["rebalance"]};
  where {c["where"]};
  rank {c["rank"]} {c["direction"]};
  top {c["top"]};
  weight equal;
  cap {c["cap"]}%;
  execution next_open;
  fee {c["fee"]} bps;
  slippage {c["slippage"]} bps;
  lot {c["lot"]};
  cash {c["cash"]};
}}
"""
    return f"""estrategia {c["name"]}
ativo PREFIXADO_LONGO
quando {c["when"]}
alocar {c["weight"]}%
limite {c["cap"]}%
a_cada {c["step"]}
atraso {c["lag"]}
custo {c["fee"]}pb
"""


def resumo(codigo, mercado):
    if mercado == "acoes":
        a = parse(codigo)
        ordem = "maior" if a["direction"] == "desc" else "menor"
        filtro = expressao(a["where"], True)
        limite = numero(Decimal(a["cap_bps"]) / 100, True)
        caixa = numero(Decimal(a["cash_cents"]) / 100, True)
        periodo = "diária" if a["rebalance"] == "daily" else FREQ[a["rebalance"]]
        papeis = "um papel" if a["top"] == 1 else f"até {a['top']} papéis"
        resposta = (
            f"Seleção {periodo} de {papeis} pelo {ordem} "
            f"valor de {expressao(a['rank'], True)}. Filtro aplicado — {filtro}."
        )
        premissas = [
            f"R$ {caixa} de caixa. Pesos iguais com alvo de até {limite}% por código. A posição pode ultrapassar o alvo na abertura.",
            f"Plano no fechamento e tentativa na abertura seguinte. Lote de {a['lot']}, tarifa de {a['fee_bps']} pb e deslizamento de {a['slippage_bps']} pb.",
            "Só entram os papéis e as versões disponíveis na base escolhida. A demonstração usa dados sintéticos.",
        ]
        if a["top"] * a["cap_bps"] < 10000:
            premissas.append("Mesmo com a lista completa, a soma dos pesos-alvo fica abaixo de 100%.")
        return a["name"], resposta, premissas
    p = compilar(codigo)
    clausula = (" ou " if p.qualquer else " e ").join(predicado(r, True) for r in p.regras)
    destino = "LTN no secundário" if mercado == "ltn" else "prefixado do Tesouro Direto"
    indice = "CDI" if mercado == "ltn" else "Selic"
    preco = (
        "Preço médio histórico da LTN elegível com pelo menos 180 dias desde a emissão."
        if mercado == "ltn"
        else "Preços de compra e de venda do Tesouro Direto."
    )
    resposta = (
        f"A cada {p.passo} pregões, simule {p.peso // 100}% em {destino} se ocorrer {clausula}. "
        "Caso contrário, fique em caixa."
    )
    return (
        p.nome,
        resposta,
        [
            f"R$ 100 mil iniciais. Caixa e referência pelo {indice}. Limite de {p.limite // 100}% após rebalancear, com possível desvio entre datas.",
            f"Maior vencimento elegível no sinal, defasado em {p.atraso} pregões. Custo de {p.custo} pb por lado. Liquidação no fim da amostra.",
            preco + " A quantidade usa o preço da sessão simulada. É uma reconstrução histórica.",
        ],
    )
