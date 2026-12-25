"""Interpretação local. Uma minuta não dá autorização para simular."""
import re

from .fontes import fixo
from .util import exigir, sha
from .nl_regras import normalizar
from .nl_forma import campos
from . import __version__

ITR = "Explore o caso ITR da CVM com lucro trimestral acima de 400 milhões."
TETO = "Teste as 3 ações de menor volatilidade em 20 pregões, com lucro positivo, todo mês."


def exemplos():
    from .assistente import exemplos as ex
    return [
        *ex(),
        dict(mercado="acoes", titulo="ITR da CVM", texto=ITR),
        dict(mercado="acoes", titulo="Qual teto por ação?", texto=TETO),
    ]


_LIMITE = re.compile(
    r"(?:(?:use|aplique|defina|com) )?(?:(?:limite|teto|cap)(?: de| em| por acao de)? )?"
    r"(\d{1,3}(?:\.\d{1,2})?) *(?:%|por cento)(?: por (?:acao|ativo|papel|codigo))?"
    r"(?: (?:e )?(?:sim )?(?:(?:mantenha|deixe|manter|deixar) )?(?:o )?"
    r"(?:(?:saldo|restante|residual|resto|excedente|dinheiro|caixa)(?: restante| residual)? )?"
    r"(?:(?:em |no )?caixa(?: residual)?|pode ficar em caixa|sim))?"
)
_CAP = re.compile(r"\b(?:teto|cap|limite|peso maximo|exposicao maxima)\b")
_AMOSTRA = re.compile(r"\bibov(?:espa)?\b")
_CENARIO = re.compile(r"(?: e )?compar(?:e|ar) (?:os |dois |ambos os )?calendarios$")
_CODIGO = re.compile(r"(^|\n)\s*(?:strategy\s+|estrategia\s+\w+\s*\n|ativo\s+PREFIXADO_LONGO)",re.I)


def _pergunta_teto(pedido):
    from .assistente import _pausa
    return _pausa(
        "ESCLARECER",
        "Qual é o limite por ação? Se faltarem papéis elegíveis, o saldo pode ficar em caixa? "
        "Responda com o percentual e a política de caixa.",
        "acoes", pendente_teto=pedido, pendencias=["limite_pb", "caixa_residual"],
    )


def _cobertura(t):
    from .assistente import _pausa
    if _AMOSTRA.search(t):
        m = ("A série histórica do Ibovespa não está disponível nesta edição. "
             "A referência implementada para ações é uma carteira equiponderada dos ativos da base. "
             "Não substituí o índice.")
        if "liquidez" in t:
            m += (" Liquidez usa uma média de volume financeiro em uma janela explícita. "
                  "Um mínimo em todos os dias do período é uma regra diferente.")
        if "volatilidade" in t:
            m += " Indique a janela da volatilidade e confirme a referência desejada em uma nova hipótese."
        return _pausa("ESCLARECER", m, "acoes", indisponivel=["Ibovespa"])
    if re.search(r"\b(?:confira|verifique) a ordem de .* abertura",t):
        return _pausa(
            "ESCLARECER",
            "Um preço de abertura e um peso não identificam uma estratégia. "
            "Informe a regra e a base ou confira a ordem isolada no ensaio de mandato do SDK.",
            "acoes",
        )
    return None


def _vincular(p,texto,ctx):
    p.update(pedido=texto, versao=__version__, pai=ctx.get("id"))
    p.setdefault("perfil",p.get("mercado"))
    if p["estado"]=="PRONTA":
        if p["perfil"]=="documento":
            p.update(titulo="ITR e proventos", resposta=p["resposta"]+" Acompanhe o direito após a venda.")
            p["premissas"]=p["premissas"][:2]+[
                "TEST3 é um apelido. Cotação e dividendo fictícios.",
                "CVM 020087, lucro consolidado do trimestre. Corte às 20h UTC−03.",
                "Seis sessões de teste. Sem inferência de desempenho.",
            ]
        p["base_aviso"]={
            "documento":"ITR real e preços fictícios",
            "acoes":"Preços e papéis sintéticos · 320 sessões",
            "ltn":"LTN histórica · CDI · 2019 a 2025",
            "tesouro":"Tesouro Direto histórico · Selic · 2019 a 2025",
        }[p["perfil"]]
        if p["mercado"]=="acoes":
            p["premissas"].append("Qualquer parcela não alocada permanece em caixa. Ao confirmar o plano, confirme também essa política.")
            p["caixa_residual"]="MANTER"
            c=campos(p["codigo"], "acoes")
            p["teto"]=dict(percentual=c["cap"], origem=p.get("origem_teto") or (
                "DSL" if p["origem"]=="dsl" else
                "pedido" if _CAP.search(normalizar(texto)) else
                "herdado" if p.get("origem")=="ajuste" else "estratégia nomeada"))
    p.pop("id",None)
    p["id"]=sha(p)
    return p


def propor(texto, contexto=None, *, modelo=None):
    from .assistente import propor as agente, descrever, _pausa
    exigir(type(texto) is str and 0<len(texto.strip())<=8000,"Escreva de 1 a 8.000 caracteres")
    exigir(contexto is None or type(contexto) is dict,"Contexto inválido")
    texto=texto.strip()
    t=normalizar(texto)
    ctx=contexto or {}
    if ctx:
        exigir(ctx.get("id")==sha({k:v for k,v in ctx.items() if k!="id"}),
               "A proposta anterior foi alterada. Retome a revisão registrada.")
    original=t==normalizar(ITR)
    if original:
        p=descrever(fixo("CrivoLab/documento.qb").read_text(encoding="utf8"),"acoes")
    elif (problema:=_cobertura(t)) and not _CODIGO.search(texto):
        return _vincular(problema,texto,ctx)
    elif ctx.get("pendente_teto") and (m:=_LIMITE.fullmatch(t)):
        # Recompilar apenas o pedido original mais o campo autorizado. Não reaproveitar
        # código proposto por terceiros ou herdar uma alteração adicional da resposta.
        anterior=ctx["pendente_teto"]
        p=agente(anterior+" com limite de "+m[1]+"% por ação")
        if p["estado"]=="PRONTA":
            p.update(origem="esclarecimento", origem_teto="resposta", pedido_inicial=anterior,
                     mudancas=[dict(campo="Teto por ação",antes="pendente",depois=m[1]+"%"),
                               dict(campo="Saldo remanescente",antes="pendente",depois="Em caixa ao confirmar")])
    elif ctx.get("pendente_teto") and not re.search(r"\b(?:testar|teste|estrategia|simule|escolha|selecione|strategy|top)\b",t):
        p=_pergunta_teto(ctx["pendente_teto"])
        p["resposta"]="Só posso aplicar o teto e manter o saldo em caixa nesta resposta. Para outra política, faça uma nova proposta."
        p["perguntas"]=[p["resposta"]]
    else:
        cal=not _CODIGO.search(texto) and _CENARIO.search(t)
        pedido=t[:cal.start()].strip() if cal else texto
        p=agente(pedido, contexto, modelo=modelo)
        if cal and p["estado"]=="PRONTA":
            if p["mercado"]!="ltn":
                p=_pausa("ESCLARECER","O contraste entre os dois calendários está disponível para LTN.")
            else:
                p["comparar_calendarios"]=True
                p["premissas"].append("Estude uma agenda de cada vez. A comparação exige uma nova confirmação da agenda alternativa.")
        if p["estado"]=="PRONTA" and p["mercado"]=="acoes" and p["origem"] not in ("dsl","ajuste"):
            c=campos(p["codigo"],"acoes")
            if c["name"]=="IdeiaBR" and not _CAP.search(t):
                p=_pergunta_teto(texto)
    if original or (ctx.get("perfil")=="documento" and p.get("mercado")=="acoes" and p.get("origem")=="ajuste"):
        p["perfil"]="documento"
    return _vincular(p,texto,ctx)


def confirmar(p):
    exigir(p.get("estado") == "PRONTA", "A hipótese ainda exige esclarecimento.")
    exigir(
        p.get("id") == sha({k: v for k, v in p.items() if k != "id"}),
        "A proposta mudou. Recompile antes de confirmar.",
    )
    exigir(p.get("mercado") in ("acoes", "ltn", "tesouro"), "Mercado ausente")
