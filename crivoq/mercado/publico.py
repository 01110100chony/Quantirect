"""Séries públicas descritivas. Uma consulta HTTPS por autorização, sem URLs livres."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from http.client import HTTPSConnection, HTTPException
import re

from quantb3.data import BRT
from ..nl_regras import normalizar
from ..util import exigir, ler, sha

ACOES = ("PETR4","VALE3","ITUB4","MGLU3")
SGS = {"SELIC": (432, "Meta Selic", "% a.a.", 2), "CDI": (12, "CDI diário", "% a.d.", 6),
       "IPCA": (433, "IPCA mensal", "% no mês", 2), "DOLAR": (1, "Dólar de venda", "R$/US$", 4)}
CATALOGO = {**{s:s for s in ACOES}, **{s:v[1] for s,v in SGS.items()}}


def pedido(x):
    if x.get("id") or x.get("piloto") or x.get("teste") or x.get("contexto"):
        return None
    t = normalizar(x["texto"])
    m = re.fullmatch(r"(?:(?:por favor|me|pode|voce|quero|ver|um|uma|o|a|os|as|do|da|de|para|sobre|"
                     r"mostr[ea]|mostrar|traga|buscar|busque|pesquise|pesquisar|consulte|consultar|"
                     r"qual|e|como|esta|historico|grafico|serie|cotacao|preco|fechamento|dados|"
                     r"publicos|meta|taxa|acao|evolucao) )+([a-z0-9]+)(?: por favor)?", t)
    if m and re.search(r"\b(?:grafico|serie|cotacao|historico|preco|fechamento|dados|evolucao|"
                       r"pesquise|consulte|busque|traga|mostre)\b", t):
        codigo = m[1].upper()
        if codigo in CATALOGO:
            return codigo
    return None


def previa(codigo):
    exigir(type(codigo) is str and codigo in CATALOGO, "Escolha um código público disponível.")
    hoje = datetime.now(BRT).date()
    if codigo in SGS:
        numero, nome, unidade, casas = SGS[codigo]
        inicio = hoje - timedelta(days=730)
        if codigo == "IPCA":
            inicio = inicio.replace(day=1)
        host = "api.bcb.gov.br"
        path = (f"/dados/serie/bcdata.sgs.{numero}/dados?formato=json"
                f"&dataInicial={inicio:%d/%m/%Y}&dataFinal={hoje:%d/%m/%Y}")
        fonte = f"Banco Central · SGS {numero}"
        periodo = "2 anos"
    else:
        host = "brapi.dev"
        path = f"/api/quote/{codigo}?range=3mo&interval=1d"
        nome, unidade, casas = codigo + " · fechamento", "R$", 2
        fonte = "brapi · histórico diário"
        periodo = "3 meses"
    return dict(codigo=codigo, nome=nome, host=host, caminho=path, fonte=fonte, unidade=unidade,
                casas=casas, periodo=periodo, solicitado_em=hoje.isoformat())


def _ler(p):
    # URL reconstruída e conferida mesmo em uso Python fora do painel.
    exigir(p == previa(p["codigo"]), "Consulta vencida. Abra outra prévia.")
    cliente = HTTPSConnection(p["host"], timeout=10)
    try:
        cliente.request("GET", p["caminho"], headers={"User-Agent":"Quantirect/0.5", "Accept":"application/json"})
        with cliente.getresponse() as r:
            exigir(r.status == 200 and r.headers.get_content_type() == "application/json",
                   f'{p["host"]} não entregou a série solicitada (HTTP {r.status}).')
            raw = r.read(512*1024+1)
            exigir(len(raw) <= 512*1024, "Resposta pública acima do limite.")
            return raw
    except (OSError, HTTPException):
        raise ValueError("Fonte pública indisponível. Tente novamente mais tarde.") from None
    finally:
        cliente.close()


def _pontos(p, conteudo):
    acao = p["codigo"] in ACOES
    if acao:
        resultados = conteudo["results"]
        exigir(len(resultados)==1, "Resposta de ativo ambígua.")
        r = resultados[0]
        exigir(r["symbol"] == p["codigo"] and r["currency"] == "BRL"
               and r.get("usedInterval","1d")=="1d" and r.get("usedRange","3mo")=="3mo",
               "Código, intervalo ou moeda divergente.")
        itens = r["historicalDataPrice"]
    else:
        itens = conteudo
    exigir(type(itens) is list and 1 <= len(itens) <= (100 if acao else 750),
           "Quantidade de observações inválida.")
    pontos = []
    for item in itens:
        if acao:
            exigir(type(item["date"]) is int, "Data de pregão inválida.")
            dia = datetime.fromtimestamp(item["date"], timezone.utc).date()
            valor = item["close"]
        else:
            dia = datetime.strptime(item["data"], "%d/%m/%Y").date()
            valor = item["valor"]
        exigir(re.fullmatch(r"-?\d{1,10}(?:\.\d{1,10})?", str(valor)) and
               (not acao and p["codigo"]!="DOLAR" or Decimal(str(valor))>0), "Valor de série inválido.")
        data = dia.isoformat()
        exigir(data <= p["solicitado_em"] and (not pontos or pontos[-1]["dia"] < data),
               "Data futura, repetida ou fora de ordem na fonte pública.")
        pontos.append(dict(dia=data, valor=float(valor)))
    return pontos


def buscar(p, *, simulado=False):
    exigir(not simulado, "O simulador não consulta a rede externa.")
    raw = _ler(p)
    try:
        pontos = _pontos(p, ler(raw))
    except (KeyError, TypeError, IndexError, OverflowError, OSError, ValueError, RecursionError):
        raise ValueError("A série pública não corresponde ao código, às datas ou à unidade solicitada.") from None
    return dict(**p, pontos=pontos, sha256=sha(raw), obtido_em=datetime.now(timezone.utc).isoformat(),
                uso="Consulta descritiva. Pode haver atraso e revisões. Fora das simulações.")
