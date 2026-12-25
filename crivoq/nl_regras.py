"""Análise estrita de pedidos curtos em português. Cada trecho deve ser consumido."""

import re
from decimal import Decimal
from unicodedata import normalize

from .nl_forma import BOLSA, JUROS, arquivo, campos, emitir, numero


class Duvida(ValueError):
    def __init__(self, mensagem, mercado=None, pendente=""):
        super().__init__(mensagem)
        self.mercado = mercado
        self.pendente = pendente


class ForaGramatica(Duvida):
    """Candidato à reescrita opcional por um modelo local."""


def normalizar(t):
    t = "".join(c for c in normalize("NFD", t.casefold()) if not 0x300 <= ord(c) <= 0x36F)
    t = t.replace("≥", ">=").replace("≤", "<=").replace("a.a.", "ao ano").replace("a.a", "ao ano")
    t = re.sub(r"(?<!\w)(\d{1,3}(?:\.\d{3})+)(?![\d.])(?! *%)", lambda m: m[1].replace(".", ""), t)
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)
    t = re.sub(r"[?!;,:]|(?<!\d)\.|\.(?!\d)", " ", t)
    return " ".join(t.split())


_PB = r"(?:pbs?|bps?|pontos?[- ]base)"
_N = r"([0-9]{1,14}(?:\.[0-9]{1,6})?)"
_I = r"([0-9]{1,9})"
_MOD = r"(?:(?:para|pra|de|em|igual a|seja|for para|for|a|ate|maximo de|minimo de|=) )?"
_DIA = r"(?: (?:pregoes|pregao|dias?|sessoes|sessao|observacoes))?"
_SINAL = r"(momentum|volatilidade|liquidez|media movel|roe|lucro|fechamento)"
_TAXA = r"(?:taxa(?: anual)?|juros?)(?: (?:for|ficar|estiver|de|seja|chegar a))? "
_COMPARADORES = {
    "maior ou igual a": ">=",
    "menor ou igual a": "<=",
    "igual a": "==",
    "maior que": ">",
    "menor que": "<",
    "superior a": ">",
    "inferior a": "<",
    "pelo menos": ">=",
    "no minimo": ">=",
    "minimo de": ">=",
    "minima de": ">=",
    "no maximo": "<=",
    "maximo de": "<=",
    "maxima de": "<=",
    "a partir de": ">=",
    "acima de": ">",
    "abaixo de": "<",
    "superar": ">",
    "atingir": ">=",
    ">=": ">=",
    "<=": "<=",
    ">": ">",
    "<": "<",
}
_CMP = "(" + "|".join(_COMPARADORES) + ")"
SEM_CUSTOS = r"\bsem (?:custos?|tarifas?) (?:nem|e sem) (?:deslizamento|slippage)\b"
_RESIDUAL = (
    r"(?:(?:deixe|mantenha|deixar|manter) )?(?:o )?"
    r"(?:(?:saldo(?: restante| residual)?|restante|resto|excedente|residual) "
    r"(?:(?:fica|ficara) )?(?:em|no) caixa|caixa residual)"
)
_CONTAGEM = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
             "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10}
_TOTAL = re.compile(r"\bcusto total " + _MOD + _N + r" *(%|" + _PB + r")(?=\s|$)")
_SEM_UNIDADE = re.compile(
    r"\b(custos?|tarifa|corretagem|deslizamento|slippage) " + _MOD + _N
    + r"(?=\s|$)(?! *(?:%|" + _PB + r")(?=\s|$))"
)
_ESTRITO = r"maior que|menor que|inferior a|superior a|acima de|abaixo de|[<>](?!=)"
LIMIAR_ESTRITO = re.compile(_TAXA + r"(?:de )?(?:estritamente )?(?:" + _ESTRITO + r") *\d")
_MAP = {
    "momentum": "momentum",
    "volatilidade": "volatility",
    "liquidez": "liquidity",
    "media movel": "sma",
    "roe": "roe",
    "lucro": "profit",
    "fechamento": "close",
}
# Evitar retirar palavras desconhecidas ou números sem unidade silenciosamente.
_PADROES = [
    (
        "estatuto",
        r"(?:como funciona|explique|explique a regra|resuma|quais as premissas|o que significa|o que muda|como ficou|como funciona a regra)",
    ),
    ("rotulo", r"(ciclo|contraria|premio|qualidade|reversao)"),
    ("ltn", r"(?:ltns?|(?:mercado )?secundario)"),
    ("tesouro", r"(?:tesouro(?: direto)?|td)"),
    ("acoes", r"(?:acoes|acao|bolsa|b3|papeis|ativos)"),
    ("residual", _RESIDUAL),
    ("sem_custos", SEM_CUSTOS),
    (
        "tarifa",
        r"(custo|custos|tarifa|corretagem|slippage|deslizamento)(?: por lado)? "
        + _MOD
        + _N
        + r" *("
        + _PB
        + r"|%)(?: por lado| por operacao)?",
    ),
    (
        "cap",
        r"(?:teto|cap|limite|peso maximo|exposicao maxima)(?: por (?:acao|ativo|papel|codigo))? "
        + _MOD
        + _N
        + r" *%(?: por (?:acao|ativo|papel|codigo))?",
    ),
    (
        "weight",
        r"(?:alocar|aloque|alocacao|alocando|invista|investir|aplicar|aplique|exposicao|peso|alvo|alocar ate|comprar) "
        + _MOD
        + _N
        + r" *%",
    ),
    ("step", r"(?:a cada|de|intervalo de|passo de) " + _I + r" (?:pregoes|pregao|dias?|sessoes|sessao)"),
    ("lag", r"(?:atraso|defasagem|defasado|lag) " + _MOD + _I + _DIA),
    (
        "media",
        r"(?:"
        + _TAXA
        + r")?(abaixo da|acima da|menor que a|maior que a|<|>) *media(?: movel)?(?: de)? "
        + _I
        + _DIA,
    ),
    (
        "movimento",
        r"(?:taxa )?(queda|alta|cair|subir|suba|caia)(?: de)?(?: pelo menos| de pelo menos| minima de)? "
        + _I
        + r" *"
        + _PB
        + r" (?:em|nos ultimos) "
        + _I
        + _DIA,
    ),
    ("limiar", _TAXA + r"(?:de )?(?:estritamente (?=" + _ESTRITO + r"))?" + _CMP
     + r" *" + _N + r" *(%|" + _PB + r")(?: ao ano)?"),
    (
        "limiar2",
        r"(?:taxa|juros?) (minima|minimo|maxima|maximo) "
        + _MOD
        + _N
        + r" *(%|"
        + _PB
        + r")(?: ao ano)?",
    ),
    (
        "top",
        r"(?:top|top de|selecione|selecionar|escolha|escolher) (?:as |os |ate )?"
        + _I
        + r"(?: (?:acoes|acao|papeis|ativos))?",
    ),
    ("ntop", r"(?:ate )?" + _I + r" (?:acoes|acao|ativos|papeis)"),
    ("top_texto", r"(" + "|".join(_CONTAGEM) + r") (?:acoes|acao|ativos|papeis)"),
    (
        "rebalance",
        r"(mensal(?:mente)?|semanal(?:mente)?|diario|diaria(?:mente)?|todo mes|a cada mes|toda semana|todo dia)",
    ),
    ("lot", r"lote " + _MOD + _I + r"(?: acoes)?"),
    (
        "cash",
        r"(?:capital|caixa|patrimonio)(?: inicial)? "
        + _MOD
        + r"(?:r\$ *)?"
        + _N
        + r"( mil)?(?: reais)?",
    ),
    (
        "rank",
        r"(?:por |de |com )?(maior|menor|melhor|pior|maiores|menores|melhores|piores) (?:valor de )?"
        + _SINAL
        + r"(?: (?:de |em |nos ultimos |nas ultimas )?"
        + _I
        + _DIA
        + r")?",
    ),
    (
        "filtro",
        _SINAL
        + r"(?: (?:de )?"
        + _I
        + _DIA
        + r")? "
        + _CMP
        + r" *(r\$ *)?([+-]?\d+(?:\.\d+)?) *(%|milhao|milhoes|mil)?",
    ),
    ("positivo", r"(lucro|roe) positivo"),
    ("janela", r"(momentum|volatilidade|janela)(?: " + _MOD + _I + _DIA + r")?"),
    ("unir", r"(ou|e)"),
    (
        "intro",
        r"(?:vamos|por favor|ola|me|quero|gostaria|poderia|eu|ideia|mesma|mesmo|tambem|entender|resumir|pode|voces|voce|investir|investigue|investigar|investimento|aplique|estude|estudar|avalie|testar|testando|faz|faca|um|uma|de|do|da|das|dos|a|as|o|os|em|na|nas|no|nos|com|para|pra|se|quando|que|caso|usar|use|usando|assuma|considere|apenas|sobre|do tipo|regra|estrategia|perfil|cenario|hipotese|simulacao|simule|simular|teste|testa|rodar|rode|roda|analise|analisar|avaliar|avalie|ver|backtest|backtesting|carteira|monte|montar|compra|compre|modelar|selecionar|selecione|escolher|escolha|rankeie|entre|troque|trocar|ajuste|ajustar|altere|alterar|mudar|mude|modifique|reduza|reduzir|aumente|aumentar|coloque|defina|agora|entao|mantendo o resto|demais parametros iguais|seguir|frequencia|rebalancear|rebalance|rebalanceamento|reequilibrar|revisar|revise|revisao|reavalie|reavaliar|de juros|prefixados?|titulos?|mais longo|longo|do governo|de renda fixa|pesos iguais|posicoes iguais|compare com o cdi|contra o cdi|contra a selic|compare com a selic|esta|essa|esse|este|modelo)",
    ),
]
_LEX = [(k, re.compile(p + r"(?=\s|$)")) for k, p in _PADROES]


def _tokens(t):
    i = 0
    while i < len(t):
        for nome, exp in _LEX:
            m = exp.match(t, i)
            if m:
                i = m.end() + 1
                yield nome, m.groups()
                break
        else:
            termo = t[i : i + 48].strip()
            raise ForaGramatica(
                f"Como devo interpretar “{termo}”? Use um dos exemplos, informe outro critério ou cole a DSL."
            )


def _inteiro(x):
    d = Decimal(x)
    if d != int(d):
        raise Duvida("Esse campo exige um inteiro na unidade indicada. Qual valor devo usar?")
    return int(d)


def _sinal(nome, n):
    op = _MAP[nome]
    janela = op in ("sma", "momentum", "volatility", "liquidity")
    if janela and n is None:
        raise Duvida(f"Qual janela de {nome} devo usar, em pregões?", "acoes")
    if not janela and n:
        raise Duvida(f"O campo {nome} não recebe uma janela. Quer usar outro indicador?", "acoes")
    return op + (f"({n})" if n else "")


def _filtro(g):
    nome, n, cmp, reais, v, un = g
    s = _sinal(nome, n)
    razao = nome in ("momentum", "volatilidade", "roe")
    if razao != (un == "%") or (razao and reais):
        raise Duvida(
            "Use % para ROE, volatilidade ou momentum e reais para valores monetários.", "acoes"
        )
    valor = Decimal(v) * {"mil": 1000, "milhao": 10**6, "milhoes": 10**6}.get(un, 1)
    return f"{s} {_COMPARADORES[cmp]} {numero(valor)}" + ("%" if razao else "")


def interpretar(t, anterior=None):
    """Toda linha desconhecida interrompe a interpretação. Parâmetro repetido exige revisão."""
    anterior = anterior or {}
    perfil = anterior.get("mercado") if anterior.get("mercado") in ("acoes", "ltn", "tesouro") else None
    passado = anterior.get("codigo") if perfil and anterior.get("estado") == "PRONTA" else None
    mercados = set()
    modelos = set()
    params = {}
    condicoes = []
    filtros = []
    junta = []
    explicar = False
    residual = False

    def campo(k, v):
        if k in params:
            raise Duvida(f"Há mais de um valor para {k}. Qual deles devo testar?")
        params[k] = v

    # Nunca usar um trecho pendente como DSL nem como código livre.
    completar = t in ("tesouro", "tesouro direto", "ltn", "secundario") or re.fullmatch(
        r"(?:limite|teto|cap)(?: de)? [0-9]{1,3} *%", t
    )
    if anterior.get("estado") == "ESCLARECER" and completar:
        rascunho = anterior.get("pendente")
        if type(rascunho) is str and 0 < len(rascunho) <= 4096:
            t = rascunho + " " + t

    if m := _TOTAL.search(t):
        total = numero(Decimal(m[1]) * (100 if m[2] == "%" else 1), pt=True)
        raise Duvida(
            f"Como dividir o custo total de {total} pb entre tarifa e deslizamento? "
            "Informe os dois valores em pb para evitar a dupla contagem."
        )
    if m := _SEM_UNIDADE.search(t):
        raise Duvida(f"Qual é a unidade de {m[1]} de {m[2].replace('.', ',')}? "
                     "Especifique o valor em pontos-base (pb) ou em percentual (%).")

    for k, g in _tokens(t):
        if k == "estatuto":
            explicar = True
        elif k in ("ltn", "tesouro", "acoes"):
            mercados.add(k)
        elif k == "rotulo":
            modelos.add(g[0])
        elif k == "residual":
            residual = True
        elif k == "sem_custos":
            campo("fee", 0)
            campo("slippage", 0)
        elif k == "tarifa":
            chave = "slippage" if g[0] in ("slippage", "deslizamento") else "fee"
            campo(chave, _inteiro(Decimal(g[1]) * (100 if g[2] == "%" else 1)))
        elif k == "cap":
            campo(k, numero(g[0]))
        elif k == "top_texto":
            campo("top", _CONTAGEM[g[0]])
        elif k in ("weight", "lag", "step", "top", "lot", "ntop"):
            campo("top" if k == "ntop" else k, _inteiro(g[0]))
        elif k == "media":
            comp = "<" if g[0] in ("abaixo da", "menor que a", "<") else ">"
            condicoes.append(f"taxa {comp} media({g[1]})")
        elif k == "movimento":
            op = "queda" if g[0] in ("queda", "cair", "caia") else "alta"
            condicoes.append(f"{op}({g[2]}) >= {g[1]}pb")
        elif k in ("limiar", "limiar2"):
            cmp = _COMPARADORES.get(g[0], ">=" if g[0].startswith("min") else "<=")
            if cmp == "==":
                raise Duvida("Para juros, use uma taxa mínima ou máxima. Qual delas deseja?")
            # As taxas da DSL nativa são pontos-base inteiros.
            valor = _inteiro(Decimal(g[1]) * (100 if g[2] == "%" else 1))
            valor += int(cmp == ">") - int(cmp == "<")
            condicoes.append(f"taxa {cmp[0]}= {valor}pb")
        elif k == "rebalance":
            campo(
                k,
                "monthly"
                if g[0].startswith("mensal") or g[0] in ("todo mes", "a cada mes")
                else "weekly"
                if g[0].startswith("semanal") or g[0] == "toda semana"
                else "daily",
            )
        elif k == "cash":
            campo(k, numero(Decimal(g[0]) * (1000 if g[1] else 1)))
        elif k == "rank":
            campo(k, _sinal(g[1], g[2]))
            campo("direction", "desc" if g[0].startswith(("mai", "mel")) else "asc")
        elif k == "filtro":
            filtros.append(_filtro(g))
        elif k == "positivo":
            filtros.append(_MAP[g[0]] + " > 0" + ("%" if g[0] == "roe" else ""))
        elif k == "janela":
            if g[0] != "janela":
                modelos.add(g[0])
            if g[1]:
                campo("janela", int(g[1]))
            elif g[0] == "janela":
                raise Duvida("Qual o tamanho da janela em pregões?")
        elif k == "unir":
            junta.append((g[0], len(condicoes), len(filtros)))

    if len(modelos) > 1 or len(mercados) > 1:
        raise Duvida("Envie uma hipótese de um mercado por vez. Qual quer testar primeiro?")
    modelo = next(iter(modelos), None)
    mercado = next(iter(mercados), None)
    fixa = bool(modelo in JUROS or condicoes or params.keys() & {"weight", "step", "lag"})
    acoes = bool(
        modelo in BOLSA or filtros or params.keys() & {"rank", "rebalance", "top", "lot", "slippage"}
    )
    if (fixa and acoes) or (fixa and mercado == "acoes") or (acoes and mercado in ("ltn", "tesouro")):
        raise Duvida("O pedido mistura regras de ações e juros. Qual hipótese deseja testar primeiro?")
    mercado = mercado or ("acoes" if acoes else perfil)
    if fixa and mercado not in ("ltn", "tesouro"):
        raise Duvida("Quer usar LTN do secundário ou Tesouro Direto?", pendente=t)
    if not mercado:
        raise ForaGramatica("Deseja estudar juros (LTN ou Tesouro Direto) ou uma carteira de ações?")
    if "cdi" in t and mercado != "ltn" or "selic" in t and mercado != "tesouro":
        raise Duvida("A referência depende da base. Use CDI para LTN e Selic para Tesouro Direto.")
    if "pesos iguais" in t and mercado != "acoes":
        raise Duvida("Pesos iguais estão disponíveis apenas para ações.")
    if residual and mercado != "acoes":
        raise Duvida("O saldo livre em juros é remunerado pela referência da base. Confirma essa política?")
    if "cash" in params and mercado != "acoes":
        if params["cash"] != "100000":
            raise Duvida("A simulação de juros usa R$ 100 mil. Deseja testar com esse valor?", mercado)
        params.pop("cash")
    if not (modelo or params or condicoes or filtros or explicar or (passado and mercado != perfil)):
        raise Duvida(
            "Qual regra deseja simular? Tente Ciclo ou Prêmio em juros, Momentum ou Qualidade em ações.",
            mercado,
        )
    if any(op == "ou" and not (0 < j < len(condicoes)) for op, j, _ in junta):
        raise Duvida(
            "Há uma alternativa ambígua no pedido. Use uma regra por vez ou descreva as condições na DSL."
        )
    if re.search(r"\b(?:aumente|aumentar|reduza|reduzir)\b", t) and not re.search(
        r"\b(?:para|pra)\b", t
    ):
        raise Duvida(
            "Qual deve ser o valor final? Escreva, por exemplo, 'troque o custo para 8 pb'.", mercado
        )
    if modelo:
        c = campos(arquivo(modelo), mercado)
    elif condicoes:
        # Regras de juros avulsas herdam apenas os parâmetros operacionais de Prêmio.
        continuar = (
            passado
            and perfil in ("ltn", "tesouro")
            and re.match(r"(?:e se|mude|altere|ajuste|troque)\b", t)
        )
        c = campos(passado if continuar else arquivo("premio"), mercado)
        c["name"] = "Hipotese"
    elif "rank" in params:
        c = campos(arquivo("momentum"), mercado)
        c.update(name="IdeiaBR", where="true")
    elif passado and (mercado == "acoes") == (perfil == "acoes"):
        c = campos(passado, mercado)
    else:
        raise Duvida(
            "Qual é a regra de seleção? Informe o critério de taxa, o indicador de ordenação ou o nome da estratégia.",
            mercado,
        )
    if condicoes:
        if modelo:
            raise Duvida(
                "Especificou uma regra nomeada e outra condição. Use apenas a condição ou edite o código da estratégia.",
                mercado,
            )
        rel = {op for op, i, _ in junta if 0 < i < len(condicoes)}
        if len(rel) > 1 or len(condicoes) > 1 and not rel:
            raise Duvida("As condições de juros usam somente 'e' ou somente 'ou'?", mercado)
        c["when"] = (" ou " if rel == {"ou"} else " e ").join(condicoes)
        if c["when"] == "taxa >= 1200pb" and not continuar:
            c["name"] = "Premio"
    if filtros:
        if len(filtros) > 4:
            raise Duvida("Use até quatro filtros em português ou cole o programa completo.", mercado)
        if c["where"] == "true":
            c["where"] = " and ".join(filtros)
        else:
            chaves = set()
            for expr in filtros:
                key = expr.split()[0]
                if key in chaves:
                    raise Duvida(
                        "Mais de uma condição altera o mesmo indicador. Confirme a regra diretamente na DSL.",
                        mercado,
                    )
                chaves.add(key)
                # Ajustar o único filtro de ROE de Qualidade. Outros filtros são
                # aditivos, e uma repetição com novo valor exige edição explícita.
                if (
                    "not " not in c["where"]
                    and " or " not in c["where"]
                    and expr in c["where"]
                    and re.search(re.escape(expr) + r"(?=$|[ )])", c["where"])
                ):
                    continue
                if (
                    key == "roe"
                    and c["name"] == "QualidadeBR"
                    and c["where"].count("roe") == 1
                    and " or " not in c["where"]
                    and "not" not in c["where"]
                ):
                    novo, n = re.subn(r"roe (?:>=|>|<=|<) -?[0-9.]+%", expr, c["where"])
                    if n:
                        c["where"] = novo
                        continue
                if key in c["where"]:
                    raise Duvida(
                        "Uma condição para o mesmo indicador já existe. Edite a expressão na DSL para evitar ambiguidade.",
                        mercado,
                    )
                c["where"] = f"({c['where']}) and {expr}"
    if "janela" in params:
        n = params.pop("janela")
        rank = c.get("rank", "")
        j = re.fullmatch(r"(volatility|momentum|liquidity|sma)\([0-9]+\)", rank)
        if not j:
            raise Duvida(
                "Qual indicador deve ter a janela alterada? Ajuste o código para indicar o campo.",
                mercado,
            )
        novo = f"{j[1]}({n})"
        c["where"] = c["where"].replace(rank, novo)
        c["rank"] = novo
    if params.keys() - c.keys():
        raise Duvida("Há parâmetros incompatíveis com esse mercado. Revise a regra.", mercado)
    c.update(params)
    if (
        mercado != "acoes"
        and not modelo
        and condicoes
        and "cap" not in params
        and c["weight"] > int(c["cap"])
    ):
        raise Duvida(
            f"Qual deve ser o limite para a alocação de {c['weight']}%? O padrão dessa regra é {c['cap']}%.",
            mercado,
            t,
        )
    origem = "ajuste" if passado and not (modelo or condicoes or "rank" in params) else "portugues"
    return emitir(c, mercado), mercado, origem
