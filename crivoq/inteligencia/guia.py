"""Conversa educativa. Sem acesso ao diário, ao compilador ou à execução."""
from dataclasses import dataclass
from decimal import Decimal
import re

from ..assistente import _BLOQUEAR
from ..consulta import _pct
from ..nl_regras import normalizar


@dataclass(frozen=True)
class Conceito:
    nome: str
    padrao: str
    resumo: str
    conta: str
    exemplo: str
    teste: str = ""
    pergunta: str = ""


def _variacao(inicio, fim):
    return _pct(Decimal(fim) / inicio - 1)


def _covariancia():
    a = list(map(Decimal, ("-0.01","0","0.01")))
    b = list(map(Decimal, ("-0.02","0","0.02")))
    n = len(a)
    ma, mb = sum(a)/n, sum(b)/n
    valor = sum((x-ma)*(y-mb) for x,y in zip(a,b))/(n-1)
    return ("Imagine três pregões. A teve retornos de −1%, 0% e +1%. B teve −2%, 0% e +2%. "
            "As médias são zero. Usando retornos em fração, a soma dos produtos dos desvios "
            f"dividida por {n-1} dá uma covariância amostral de {str(valor).replace('.',',')}.")


# Os exemplos são didáticos. Os nomes e fórmulas de seleção seguem Market.observation.
TEMAS = {
    "covariancia": Conceito("Covariância", r"co[ -]?variancia|covariance",
        "Covariância mede como dois retornos se afastam das respectivas médias nas mesmas datas. "
        "Se é positiva, tendem a ficar do mesmo lado das médias. Se é negativa, tendem a ficar em lados opostos. "
        "Ela entra no cálculo do risco de uma carteira. A correlação padroniza essa medida pela volatilidade de cada ativo.",
        "Alinhe os retornos por data e subtraia de cada série a própria média. Multiplique os desvios de cada par "
        "e some. Divida por n − 1 na estimativa amostral com pelo menos dois pares, ou por n para descrever a população.", _covariancia()),
    "momentum": Conceito("Momentum", r"momentu[mn]|momento dos precos|forca relativa dos precos",
        "Momentum mede quanto o preço de um ativo subiu ou caiu numa janela de tempo. "
        "Ao ordenar ações por momentum, você compara o desempenho passado delas na mesma janela.",
        "Momentum = (fechamento atual ÷ fechamento de N pregões atrás) − 1. "
        "O motor ajusta os preços por desdobramentos. Se faltar um dos dois preços, o sinal fica indisponível.",
        f"Imagine que uma ação passou de R$ 50 para R$ 55 em 20 pregões. "
        f"O momentum foi de {_variacao(50,55)}. Isso não diz se a alta vai continuar.",
        "As ações que mais subiram continuam à frente no mês seguinte?",
        "Escolha 3 ações por maior momentum de {n} pregões, rebalanceamento mensal, limite de 35% e saldo em caixa."),
    "volatilidade": Conceito("Volatilidade", r"volatilidade|volatil",
        "Volatilidade mede a dispersão dos retornos. Duas ações podem terminar o mês com o mesmo ganho e oscilar de formas bem diferentes.",
        "Para selecionar ações, o motor usa o desvio padrão populacional de N retornos simples consecutivos. "
        "São necessários N + 1 fechamentos. A volatilidade anualizada do resultado usa outra convenção.",
        "Uma série com retornos de +2% e −2% oscila mais do que uma com +0,2% e −0,2%, mesmo com média zero nas duas.",
        "Escolher ações que oscilaram menos reduz as quedas da carteira?",
        "Escolha 3 ações por menor volatilidade de {n} pregões, rebalanceamento mensal, limite de 35% e saldo em caixa."),
    "media": Conceito("Média móvel", r"media movel|sma",
        "A média móvel simples suaviza as variações de uma série. A cada pregão entra um valor novo e sai o mais antigo.",
        "Some os N últimos valores disponíveis em sessões consecutivas e divida por N. Na seleção de ações a série usa fechamentos ajustados por desdobramentos.",
        "Com três fechamentos de R$ 10, R$ 11 e R$ 12, a média de três pregões é R$ 11."),
    "liquidez": Conceito("Liquidez", r"liquidez|volume financeiro",
        "Liquidez é a facilidade de negociar um ativo. Aqui, o critério de liquidez das ações usa o volume financeiro médio como aproximação.",
        "Some o volume financeiro dos N pregões consecutivos e divida por N. O resultado está em reais.",
        "Volumes de R$ 1 milhão e R$ 3 milhões dão média de R$ 2 milhões em dois pregões. Isso não garante a execução de uma ordem."),
    "roe": Conceito("ROE", r"roe|retorno (?:sobre|do) (?:o )?patrimonio liquido",
        "ROE relaciona o lucro ao patrimônio líquido da empresa. É uma medida contábil, diferente da alta no preço da ação.",
        "Uma forma usual é dividir o lucro do período pelo patrimônio líquido médio. O motor lê o ROE fornecido pela base e respeita a data de disponibilidade.",
        "Um lucro de R$ 8 milhões sobre patrimônio médio de R$ 100 milhões corresponde a 8% no período.",
        "Como se comporta a estratégia Qualidade com um piso para o ROE?",
        "Teste Qualidade em ações com ROE mínimo de 8%."),
    "drawdown": Conceito("Drawdown", r"drawdown|draw down|recuo|queda maxima|maior queda",
        "Drawdown é a queda do patrimônio em relação ao maior valor já alcançado. Ela pode se acumular por vários pregões.",
        "Drawdown = (patrimônio no fechamento ÷ pico até a data) − 1. O pico começa no capital inicial. "
        "A recuperação ocorre no primeiro fechamento que alcança ou supera aquele pico.",
        f"Se uma carteira vai de R$ 100 mil a R$ 90 mil, o recuo é de {_variacao(100,90)}. "
        f"Para voltar a R$ 100 mil a partir daí, precisa subir {_variacao(90,100)}."),
    "retorno": Conceito("Retorno acumulado", r"retorno(?: acumulado)?|rentabilidade|rendimento",
        "O retorno acumulado compara o patrimônio final com o capital inicial no período simulado.",
        "Retorno = (patrimônio final ÷ capital inicial) − 1. O patrimônio do estudo já reflete os custos registrados.",
        f"Se R$ 100 mil viram R$ 112 mil sem novos aportes, o retorno acumulado é {_variacao(100,112)}."),
    "custos": Conceito("Pontos-base e tarifas", r"pontos?[- ]base|basis points?|pb|bps|tarifas?|custos?|corretagem",
        "Um ponto-base (pb) equivale a 0,01 ponto percentual. A tarifa por lado incide separadamente sobre compras e vendas.",
        "Converta a tarifa em pb para uma fração dividindo por 10.000. Multiplique pelo valor negociado e observe o arredondamento do mercado.",
        "Em uma compra de R$ 10.000, uma tarifa de 5 pb equivale a 0,05%, ou R$ 5. A venda tem sua própria tarifa."),
    "deslizamento": Conceito("Deslizamento", r"slippage|deslizamento",
        "Deslizamento é a diferença entre o preço de referência e o preço simulado da execução.",
        "No modelo de ações, o deslizamento aumenta o preço de compra e reduz o de venda. A tarifa é separada.",
        "Com preço de R$ 100 e deslizamento de 10 pb, a compra simulada usa R$ 100,10 antes da tarifa."),
    "janela": Conceito("Janela de cálculo", r"janela|pregoes|pregao",
        "Uma janela indica quanto histórico entra no indicador. Um pregão é uma sessão de negociação.",
        "Conte as sessões no calendário da base. Uma janela de 21 pregões pode atravessar dois meses civis.",
        "Você pode medir momentum em 42 pregões e rever a carteira mensalmente. São duas escolhas diferentes."),
    "rebalanceamento": Conceito("Rebalanceamento", r"rebalanceamento|rebalancear",
        "Rebalancear é rever a composição da carteira e os pesos desejados em datas definidas.",
        "Nas ações, a regra define os alvos no fechamento e as tentativas ocorrem na abertura seguinte. Em juros, a agenda usa intervalos fixos em sessões.",
        "Uma revisão mensal segue o calendário do mês. Uma revisão a cada 21 pregões pode cair em outra data."),
    "limite": Conceito("Limite por ativo", r"limite|teto|cap|peso maximo",
        "O teto limita o peso desejado de cada ativo na revisão. Os preços podem fazer o peso realizado variar depois.",
        "Na seleção com pesos iguais, compare a divisão entre os selecionados com o teto. O saldo que a regra não aloca permanece em caixa.",
        "Para dois papéis elegíveis com teto de 35% por papel, os alvos somam 70%. Sobram 30% antes dos efeitos de lotes e custos."),
    "sharpe": Conceito("Índice de Sharpe", r"sharpe",
        "O Sharpe relaciona o retorno acima de uma referência à oscilação desse excesso. Ele depende do período e da referência escolhidos.",
        "No estudo de juros, subtraia do retorno diário da carteira o retorno diário da referência. "
        "Divida a média desses excessos pelo desvio padrão amostral deles e multiplique por √252. "
        "Sem variação ou sem observações suficientes, o indicador fica indefinido.",
        "Se duas carteiras têm o mesmo excesso médio positivo, a que oscila menos em torno desse excesso terá Sharpe maior."),
    "compostos": Conceito("Juros compostos", r"juros compostos?|capitalizacao composta",
        "Com juros compostos, o rendimento de cada período passa a compor a base do período seguinte.",
        "Com taxa constante e sem aportes, o valor final é capital inicial × (1 + taxa por período) elevado ao número de períodos.",
        "Com R$ 100 a 10% por período, o saldo ilustrativo passa para R$ 110 no primeiro período e R$ 121 no segundo."),
    "selic": Conceito("Selic", r"selic",
        "A Selic é uma referência de juros no Brasil. No exemplo Tesouro Direto, o painel compara a carteira com a acumulação da Selic da base.",
        "A comparação usa a série da referência ao longo do período do estudo. A diferença entre os retornos acumulados é dada em pontos percentuais.",
        "Se o retorno da carteira for 9% e o da referência for 8%, a diferença é de 1 ponto percentual."),
    "cdi": Conceito("CDI", r"cdi",
        "O CDI serve como referência de juros. No exemplo Ciclo em LTN, ele permite comparar a carteira com a acumulação diária dessa referência.",
        "Para acumular taxas diárias, multiplique os fatores (1 + taxa do dia) e subtraia 1 ao final.",
        "Duas taxas ilustrativas de 1% em sequência resultam em 2,01% acumulados. A comparação do estudo usa as taxas da base."),
    "ltn": Conceito("LTN", r"ltns?|tesouro prefixado|titulos? prefixados?|prefixad[oa]s?|tesouro direto|juros",
        "A LTN é um título público prefixado com pagamento no vencimento. Antes dele, seu preço varia com a taxa de mercado.",
        "Mantido o prazo, uma taxa de desconto maior reduz o preço atual de um pagamento futuro. O estudo usa os preços registrados na base.",
        "Na regra Ciclo, o sinal depende da taxa em relação à média e da queda da taxa. O alvo define a parcela destinada ao título.",
        "Como a carteira se comporta ao aplicar em LTN quando os juros recuam?",
        "Teste Ciclo em LTN com alvo de 60% e limite de 70%."),
    "acoes": Conceito("Ações", r"acoes|acao|papeis|bolsa|ativos?",
        "Uma ação representa uma participação em uma empresa. No Quantirect, a base padrão de ações é sintética e serve para testar regras.",
        "Você escolhe um critério para ordenar os papéis, quantos entram, um teto por ação e quando rever a carteira.",
        "Um teste possível é comparar as ações de maior alta recente com as de menor oscilação.",
        "As ações de maior alta recente mantêm a vantagem?",
        "Escolha 3 ações por maior momentum de {n} pregões, rebalanceamento mensal, limite de 35% e saldo em caixa."),
    "hipotese": Conceito("Formular uma hipótese", r"hipotese|estrategia|backtest|regra",
        "Comece com uma pergunta que possa dar errado. Escolha o ativo, o sinal observado e o resultado que você quer comparar.",
        "Depois fixe a janela, a frequência de revisão, a seleção, os limites e o destino do saldo. Revise a base, os custos e a referência antes de simular.",
        "Por exemplo, será que as ações que mais subiram nos últimos 20 pregões continuam à frente no mês seguinte?",
        "Você pode testar essa ideia com um exemplo na base sintética.",
        "Escolha 3 ações por maior momentum de {n} pregões, rebalanceamento mensal, limite de 35% e saldo em caixa."),
}

FOCOS = ("conceito", "calculo", "exemplo", "hipotese", "simples")
_TICKER = re.compile(r"\b[a-z]{4}\d{1,2}\b")
_OI = re.compile(r"^(?:ola+|oi+|opa|e ai|bom dia|boa tarde|boa noite|hey|hello|fala(?=$| quantirect))(?: quantirect)?(?: tudo (?:bem|bom|certo))?\b *")
_APRENDER = re.compile(
    r"^(?:(?:e|mas|por favor|pode|voce|vc|poderia|me|da pra|da para|quero|gostaria de|preciso|"
    r"queria|tenho uma duvida|afinal) )*(?:o ?q(?:ue)? (?:e|eh|significa|sao|seria|quer dizer)|"
    r"o que voce sabe sobre|qual (?:a |e a |o |e o )?(?:formula|diferenca|definicao|conceito|calculo)|"
    r"como (?:eu |se |posso |faco (?:pra |para )?)?(?:calcul\w*|funciona\w*|medir|usar|interpretar|"
    r"mont\w*|criar|formular|escrever|construir|test\w*|transformar|comec\w*|faria|saber)|"
    r"como (?:e|eh) (?:o calculo|calculad[oa])|(?:expli\w+|ensina\w*|fala\w*|ajud\w*|conta\w*|"
    r"mostr\w* (?:um |uma |o |a )?(?:exemplo|formula)|d[ae] (?:um |uma )?(?:exemplo|hipotese|ideia))|"
    r"como (?:fazer|elaborar|pensar|avaliar|definir|simular)|entender|aprender|saber (?:o|como|se)|exemplo|formula|na pratica|nao entendi|mais simples|"
    r"tenho uma ideia|minha ideia|tenho uma hipotese|estou pensando|meu palpite|(?:descobrir|investigar|ver|testar) se)\b")
_IDEIAS = {
    "momentum": r"mais (?:subiram|valorizaram)|continu\w* (?:em alta|subindo|a subir)|alta recente|vem subindo|maiores altas",
    "volatilidade": r"(?:menos|pouco) (?:volateis|instaveis)|mais estaveis|oscil\w* (?:menos|pouco)|menor oscilacao",
    "drawdown": r"perda (?:desde|a partir)|demor\w* (?:pra|para) voltar ao topo",
}


_PESQUISAR = re.compile(r"^(?:(?:por favor|pode|poderia|quero|me|voce|vc) )*(?:pesquis(?:e|a|ar)|bus(?:que|ca|car)|procur(?:e|a|ar))\b")
_COMANDO = re.compile(r"\b(?:teste|simule|rode|execute|avalie|selecione|altere|corrija|ajuste|mude|reduza|"
                       r"mantenha|aumente|troque|retire|escolha|aloque|compre|venda|use|strategy|"
                       r"testar|simular|rodar|executar|capital inicial|saldo em caixa)\b|[%=]")
_PAPO = re.compile(r"^(?:e (?:se|quando|por que|como|isso)|mas |por ?que|pra que|para que|qual seria|"
                   r"isso|converse|vamos (?:falar|conversar|discutir)|me ajuda|quero (?:conversar|discutir|explorar|saber mais)|"
                   r"pode (?:aprofundar|elaborar|detalhar)|detalhe|aprofunde|continue|resuma|qual a relacao)\b")


def pesquisa_pedida(t):
    return bool(_PESQUISAR.match(_OI.sub("",t)))


def aberta(t, texto, corrigindo):
    """Último recurso depois dos leitores de estudo, cobertura e instruções."""
    if _BLOQUEAR.search(t) or _COMANDO.search(t) or not t or _TICKER.search(t):
        return False
    if corrigindo and re.search(r"\d|\b(?:alvo|custo|limite|tarifa|janela|teto|filtro|mensal|diario)\b",t):
        return False
    if texto.rstrip().endswith("?") or _PAPO.search(t):
        return True
    # Um termo isolado fora do vocabulário de estratégias também pode ser uma dúvida.
    if not corrigindo and re.fullmatch(r"[a-z][a-z-]*(?: [a-z][a-z-]*){0,3}",t):
        from .intencao import leitura
        campos = leitura(texto)
        return bool(campos) and all(x["campo"]=="desconhecido" for x in campos)
    return False


def assunto(t, estudo, corrigindo=False):
    """Apenas leitura. Não reescrever pedidos de simulação ou correções."""
    if _BLOQUEAR.search(t):
        return None
    u = _OI.sub("", t)
    u = re.sub(r"^(?:eu |por favor |voce sabe |vc sabe |sera que |queria saber )+", "", u)
    if not u and _OI.match(t):
        return "inicio"
    if u in {"obrigado","obrigada","valeu","vlw","obg"}:
        return "obrigado"
    if u in {"ajuda","socorro","como comecar","tudo bem","o que voce faz","como funciona","como usar o quantirect","como voce funciona","o que vc faz","preciso de ajuda"}:
        return "inicio"
    if re.search(r"\b(?:devo (?:comprar|vender|investir)|me recomenda|melhor (?:acao|ativo) para comprar|"
                 r"qual acao comprar|o que comprar hoje|vale a pena (?:comprar|vender|investir))\b",u):
        return "conselho"
    if u in {"quais ativos posso testar", "quais ativos tem aqui", "quais ativos", "e quais ativos"}:
        return "ativos"
    if not estudo and _TICKER.search(u) and re.match(r"(?:da (?:pra|para)|tem|ha|posso|consigo|voce|quais|qual|e possivel|e |[a-z]{4}\d)",u):
        return "papel"
    if re.search(r"\b(?:meu (?:estudo|resultado|retorno|saldo|backtest)|minha (?:carteira|simulacao)|"
                 r"(?:quanto|o que) (?:rendeu|lucrei|perdi)|(?:n?esse|n?este|do|no) estudo)\b",u):
        return None if estudo else "sem_estudo"
    if not estudo and pesquisa_pedida(u) and not _COMANDO.search(u):
        return next((k for k,c in TEMAS.items() if re.search(r"\b(?:"+c.padrao+r")\b",u)), "inferir")
    # Resultados, datas e cobertura continuam passando pelos leitores específicos.
    if re.search(r"\b(?:dados|cobertura|bases?|catalogo|historico|fontes|no estudo|nesse estudo|neste estudo|"
                 r"meu estudo|meu resultado|na simulacao|foi|foram|recebeu|aconteceu|naquele|nesse dia)\b",u):
        return None
    if not estudo and re.match(r"^(?:e se (?:for|fosse) (?:positiv|negativ)|pode (?:aprofundar|detalhar)|aprofunde|continue|resuma)",u):
        return "continuar"
    if re.fullmatch(r"(?:e )?(?:como (?:assim|eu faco|isso funciona|testo isso)|qual a conta|com \d+ pregoes|um exemplo|na pratica)",u):
        return "continuar"
    explicito = _APRENDER.search(u)
    achados = [k for k,c in TEMAS.items() if re.search(r"\b(?:"+c.padrao+r")\b", u)]
    if not explicito:
        if not estudo and re.match(r"(?:quero|gostaria de|penso em|tenho interesse em|minha ideia|que tal|tenho um palpite)",u) and any(
                re.search(v,u) for v in _IDEIAS.values()):
            explicito = True
        elif not (achados and (u.startswith("e ") or not (corrigindo or estudo)) and re.fullmatch(r"(?:e )?(?:o |a |as |um |uma )?(?:"+TEMAS[achados[0]].padrao+r")",u)):
            return None
    if _TICKER.search(u):
        return "papel"
    if re.search(r"\b(?:bitcoin|btc|cripto\w*|etfs?|opcoes|forex|ibov\w*)\b",u):
        return "fora"
    for k,v in _IDEIAS.items():
        if re.search(v,u):
            return k
    if re.search(r"\b(?:diferenca|diferenciar|versus|vs|comparar)\b",u) and len(achados)>1:
        return "contraste"
    if "janela" in achados and re.search(r"\d+ (?:pregoes|sessoes)",u):
        achados.remove("janela")
    if achados:
        return achados[0]
    if re.search(r"\b(?:isso|disso|ele|ela|desse|dessa|essa ideia|mais simples|na pratica|nao entendi|como assim|qual a conta|com \d+ pregoes)\b",u) or re.search(
            r"\b(?:calcul\w*|test\w*|exemplo|formula|funciona|aplicar)(?: por favor)?$",u):
        return "continuar"
    return "inferir"


def leitura(texto, alvo, anterior=None):
    t = normalizar(texto)
    if alvo == "continuar":
        alvo = (anterior or {}).get("tema")
        if alvo not in TEMAS:
            alvo = "incerto"
    foco = "conceito"
    if re.search(r"\b(?:test\w*|hipotese|montar|formular|ideia|investigar|descobrir|ver se|usar|palpite|que tal)\b", t) or re.fullmatch(r"(?:e )?com \d+ pregoes",t):
        foco = "hipotese"
    elif re.search(r"\b(?:exemplo|na pratica|ilustre)\b",t):
        foco = "exemplo"
    elif re.search(r"\b(?:calcul\w*|formula|conta|medir)\b",t):
        foco = "calculo"
    elif re.search(r"\b(?:simples|nao entendi|leigo|iniciante)\b",t):
        foco = "simples"
    return dict(tema=alvo, foco=foco)


def responder(x, escolha, anterior=None, *, piloto=None):
    """Fórmulas e exemplos locais. Nenhum parâmetro vem da prosa do modelo."""
    tema, foco = escolha["tema"], escolha["foco"]
    t = normalizar(x["texto"])
    guia = dict(tema=tema, foco=foco)
    if tema == "inicio":
        texto = ("Olá! Posso explicar um cálculo, mostrar quais ativos estão disponíveis ou ajudar a transformar uma ideia em uma hipótese. "
                 "O que você quer investigar?")
    elif tema == "obrigado":
        texto = "Por nada! Quer explorar outro conceito ou montar um teste?"
    elif tema == "sem_estudo":
        texto = "Abra uma simulação em Estudos para consultar valores e conferir as evidências do cálculo."
    elif tema == "conselho":
        texto = "Posso ajudar a testar uma regra histórica. Não indico o que comprar ou vender. Qual critério você quer investigar?"
    elif tema == "contraste":
        conceitos = [c for c in TEMAS.values() if re.search(r"\b(?:"+c.padrao+r")\b",t)]
        texto = "\n\n".join(c.resumo for c in conceitos[:2])
    elif piloto and tema in {"ativos", "papel"}:
        from .piloto import cobertura
        codigos = dict.fromkeys(s.upper() for s in _TICKER.findall(t))
        texto = cobertura(piloto, codigos)
    elif tema == "ativos":
        from .evidencias import base
        texto = ("Para ações, a base padrão usa oito papéis fictícios. " + ", ".join(base("acoes")["universo"]) +
                 ". Para juros, há exemplos com LTN e Tesouro Direto. Quer entender uma ação ou uma LTN?")
    elif tema == "papel":
        from .evidencias import base
        codigos = list(dict.fromkeys(s.upper() for s in _TICKER.findall(t)))
        universo = base("acoes")["universo"]
        texto = " ".join(f"{s} é um papel fictício da base padrão." if s in universo else
                         f"{s} não faz parte da base padrão de ações." for s in codigos)
        texto += " Essa base é sintética e inclui " + ", ".join(universo) + ". Quer testar uma regra com esses papéis?"
    elif tema == "fora":
        texto = "Não tenho uma base para simular esse mercado aqui. Posso explicar como testar uma ideia com ações sintéticas ou títulos prefixados."
    elif tema not in TEMAS:
        texto = "Não tenho uma explicação local para essa pergunta. Com o Azure ativo, posso discutir o conceito e pesquisar fontes públicas."
    else:
        c = TEMAS[tema]
        guia["titulo"] = c.nome
        janela = re.findall(r"\b(\d+) (?:pregoes|sessoes)\b",t)
        numeros = re.findall(r"\d+", t)
        padrao = 3 if piloto else 20
        n = (anterior or {}).get("janela",padrao) if (anterior or {}).get("tema")==tema else padrao
        if "{n}" in c.pergunta:
            if janela:
                n = int(janela[0]) if len(janela)==1 and len(janela[0])<=3 else 0
            if not 1 <= n <= 252:
                return dict(guia=dict(tema="incerto", foco=foco), referencias=[],
                            resposta="Informe uma única janela de 1 a 252 pregões para o exemplo.")
            guia["janela"] = n
        exemplo = c.exemplo
        if tema=="momentum":
            exemplo = exemplo.replace("20 pregões", f"{n} pregões")
            if foco=="exemplo":
                exemplo = (f"Compare duas ações fictícias em {n} pregões. A primeira passou de R$ 50 a R$ 55 "
                           f"({_variacao(50,55)}) e a segunda de R$ 100 a R$ 95 ({_variacao(100,95)}). "
                           "A primeira ficaria à frente na ordenação por maior momentum.")
        guia["testavel"] = bool(c.pergunta)
        if foco=="calculo":
            partes = [c.conta, exemplo]
        elif foco=="exemplo":
            partes = [exemplo, c.resumo]
        elif foco=="simples":
            partes = [exemplo, c.resumo.split(". ")[0]+"."]
        elif foco=="hipotese" and c.teste and tema!="hipotese":
            partes = [c.teste]
        else:
            partes = [c.resumo, c.conta if tema=="hipotese" else exemplo]
        if foco=="hipotese" or tema=="hipotese":
            if c.pergunta:
                sinais = [k for k in ("momentum","volatilidade","media","roe","liquidez","ltn")
                          if re.search(r"\b(?:"+TEMAS[k].padrao+r")\b",t)]
                if (len(sinais)>1 or (numeros and (numeros!=janela or len(numeros)!=1 or "{n}" not in c.pergunta))
                        or re.search(r"\b(?:sem|nao|exceto|ou|dias|filtro|lucro|custo|tarifa|limite|teto|semanal)\b", t)):
                    partes.append("Há condições a esclarecer. Escreva a janela em pregões, os filtros e os limites que quer manter. Não preparei uma regra parcial.")
                elif piloto and tema=="ltn":
                    partes = ["Para testar juros, abra uma nova hipótese. O piloto atual cobre ações."]
                elif piloto and ("mensal" in t or n >= piloto["sessoes"]-1):
                    partes.append("O recorte tem só 21 pregões. Use uma janela mais curta e revisão diária para observar as tentativas de negociação.")
                elif piloto:
                    partes = [c.resumo if tema=="hipotese" else "Como se comporta a carteira nesta amostra curta?",
                              "Exemplo editável para a base B3 e CVM. A revisão diária permite observar mais de uma decisão em maio."]
                    guia["rascunho"] = ("Escolha 2 ações por maior ROE, ROE mínimo de 8%, rebalanceamento diário, limite de 45% e saldo em caixa."
                                         if tema=="roe" else c.pergunta.format(n=n).replace("rebalanceamento mensal", "rebalanceamento diário"))
                else:
                    guia["rascunho"] = c.pergunta.format(n=n)
                    partes.append("Exemplo editável com ações sintéticas. Confira os parâmetros antes de enviar." if tema!="ltn"
                                  else "Exemplo editável com a regra Ciclo na base de LTN.")
            else:
                partes.append("Que regra você gostaria de comparar? Indique o mercado, o sinal e o parâmetro que quer mudar.")
        texto = "\n\n".join(partes)
    return dict(guia=guia, resposta=texto, referencias=[])
