"""Regressões da revisão por trecho e da investigação no estudo aberto."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq import Auditor, exemplos, nl_forma
from crivoq.inteligencia.azure import Retorno, Uso
from crivoq.inteligencia.sessao import Assistencia
from crivoq.inteligencia.intencao import extrair
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador

REGRA = "Teste Momentum em ações com janela de 20 pregões, lucro positivo, tarifa de 0,15% e limite de 31,25%."
QUEDA = "Quando foi a maior queda e o que aconteceu naquele pregão?"
PRAZO = "E quanto demorou para recuperar?"


class Pesquisa(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.app = Auditor(tmp.name, lean=False)
        pl = cls.app.preparar(exemplos()[0]["texto"])
        cls.e = cls.app.executar(pl, confirmado=pl["id"], lean=False)

    def setUp(self):
        self.provedor = Simulador()
        self.s = Assistencia(self.app, self.provedor).abrir()
        self.s.permitir(self.e)

    def enviar(self, x):
        r = self.s.iniciar(x)
        while "consentimento" in r:
            r = self.s.autorizar(r["consentimento"])
        return r

    def test_decimais_e_filtro(self):
        a = self.enviar(dict(texto=REGRA))
        b = self.enviar(dict(texto="Agora momentum de 42 pregões.", contexto=a["proposta"]["id"]))
        self.assertEqual(b["plano"]["ir"]["fee_bps"], 15)
        self.assertEqual(b["plano"]["politicas"]["limite_pb"], 3125)
        self.assertEqual(b["plano"]["ir"], nl_forma.parse(a["proposta"]["codigo"].replace("momentum(20)", "momentum(42)")))

    def test_selecao_fechada(self):
        xs = [dict(ref=f"T{i}", campo=x["campo"]) for i,x in enumerate(extrair(REGRA),1)]
        for itens in ([], [x for x in xs if x["campo"] != "condicao"], xs[::-1], xs+xs[:1],
                      xs[:-1]+[dict(xs[-1],campo="tarifa")], xs[:-1]+[dict(xs[-1],ref="T1")],
                      xs[:-1]+[dict(xs[-1],valor="31,25 pb")], [dict(concordo=True)],
                      [dict(ref="T1",campo="discordo")]+xs[1:]):
            a = self.s.iniciar(dict(texto=REGRA))
            r = Retorno(Uso(10,5),"prepare_backtest",dict(alvo="pedido",campos=itens),"call")
            with patch.object(self.provedor,"chamar",return_value=r):
                self.assertIn("falha", self.s.autorizar(a["consentimento"]))
            self.assertIsNone(self.s.plano)
        self.assertEqual([x["ref"] for x in a["previa"]["envio"]["leitura"]], [x["ref"] for x in xs])

    def perguntar(self, texto):
        return dict(texto=texto,id=self.e["id"])

    def test_segunda_chamada(self):
        for refs in ([], ["falsa"], ["duplicada"]*2):
            a = self.s.iniciar(self.perguntar("Qual foi o risco?"))
            b = self.s.autorizar(a["consentimento"])
            f = Retorno(Uso(10,5),final=dict(acao="responder",referencias=refs))
            with patch.object(self.provedor,"chamar",return_value=f):
                self.assertIn("falha", self.s.autorizar(b["consentimento"]))
        props = b["previa"]["corpo"]["response_format"]["json_schema"]["schema"]["properties"]
        self.assertNotIn("campos",props)
        self.assertEqual(props["referencias"]["items"]["enum"],b["recibo"]["evidencias"])

    def test_cancelar_entre_chamadas(self):
        a = self.s.iniciar(self.perguntar(QUEDA))
        b = self.s.autorizar(a["consentimento"])
        self.s.cancelar()
        with self.assertRaises(ValueError):
            self.s.autorizar(b["consentimento"])
        self.assertFalse(self.s.local(self.perguntar(PRAZO))["referencias"])

    def test_temas_fechados(self):
        r = self.s.iniciar(self.perguntar(QUEDA))
        f, = r["previa"]["corpo"]["tools"]
        itens = f["function"]["parameters"]["properties"]["temas"]["items"]
        self.assertEqual(itens["enum"], ["maior_queda"])
        self.s.cancelar()

    def test_contexto(self):
        for enviar in (self.s.local, self.enviar):
            r = enviar(self.perguntar(QUEDA))
            self.assertIn("negócio",r["resposta"].lower())
            self.assertIn("causa",r["resposta"])
            q = enviar(self.perguntar(PRAZO))
            self.assertIn("após o fundo",q["resposta"])
            self.assertEqual(r["fundo"],q["fundo"])
            self.s.permitir(self.e)
            self.assertFalse(enviar(self.perguntar(PRAZO))["referencias"])

    def test_variante(self):
        self.s.local(self.perguntar(QUEDA))
        q = self.s.local(self.perguntar(PRAZO))
        self.assertIsNone(self.s.plano)
        self.assertNotIn("plano",q)
        p = self.s.local(dict(texto=q["sugestao"]["texto"],contexto=self.e["proposta"]["id"]))["plano"]
        self.assertEqual(p["ir"],dict(self.e["plano"]["ir"],custo=3))
        self.assertEqual(p["dados"],self.e["plano"]["dados"])
        self.s.consumir(p["id"])
        with self.assertRaises(ValueError):
            self.s.consumir(p["id"])

    def test_empate_e_troca(self):
        from crivoq.inteligencia.analise import _queda
        saldos = [dict(dia=f"2025-01-0{i}",nav_cent=n) for i,n in enumerate([100,90,91,90],1)]
        texto, pontos = _queda(dict(capital_cent=100,drawdown=90/100-1),saldos)
        self.assertIn("?", texto)
        self.assertEqual(pontos,[1,3])
        q = self.s.local(self.perguntar(QUEDA))
        self.assertEqual(q["fundo"],"2019-07-19")
        self.assertFalse(self.s.local(dict(self.perguntar(PRAZO),fundo="2019-07-18"))["referencias"])
        self.s.local(self.perguntar(QUEDA))
        p = self.app.preparar(exemplos()[0]["texto"],filtrar=True)
        outro = self.app.executar(p, confirmado=p["id"], lean=False)
        self.s.permitir(outro)
        self.assertFalse(self.s.local(dict(id=outro["id"],texto=PRAZO))["referencias"])
        self.assertFalse(self.s.local(self.perguntar(PRAZO))["referencias"])
        self.s.local(self.perguntar(QUEDA))
        self.s.local(dict(self.perguntar("Compare os saldos"), outro=outro["id"]))
        self.assertFalse(self.s.local(self.perguntar(PRAZO))["referencias"])

    def test_ambiguidade(self):
        r = self.s.local(self.perguntar("Qual foi a maior queda e o pior pregão? O que aconteceu naquele dia?"))
        self.assertIn("?",r["resposta"])
        self.assertFalse(self.s.local(self.perguntar(PRAZO))["referencias"])
