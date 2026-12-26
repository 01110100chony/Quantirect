"""A orientação educacional não concede autoridade de simulação."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq import Auditor, exemplos
from crivoq.inteligencia.azure import Retorno, Uso
from crivoq.inteligencia.caderno import Caderno
from crivoq.inteligencia.sessao import Assistencia
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador


DUVIDA = "ola, me explique oque eh momentum?"


class Conversa(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Auditor(temp.name, lean=False)
        self.provedor = Simulador()
        self.servico = Assistencia(self.app, self.provedor)
        self.s = self.servico.abrir()

    def perguntar(self, texto, **kwargs):
        r = self.s.local(dict(texto=texto, **kwargs))
        self.assertNotIn("proposta", r)
        self.assertNotIn("plano", r)
        self.assertIsNone(self.s.plano)
        return r

    def test_captura_e_continuacao(self):
        with patch("socket.socket.connect", side_effect=AssertionError):
            for t in ("ola","oi, tudo bem?", "bom dia"):
                self.assertIn("Olá",self.perguntar(t)["resposta"])
            r = self.perguntar(DUVIDA)
            self.assertEqual(r["guia"]["tema"], "momentum")
            self.assertIn("preço",r["resposta"].lower())
            self.assertIn("÷",self.perguntar("e como calcula?")["resposta"])
            self.assertIn("10,00%",self.perguntar("me dá um exemplo")["resposta"])
            q = self.perguntar("e como testar isso?")
            self.assertIn("momentum",q["guia"]["rascunho"].lower())
            self.assertFalse(self.app.diario.eventos())
            p = self.s.local(dict(texto=q["guia"]["rascunho"]))
            self.assertEqual(p["plano"]["ir"]["rank"],dict(op="momentum",n=20))
            self.assertFalse(self.app.historico())

    def test_ideia_e_ativo(self):
        for t,tema in (("Como posso formular uma hipótese?", "hipotese"),
                       ("Quero descobrir se as ações que mais subiram continuam subindo", "momentum"),
                       ("O que é uma LTN?", "ltn"),
                       ("Pode me explicar a volatilidade?", "volatilidade"),
                       ("Como é calculado o drawdown?", "drawdown")):
            with self.subTest(t=t):
                self.assertEqual(self.perguntar(t)["guia"]["tema"],tema)
        r = self.perguntar("Dá pra testar PETR4?")
        self.assertIn("PETR4",r["resposta"])
        self.assertNotIn("rascunho",r["guia"])
        self.assertNotIn("rascunho",self.perguntar("Que ação devo comprar hoje?")["guia"])

    def test_janela_e_condicoes(self):
        self.perguntar(DUVIDA)
        r = self.perguntar("me dá um exemplo com 42 pregões?")
        self.assertIn("42 pregões",r["resposta"])
        self.assertIn("42 pregões",self.perguntar("Como testo isso?")["guia"]["rascunho"])
        for texto in ("Como testar momentum de 20 pregões com limite de 30%?",
                      "Como testar momentum e volatilidade?", "Como testar momentum de 0 pregões?"):
            self.assertNotIn("rascunho",self.perguntar(texto)["guia"])
        self.perguntar(DUVIDA)
        self.assertNotEqual("momentum",self.perguntar("Como calcular beta?")["guia"]["tema"])
        self.assertIn("SIMA3",self.perguntar("Quais ativos posso testar?")["resposta"])
        self.assertEqual(self.perguntar("e uma LTN?")["guia"]["tema"],"ltn")
        r = self.perguntar("Qual a diferença entre momentum e volatilidade?")
        self.assertIn("Momentum", r["resposta"])
        self.assertIn("Volatilidade", r["resposta"])

    def test_ideia_indireta_azure(self):
        p = self.s.iniciar(dict(texto="Quero entender o tombo desde o pico"))
        self.assertEqual(p["previa"]["envio"]["orientacao"]["tema"],"inferir")
        with patch.object(self.provedor,"chamar",return_value=Retorno(Uso(24,6),final=dict(tema="drawdown",foco="conceito"))):
            r = self.s.autorizar(p["consentimento"])
        self.assertIn("Drawdown",r["resposta"])
        self.assertFalse(r["referencias"])
        self.assertFalse(self.app.diario.eventos())

    def test_linhas_distintas(self):
        p = self.s.local(dict(texto="Teste Momentum em ações, lucro positivo, tarifa de 8 pb e limite de 40%."))
        ctx = p["proposta"]["id"]
        self.perguntar("o que são pontos-base?",contexto=ctx)
        with self.assertRaises(ValueError):
            self.s.consumir(p["plano"]["id"])
        b = self.s.local(dict(texto="Troque a tarifa para 0,15% por lado.",contexto=ctx))
        self.assertEqual(b["plano"]["ir"],dict(p["plano"]["ir"],fee_bps=15))
        self.assertNotIn("guia", self.s.local(dict(texto="Quero testar Prêmio em LTN com custo de 5 pb.")))
        self.assertNotIn("guia",self.s.local(dict(texto="Quais bases estão disponíveis?")))

    def test_contexto_e_escopo(self):
        self.perguntar(DUVIDA)
        outra = self.servico.abrir()
        self.assertNotIn("momentum",outra.local(dict(texto="como calcula?"))["resposta"].lower())
        self.s.cancelar()
        self.assertNotIn("momentum", self.perguntar("como calcula?")["resposta"].lower())
        pl = self.app.preparar(exemplos()[4]["texto"])
        e = self.app.executar(pl, confirmado=pl["id"], lean=False)
        self.s.permitir(e)
        r = self.perguntar("O que é drawdown?",id=e["id"])
        self.assertEqual(r["memoria"],e["economia"])
        self.assertFalse(r["referencias"])
        self.assertTrue(self.perguntar("Quando foi a maior queda?",id=e["id"])["referencias"])
        self.assertFalse(self.perguntar("Qual o pior pregão em 2023?",id=e["id"])["referencias"])

    def test_azure_isolado(self):
        with patch.object(self.provedor,"chamar",wraps=self.provedor.chamar) as rede:
            oi = self.s.iniciar(dict(texto="ola"))
            self.assertNotIn("consentimento",oi)
            p = self.s.iniciar(dict(texto=DUVIDA))
            self.assertNotIn("tools",p["previa"]["corpo"])
            rede.assert_not_called()
            r = self.s.autorizar(p["consentimento"])
            self.assertEqual(rede.call_count,1)
            self.assertEqual(r["guia"]["tema"],"momentum")
            self.assertNotIn("plano",r)
            with self.assertRaises(ValueError):
                self.s.autorizar(p["consentimento"])
            with self.assertRaises(ValueError):
                self.s.iniciar(dict(texto="Me explique a senha do operador"))
            p = self.s.iniciar(dict(texto="como testar momentum?"))
            self.s.cancelar()
            with self.assertRaises(ValueError):
                self.s.autorizar(p["consentimento"])
        self.assertFalse(self.app.diario.eventos())

    def test_modelo_nao_inventa_plano(self):
        for final in (dict(tema="momentum",foco="calculo",plano="forjado"),
                      dict(tema="ltn",foco="calculo"), dict(tema="momentum",foco="executar")):
            p = self.s.iniciar(dict(texto=DUVIDA))
            with patch.object(self.provedor,"chamar",return_value=Retorno(Uso(15,4),final=final)):
                self.assertIn("falha",self.s.autorizar(p["consentimento"]))
            self.assertIsNone(self.s.plano)

    def test_caderno_sem_execucao(self):
        c = Caderno(self.app)
        consultas = [DUVIDA,"Como calcula?"]
        salvo = c.salvar(self.s,dict(titulo="Dúvidas",proposta=None,estudo=None,memoria=None,
                                     catalogo=consultas,consultas=[],rascunho=""))
        with patch.object(self.provedor,"chamar",side_effect=AssertionError):
            r = c.abrir(self.s,salvo["id"],None)
            self.assertIn("÷",r["catalogo"][-1]["resultado"]["resposta"])
            self.assertEqual(self.perguntar("me dá um exemplo")["guia"]["tema"],"momentum")
            self.assertFalse(self.app.diario.eventos())
