"""Revisão anterior à simulação. A intenção nunca entra no objeto econômico selado.

O campo "trecho" conserva o literal na mensagem, "valor" é sua forma lexical
(sem acentos, caixa ou vírgula decimal). As unidades quantitativas e a árvore
de operadores vêm exclusivamente dos dois compiladores nativos.
"""
import re
from decimal import Decimal

from .. import assistente, contratos, conversa, fontes, nl_forma, nl_regras
from ..aplicacao import selecionar
from ..nl_regras import normalizar
from ..util import exigir, sha


FORMATO = "quantirect.intencao/1"
_MANTER = re.compile(
    r"^(?:(?:mantenha|manter|mantendo|preserve|conserve) (?:o )?(?:resto|restante|demais parametros)"
    r"|(?:deixe )?o resto igual) (?:mas )?(?:apenas |so )?"
)
_ALTERAR = r"(?:troque|mude|ajuste|altere|substitua|modifique|corrija)"
_MOV = r"(queda|alta|cair|subir|suba|caia)(?: de)?(?: pelo menos| de pelo menos| minima de)? "
_PP = re.compile(r"\b" + _MOV + r"(\d{1,5}(?:\.\d{1,6})?) *(?:ponto percentual|pontos percentuais|p ?p)\b")
_CORRIGIR_MOV = re.compile(_ALTERAR + r" (?:a )?(queda|alta) para (\d{1,4}) *(?:pb|pontos?[- ]base)"
                                      r"(?: em (\d{1,3}) (?:pregoes|sessoes))?")
_DIAS = re.compile(r"\b(\d+) dias?\b")
_EXCLUIR_PREJUIZO = r"exclua (?:as )?(?:empresas|acoes|papeis) com lucro negativo"
_NUMERO_JANELA = re.compile(r"(?:agora |e se (?:fosse |usarmos )?|e com )?(?:(momentum|volatilidade) (?:de |em )?)?"
                            r"(\d{1,4}) (?:pregoes|sessoes)(?= |$)")
_DIRECAO = re.compile(r"\b(aumente|aumentar|reduza|reduzir)\b")
_MENSAL = re.compile(r"\b(?:mensal(?:mente)?|todo mes|a cada mes)\b")
_NEGACAO = re.compile(r"(?:nao|exceto|exclua|excluir|inverta|inverter|nunca|sem|menos que zero|excetuando)(?= |$)")
_DSL = re.compile(r"(?:^|\n)\s*(?:(?:ltn|tesouro(?: direto)?|a[cç][oõ]es)\s*:\s*)?"
                  r"(?:strategy\s+|estrategia\s+\w+\s*(?:\n|$)|ativo\s+PREFIXADO_LONGO)", re.I)
_NOMES = {
    "ltn": "perfil", "tesouro": "perfil", "acoes": "perfil", "rotulo": "estrategia",
    "residual": "caixa", "sem_custos": "tarifa", "tarifa": "tarifa", "cap": "limite",
    "weight": "alocacao", "step": "intervalo", "lag": "atraso", "media": "condicao",
    "movimento": "condicao", "limiar": "condicao", "limiar2": "condicao", "filtro": "condicao",
    "positivo": "condicao", "top": "selecao", "ntop": "selecao", "top_texto": "selecao",
    "rebalance": "frequencia", "lot": "lote", "cash": "capital", "rank": "ordenacao",
    "janela": "janela", "unir": "relacao",
}
_ESPECIAIS = [
    ("condicao", re.compile(_EXCLUIR_PREJUIZO + r"(?= |$)")),
    ("heranca", re.compile(r"(?:mantenha|manter|mantendo|preserve|conserve) (?:o )?(?:resto|restante|demais parametros)(?: mas)?(?= |$)")),
    ("intro", re.compile(r"explore(?= caso itr )|explore(?= o caso itr )")),
    ("condicao", re.compile(_PP.pattern + r" (?:em|nos ultimos) \d+ (?:pregoes|sessoes|dias)(?= |$)")),
    ("condicao", re.compile(r"(?:queda|alta) para \d+ *(?:pb|pontos?[- ]base)"
                           r"(?: em \d+ (?:pregoes|sessoes))?(?= |$)")),
    ("condicao", re.compile(r"lucro trimestral acima de 400 milhoes(?= |$)")),
    ("perfil", re.compile(r"itr da cvm(?= |$)")),
    ("limite", re.compile(r"\d+(?:\.\d+)? *%(?= |$)")),
    ("tarifa", re.compile(r"custo de \d+(?: *pb)? para \d+ *(?:pb|bps)(?= |$)")),
]


def extrair(texto: str) -> list[dict[str, str]]:
    """Recorta usando o léxico nativo. Não descarta um termo não reconhecido."""
    if _DSL.search(texto):
        return [dict(campo="dsl", trecho=texto.strip(), valor=normalizar(texto))]
    # Pontuação de seção fica de fora. Separadores de decimais e milhares
    # permanecem na fatia original, independentemente da grafia canônica.
    partes, inicio, fim = [], {}, {}
    pos = 0
    for m in re.finditer(r"(?:[^\s?!;,:.]|(?<=\d)[.,](?=\d))+", texto):
        parte = normalizar(m[0])
        inicio[pos] = m.start()
        partes.append(parte)
        pos += len(parte)
        fim[pos] = m.end()
        pos += 1
    t = " ".join(partes)
    trechos = []
    i = 0
    if ajuste := _NUMERO_JANELA.match(t):
        trechos.append(dict(campo="janela", trecho=texto[inicio[0]:fim[ajuste.end()]], valor=ajuste[0]))
        i = ajuste.end()+1
    while i < len(t):
        for k, exp in _ESPECIAIS + nl_regras._LEX:
            m = exp.match(t, i)
            if m and m.end() in fim:
                valor = m[0]
                campo = _NOMES.get(k, k)
                if k == "tarifa" and valor.startswith(("deslizamento", "slippage")):
                    campo = "deslizamento"
                if k == "janela" and valor in ("momentum", "volatilidade"):
                    campo = "estrategia"
                if k == "intro" and valor.endswith((" cdi", " selic")):
                    campo = "referencia"
                break
        else:
            m = _NEGACAO.match(t, i)
            if m:
                campo, valor = "negacao", m[0]
            else:
                valor = t[i:].split(" ", 1)[0]
                campo = "desconhecido"
        j = i + len(valor)
        if campo not in ("intro", "estatuto"):
            trechos.append(dict(campo=campo, trecho=texto[inicio[i]:fim[j]], valor=valor))
        i = j + 1
    return trechos


def leitura(texto):
    """A referência vale exclusivamente para a mensagem desta investigação."""
    return [dict(ref=f"T{i}", **item) for i, item in enumerate(extrair(texto), 1)]


def _pausar(texto, ctx, mensagem, *, estado="ESCLARECER", **infos):
    p = assistente._pausa(estado, mensagem, ctx.get("mercado"), **infos)
    if ctx.get("estado") == "PRONTA" and estado == "ESCLARECER":
        p["retomar"] = dict(codigo=ctx["codigo"], mercado=ctx["mercado"])
        p["perfil"] = ctx["perfil"]
    return conversa._vincular(p, texto, ctx)


def _movimento(m, texto, ctx):
    """Edite exatamente um átomo sem mudar a junção nem a ordem das regras."""
    if ctx.get("estado") != "PRONTA" or ctx["mercado"] not in ("ltn", "tesouro"):
        return _pausar(texto, ctx, "Qual regra de juros quer corrigir?")
    mercado = ctx["mercado"]
    c = nl_forma.campos(ctx["codigo"], mercado)
    padrao = rf"\b{m[1]}\((\d+)\) >= \d+pb"
    if len(re.findall(padrao, c["when"])) != 1:
        return _pausar(texto, ctx, "Não há uma única condição desse tipo. Especifique a condição na DSL.")
    c["when"] = re.sub(padrao, lambda a: f"{m[1]}({m[3] or a[1]}) >= {m[2]}pb", c["when"])
    try:
        p = assistente.descrever(nl_forma.emitir(c, mercado), mercado)
    except ValueError as erro:
        return _pausar(texto, ctx, str(erro), estado="RECUSADA")
    p.update(origem="ajuste", mudancas=assistente._mudancas(ctx, p))
    return conversa._vincular(p, texto, ctx)


def _em_pb(m):
    pb = Decimal(m[2]) * 100
    if pb != int(pb):
        raise ValueError("A variação deve representar um número inteiro de pontos-base.")
    return f"{m[1]} {int(pb)} pb"


def _atomos(no):
    if no["op"] in ("and", "or"):
        yield from _atomos(no["left"])
        yield from _atomos(no["right"])
    else:
        yield nl_forma.expressao(no)


def _filtro_explicito(t):
    if t["campo"] != "condicao":
        return None
    if re.fullmatch(_EXCLUIR_PREJUIZO, t["valor"]):
        return "profit >= 0"
    if m := dict(nl_regras._LEX)["filtro"].fullmatch(t["valor"]):
        return nl_regras._filtro(m.groups())
    return {"lucro positivo": "profit > 0", "roe positivo": "roe > 0%",
            "lucro trimestral acima de 400 milhoes": "profit > 400000000"}.get(t["valor"])


def _preserva_filtros(p, texto):
    # A edição nativa de janela também pode trocar o mesmo indicador no
    # filtro. Uma condição explícita deve sobreviver como átomo inteiro.
    if p["mercado"] != "acoes":
        return True
    atomos = list(_atomos(nl_forma.parse(p["codigo"])["where"]))
    return all(f in atomos for t in extrair(texto) if (f := _filtro_explicito(t)))


def _direcao_valida(t, ctx, p):
    verbos = _DIRECAO.findall(t)
    if not verbos:
        return True
    if (len(verbos) != 1 or not ctx.get("codigo") or ctx["mercado"] != p["mercado"]
            or p.get("origem") != "ajuste"):
        return False
    a = nl_forma.campos(ctx["codigo"],ctx["mercado"])
    b = nl_forma.campos(p["codigo"],p["mercado"])
    diff = [k for k in a if a[k] != b[k]]
    if len(diff) != 1 or diff[0] not in ("fee","cap","lot","cash","top","weight","lag","step","slippage"):
        return False
    k = diff[0]
    return (Decimal(b[k]) > Decimal(a[k])) == verbos[0].startswith("aument")


def _interpretar(texto, ctx, *, compartilhavel=False):
    if _DSL.search(texto):
        return conversa.propor(texto, ctx)
    t = normalizar(texto)
    if assistente._BLOQUEAR.search(t):
        return _pausar(texto, ctx, "Remova ordens reais, código livre, links e credenciais.", estado="RECUSADA")
    if re.search(r"\bibov(?:espa)?\b", t):
        return _pausar(texto, ctx, "Faltam a composição histórica do Ibovespa, a série do índice "
                       "e fundamentos disponíveis em cada corte para esse universo. Não é válido "
                       "projetar a carteira atual no passado. Qual base e referência deseja usar?",
                       indisponivel=["Ibovespa"])
    if _DIAS.search(t):
        return _pausar(texto, ctx, "São dias corridos ou pregões? A janela numérica nesta edição usa "
                       "pregões. Para adotá-los, responda “pregões” ou reescreva a regra.",
                       pendente_dias=True)
    agenda = ctx.get("pendente_agenda") and not (_MENSAL.search(t) or assistente._REINICIAR.match(t))
    if agenda:
        t += " mensal"
    if _MENSAL.search(t):
        juros = re.search(r"\b(?:ltns?|tesouro|ciclo|contraria|premio|taxa|juros)\b", t)
        if juros or (ctx.get("mercado") in ("ltn", "tesouro") and not re.search(r"\bacoes\b", t)) or not (
            ctx.get("mercado") or re.search(r"\b(?:acoes|papeis|momentum|volatilidade|reversao|qualidade|bolsa)\b", t)
        ):
            simples = re.fullmatch(r"(?:quero )?(?:rebalancear |rebalanceamento )?"
                                   r"(?:mensal(?:mente)?|todo mes|a cada mes)", t)
            return _pausar(texto, ctx, "O rebalanceamento mensal está disponível em ações. Juros exigem "
                           "intervalo fixo em pregões, diferente de um mês civil. Qual mercado e regra deseja testar?",
                           pendente_agenda=bool(simples))
    if re.search(r"\b0\.\d{3}\b", texto):
        return _pausar(texto, ctx, "Separador ambíguo. Use vírgula decimal e explicite a unidade.")
    if re.search(r"\b(?:custos?|tarifa|corretagem|deslizamento|slippage|alvo|alocar|aloque|alocacao|"
                 r"invista|investir|aplicar|aplique|comprar|capital|caixa|patrimonio|lote|atraso|"
                 r"defasagem|defasado|lag|janela)(?: por lado| inicial)? (?:ate|maximo de|minimo de)\b"
                 r"|\b(?:limite|cap|teto|peso maximo|exposicao maxima)(?: por (?:acao|ativo|papel|codigo))? minimo de\b"
                 r"|\bpeso (?:ate|minimo de)\b", t):
        return _pausar(texto, ctx, "É um valor exato ou uma restrição? Especifique a regra e o limite separadamente.")
    if re.search(r"\b(?:apenas|somente) (?:com|se|quando)\b", t):
        return _pausar(texto, ctx, "Quais filtros devem permanecer? Para exigir condições exclusivas, revise a DSL.")
    manter = _MANTER.match(t)
    if manter:
        if ctx.get("estado") != "PRONTA":
            return _pausar(texto, ctx, "Qual proposta pronta devo manter? Informe a regra completa.")
        t = t[manter.end():]
    anterior = ctx.get("retomar") or ctx
    if anterior.get("codigo") and anterior.get("mercado") == "acoes":
        janela = _NUMERO_JANELA.match(t)
        if janela:
            rank = nl_forma.campos(anterior["codigo"],"acoes")["rank"].split("(")[0]
            if janela[1] and nl_regras._MAP[janela[1]] != rank:
                return _pausar(texto, ctx, "O indicador mudou. Especifique uma nova seleção ou ajuste apenas a janela.")
            t = "ajuste a janela para " + janela[2] + " pregoes" + t[janela.end():]
    if not re.search(r"\b(?:nao|nunca|exceto|sem|ou)\b", t):
        t = re.sub(r"\b" + _EXCLUIR_PREJUIZO + r"\b", "lucro maior ou igual a 0", t)
    try:
        novo = _PP.sub(_em_pb, t)
    except ValueError as erro:
        return _pausar(texto, ctx, str(erro))
    if m := _CORRIGIR_MOV.fullmatch(novo):
        return _movimento(m, texto, ctx)
    # Não substituir o pedido original por sua grafia intermediária no diário.
    p = conversa.propor(novo if novo != normalizar(texto) else texto, ctx)
    if p["estado"] == "PRONTA" and not _direcao_valida(t, anterior, p):
        return _pausar(texto, ctx, "A direção pedida não corresponde a uma mudança única. Confira o valor anterior e indique o valor final.")
    if p.get("retomar") and ctx.get("perfil") == "documento":
        p = contratos.selar(dict(p, perfil="documento"))
    if p["estado"] == "PRONTA" and not _preserva_filtros(p, texto):
        return _pausar(texto, ctx, "A janela do ranking alteraria um filtro explícito. "
                       "Separe as duas janelas na DSL.")
    if (p["estado"] == "PRONTA" and p["origem"] == "ajuste" and p["mercado"] == "acoes"
            and anterior.get("codigo") and anterior["mercado"] == "acoes"):
        antes = nl_forma.parse(anterior["codigo"])
        depois = nl_forma.parse(p["codigo"])
        # No modelo nativo, uma janela de indicador governa a ordenação e
        # seu filtro padrão. Só admitir o acoplamento quando for verificável
        # no pedido que originou o modelo. Uma DSL ou condição explícita
        # pode ter duas janelas iguais por coincidência.
        compartilhada = compartilhavel and not manter and any(v["campo"] == "janela" for v in extrair(texto))
        if (re.search(r"^(?:e |tambem |agora com |inclua |adicione )", t)
                and not set(_atomos(antes["where"])).issubset(_atomos(depois["where"]))):
            return _pausar(texto, ctx, "Isso substituiria um filtro anterior. Para combinar os limites, indique ambos na DSL.")
        if (antes["rank"] != depois["rank"] and antes["where"] != depois["where"]
                and not compartilhada):
            return _pausar(texto, ctx, "A alteração afetaria a janela de ordenação e o filtro. "
                           "Indique as duas janelas explicitamente na DSL.")
    if p["estado"] == "PRONTA" and ctx.get("estado") == "PRONTA":
        alteracao = manter or re.match(_ALTERAR + r"\b|(?:agora|tambem|e)\b", t)
        if alteracao and (p["origem"] != "ajuste" or (manter and p["mercado"] != ctx["mercado"])):
            return _pausar(texto, ctx, "Essa edição pode substituir outras condições. Para preservar o restante, "
                           "indique um único parâmetro ou revise a DSL completa.")
    return contratos.selar(dict(p, pedido=texto)) if p["pedido"] != texto else p


def _arvore(c, mercado):
    codigo = nl_forma.emitir(c, mercado)
    return nl_forma.parse(codigo) if mercado == "acoes" else nl_forma.compilar(codigo).ir()


_PAPEIS = {
    "perfil": ("perfil",), "name": ("estrategia",), "where": ("condicao",),
    "rank": ("ordenacao", "janela"), "direction": ("ordenacao",), "top": ("selecao",),
    "rebalance": ("frequencia",), "cap": ("limite",), "fee": ("tarifa",),
    "lot": ("lote",), "slippage": ("deslizamento",), "cash": ("capital",),
    "weight": ("alocacao",), "step": ("intervalo",), "lag": ("atraso",),
    "when": ("condicao",), "referencia": ("referencia",), "caixa": ("caixa",),
}
_DIRETIVAS = {"name": "estrategia", "weight": "alocar", "cap": "limite", "fee": "custo",
              "step": "a_cada", "lag": "atraso", "when": "quando"}


def _literais(campo, trechos, mercado, valor, indice):
    if trechos and trechos[0]["campo"] == "dsl":
        codigo = trechos[0]["trecho"]
        limpo = re.sub(r"(?:#|//).*", lambda m: " " * len(m[0]), codigo)
        if mercado == "acoes":
            chave = {"name": "strategy", "direction": "rank"}.get(campo, campo)
            m = re.search(r"\b" + chave + r"\s+[^;{]+", limpo)
        else:
            chave = _DIRETIVAS.get(campo, campo)
            m = re.search(r"\b" + chave + r"\s+[^\r\n]+", limpo)
        return [codigo[m.start():m.start()+len(m[0].rstrip())]] if m else []
    if campo == "where":
        return [t["trecho"] for t in trechos if _filtro_explicito(t) == valor]
    if campo == "when":
        clausulas = [t for t in trechos if t["campo"] == "condicao"]
        if len(clausulas) == 1 and (m := re.match(r"(queda|alta) para ", clausulas[0]["valor"])):
            return [clausulas[0]["trecho"]] if valor.startswith(m[1]+"(") else []
        return [clausulas[indice]["trecho"]] if indice < len(clausulas) else []
    return [t["trecho"] for t in trechos if t["campo"] in _PAPEIS[campo] or (
        campo == "slippage" and t["valor"].startswith("sem custo")
    ) or (
        campo == "perfil" and t["campo"] == "selecao" and t["valor"].endswith(("acoes", "acao", "papeis"))
    )]


def _revisao(p, ctx, pl, descartados):
    trechos = extrair(p["pedido"])
    itens = []
    ir = dict(formato=FORMATO, estado=p["estado"], proposta=p["id"], pai=p["pai"],
              trechos=trechos, campos=itens, premissas=p["premissas"],
              mudancas=list(p.get("mudancas", [])), pendencias=[])
    if pl is None:
        ir["pendencias"] = p.get("pendencias") or [p["resposta"]]
        for falta in ir["pendencias"]:
            itens.append(dict(campo=falta, valor=None, origem="desconhecido", fonte=p["id"], trechos=[]))
        return ir
    d, pol, mercado = pl["dados"], pl["politicas"], p["mercado"]
    ir.update(plano=pl["id"], regra=pl["ir"], dados=d["id"], politicas=pol)
    if ctx.get("estado") == "PRONTA" and not ir["mudancas"]:
        # Uma troca explícita de hipótese reinicia o parser, mas a revisão mantém o contraste.
        ir["mudancas"] = assistente._mudancas(ctx, p)
    anterior = ctx.get("retomar") or ctx
    ajuste = p["origem"] == "ajuste" and anterior.get("codigo")
    herdados = nl_forma.campos(anterior["codigo"], anterior["mercado"]) if ajuste else {}
    anteriores = extrair(ctx["pedido"]) if ctx and (
        p["origem"] == "esclarecimento" or ctx.get("pendente_dias") or ctx.get("pendente_dsl")
        or ctx.get("pendente") or ctx.get("pendente_agenda")
    ) else []
    padrao = "Regra " + p["titulo"]
    valores = nl_forma.campos(p["codigo"], mercado)

    def inserir(k, nome, valor, base=False, indice=None):
        evidencias = _literais(k, trechos, mercado, valor, indice)
        anteriores_k = _literais(k, anteriores, mercado, valor, indice)
        if evidencias:
            origem, fonte = "pedido", p["id"]
        elif anteriores_k or (k in herdados and (herdados[k] == valor or (
            indice is not None and valor in herdados[k]
        ))) or (
            k == "perfil" and mercado == ctx.get("mercado") and ajuste
        ):
            origem, fonte = "herdado", ctx["id"]
            evidencias = anteriores_k
        else:
            origem, fonte = "padrão", d["id"] if base else padrao
        itens.append(dict(campo=nome, valor=valor, origem=origem, fonte=fonte, trechos=evidencias))

    inserir("perfil", "Perfil", p["perfil"], True)
    for k, valor in valores.items():
        # Preservar grupos com OU e negações da DSL. As conjunções de ações
        # e as regras uniformes de juros podem receber fontes por átomo.
        if k == "when" or (k == "where" and " or " not in valor):
            if k == "when":
                partes = re.split(r" (?:e|ou) ", valor)
                relacao = "OU" if pl["ir"]["qualquer"] else "E"
            else:
                partes = list(_atomos(pl["ir"]["where"]))
                relacao = "E"
            for i, parte in enumerate(partes):
                nome = assistente._LABEL[k] + (f" {i+1} · {relacao}" if len(partes)>1 else "")
                inserir(k, nome, parte, indice=i)
        else:
            inserir(k, assistente._LABEL[k], valor)
    inserir("referencia", "Referência", pol["referencia"], True)
    inserir("caixa", "Caixa residual", pol["caixa"], True)
    if mercado != "acoes":
        inserir("cash", "Capital inicial (centavos)", pol["capital_cent"])
    for nome, valor in [
        ("Fonte", d["origem"]["classe"]), ("Cobertura", d["cobertura"]),
        ("Calendário", pol["calendario"]), ("Universo", pol["universo"]),
        ("Período", pol["periodo"]), ("Disponibilidade", pol["corte"]),
        ("Execução", pol["execucao"]), ("Aquecimento exigido (sessões)", pol["janela"]["aquecimento_exigido"]),
    ]:
        itens.append(dict(campo=nome, valor=valor, origem="recorte", fonte=d["id"], trechos=[]))
    for antes in descartados:
        ir["mudancas"].append(dict(campo="Recorte incompatível", antes=antes, depois=pol["calendario"]))
    return ir


def _janela_do_modelo(app, ctx):
    """Verifica se o filtro usa a janela padrão sem uma condição explícita na linhagem."""
    for _ in range(32):
        if ctx.get("mercado") != "acoes" or ctx.get("estado") != "PRONTA":
            return False
        for item in extrair(ctx["pedido"]):
            if item["campo"] == "dsl" or (item["campo"] == "condicao" and
                    re.search(r"\b(momentum|volatilidade|liquidez|media movel)\b", item["valor"])):
                return False
        if ctx["origem"] != "ajuste":
            return ctx["origem"] == "portugues"
        if not ctx.get("pai"):
            return False
        ctx = app.diario.obter(ctx["pai"], "PROPOSTA")
    return False


def propor(app, x: dict, *, registrar: bool = True, base_piloto=None) -> dict:
    """Aplicar somente após autorização do contexto pelo servidor.

    A proposta recebe o texto original. A IR editorial é uma projeção separada.
    Apenas o Auditor registra o plano, após validação de cobertura e da árvore.
    A prévia de ferramenta usa registrar=False e é integralmente descartável.
    """
    exigir(type(x) is dict and set(x) <= {"texto", "contexto", "filtrar", "dois"}
           and all(type(x.get(k, False)) is bool for k in ("filtrar", "dois")),
           "Parâmetros de proposta inesperados.")
    exigir(type(x.get("texto")) is str and 0 < len(x["texto"].strip()) <= 8000, "Pedido vazio ou muito extenso.")
    exigir(x.get("contexto") is None or type(x["contexto"]) is str, "Informe o ID da proposta anterior.")
    texto = x["texto"].strip()
    ctx = app.diario.obter(x["contexto"], "PROPOSTA") if x.get("contexto") is not None else {}
    if ctx.get("pendente_dias") and normalizar(texto) in {"pregoes", "em pregoes", "use pregoes"}:
        anterior = app.diario.obter(ctx["pai"], "PROPOSTA") if ctx.get("pai") else {}
        original = re.sub(r"\b(\d+)\s+dias?(?: corridos)?\b", r"\1 pregões", ctx["pedido"], flags=re.I)
        p = _interpretar(original, anterior)
        p = contratos.selar(dict(p, pedido=texto, pai=ctx["id"]))
    else:
        janela = any(v["campo"] == "janela" for v in extrair(texto))
        p = _interpretar(texto, ctx, compartilhavel=janela and _janela_do_modelo(app, ctx))

    if base_piloto is not None:
        exigir(not x.get("dois") and not x.get("filtrar"), "O piloto não admite recortes da demonstração.")
        if p["estado"] == "PRONTA":
            exigir(p["perfil"] == "acoes", "A base B3 e CVM aceita regras de ações. Abra outra hipótese para mudar de mercado.")
    pl, descartados = None, []
    if p["estado"] == "PRONTA":
        filtrar, dois = x.get("filtrar", False), x.get("dois", False)
        if ctx:
            if filtrar and p["mercado"] != "ltn":
                descartados.append("LTN filtrada")
                filtrar = False
            if dois and p["perfil"] != "acoes":
                descartados.append("SIMA3 e SIMB3")
                dois = False
        mercado = p["mercado"]
        regra = _arvore(nl_forma.campos(p["codigo"], mercado), mercado)
        exigir(sha(regra) == p["ir_sha256"], "A intenção compilada difere da regra. Revise a DSL.")
        base = base_piloto or selecionar(p, filtrar=filtrar, simbolos=("SIMA3", "SIMB3") if dois else ())
        try:
            fontes.janela(base, regra)
            if base.origem["perfil"] == "mercado":
                exigir(not re.search(r"\b(?:profit|roe)\b", p["codigo"]) or base.dados.fundamentals,
                       "A regra usa fundamentos. Inclua fundamentos.csv com versões e horários de publicação.")
        except ValueError as erro:
            p = _pausar(texto, ctx, str(erro))
        else:
            if base_piloto is not None:
                premissas = [v for v in p["premissas"] if "sintétic" not in v.lower()]
                p = contratos.selar(dict(p, piloto=contratos.dados(base)["id"],
                    base_aviso=base.origem["fonte"], premissas=premissas + [base.origem["nota"]]))
            pl = app.preparar(p, base=base) if registrar else contratos.plano(p, base)
    if base_piloto is not None and pl is None:
        p = contratos.selar(dict(p, piloto=contratos.dados(base_piloto)["id"]))
    if registrar and pl is None:
        app.diario.registrar("PROPOSTA", p["id"], p, estado=p["estado"], pai=p["pai"])
    return dict(proposta=p, plano=pl, intencao=_revisao(p, ctx, pl, descartados))
