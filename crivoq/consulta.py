"""Perguntas locais sobre um estudo já aberto, sem inferência ou nova simulação."""

from datetime import date, datetime
from decimal import Decimal
import re

from .nl_regras import normalizar


def _real(cent):
    if cent is None:
        return "indisponível"
    valor = f"{abs(Decimal(cent)) / 100:,.2f}".translate(str.maketrans(",.", ".,"))
    return ("−" if cent < 0 else "") + "R$ " + valor


def _pct(n, escala=100):
    return f"{n * escala:.2f}%".replace(".", ",") if n is not None else "indisponível"


def _dia(s):
    return date.fromisoformat(s).strftime("%d/%m/%Y")


def _sessao(d, mem):
    try:
        iso = (
            datetime.strptime(d, "%d/%m/%Y").date().isoformat()
            if "/" in d
            else date.fromisoformat(d).isoformat()
        )
    except ValueError:
        return "Data inválida. Use dia/mês/ano."
    s = next((s for s in mem["saldos"] if s["dia"] == iso), None)
    if s is None:
        return f"Sem fechamento em {_dia(iso)} no calendário do estudo."
    fatos = [
        f"Em {_dia(iso)}, o patrimônio fechou em {_real(s['nav_cent'])}.",
        f"Caixa de {_real(s['caixa_cent'])}, posição de {_real(s['posicao_cent'])} e {_real(s['receber_cent'])} a receber.",
    ]
    ds = [x for x in mem["decisoes"] if x["dia"] == iso]
    if ds:
        a = ds[0]
        if a.get("liquidacao"):
            fatos.append("Liquidação de encerramento.")
        elif "alvo_pb" in a:
            fatos.append(f"Alvo de {_pct(a['alvo_pb'], 0.01)} com taxa de {_pct(a['taxa_pb'], 0.01)} observada em {_dia(a['fonte'])}.")
        else:
            alvos = " · ".join(f"{k} {_pct(v, 0.01)}" for k, v in a["alvos_pb"].items()) or "caixa"
            fatos.append(f"Plano de fechamento — {alvos}.")
    else:
        fatos.append("Sem nova decisão.")
    ordens = [x for x in mem["negocios"] if x["dia"] == iso]
    if not ordens:
        fatos.append("Nenhum negócio.")
    for x in ordens[:5]:
        op = "Compra" if x["q"] > 0 else "Venda"
        fatos.append(
            f"{op} de {x['instrumento']} com fluxo de {_real(x['fluxo_cent'])} e caixa de {_real(x['caixa_cent'])}."
        )
    if len(ordens) > 5:
        fatos.append(f"Mais {len(ordens) - 5} negócios na memória.")
    for e in mem.get("eventos",[]):
        if e["dia"]==iso and e.get("paid_cents"):
            fatos.append(f"Recebimento de {_real(e['paid_cents'])} em {e['symbol']}.")
        if e["dia"]==iso and e.get("dividend_cents"):
            fatos.append(f"Direito de {_real(e['dividend_cents'])} em {e['symbol']}.")
    return " ".join(fatos)


_ATUALIZACAO = re.compile(
    r"\b(troque|trocar|mude|mudar|aument\w*|reduz\w*|altere|alterar|ajuste|ajustar|use|usar|"
    r"calcule|recalcule|refaca|rode|rodar|teste|testar|escolha|selecione|simule|simular|"
    r"avalie|investir|comprar|vender|compraria|recomend\w*|hoje|agora|amanha|futuro|previ\w*|"
    r"novo|nova|cenario com|e se|hipotese|remov\w*|inclu\w*|strategy|estrategia [a-z]+ em)\b"
)
_TEMPO = re.compile(
    r"(?:por que(?: (?:comprou|vendeu|mudou|ficou em caixa))?|o que (?:houve|ocorreu|aconteceu)|(?:qual (?:foi |era )?(?:a |o )?)?"
    r"(?:saldo|caixa|posicao|patrimonio|negocios|decisao|sinal|resumo)|mostre (?:o )?(?:dia|fechamento))"
    r"(?: em| de| no dia| no)? (\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})"
)


# Um verbo ou valor de alteração sempre volta ao criador de proposta.
def responder(texto: str, estudo: dict) -> str | None:
    """Responde sobre as evidências carregadas. None devolve o controle ao roteador."""
    if not isinstance(texto, str) or not isinstance(estudo, dict) or len(texto) > 320:
        return None
    t = normalizar(texto)
    if not t or _ATUALIZACAO.search(t):
        return None
    m = estudo.get("memoria") or {}
    s = estudo.get("resumo")
    if not s:
        return None
    o = estudo.get("origem") or {}
    a = estudo.get("adversario") or {}
    exposicao = a.get("exposicao") or {}
    prefixo = {"MISTO": "Caso misto com preços fictícios. ", "SINTETICO": "Exemplo sintético. "}.get(
        o.get("classe"), ""
    )
    if match := _TEMPO.fullmatch(t):
        return prefixo + _sessao(match[1], m)
    if re.search(
        r"\d|%|[<>=]|\b(ltn|tesouro|momentum|ciclo|contraria|premio|qualidade|rebalanceamento|semanal|mensal|diario)\b",
        t,
    ):
        return None
    if not re.match(
        r"^(?:onde|quando|quem|por que|porque|de onde|de qual|de quais|qual|quais|quanto|quantos|como|houve|tem|o que|isso|me|explique|mostre|resuma|me diga|essa|este|esses|os dados|o lean|foi|passou|a regra)\b",
        t,
    ):
        return None

    def trata(regex):
        return bool(re.search(r"\b(?:" + regex + r")\b", t))

    apresentacao = estudo.get("apresentacao")
    if apresentacao and (
        trata("lean|prova|provado|demonstrado|verificou|verificad[ao]s?|formal|formais|verificacao|"
              "parecer|conclusao|aprovad[oa]|confiavel|ressalvas?|conferido|conferencias?")
        or (estudo["conclusao"] == "DIVERGENTE" and trata("divergencias?|divergiu|erros?|falhas?|inconsistencias?"))
        or (estudo["controles"]["referencia"]["estado"] != "PASSOU" and
            trata("resultado[s]?|desempenho|rentabilidade|retorno|superou|bateu|referencia|benchmark|resumo|estatistica"))
    ):
        return " ".join(apresentacao[k] for k in (
            "geral", "lean", "publicacao", "referencia", "detalhe", "proximo"
        ))
    if trata(r"origem|dados|fonte|fontes|procedencia|sinteticos?|fictici[oa]s?|reais|de onde"):
        return f"{o['fonte']}. {o['nota']} {o.get('disponibilidade', 'Confira a disponibilidade na fonte').rstrip('.')}. São {s['sessoes']} sessões de {_dia(s['primeiro'])} a {_dia(s['ultimo'])}."
    if trata("lean|prova|provado|demonstrado|verificou|verificado|formal|formais|verificacao"):
        lean = estudo.get("lean") or {}
        if lean.get("estado") != "PASSOU":
            return f"Lean — {lean.get('estado', 'NAO_EXECUTADO')}. {lean.get('detalhe', 'Conferência indisponível.')}"
        escopo = (
            "O sinal Python é uma entrada externa e sua lógica fica fora da prova."
            if estudo.get("entrada_python")
            else "A conferência usa a regra compilada e as entradas normalizadas."
        )
        return (
            f"{lean['detalhe']} {escopo} Não comprova a fidelidade da fonte nem a rentabilidade futura."
        )
    if trata("divergencia[s]?|divergiu|erros?|falhas?|python|inconsistencias?"):
        py = estudo.get("comparacao_python")
        if py and py.get("primeira"):
            return f"A primeira diferença nas decisões Python ocorreu em {_dia(py['primeira']['dia'])}. Foram {py['divergencias']} em {py['cortes']} cortes."
        if py:
            return f"Os {py['cortes']} cortes Python conferidos coincidiram. A comparação está limitada a essa amostra."
        falhas = [r["nome"] for r in a.get("metricas", []) if r.get("estado") == "FALHOU"]
        if falhas:
            return "Métricas divergentes — " + ", ".join(falhas) + "."
        return f"Livro — {estudo['auditoria']['livro']}. {a.get('detalhe', '')} Sem comparação Python anexada. Para localizar diferenças com a mesa, compare sua memória de cálculo."
    if o.get("perfil") == "documento" and trata(
        "mudou|mudanca|mudaram|balanco|itr|demonstrativo|por que vendeu|por que venderam"
    ):
        linhas = []
        anterior = None
        for d in m["decisoes"]:
            for item in d.get("leituras", []):
                fato = item.get("inputs", {}).get("profit") or {}
                lucro = (fato.get("reading") or {}).get("value")
                if lucro is None:
                    continue
                alvo = d["alvos_pb"].get(item["symbol"], 0)
                chave = (fato.get("source"), alvo, item.get("filter"))
                if chave == anterior:
                    continue
                anterior = chave
                status = "passou no filtro" if item.get("filter") else "ficou fora do filtro"
                linhas.append(
                    f"Em {_dia(d['dia'])}, o lucro de {_real(round(lucro * 100))} {status}. Alvo de {_pct(alvo, 0.01)}. {fato['source'].split(' | ')[0]}."
                )
        if linhas:
            return (
                prefixo
                + " ".join(linhas)
                + " Os alvos são definidos no fechamento. A tentativa de execução ocorre na abertura seguinte."
            )
    if trata("sinal|decisao|alvos?|ultima carteira|ultimos pesos|indicacao"):
        x = estudo.get("sinal")
        if not x:
            return "Não há sinal disponível nesta simulação."
        return (
            prefixo
            + f"Sinal histórico em {_dia(x['dia'])} — {x['texto']}. {x['nota']} Uso restrito à simulação."
        )
    if trata("adversari[oa]|adversarial|estresses?|stress|mutacoes|contraprovas|cenarios?"):
        cenarios = [
            x
            for x in a.get("cenarios", [])
            if x.get("estado") == "SIMULADO" and x.get("impacto_cent") is not None
        ]
        extra = ""
        if cenarios:
            pior = min(cenarios, key=lambda x: x["impacto_cent"])
            extra = f" Menor saldo entre as variações testadas — {pior['nome']}. A diferença para a base foi {_real(pior['impacto_cent'])}."
        return prefixo + a.get("detalhe", "Sem avaliação adversarial registrada.") + extra
    if trata("custou|custos?|tarifas?|taxas|deslizamento|spread|gasto|corretagem"):
        extra = ""
        if m.get("negocios"):
            campo, rotulo = (
                ("deslizamento_cent", "deslizamento")
                if m["mercado"] == "acoes"
                else ("spread_cent", "spread")
            )
            if all(campo in r for r in m["negocios"]):
                valor = sum(r[campo] for r in m["negocios"])
                extra = f" O {rotulo} registrado foi {_real(valor)}, já refletido nos preços."
        return (
            prefixo
            + f"Tarifas de {_real(s['tarifas_cent'])} em {s['negocios']} negócios simulados.{extra} O saldo final já considera os custos do modelo."
        )
    if trata("risco[s]?|perda[s]?|pior queda|drawdown|exposicao|limite|desenquadramento"):
        extra = ""
        if exposicao.get("pico_pb") is not None and exposicao.get("dia_pico"):
            extra = f" O pico por instrumento foi {_pct(exposicao['pico_pb'], 0.01)} em {_dia(exposicao['dia_pico'])}. Fechamentos acima do limite de {_pct(exposicao['teto_pb'], 0.01)} — {exposicao['dias_acima']}."
        return (
            prefixo + f"A maior queda desde um pico do patrimônio foi {_pct(abs(s['drawdown']))}.{extra}"
        )
    if trata("dividendo[s]?|provento[s]?|recebiveis|pagamento[s]?"):
        if m.get("mercado") != "acoes":
            return "O perfil de prefixados deste estudo não modela proventos de ações."
        ev = m["eventos"]
        credito = sum(x.get("dividend_cents", 0) for x in ev)
        pago = sum(x.get("paid_cents", 0) for x in ev)
        return (
            prefixo
            + f"Direitos registrados de {_real(credito)}, pagamentos de {_real(pago)} e saldo a receber de {_real(m['saldos'][-1]['receber_cent'])} no encerramento."
        )
    if trata(
        "parecer|conclusao|reteve|reter|retida|retido|aprovad[oa]|confiavel|significativo|estatistica|alertas?|ressalvas?"
    ):
        motivos = estudo.get("alertas", [])[:2] or [estudo.get("estatistica", {}).get("motivo", "")]
        return (
            prefixo
            + f"Conclusão — {estudo['conclusao']}. "
            + " ".join(motivos)
            + " O estudo não autoriza operações."
        )
    if trata(
        "resultado[s]?|saldo|desempenho|lucro|rendeu|rentabilidade|retorno|ganho|patrimonio|superou|bateu|cdi|selic|referencia|benchmark|resumo"
    ):
        ref = ""
        if s.get("excesso_pp") is not None:
            pp = f"{s['excesso_pp']:+.2f}".replace(".", ",")
            ref = f" {s['referencia']} acumulou {_pct(s['retorno_ref'])}. Diferença de {pp} p.p."
        return (
            prefixo
            + f"De {_dia(s['primeiro'])} a {_dia(s['ultimo'])}, o capital passou de {_real(s['capital_cent'])} a {_real(s['final_cent'])}. Retorno acumulado de {_pct(s['retorno'])}.{ref}"
        )
    return None
