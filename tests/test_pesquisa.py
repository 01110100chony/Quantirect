"""Extensões de pesquisa. Não dependem de provedor ou acesso externo."""
from tempfile import TemporaryDirectory
from unittest import TestCase

from crivoq import Auditor, exemplos
from crivoq import nl_forma
from crivoq.inteligencia.analise import _queda, _pior_dia
from crivoq.inteligencia.azure import Retorno, Uso
from crivoq.inteligencia.protocolo import lote
from crivoq.inteligencia.sessao import Assistencia
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador


class Revisoes(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s = Assistencia(Auditor(tmp.name, lean=False)).abrir()

    def propor(self, t, anterior=None):
        return self.s.local(dict(texto=t, contexto=anterior["proposta"]["id"] if anterior else None))

    def test_parametro_nao_e_desigualdade(self):
        for trecho in ("limite por ação mínimo de 35%", "custo por lado máximo de 5 pb",
                       "capital inicial mínimo de 30 mil", "peso máximo por ativo mínimo de 30%"):
            with self.subTest(trecho=trecho):
                self.assertIsNone(self.propor("Teste Momentum em ações com " + trecho)["plano"])

    def test_direcao(self):
        a = self.propor("Teste Momentum em ações, limite de 40% e custo de 8 pb.")
        for t in ("Reduza o limite para 60%.", "Aumente o custo para 5 pb.", "Reduza o custo para 8 pb."):
            self.assertIsNone(self.propor(t,a)["plano"])
        self.assertEqual(self.propor("Reduza o custo para 5 pb.",a)["plano"]["ir"]["fee_bps"],5)

    def test_operador_nao_substitui_filtro(self):
        a = self.propor("Teste Qualidade em ações com lucro positivo e ROE maior ou igual a 9%.")
        self.assertIsNotNone(a["plano"])
        self.assertIsNone(self.propor("E ROE abaixo de 12%.", a)["plano"])

    def test_janela_e_exclusao(self):
        a = self.propor("Teste Momentum em ações com janela de 20 pregões, lucro positivo, tarifa de 8 pb, top 2 e limite de 40%.")
        b = self.propor("Agora momentum de 42 pregões.", a)
        esperado = a["proposta"]["codigo"].replace("momentum(20)","momentum(42)")
        self.assertEqual(b["plano"]["ir"], nl_forma.parse(esperado))
        self.assertIsNone(self.propor("Agora Volatilidade de 42 pregões.",a)["plano"])
        m = self.propor("Teste uma estratégia de momentum com rebalanceamento mensal.")
        n = self.propor("126 pregões. Exclua empresas com lucro negativo.", m)
        self.assertIsNotNone(n["plano"])
        self.assertIn("profit >= 0", n["proposta"]["codigo"])
        self.assertEqual(n["plano"]["ir"]["rank"]["n"],126)
        self.assertEqual(n["plano"]["ir"]["rebalance"],"monthly")
        self.assertTrue(any("Exclua empresas com lucro negativo" in x["trechos"] for x in n["intencao"]["campos"]))
        self.assertIsNone(self.propor("126 dias. Exclua empresas com lucro negativo.",m)["plano"])
        self.assertIsNone(self.propor("Não exclua empresas com lucro negativo.",m)["plano"])


class Consultas(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        app = Auditor(tmp.name, lean=False)
        cls.s = Assistencia(app).abrir()
        def criar(n):
            plano = app.preparar(exemplos()[n]["texto"])
            e = app.executar(plano, confirmado=plano["id"],lean=False)
            cls.s.permitir(e)
            return e
        cls.acoes = criar(4)
        cls.ciclo = criar(0)

    def test_perguntas_fora_do_escopo(self):
        for t in ("Quanto ganhei em 2028?", "Qual foi o saldo da estratégia de Volatilidade?",
                  "Qual a posição de PETR4 em 20/02/2024?", "Quanto rendeu o CDI?",
                  "Qual foi a rentabilidade anualizada?", "Qual foi o saldo na abertura em 04/03/2024?"):
            with self.subTest(texto=t):
                r = self.s.local(dict(id=self.acoes["id"], texto=t))
                self.assertFalse(r["referencias"])
                self.assertNotIn("None", r["resposta"])

    def test_diagnostico_e_fontes(self):
        for e in (self.acoes, self.ciclo):
            x = dict(id=e["id"], texto="Quanto rendeu, quanto custou e quando foi a maior queda?")
            r = self.s.local(x)
            for palavra in ("Retorno acumulado", "Tarifas", "Maior queda", "pico"):
                self.assertIn(palavra,r["resposta"])
            for ref in r["referencias"]:
                v = e
                for k in ref["campo"].split("."):
                    v = v[int(k)] if isinstance(v,list) else v[k]
                self.assertEqual(ref["valor"],v)
                if "dia" in ref:
                    self.assertEqual(ref["dia"], v["dia"])
            self.assertNotIn("memoria.negocios",str(lote(r,"analyze_study")))
            self.assertIn("Pior pregão",self.s.local(dict(id=e["id"],texto="Qual o pior pregão?"))["resposta"])
            self.assertFalse(self.s.local(dict(id=e["id"],texto="Qual o pior pregão em 2023?"))["referencias"])

    def test_analise_controlada(self):
        e = self.ciclo
        provedor = Simulador()
        s = Assistencia(self.s.app,provedor).abrir()
        s.permitir(e)
        x = dict(id=e["id"], texto="Faça um diagnóstico do estudo.")
        p = s.iniciar(x)
        self.assertEqual(p["previa"]["ferramentas"],["analyze_study"])
        self.assertNotIn(e["id"],str(p["previa"]["corpo"]))
        q = s.autorizar(p["consentimento"])
        self.assertIn("consentimento",q)
        self.assertNotIn(e["id"],str(q["previa"]["corpo"]))
        fim = s.autorizar(q["consentimento"])
        self.assertEqual(fim["resposta"],self.s.local(x)["resposta"])
        self.assertNotIn("plano",fim)
        x["texto"] = "Quando foi a maior queda?"
        for temas in ([], ["parecer"], ["maior_queda"]*2, ["maior_queda", "parecer"], ["desconhecido"],
                      ["maior_queda", "desempenho", "custos", "parecer"]):
            provedor.chamar = lambda pedido: Retorno(Uso(10,5), nome="analyze_study", chamada="inv",
                                             argumentos=dict(alvo="estudo",temas=temas))
            falhou = s.autorizar(s.iniciar(x)["consentimento"])
            self.assertIn("falha",falhou)
            self.assertNotIn("referencias",falhou)


class Episodios(TestCase):
    def test_extremos(self):
        def serie(*valores):
            return [dict(dia=f"2025-01-{i:02d}", nav_cent=n) for i,n in enumerate(valores,1)]
        resumo = dict(capital_cent=100,ultimo="2025-01-05",drawdown=80/100-1)
        a = serie(80,90,100,105,106)
        self.assertEqual(_queda(resumo,a)[1],[0,2])
        self.assertEqual(_pior_dia(a)[1],[3,4])
        b = serie(110,110,99,88,91)
        self.assertEqual(_queda(resumo,b)[1],[1,3,4])
        self.assertIn("não foi recuperado", _queda(resumo,b)[0])
        self.assertEqual(_pior_dia(b)[1],[2,3])
        self.assertEqual(_queda(dict(resumo,drawdown=0),serie(100,104))[1],[])
        with self.assertRaises(ValueError):
            _queda(dict(resumo,drawdown=-.21),a)
