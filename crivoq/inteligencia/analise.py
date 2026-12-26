"""Leitura de um estudo já autorizado. Não altera nem executa a estratégia."""
from fractions import Fraction
import re

from ..consulta import _dia, _pct, _real, responder
from ..util import exigir

TEMAS = {
    "desempenho": r"retorno|rendeu|rendiment[oa]|ganhei|resultado|desempenho|rentabilidade",
    "custos": r"tarifas?|custos?|custou|gastei|corretagem|deslizamento|spread",
    "maior_queda": r"drawdown|maior queda|pior queda|recuo|recuperacao|recuperou|voltou ao pico",
    "pior_dia": r"pior (?:dia|sessao|pregao)|maior (?:queda|perda) (?:em um dia|diaria)",
    "estresse": r"cenarios?|estresse|stress|adversario",
    "parecer": r"parecer|alertas?|ressalvas?|conclusao",
}
_ABERTA = re.compile(r"\b(?:diagnostico|visao geral|analise (?:o |este |esse )?estudo|"
                     r"pontos? (?:fracos?|de atencao)|o que (?:mais )?merece atencao)\b")


def selecao(t):
    """Temas explícitos são obrigatórios. Uma pergunta aberta permite priorizá-los."""
    if re.search(r"\d|%|\b(?:qual seria|por ativo|projecao|se tivesse|hipotetic\w*|"
                 r"prev\w*|amanha|vai|futur\w*|comprar|vender|semana|mes|ano|"
                 r"sharpe|sortino|var|volatilidade|inflacao|real|dolar|mediana|media)\b", t):
        return (), False
    temas = tuple(k for k, padrao in TEMAS.items() if re.search(r"\b(?:"+padrao+r")\b", t))
    if "pior_dia" in temas and re.search(r"maior queda (?:em um dia|diaria)", t):
        temas = tuple(k for k in temas if k != "maior_queda")
    aberta = bool(_ABERTA.search(t))
    if aberta or len(temas) > 1 or set(temas) & {"maior_queda","pior_dia"} or "ganhei" in t:
        return temas, aberta
    return (), False


_PRAZO = re.compile(r"(?:e )?(?:em )?quanto(?: tempo)? (?:demorou|levou|tardou) "
                    r"(?:para|pra|ate) (?:se )?recuperar(?: o pico| a queda)?")
_SESSAO = re.compile(r"\b(?:naquele|nesse|neste) (?:dia|pregao)|\b(?:aconteceu|ocorreu) no fundo\b")


def prazo(t):
    return bool(_PRAZO.fullmatch(t))


def extremos(s, saldos):
    # Último fechamento no pico anterior. Fundos empatados exigem escolha.
    fundos = []
    pico, ip, pior = s["capital_cent"], None, Fraction(0)
    for i, linha in enumerate(saldos):
        v = linha["nav_cent"]
        if v >= pico:
            pico, ip = v, i
        recuo = Fraction(v - pico, pico)
        if recuo < pior:
            pior, topo, inicio, fundo = recuo, pico, ip, i
            fundos = [i]
        elif recuo == pior and pior:
            fundos.append(i)
    if not pior:
        exigir(s["drawdown"] == 0, "Recuo incompatível com os fechamentos.")
        return None, None, []
    exigir(saldos[fundo]["nav_cent"] / topo - 1 == s["drawdown"],
           "Recuo incompatível com os fechamentos.")
    return topo, inicio, fundos


def _queda(s, saldos, *, detalhar=False):
    topo, inicio, fundos = extremos(s, saldos)
    if not fundos:
        return "Não houve queda em relação ao pico nas sessões observadas.", []
    if len(fundos) > 1:
        dias = ", ".join(_dia(saldos[i]["dia"]) for i in fundos[:4])
        return f"Há empate na maior queda. Qual pregão quer consultar? Indique uma data entre {dias}.", fundos[:4]
    fundo, = fundos
    posicoes = [fundo] if inicio is None else [inicio, fundo]
    origem = "capital inicial" if inicio is None else "pico em " + _dia(saldos[inicio]["dia"])
    texto = (f'Maior queda de {_pct(abs(s["drawdown"]))}, do {origem} ({_real(topo)}) '
             f'até {_dia(saldos[fundo]["dia"])} ({_real(saldos[fundo]["nav_cent"])}). ')
    if detalhar:
        return texto, posicoes
    for i in range(fundo+1, len(saldos)):
        if saldos[i]["nav_cent"] >= topo:
            posicoes.append(i)
            prazo = "uma sessão" if i-fundo == 1 else f"{i-fundo} sessões"
            texto += f'Recuperou o pico em {_dia(saldos[i]["dia"])}, {prazo} após o fundo.'
            break
    else:
        texto += f'O pico não foi recuperado até {_dia(s["ultimo"])}.'
        if fundo != len(saldos)-1:
            posicoes.append(len(saldos)-1)
    return texto, posicoes


def _pior_dia(saldos):
    if len(saldos) < 2 or any(v["nav_cent"] <= 0 for v in saldos[:-1]):
        return "Não há fechamentos consecutivos suficientes com bases positivas.", []
    def razao(i):
        return Fraction(saldos[i]["nav_cent"], saldos[i-1]["nav_cent"])
    i = min(range(1, len(saldos)), key=razao)
    a, b = saldos[i-1], saldos[i]
    return (f'Pior pregão entre fechamentos consecutivos, em {_dia(b["dia"])}. '
            f'Variação de {_pct(float(razao(i)-1))}, de {_real(a["nav_cent"])} '
            f'em {_dia(a["dia"])} para {_real(b["nav_cent"])}.'), [i-1, i]


def diagnostico(e, temas):
    """Retorna prosa local e caminhos para os valores originais, nunca números do provedor."""
    saldos, s = e["memoria"]["saldos"], e["resumo"]
    linhas = [{"SINTETICO":"Exemplo sintético.", "MISTO":"Caso misto com preços fictícios."}.get(
              e["origem"]["classe"], "Simulação histórica.")]
    campos = dict.fromkeys(("conclusao", "resumo.primeiro", "resumo.ultimo"))
    if e["conclusao"] == "DIVERGENTE" or e["controles"]["referencia"]["estado"] != "PASSOU":
        linhas.append(responder("Qual o parecer?", e))
        campos["apresentacao"] = None
        campos["controles.referencia.estado"] = None
        if e["conclusao"] == "DIVERGENTE":
            return "\n\n".join(linhas), campos
    for tema in temas:
        if tema in ("maior_queda", "pior_dia"):
            if tema == "maior_queda":
                texto, indices = _queda(s, saldos)
                campos.update(dict.fromkeys(("resumo.drawdown", "resumo.capital_cent")))
            else:
                texto, indices = _pior_dia(saldos)
            for i in indices:
                campos[f"memoria.saldos.{i}"] = saldos[i]["dia"]
        elif tema == "desempenho":
            if e["controles"]["referencia"]["estado"] != "PASSOU":
                continue
            texto = responder("Qual foi o retorno?", e)
            campos.update(dict.fromkeys("resumo."+k for k in ("capital_cent", "final_cent", "retorno",
                                       "referencia", "retorno_ref", "excesso_pp")))
        elif tema == "custos":
            texto = responder("Quanto custou?", e)
            campos.update(dict.fromkeys(("resumo.tarifas_cent", "resumo.negocios")))
            # A projeção remota contém apenas os totais. O detalhamento fica no livro.
            if e["memoria"]["negocios"]:
                campos["memoria.negocios"] = None
        elif tema == "estresse":
            texto = responder("Quais os cenários de estresse?", e)
            campos.update(dict.fromkeys(("adversario.cenarios", "adversario.detalhe")))
        else:
            exigir(tema == "parecer", "Tema não disponível.")
            texto = e["conclusao"] + ". " + " ".join(e["alertas"] or [e["apresentacao"]["geral"]])
            campos.update(dict.fromkeys(("alertas", "apresentacao")))
        for prefixo in ("Exemplo sintético. ", "Caso misto com preços fictícios. "):
            texto = texto.removeprefix(prefixo)
        linhas.append(texto)
    return "\n\n".join(linhas), campos
