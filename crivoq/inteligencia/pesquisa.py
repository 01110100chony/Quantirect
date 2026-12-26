"""Pesquisa educativa. Destinos, identificadores e limites controlados pelo servidor."""
from html import unescape
from http.client import HTTPSConnection, HTTPException
from itertools import zip_longest
import re
import ssl
from threading import Lock
from time import monotonic
from urllib.parse import quote, urlencode
from xml.etree import ElementTree as ET

from .protocolo import seguro
from .azure import Falha
from ..util import exigir, ler


# O cliente escolhe chaves. Nunca se aceita um domínio, URL ou caminho da página.
SITES = {
    "ipea": ("Ipea","repositorio.ipea.gov.br"),
    "crossref": ("Crossref","api.crossref.org"),
    "arxiv": ("arXiv","export.arxiv.org"),
    "pt": ("Wikipédia em português","pt.wikipedia.org"),
    "en": ("Wikipédia em inglês","en.wikipedia.org"),
}
_NOMES = r"ipea|crossref|arxiv|wikip[eé]dia"
_ARTIGOS = r"(?:artigos?|papers?|publicações|estudos acadêmicos)(?: cient[ií]ficos?)?"
_ARXIV = Lock()
_ultima_arxiv = float("-inf")


def validar(termo, idioma, chave):
    exigir(type(idioma) is str and idioma in SITES and type(termo) is str and 2 <= len(termo) <= 100
           and termo == termo.strip() and re.fullmatch(r"[^\W\d_][^\W_]*(?:[ '’\-][^\W_]+)*",termo),
           "Informe apenas o conceito público, em até 100 caracteres, e selecione a fonte.")
    seguro(termo,chave)
    exigir(not re.search(r"\d{5,}",termo), "Retire identificadores e números longos da pesquisa.")


def destinos(idioma, origens):
    exigir(idioma in ("pt","en") and type(origens) is list and 1 <= len(origens) <= 4
           and all(k in ("ipea","crossref","arxiv","wiki") for k in origens)
           and len(set(origens))==len(origens), "Escolha uma ou mais fontes disponíveis, sem repetir.")
    return [idioma if k=="wiki" else k for k in origens]


def selecao(texto):
    nomes = re.findall(r"\b(?:"+_NOMES+r")\b",texto.lower())
    if nomes:
        return list(dict.fromkeys("wiki" if s.startswith("wiki") else s for s in nomes))
    if re.search(r"\b"+_ARTIGOS+r"\b",texto,re.I):
        return ["crossref","arxiv"]
    return ["ipea","wiki"]


def sugestao(texto, titulo=""):
    t = re.sub(r"^(?:(?:por favor|pode|me|voce|você|quero|poderia) +)*(?:pesquis\w*|busc\w*|procure|"
               r"explique|o ?que [eé]|o ?que eh)\b","",texto.strip(),flags=re.I)
    t = re.sub(r"^(?:(?:na (?:web|internet)|"+_ARTIGOS+r"|(?:n[ao] |em |e (?:n[ao] )?)?(?:"+
               _NOMES+r")|sobre|por|o|a|um|uma)\b[ ,:]*)+","",t.strip(),flags=re.I)
    termo = re.split(r" (?:e me |(?:n[oa]|em) (?:"+_NOMES+r")\b)",t.strip(' ?.!"“”'),flags=re.I)[0]
    return (termo if re.fullmatch(r"[\w '’\-]+",termo) else titulo or termo)[:100]


def _incluir(fontes, site, titulo, trecho, url, ano=""):
    if not isinstance(titulo,str) or not isinstance(trecho,str):
        return
    titulo = " ".join(titulo.split())
    trecho = " ".join(trecho.split())
    limite = 700 if site in ("pt","en") else 500
    if len(trecho)>limite:
        trecho = trecho[:limite-1].rsplit(" ",1)[0]+"…"
    if not titulo or len(titulo)>240 or len(trecho)<30 or re.search(
            r"[<>]|\{\\|[\u202a-\u202e\u2066-\u2069]",titulo+trecho):
        return
    try:
        seguro(titulo+" "+trecho)
    except Falha:
        return
    fonte = dict(id=f"F{len(fontes)+1}",origem=SITES[site][0],titulo=titulo,trecho=trecho,url=url)
    if re.fullmatch(r"(?:19|20)\d{2}",str(ano)):
        fonte["ano"] = str(ano)
    fontes.append(fonte)


def extrair(d, idioma):
    paginas = d.get("query",{}).get("pages",[])
    exigir(isinstance(paginas,list) and len(paginas)<=3, "Pesquisa inválida.")
    fontes = []
    for p in sorted(paginas,key=lambda p:p.get("index",100)):
        if p.get("ns")!=0 or type(p.get("lastrevid")) is not int or p["lastrevid"]<=0:
            continue
        _incluir(fontes,idioma,p.get("title"),p.get("extract"),
                 f'https://{SITES[idioma][1]}/w/index.php?oldid={p["lastrevid"]}')
    return fontes


def _primeiro(valores):
    return valores[0] if isinstance(valores,list) and valores else None


def ipea(d):
    objetos = d["_embedded"]["searchResult"].get("_embedded",{}).get("objects",[])
    fontes = []
    for registro in objetos[:3]:
        item = registro.get("_embedded",{}).get("indexableObject",{})
        uid = item.get("uuid")
        if (item.get("type")!="item" or item.get("withdrawn") is not False
                or item.get("discoverable") is not True or item.get("inArchive") is not True
                or not isinstance(uid,str) or not re.fullmatch(r"[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}",uid)):
            continue
        meta = item.get("metadata",{})
        trecho = _primeiro(meta.get("dc.description.abstract")) or {}
        ano = _primeiro(meta.get("dc.date.issued")) or {}
        _incluir(fontes,"ipea",item.get("name"),trecho.get("value"),
                 "https://repositorio.ipea.gov.br/items/"+uid,str(ano.get("value",""))[:4])
    return fontes


def _jats(texto):
    """Retira apenas marcações editoriais conhecidas. Outros elementos impedem o uso."""
    if isinstance(texto,str):
        return unescape(re.sub(r"</?(?:jats:)?(?:p|abstract|title|italic|bold|sup|sub|i|b|em|strong)\s*>",
                               " ",texto,flags=re.I))


def crossref(d):
    fontes = []
    for item in d["message"]["items"][:6]:
        doi = item.get("DOI")
        if (not isinstance(doi,str) or len(doi)>220 or not re.fullmatch(r"10\.\d{4,9}/[A-Za-z0-9._;()/:-]+",doi)
                or any(t in ("",".","..") for t in doi.split("/"))):
            continue
        ano = _primeiro(_primeiro(item.get("published",{}).get("date-parts")))
        _incluir(fontes,"crossref",_jats(_primeiro(item.get("title"))),_jats(item.get("abstract")),
                 "https://doi.org/"+quote(doi,safe="/:;()"),ano)
    return fontes


def arxiv(raw):
    texto = raw.decode("utf-8")
    exigir("<!" not in texto and "\x00" not in texto, "XML incompatível.")
    feed = ET.fromstring(texto)
    ns = "{http://www.w3.org/2005/Atom}"
    fontes = []
    for item in feed.findall(ns+"entry")[:6]:
        ident = re.fullmatch(r"https?://arxiv\.org/abs/((?:\d{4}\.\d{4,5}|[a-z-]+/\d{7})v\d+)",
                             item.findtext(ns+"id","").strip())
        if ident:
            _incluir(fontes,"arxiv",item.findtext(ns+"title"),item.findtext(ns+"summary"),
                     "https://arxiv.org/abs/"+ident[1],item.findtext(ns+"published","")[:4])
    return fontes


def _pedido(site,termo):
    if site=="ipea":
        return "/server/api/discover/search/objects",dict(query=termo,size=3)
    if site=="crossref":
        return "/works",{"query.title":termo,"filter":"has-abstract:true","rows":6,
                         "select":"DOI,title,abstract,published"}
    if site=="arxiv":
        return "/api/query",dict(search_query=f'(ti:"{termo}" OR abs:"{termo}") AND (cat:q-fin.* OR cat:econ.EM OR cat:stat.AP)',
                                 max_results=6)
    return "/w/api.php",dict(action="query",format="json",formatversion=2,generator="search",
                             gsrsearch=termo,gsrnamespace=0,gsrlimit=3,prop="info|extracts",
                             exintro=1,explaintext=1,exlimit=3,exchars=800)


def _tls():
    if not hasattr(ssl,"enum_certificates"):
        return ssl.create_default_context()
    # A loja CA do Windows também contém intermediários antigos. Confie apenas
    # nas raízes para autenticação de servidor e use a cadeia enviada pelo site.
    contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    for cert, formato, usos in ssl.enum_certificates("ROOT"):
        if formato=="x509_asn" and (usos is True or ssl.Purpose.SERVER_AUTH.oid in usos):
            contexto.load_verify_locations(cadata=cert)
    return contexto


def _obter(termo,site):
    caminho, query = _pedido(site,termo)
    nome, dominio = SITES[site]
    tipos = {"application/atom+xml"} if site=="arxiv" else {"application/json","application/hal+json"}
    limite = 196608 if site=="ipea" else 65536
    conexao = None
    try:
        conexao = HTTPSConnection(dominio,timeout=10,context=_tls())
        conexao.request("GET",caminho+"?"+urlencode(query),headers={
            "User-Agent":"Quantirect/0.4 (local educational reader; Python)",
            "Accept":", ".join(sorted(tipos))})
        with conexao.getresponse() as r:
            exigir(r.status==200 and r.headers.get_content_type() in tipos, "Resposta inválida.")
            dados = r.read(limite+1)
            exigir(len(dados)<=limite, "Pesquisa acima do limite.")
            if site=="arxiv":
                return arxiv(dados)
            d = ler(dados)
            if site=="ipea":
                return ipea(d)
            if site=="crossref":
                return crossref(d)
            return extrair(d,site)
    except (OSError,HTTPException,ValueError,TypeError,AttributeError,LookupError,RecursionError,ET.ParseError):
        raise ValueError(f"Não consegui consultar {nome}.") from None
    finally:
        if conexao:
            conexao.close()


def consultar(termo, idioma, *, simulado=False):
    global _ultima_arxiv
    validar(termo,idioma,"")
    if simulado:
        return []
    if idioma!="arxiv":
        return _obter(termo,idioma)
    # Uma conexão por processo e intervalo mínimo entre requisições ao arXiv.
    if not _ARXIV.acquire(False):
        raise ValueError("O arXiv já está em consulta.")
    try:
        agora = monotonic()
        exigir(agora-_ultima_arxiv>=3,"Aguarde três segundos entre consultas ao arXiv.")
        _ultima_arxiv = agora
        return _obter(termo,idioma)
    finally:
        _ARXIV.release()


def combinar(grupos):
    """Intercala resultados, priorizando cobertura das origens e links distintos."""
    fontes, links, titulos = [], set(), set()
    for rodada in zip_longest(*grupos):
        for f in rodada:
            if not f:
                continue
            titulo, link = f["titulo"].casefold(), f["url"].casefold()
            if titulo in titulos or link in links:
                continue
            titulos.add(titulo)
            links.add(link)
            fontes.append(dict(f,id=f"F{len(fontes)+1}"))
            if len(fontes)==4:
                return fontes
    return fontes
