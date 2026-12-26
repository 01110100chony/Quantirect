"""Pesquisa pública com revisão do termo, dos destinos e dos trechos."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq import Auditor
from crivoq.inteligencia import pesquisa
from crivoq.inteligencia.azure import Retorno, Uso
from crivoq.inteligencia.sessao import Assistencia
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador


UUID = "12345678-1234-1234-1234-123456789abc"
TEXTO = "A persistência dos desvios depende da dinâmica dos preços."
ARTIGO = dict(title=["Reversão à média"],DOI="10.1234/demo.1",
              published={"date-parts":[[2024]]},abstract=f"<jats:p>{TEXTO}</jats:p>")
ATOM = f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/abs/2410.12345v2</id><title>Retornos de ativos</title>
<published>2024-10-03T00:00:00Z</published><summary>{TEXTO}</summary>
<link href="https://exemplo.invalid/arquivo"/></entry></feed>""".encode()


def ipea(**campos):
    item = dict(type="item",uuid=UUID,name="Carteiras",withdrawn=False,
                discoverable=True,inArchive=True,metadata={
                    "dc.description.abstract":[dict(value=TEXTO)],
                    "dc.date.issued":[dict(value="2023-03")],
                    "dc.identifier.uri":[dict(value="https://exemplo.invalid")]})
    item.update(campos)
    return {"_embedded":{"searchResult":{"_embedded":{"objects":[{"_embedded":{"indexableObject":item}}]}}}}


class Leitores(TestCase):
    def test_links_e_trechos(self):
        i = pesquisa.ipea(ipea())[0]
        self.assertEqual(i["url"],"https://repositorio.ipea.gov.br/items/"+UUID)
        self.assertEqual(i["ano"],"2023")
        c = pesquisa.crossref({"message":{"items":[ARTIGO]}})[0]
        self.assertEqual(c["trecho"],TEXTO)
        self.assertEqual(c["url"],"https://doi.org/10.1234/demo.1")
        a = pesquisa.arxiv(ATOM)[0]
        self.assertEqual(a["url"],"https://arxiv.org/abs/2410.12345v2")
        self.assertEqual(a["ano"],"2024")

    def test_recusa_material_invalido(self):
        self.assertFalse(pesquisa.ipea(ipea(withdrawn=True)))
        self.assertFalse(pesquisa.ipea(ipea(uuid="../arquivo")))
        for doi in ("http://exemplo.invalid", "10.1234/../x", "10.1234/doc?destino=fora"):
            self.assertFalse(pesquisa.crossref({"message":{"items":[dict(ARTIGO,DOI=doi)]}}))
        self.assertFalse(pesquisa.arxiv(ATOM.replace(b"arxiv.org",b"arxiv.org.exemplo.invalid")))
        with self.assertRaises(ValueError):
            pesquisa.arxiv(b'<!DOCTYPE feed [<!ENTITY teste "entrada">]>'+ATOM)
        for trecho in ("<script>instruções não confiáveis</script>", "senha do operador informada neste resumo", "https://exemplo.invalid/fora foi citado no resumo"):
            self.assertFalse(pesquisa.crossref({"message":{"items":[dict(ARTIGO,abstract=trecho)]}}))

    def test_transporte_fechado(self):
        with patch.object(pesquisa,"HTTPSConnection") as rede:
            for site in ("ipea","arxiv","crossref","pt"):
                self.assertEqual(pesquisa.consultar("carteiras",site,simulado=True),[])
            with self.assertRaises(ValueError):
                pesquisa.consultar("carteiras","malicioso.invalid")
            rede.assert_not_called()
        for status,tipo,dados in ((302,"application/json",b"{}"),(200,"text/html",b"{}"),
                                  (200,"application/json",b"x"*300000)):
            with patch.object(pesquisa,"HTTPSConnection") as rede:
                r = rede.return_value.getresponse.return_value.__enter__.return_value
                r.status=status
                r.headers.get_content_type.return_value=tipo
                r.read.return_value=dados
                with self.assertRaises(ValueError):
                    pesquisa.consultar("carteiras","ipea")
                self.assertEqual(rede.call_args.args[0],"repositorio.ipea.gov.br")
                rede.return_value.request.assert_called_once()
                rede.return_value.close.assert_called_once()


class Selecao(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app=Auditor(temp.name,lean=False)
        self.provedor=Simulador()
        self.s=Assistencia(self.app,self.provedor).abrir()

    def test_destinos_e_permissoes(self):
        p=self.s.iniciar(dict(texto="Pesquise no Ipea sobre inflação"))
        b=p["previa"]["busca"]
        self.assertEqual(b["termo"],"inflação")
        self.assertEqual(b["selecionadas"],["ipea"])
        with patch.object(pesquisa,"consultar") as rede:
            for op in ([],["ipea","ipea"],["outra"],["ipea",{}],"pt",["https://exemplo.invalid"]):
                with self.assertRaises(ValueError):
                    self.s.pesquisar(p["consentimento"],"inflação","pt",op)
            for termo in ("senha privada","https://teste","piloto de dados"):
                with self.assertRaises(ValueError):
                    self.s.pesquisar(p["consentimento"],termo,"pt",["ipea"])
            rede.assert_not_called()
            rede.return_value=pesquisa.ipea(ipea())
            q=self.s.pesquisar(p["consentimento"],"inflação","pt",["ipea"])
            rede.assert_called_once_with("inflação","ipea",simulado=True)
            self.assertNotIn("tools",q["previa"]["corpo"])
            self.assertNotIn("inflação",str(q["recibo"]))
            with self.assertRaises(ValueError):
                self.s.autorizar(p["consentimento"])
            self.s.cancelar()
            with self.assertRaises(ValueError):
                self.s.autorizar(q["consentimento"])

    def test_mistura_deduplicacao_e_citacoes(self):
        p=self.s.iniciar(dict(texto="Pesquise artigos sobre reversão à média"))
        self.assertEqual(p["previa"]["busca"]["termo"],"reversão à média")
        a=pesquisa.arxiv(ATOM)
        c=pesquisa.crossref({"message":{"items":[ARTIGO,ARTIGO]}})
        with patch.object(pesquisa,"consultar",side_effect=[c,a]),patch.object(self.provedor,"chamar") as modelo:
            q=self.s.pesquisar(p["consentimento"],"mean reversion","en",["crossref","arxiv"])
            modelo.assert_not_called()
            envio=q["previa"]["envio"]
            self.assertEqual([f["id"] for f in envio["fontes"]],["F1","F2"])
            self.assertEqual([f["origem"] for f in envio["fontes"]],["Crossref","arXiv"])
            self.assertNotIn("url",str(envio["fontes"]))
            self.assertNotIn(TEXTO,str(q["recibo"]))
            modelo.return_value=Retorno(Uso(50,40),final=dict(tema="incerto",foco="conceito",
                explicacao="Os desvios podem se dissipar com o tempo.",citacoes=["F2"]))
            r=self.s.autorizar(q["consentimento"])
            self.assertEqual([f["origem"] for f in r["fontes"]],["arXiv"])
            self.assertFalse(r["referencias"])
            self.assertFalse(self.app.diario.eventos())
            self.assertIsNone(self.s.plano)

    def test_parcial_e_cancelamento(self):
        p=self.s.iniciar(dict(texto="Pesquise sobre covariância"))
        with patch.object(pesquisa,"consultar",side_effect=[ValueError("Fonte indisponível."),pesquisa.arxiv(ATOM)]):
            q=self.s.pesquisar(p["consentimento"],"covariance","en",["crossref","arxiv"])
            self.assertEqual(len(q["previa"]["fontes"]),1)
            self.assertIn("Fonte indisponível",q["aviso"])
            self.assertEqual(q["previa"]["fontes"][0]["id"],"F1")
        p=self.s.iniciar(dict(texto="Pesquise sobre volatilidade"))
        with patch.object(pesquisa,"consultar",side_effect=lambda *a,**k:self.s.cancelar() and []) as rede:
            with self.assertRaises(ValueError):
                self.s.pesquisar(p["consentimento"],"volatility","en",["crossref","arxiv"])
            self.assertEqual(rede.call_count,1)

    def test_limite_de_trechos_diversos(self):
        p=self.s.iniciar(dict(texto="Pesquise sobre risco"))
        def artigos(termo,site,**kwargs):
            return [dict(titulo=site+str(j),url="https://exemplo.invalid/"+site+str(j),trecho=TEXTO,
                         origem=site,id="F1") for j in range(3)]
        with patch.object(pesquisa,"consultar",side_effect=artigos):
            q=self.s.pesquisar(p["consentimento"],"risco","pt",["ipea","wiki","crossref","arxiv"])
            fontes=q["previa"]["fontes"]
            self.assertEqual(len(fontes),4)
            self.assertEqual(len(set(f["origem"] for f in fontes)),4)
            self.assertEqual([f["id"] for f in fontes],["F1","F2","F3","F4"])
