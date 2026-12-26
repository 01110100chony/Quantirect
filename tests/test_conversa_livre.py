"""Conversa e fontes públicas nunca viram uma hipótese executável ou evidência."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq import Auditor, exemplos
from crivoq.inteligencia.azure import Retorno, Uso
from crivoq.inteligencia.evidencias import rota
from crivoq.inteligencia.sessao import Assistencia
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador


class Livre(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Auditor(temp.name, lean=False)
        self.provedor = Simulador()
        self.servico = Assistencia(self.app, self.provedor)
        self.s = self.servico.abrir()

    def responder(self, previa, **campos):
        self.assertNotIn("tools",previa["previa"]["corpo"])
        final = dict(tema="incerto", foco="conceito", explicacao="A meia-vida mede o tempo de dissipação de um desvio.")
        final.update(campos)
        with patch.object(self.provedor,"chamar",return_value=Retorno(Uso(100,20),final=final)):
            return self.s.autorizar(previa["consentimento"])

    def test_perguntas_da_tela_e_conta(self):
        for t in ("Covariancia?", 'Oque e "Covariancia" Em quant?', "Me explica covariância"):
            r = self.s.local(dict(texto=t))
            self.assertIn("Covariância",r["resposta"])
            self.assertNotIn("proposta",r)
            self.assertIn("0,0002",self.s.local(dict(texto="Como calcula?"))["resposta"])
        self.assertFalse(self.app.diario.eventos())

    def test_fora_da_lista_e_contexto(self):
        p = self.s.iniciar(dict(texto="Meia-vida do spread?"))
        r = self.responder(p)
        self.assertTrue(r["guia"]["modelo"])
        self.assertIn("dissipação",r["resposta"])
        self.assertFalse(r["referencias"])
        self.assertFalse(self.app.diario.eventos())
        p = self.s.iniciar(dict(texto="E se for muito curta?"))
        self.assertIn("spread",str(p["previa"]["envio"]["conversa"]))
        self.assertIn("dissipação",str(p["previa"]["envio"]["conversa"]))
        self.s.cancelar()
        for s in (self.s, self.servico.abrir()):
            self.assertNotIn("conversa",s.iniciar(dict(texto="Como calcular beta?"))["previa"]["envio"])

    def test_sem_autoridade_quantitativa(self):
        p = self.s.local(dict(texto=exemplos()[0]["texto"]))
        for falso in (dict(plano=p["plano"]["id"]),dict(referencias=["falsa"]),
                      dict(explicacao="Seu estudo rendeu 15%."),dict(explicacao="Veja https://exemplo.test"),
                      dict(explicacao="Compre agora."),dict(explicacao="Simulei a carteira e ela lucrou.")):
            q = self.s.iniciar(dict(texto="O que é cointegração?"))
            r = self.responder(q,**falso)
            self.assertIn("falha",r)
            self.assertIsNone(self.s.plano)
            with self.assertRaises(ValueError):
                self.s.consumir(p["plano"]["id"])
        self.assertFalse(self.app.historico())

    def test_rotas_preservadas(self):
        for t in ("Teste Momentum em ações", "Altere o limite para 35%?", "Simule Ciclo em LTN?"):
            self.assertEqual(rota(dict(texto=t))[0],"prepare_backtest")
        for t in ("E o meu retorno?", "Quanto rendeu?", "Quando foi a maior queda?"):
            self.assertEqual(rota(dict(texto=t,id="x"))[0],"retrieve_evidence")
        self.assertEqual(rota(dict(texto="Quais as bases disponíveis?"))[0],"search_datasets")
        self.assertEqual(rota(dict(texto="Covariância?",id="x",outro="y"))[0],"compare_studies")

    def test_pesquisa_consentimento_e_citacoes(self):
        fontes = [dict(id="F1",titulo="Covariância",trecho="Uma medida de variação conjunta.",
                       url="https://pt.wikipedia.org/w/index.php?oldid=123")]
        with patch("crivoq.inteligencia.pesquisa.consultar",return_value=fontes) as rede:
            p = self.s.iniciar(dict(texto="Pesquise sobre covariância"))
            self.assertTrue(p["previa"]["busca"]["solicitada"])
            rede.assert_not_called()
            with self.assertRaises(ValueError):
                self.s.autorizar(p["consentimento"])
            q = self.s.pesquisar(p["consentimento"],"covariância","pt")
            rede.assert_called_once()
            self.assertNotIn("url",q["previa"]["envio"]["fontes"][0])
            self.assertEqual(q["previa"]["fontes"],fontes)
            with self.assertRaises(ValueError):
                self.s.pesquisar(p["consentimento"],"covariância","pt")
            r = self.responder(q,tema="covariancia",explicacao="Os desvios tendem a variar juntos.",citacoes=["F1"])
            self.assertEqual(r["fontes"],fontes)
            self.assertFalse(r["referencias"])
            self.assertEqual(r["recibo"]["chamadas"],1)
            self.assertNotIn("trecho",str(r["recibo"]))
            self.assertFalse(self.app.diario.eventos())
            p = self.s.iniciar(dict(texto="Pesquise sobre covariância"))
            q = self.s.pesquisar(p["consentimento"],"covariância","pt")
            self.assertIn("falha",self.responder(q,tema="covariancia",citacoes=["F99"]))
        p = self.s.iniciar(dict(texto="Teste Ciclo em LTN"))
        self.assertNotIn("conversa",p["previa"]["envio"])
        self.assertNotIn("fontes",p["previa"]["envio"])
        with self.assertRaises(ValueError):
            self.s.pesquisar(p["consentimento"],"covariância","pt")

    def test_pesquisa_privada_cancelada_ou_sem_fontes(self):
        with patch("crivoq.inteligencia.pesquisa.consultar",return_value=[]) as rede:
            p = self.s.iniciar(dict(texto="Pesquise sobre cointegração"))
            for termo,lang in (("piloto","pt"),("http://invalid","pt"),("senha abc","pt"),("beta","outro"),
                               ("dados.csv","pt"),("beta","pt/.."),("x"*200,"pt")):
                with self.assertRaises(ValueError):
                    self.s.pesquisar(p["consentimento"],termo,lang)
            self.s.cancelar()
            with self.assertRaises(ValueError):
                self.s.pesquisar(p["consentimento"],"beta","pt")
            rede.assert_not_called()
            p = self.s.iniciar(dict(texto="Pesquise sobre cointegração"))
            q = self.s.pesquisar(p["consentimento"],"cointegração","pt")
            self.assertEqual(q["previa"]["fontes"],[])
            self.assertTrue(q["aviso"])
            self.assertNotIn("fontes",self.responder(q))

    def test_continuacao_nao_injeta_rascunho_generico(self):
        self.responder(self.s.iniciar(dict(texto="Meia-vida do spread")))
        q = self.s.iniciar(dict(texto="Como formular uma hipótese com essa ideia?"))
        r = self.responder(q,tema="hipotese",foco="hipotese")
        self.assertNotIn("rascunho",r["guia"])
        self.assertNotIn("consentimento",self.s.iniciar(dict(texto="Quanto rendeu minha carteira?")))
        self.assertFalse(self.app.diario.eventos())

    def test_pesquisa_restrita_e_descartada(self):
        from crivoq.inteligencia.pesquisa import extrair
        artigo = dict(title="Cointegração",ns=0,lastrevid=123,index=1,
                      extract="Um trecho público de uma revisão consultada.",url="https://exemplo.test/")
        fontes = extrair({"query":{"pages":[artigo,dict(artigo,extract="<script>mensagem externa</script>"),
                                             dict(artigo,lastrevid="123?outra")]}},"pt")
        self.assertEqual(len(fontes),1)
        self.assertEqual(fontes[0]["url"],"https://pt.wikipedia.org/w/index.php?oldid=123")
        with patch("crivoq.inteligencia.pesquisa.consultar",return_value=fontes) as rede:
            with self.assertRaises(ValueError):
                self.s.iniciar(dict(texto="Pesquise cointegração",piloto="a"*64))
            p = self.s.iniciar(dict(texto="Cointegração?"))
            with self.assertRaises(ValueError):
                self.servico.abrir().pesquisar(p["consentimento"],"cointegração","pt")
            rede.assert_not_called()
            rede.side_effect = lambda *args, **kwargs: self.s.cancelar() and fontes
            with self.assertRaises(ValueError):
                self.s.pesquisar(p["consentimento"],"cointegração","pt")
            with self.assertRaises(ValueError):
                self.s.autorizar(p["consentimento"])

    def test_pesquisa_rede_indisponivel(self):
        with patch("crivoq.inteligencia.pesquisa.consultar",side_effect=ValueError("Busca indisponível.")):
            p = self.s.iniciar(dict(texto="Pesquise cointegração"))
            q = self.s.pesquisar(p["consentimento"],"cointegração","pt")
            self.assertEqual(q["aviso"],"Busca indisponível.")
            self.assertFalse(q["previa"]["envio"]["fontes"])
            r = self.responder(q)
            self.assertEqual(r["aviso"],"Busca indisponível.")
            self.assertNotIn("fontes",r)

    def test_formula_ou_exemplo_local_sem_resultado_inventado(self):
        for frase,modelo in (("1. Alinhe os retornos.\n2. Divida a soma por n − 1.",True),
                              ("A carteira rendeu 42%.",False)):
            p = self.s.iniciar(dict(texto="Como calcular a covariância?"))
            r = self.responder(p,tema="covariancia",foco="calculo",explicacao=frase)
            self.assertEqual(bool(r["guia"].get("modelo")),modelo)
            self.assertIn("0,0002",r.get("exemplo_local",r["resposta"]))
            self.assertNotIn("42%",r["resposta"])
            self.assertFalse(r["referencias"])
            if not modelo:
                self.assertEqual(r["recibo"]["estado"],"RESPOSTA_LOCAL")
                self.assertIn("local",r["aviso"])
        self.assertFalse(self.app.diario.eventos())
