"""Consultas fechadas. Toda prosa, escala e referência são resolvidas neste processo."""
from datetime import datetime
from functools import lru_cache
import re

from .. import asoflab, contratos, fontes
from ..consulta import _real, _dia, _sessao, responder, _ATUALIZACAO
from ..nl_regras import normalizar
from ..util import exigir
from . import guia
from .analise import _queda, _SESSAO, diagnostico, extremos, prazo, selecao

PERFIS = {"acoes": "Ações sintéticas", "documento": "ITR da CVM com cotações fictícias",
          "ltn": "LTN do mercado secundário", "tesouro": "Tesouro Direto"}
PERGUNTA = re.compile(r"^(?:como|quais|qual|que|quando|onde|quanto|o que|me|posso|ha|tem|"
                       r"(?:o )?quantirect|voce|consigo|da para|e possivel|os precos|"
                       r"liste|mostre|explique|descreva|consulte|cobertura|dados|bases|catalogo|fontes|ate onde)\b")
DATA = re.compile(r"\b(?:\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})\b")
INTRADIA = re.compile(
    r"\d\s*:\s*\d|\d\s*h(?:oras?)?\b|\d+h\d+|\b(?:intradia|meio[- ]dia|meia[- ]noite|"
    r"manhã|tarde|noite|antes (?:da|do)|após (?:a|o)|depois (?:da|do)|às \d+)\b", re.I
)
LACUNA = "Não há evidência para essa pergunta. Consulte uma data, os custos ou o último sinal."


@lru_cache(maxsize=4)
def base(perfil):
    exigir(perfil in PERFIS, "Base fora do catálogo.")
    d = contratos.dados(fontes.documento() if perfil == "documento" else fontes.padrao(perfil))
    return {**{k:d[k] for k in ("id","cobertura","sessoes","universo")},
            **{k:d["origem"][k] for k in ("classe","fonte","disponibilidade")}}


def rota(x):
    """O usuário fixa o escopo. O modelo não recebe seletores de estudo ou caminho."""
    if x.get("teste"):
        return "teste", ""
    t = normalizar(x["texto"])
    if "id" in x:
        if "outro" in x or "csv" in x:
            return "compare_studies", "par" if "outro" in x else "saldos"
        if DATA.search(t):
            return ("inspect_asof" if re.search(r"\b(?:asof|corte|itr|disponivel|publicad\w*|conhecid\w*)\b",t)
                    else "inspect_session"), "data"
    if tema := guia.assunto(t, "id" in x, bool(x.get("contexto"))):
        return "conversar", tema
    if "id" in x:
        return "retrieve_evidence", "estudo"
    if (PERGUNTA.search(t) or t.endswith("disponiveis")) and re.search(
        r"\b(?:dados|historico|historica|disponiveis|testar|quantirect|consegue|suporta|"
        r"instrumentos|mercados|ativos|fontes?|catalogo|bases?|limitacoes|cobertura|periodo|"
        r"cvm|acoes|simular|fazer|precos|hipoteses|estrategias|lt[n]s?|cdi|tesouro|itr)\b", t
    ) and not re.search(r"\b(?:teste|simule|alocar|escolha|strategy|altere|troque)\b|%",t):
        alvos = [k for k, p in (("documento",r"itr|cvm|test3"), ("ltn",r"ltns?|cdi"),
                                ("tesouro",r"tesouro|selic"), ("acoes",r"acoes|bolsa|b3|ibovespa"))
                 if re.search(r"\b(?:"+p+r")\b", t)]
        if len(alvos) == 1 and "juros" not in t:
            return "inspect_dataset", alvos[0]
        return ("search_datasets" if re.search(r"base|dado|fonte|catalogo|cobertura|histor", t)
                else "list_capabilities"), "catalogo"
    if guia.aberta(t,x["texto"],bool(x.get("contexto"))):
        return "conversar", "inferir"
    return "prepare_backtest", "pedido"


def catalogo(alvo):
    refs, linhas = [], []
    for k in PERFIS if alvo == "catalogo" else [alvo]:
        d = base(k)
        refs.extend(dict(campo=f"catalogo.{k}.{campo}", valor=v) for campo,v in d.items()
                    if campo != "universo" or alvo != "catalogo")
        inicio, fim = map(_dia, d["cobertura"])
        linhas.append(f'{PERFIS[k]} · {d["sessoes"]} sessões de {inicio} a {fim}. {d["disponibilidade"]}.')
    return dict(resposta="Posso testar seleção e pesos de ações ou regras de juros, comparar estudos e "
                "conferir operações. A cobertura inclui aquecimento. " + " ".join(linhas) +
                " Em ações há agenda diária, semanal ou mensal. Em juros o intervalo é em sessões. "
                "Faltam a composição histórica do Ibovespa e evidência de recebimento efetivo de cada dado.",
                referencias=refs)


def referencia(e, campo, dia=None):
    v = e
    for chave in campo.split("."):
        v = v[int(chave)] if type(v) is list else v[chave]
    r = dict(estudo=e["id"], memoria=e["economia"], campo=campo, valor=v)
    if dia:
        r.update(dia=dia)
    return r


def comparar(app, x, e):
    b = app.obter(x["outro"]) if "outro" in x else None
    d = app.comparar(e["id"], x.get("outro"), csv=x.get("csv"))
    refs = [dict(campo="comparacao."+k, valor=d[k]) for k in
            ("modo","primeiro_nav","final","explicacao","nota","comuns")]
    for estudo in [e,b] if b else [e]:
        refs.extend(referencia(estudo, k) for k in
                    ("versao","plano.dados.id","plano.politicas.periodo","resumo.referencia","resumo.final_cent"))
    f, p = d["final"], d["primeiro_nav"]
    texto = f'{d["modo"]} · {d["comuns"]} registros comuns. '
    if f:
        texto += (f'Em {_dia(f["dia"])}, de {_real(f["antes_cent"])} para {_real(f["depois_cent"])}. '
                  f'Impacto do segundo sobre o primeiro de {_real(f["impacto_cent"])}. ')
    else:
        texto += "Sem data final comum comparável. "
    if p:
        texto += f'Primeira diferença de saldo em {_dia(p["dia"])}. '
    return texto + (d["explicacao"] or d["nota"]), refs


def temporal(e, t, tipo):
    datas = DATA.findall(t)
    if len(datas) != 1 or re.search(r"amanha|previs|compraria|recomend", t):
        return LACUNA, []
    try:
        dia = datetime.strptime(datas[0], "%d/%m/%Y" if "/" in datas[0] else "%Y-%m-%d").date().isoformat()
    except ValueError:
        return LACUNA, []
    if tipo == "inspect_asof":
        universo = e["plano"]["politicas"]["universo"]
        citados = re.findall(r"\b[a-z]{4}\d{1,2}\b", t)
        if e["plano"]["mercado"] != "acoes" or len(citados) > 1 or (not citados and len(universo) != 1):
            return "O corte documental exige uma ação identificada na base e uma data.", []
        simbolo = citados[0].upper() if citados else universo[0]
        if simbolo not in universo:
            return LACUNA, []
        r = asoflab.inspecionar(e,dia,simbolo)
        if r["estado"] != "CONFERIDO":
            return "Evidência insuficiente para esse corte documental.", []
        doc = r["documento"]
        refs = [dict(estudo=e["id"], memoria=e["economia"], campo="asof."+k, valor=r[k], dia=dia,
                     inspecao=r["id"]) for k in ("corte","simbolo","documento","convencao")]
        return (f'{simbolo} no corte {r["corte"]}. Disponível em {doc["disponivel_em"]} '
                f'pela convenção da base. {r["convencao"]}. O recebimento efetivo é desconhecido.'), refs
    mem = e["memoria"]
    refs = [referencia(e, f"memoria.{k}.{i}", dia) for k in ("saldos","decisoes","negocios","eventos")
            for i, v in enumerate(mem.get(k, [])) if v["dia"] == dia]
    if not any(r["campo"].startswith("memoria.saldos.") for r in refs):
        return "Sem fechamento nessa data no calendário do estudo.", []
    return _sessao(dia,mem), refs


def _fora_do_recorte(t, tipo, s):
    # Nunca responder com um agregado do estudo se o usuário pediu um
    # período diferente, uma série ausente ou uma posição individual.
    if re.search(r"\b(?:\d{4}|anualiz\w*|anual|mensal|trimestre|semestre|abertura|"
                 r"janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|"
                 r"novembro|dezembro|ultimos? \d+|desde|ibov(?:espa)?)\b", DATA.sub(" ", t)):
        return True
    if tipo != "inspect_asof" and re.search(r"\b[a-z]{4}\d{1,2}\b", t):
        return True
    return any(k not in normalizar(s["referencia"]) for k in re.findall(r"\b(?:cdi|selic|equiponderada)\b", t))


def _episodio(e, anterior):
    """Conferir o fundo na mesma série antes de responder ao segundo turno."""
    saldos = e["memoria"]["saldos"]
    _, _, fundos = extremos(e["resumo"], saldos)
    if len(fundos) != 1 or e["conclusao"] == "DIVERGENTE":
        return None
    dia = saldos[fundos[0]]["dia"]
    if anterior and anterior != (e["id"], e["economia"], dia):
        return None
    if anterior:
        texto, caminhos = diagnostico(e, ("maior_queda",))
        refs = [referencia(e,k,d) for k,d in caminhos.items()]
    else:
        texto, pontos = _queda(e["resumo"], saldos, detalhar=True)
        sessao, refs = temporal(e, dia, "inspect_session")
        if not refs:
            return None
        origem = {"SINTETICO":"Exemplo sintético.", "MISTO":"Caso misto com preços fictícios."}.get(
            e["origem"]["classe"], "Simulação histórica.")
        texto = (f"{origem} {texto}{sessao} "
                 "Esses registros coincidem com o fundo e não demonstram a causa da queda.")
        refs = [referencia(e,k) for k in ("resumo.drawdown","resumo.capital_cent")] + [
            referencia(e,f"memoria.saldos.{i}",saldos[i]["dia"]) for i in pontos[:-1]] + refs
    return texto, refs, dia


def _experimento(e, refs):
    # A sugestão não tem autoridade de plano. O rascunho segue o fluxo de correção.
    custo = e["plano"]["politicas"]["custo_pb"]
    if (e["origem"]["perfil"] not in ("acoes", "ltn", "ltn_filtrada", "tesouro")
            or not e["resumo"]["negocios"] or not 0 <= custo < 100):
        return None
    refs.extend(referencia(e,k) for k in ("resumo.negocios","resumo.tarifas_cent","plano.politicas.custo_pb"))
    return dict(motivo=f'O estudo registrou {e["resumo"]["negocios"]} negócios e '
                       f'{_real(e["resumo"]["tarifas_cent"])} em tarifas. '
                       f'Para medir a sensibilidade aos custos, teste a tarifa de {custo} para {custo+1} pb por lado.',
                texto=f"Mantenha o resto, mas altere o custo para {custo+1} pb.")


def investigar(app, x, *, temas=None, anterior=None, escolha=None, piloto=None):
    tipo, alvo = rota(x)
    if tipo == "conversar":
        orientacao = escolha or guia.leitura(x["texto"], alvo, anterior)
        e = app.obter(x["id"]) if "id" in x else None
        if e and e["origem"]["perfil"] in ("piloto","mercado"):
            piloto = e["plano"]["dados"]
        r = guia.responder(x, orientacao, anterior, piloto=piloto)
        if e:
            r.update(estudo=e["id"], memoria=e["economia"])
        return r
    if "id" not in x:
        return catalogo(alvo)
    e = app.obter(x["id"])
    t = normalizar(x["texto"])
    s = e["resumo"]
    texto, refs = LACUNA, []
    fundo = None
    pedidos, aberta = selecao(t) if tipo == "retrieve_evidence" else ((), False)
    nomes = re.findall(r"\b(?:ciclo|premio|contraria|momentum|qualidade|volatilidade|reversao)\b",t)
    if tipo == "compare_studies":
        texto, refs = comparar(app,x,e)
    elif any(k not in normalizar(e["proposta"]["titulo"]) for k in nomes
             if k != "volatilidade" or re.search(r"\b(?:estrategia|regra|modelo) (?:de )?volatilidade\b",t)):
        texto = "Essa regra não corresponde ao estudo aberto. Selecione o estudo desejado."
    elif _ATUALIZACAO.search(t) or re.search(r"\b(?:preve|garante|garantir|futura|senha|csv|outro estudo|"
                                              r"projecao|vai|seria|se tivesse|se dobr\w*|previst\w*)\b", t):
        pass
    elif INTRADIA.search(x["texto"]):
        # normalizar() retira os dois-pontos. Não transformar um horário explícito
        # no fechamento convencional, nem substituir data/hora de publicação.
        texto = ("Não posso tratar esse instante como o fechamento. Para um corte documental "
                 "em ações, abra o AsOf Lab e informe a data e a hora ISO com fuso.")
    elif _fora_do_recorte(t, tipo, s):
        texto = "O recorte solicitado não está disponível nesta consulta. Confira o período, a referência e o ativo do estudo."
    elif prazo(t):
        episodio = anterior and _episodio(e, anterior)
        if episodio:
            texto, refs, fundo = episodio
        else:
            texto = "De qual queda? Pergunte pela maior queda e pelo que aconteceu naquele pregão neste estudo."
    elif len(DATA.findall(t)) > 1:
        texto = "Há mais de uma data. Qual pregão quer consultar?"
    elif tipo in ("inspect_session","inspect_asof"):
        texto, refs = temporal(e,t,tipo)
    elif _SESSAO.search(t) and "maior_queda" in pedidos:
        if pedidos != ("maior_queda",) or aberta:
            texto = "Qual pregão quer investigar? Escolha o fundo da maior queda ou indique uma data."
        elif episodio := _episodio(e, None):
            texto, refs, fundo = episodio
        else:
            texto, caminhos = diagnostico(e, ("maior_queda",))
            refs = [referencia(e,k,d) for k,d in caminhos.items()]
    elif pedidos or aberta:
        if len(pedidos) > 3:
            texto = "Consulte até três temas de cada vez para conferir cada evidência."
        else:
            if temas is None:
                temas = pedidos or ("desempenho", "maior_queda", "parecer")
            exigir(set(pedidos).issubset(temas) and (aberta or set(pedidos)==set(temas)),
                   "A leitura precisa cobrir os temas solicitados.")
            texto, caminhos = diagnostico(e, temas)
            refs = [referencia(e,k,dia) for k,dia in caminhos.items()]
    elif re.search(r"\b(?:reter|robust\w*|reteve|retid[ao])\b",t):
        a = e["adversario"]
        ensaios = [u["nome"] for u in a["cenarios"] if u["estado"]=="SIMULADO"]
        texto = (f'{e["conclusao"]} · Capital de {_real(s["capital_cent"])} e saldo de {_real(s["final_cent"])} '
                 f'contra {_real(s["referencia_cent"])} na referência {s["referencia"]}. '
                 f'Parecer da referência — {e["auditoria"]["parecer_referencia"] or "indisponível"}. '
                 + ("Os alertas levam a reter a hipótese, independentemente do saldo. "
                    if e["conclusao"]=="RETER" and e["alertas"] else "")
                 + " ".join(e["alertas"]) + (" Cenários simulados — "+", ".join(ensaios)+"." if ensaios else "")
                 + " Estes controles são finitos. Robustez em outra janela ou agenda exige um novo estudo autorizado.")
        refs = [referencia(e,k) for k in ("conclusao","auditoria.parecer_referencia","alertas","lean.estado",
            "estatistica.estado","resumo.capital_cent","resumo.final_cent","resumo.referencia_cent","resumo.referencia")]
        refs.extend(referencia(e,f"adversario.cenarios.{i}.nome") for i,u in enumerate(a["cenarios"]) if u["estado"]=="SIMULADO")
    else:
        texto = responder(x["texto"],e) or LACUNA
        if texto != LACUNA:
            if re.search("cenarios|estress|stress", t):
                nomes = [u["nome"] for u in e["adversario"]["cenarios"] if u["estado"]=="SIMULADO"]
                if nomes:
                    texto += " Cenários simulados — " + ", ".join(nomes) + ". A cobertura é limitada a essas variações."
            campos = ["resumo"]
            for padrao, extras in (
                ("lean|parecer|prova|verific|conclus|aprov", ["apresentacao","lean.estado","garantias.estado"]),
                ("dado|fonte|origem|rea[il]|sintetic", ["origem.fonte","origem.nota","origem.disponibilidade"]),
                ("risco|exposicao|perda|queda|limite|drawdown", ["adversario.exposicao"]),
                ("sinal|decisao|alvo|pesos", ["sinal"]),
                ("cenarios|advers|stress|estress|mutac|contraprova", ["adversario.cenarios","adversario.detalhe"]),
                ("parecer|estatistica|alerta", ["alertas","conclusao"]),
            ):
                if re.search(padrao, t):
                    campos.extend(extras)
            refs = [referencia(e,k) for k in campos]
            if e["origem"]["perfil"] == "documento" and re.search("itr|balanco|demonstrativo|mudou|vendeu", t):
                refs.extend(referencia(e, f"memoria.decisoes.{j}", d["dia"])
                            for j,d in enumerate(e["memoria"]["decisoes"]))
            if re.search("dividendo|provento|recebiveis|pagamento", t):
                refs.extend(referencia(e, f"memoria.eventos.{j}", v["dia"])
                            for j,v in enumerate(e["memoria"].get("eventos",[]))
                            if v.get("dividend_cents") or v.get("paid_cents"))
    sugestao = _experimento(e, refs) if fundo and prazo(t) else None
    if refs:
        refs.extend(referencia(e,k) for k in ("versao","origem.classe","plano.dados.id","plano.politicas.periodo"))
    return dict(estudo=e["id"], memoria=e["economia"], resposta=texto, referencias=refs, fundo=fundo, sugestao=sugestao)
