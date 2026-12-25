"""P1-03. Oito pedidos reservados na auditoria, seguidos de variações inéditas."""
from tempfile import TemporaryDirectory
from unittest import TestCase

from crivoq import Auditor, propor
from crivoq.conversa import confirmar
from crivoq.nl_forma import campos
from quantb3.dsl import parse


class TestPedidos(TestCase):
    def esclarece(self, texto, motivo, anterior=None):
        p = propor(texto, anterior)
        self.assertEqual(p["estado"], "ESCLARECER", p)
        self.assertIn(motivo, p["resposta"].casefold())
        self.assertFalse(p["codigo"])
        self.assertEqual(p["pedido"], texto)
        with self.assertRaises(ValueError):
            confirmar(p)
        return p

    def test_01_negacao(self):
        self.esclarece(
            "Não quero as de menor volatilidade. Escolha as 2 de maior volatilidade em 15 pregões "
            "com lucro positivo, teto de 45% e revisão mensal.", "negação"
        )

    def test_02_troca_de_mercado(self):
        anterior = propor("Teste Momentum em ações com janela de 20 pregões.")
        q = propor("Esqueça o Momentum. Agora teste Ciclo em LTN a cada 17 pregões, com custo de 3 pb.", anterior)
        confirmar(q)
        self.assertEqual(q["mercado"], "ltn")
        self.assertEqual(q["pai"], anterior["id"])
        c = campos(q["codigo"], "ltn")
        self.assertEqual((c["name"], c["step"], c["fee"]), ("Ciclo", 17, 3))
        self.assertNotIn("Momentum", q["codigo"])
        self.assertNotEqual(propor("Esqueça o Momentum. Troque o custo para 2 pb.", anterior)["estado"], "PRONTA")

    def test_03_unidade_de_custo(self):
        self.esclarece("Teste Ciclo em LTN com custo de 2 por operação.", "unidade")
        self.esclarece("Teste Momentum com tarifa de 0,03.", "unidade")

    def test_04_regra_completa_requer_confirmacao(self):
        with TemporaryDirectory() as pasta:
            a = Auditor(pasta, lean=False)
            q = a.propor("Quero as 2 ações de menor volatilidade em 13 pregões, lucro positivo, todo mês, "
                         "teto de 38% por ação e o restante em caixa.")
            confirmar(q)
            plano = a.preparar(q)
            ir = plano["ir"]
            self.assertEqual(ir["rank"], dict(op="volatility", n=13))
            self.assertEqual((ir["top"], ir["direction"], ir["cap_bps"], ir["rebalance"]),
                             (2, "asc", 3800, "monthly"))
            self.assertEqual(campos(q["codigo"], "acoes")["where"], "profit > 0")
            self.assertEqual(plano["politicas"]["caixa"], "RESIDUAL")
            self.assertEqual(a.historico(), [])
            rev = a.preparar(a.propor("Troque o teto para 36% por papel", q))
            self.assertNotEqual(rev["id"], plano["id"])
            with self.assertRaisesRegex(ValueError, "confirm"):
                a.executar(rev, confirmado=plano["id"])
            self.assertEqual(a.historico(), [])

    def test_05_limiar_estrito(self):
        q = propor("Teste LTN se a taxa for estritamente maior que 11%, aloque 30% a cada 19 pregões com custo de 4 pb.")
        confirmar(q)
        c = campos(q["codigo"], "ltn")
        self.assertEqual((c["when"], c["weight"], c["step"], c["fee"]), ("taxa >= 1101pb", 30, 19, 4))
        self.assertIn("estrito", " ".join(q["premissas"]))
        q = propor("Teste LTN se a taxa for estritamente inferior a 10,25%.")
        confirmar(q)
        self.assertEqual(campos(q["codigo"], "ltn")["when"], "taxa <= 1024pb")
        self.assertNotEqual(propor("Teste LTN se a taxa for estritamente maior ou igual a 11%.")["estado"], "PRONTA")

    def test_06_sem_custos_nem_deslizamento(self):
        q = propor("Teste Momentum em ações com teto de 34% e sem custos nem deslizamento.")
        confirmar(q)
        ir = parse(q["codigo"])
        self.assertEqual((ir["fee_bps"], ir["slippage_bps"], ir["cap_bps"]), (0, 0, 3400))
        self.esclarece("Teste Momentum sem custos.", "negação")

    def test_07_nao_adotar_comparador_inverso(self):
        self.esclarece("Não compre se a taxa for maior ou igual a 12%. Aplique 30% em LTN "
                       "nos demais casos a cada 15 pregões.", "negação")

    def test_08_total_inclui_deslizamento(self):
        q = self.esclarece("Reavalie as 3 ações de menor volatilidade em 20 pregões com lucro positivo, "
                           "todo mês, teto de 40% e custo total de 0,2% incluindo deslizamento.", "deslizamento")
        self.assertIn("tarifa", q["resposta"])
        self.assertIn("20 pb", q["resposta"])
        self.esclarece("Teste Momentum, custo total de 9 pb já com deslizamento.", "deslizamento")

    def test_parafrases_e_mudancas_de_unidade(self):
        amostra = (
            ("Selecione duas ações com menor volatilidade nos últimos 17 pregões, lucro positivo, "
             "revisão mensal, limite de 33% por papel e deixe o saldo em caixa.", 2, 17, "asc", 3300),
            ("Reavalie mensalmente 4 papéis de maior volatilidade de 10 sessões, com lucro positivo "
             "e teto de 21,5% por ativo. Mantenha o excedente em caixa.", 4, 10, "desc", 2150),
            ("Teste a cada mês as 3 ações por menor volatilidade em 24 dias, com lucro positivo, "
             "limite de 28% e caixa residual.", 3, 24, "asc", 2800),
        )
        for texto, top, janela, sentido, teto in amostra:
            with self.subTest(texto=texto):
                q = propor(texto)
                confirmar(q)
                ir = parse(q["codigo"])
                self.assertEqual(ir["rank"], dict(op="volatility", n=janela))
                self.assertEqual((ir["top"], ir["direction"], ir["cap_bps"], ir["rebalance"]),
                                 (top, sentido, teto, "monthly"))
                self.assertEqual(campos(q["codigo"], "acoes")["where"], "profit > 0")
                self.assertEqual(q["caixa_residual"], "MANTER")
        for texto in ("Teste Momentum, deixe o restante em títulos.",
                      "Teste Momentum com custo de 2 pb e sem custos nem deslizamento.",
                      "Teste Ciclo em LTN com o restante em caixa.",
                      "Esqueça o Momentum e não use LTN, agora teste Ciclo em LTN."):
            with self.subTest(texto=texto):
                self.assertNotEqual(propor(texto)["estado"], "PRONTA")
