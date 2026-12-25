"""Casos de intenção. Um pedido para esclarecer é sucesso quando falta um campo."""
import json
from pathlib import Path
from unittest import TestCase

from crivoq.conversa import ITR, TETO, confirmar, exemplos, propor
from crivoq.nl_forma import campos
from crivoq.consulta import responder
from quantb3.dsl import parse


class TestConversa(TestCase):

    def test_P1_03_catalogo(self):
        registros=json.loads(Path(__file__).with_name("catalogo_pt.json").read_text(encoding="utf-8"))
        self.assertEqual(len(registros),16)
        for q in registros:
            with self.subTest(caso=q["indice"]):
                p=propor(q["pedido"])
                if q["esperado"]=="ESCLARECER":
                    self.assertEqual(p["estado"],"ESCLARECER")
                    self.assertFalse(p["codigo"])
                    continue
                confirmar(p)
                self.assertEqual(p["perfil"],q["esperado"])
                c=campos(p["codigo"],p["mercado"])
                for chave,valor in q["campos"].items():
                    self.assertEqual(c[chave],valor)
                if q["indice"]==0:
                    self.assertTrue(p["comparar_calendarios"])

    def test_P0_01_teto(self):
        pergunta=propor(TETO)
        self.assertEqual(pergunta["estado"],"ESCLARECER")
        self.assertEqual(pergunta["pendencias"],["limite_pb","caixa_residual"])
        self.assertFalse(pergunta["codigo"])
        self.assertNotIn("retorno",pergunta)
        with self.assertRaises(ValueError):
            confirmar(pergunta)
        resultados=[]
        for n in (35,40):
            p=propor(f"{n}% e saldo em caixa",pergunta)
            confirmar(p)
            self.assertEqual(p["pai"],pergunta["id"])
            self.assertEqual(p["caixa_residual"],"MANTER")
            self.assertEqual(p["teto"]["origem"],"resposta")
            ir=parse(p["codigo"])
            self.assertEqual(ir.pop("cap_bps"),n*100)
            self.assertEqual(ir["rank"],{"op":"volatility","n":20})
            self.assertEqual(ir["top"],3)
            self.assertEqual(ir["direction"],"asc")
            self.assertEqual(ir["rebalance"],"monthly")
            self.assertEqual(campos(p["codigo"],"acoes")["where"],"profit > 0")
            self.assertEqual(p["codigo"],propor(f"{n}%",pergunta)["codigo"])
            resultados.append(ir)
        self.assertEqual(*resultados)
        for alteracao in ["35% e custo de 15 pb","35%, não deixe nada em caixa","35% ou 40%","nenhum limite"]:
            proposta=propor(alteracao,pergunta)
            self.assertNotEqual(proposta["estado"],"PRONTA")
            self.assertFalse(proposta["codigo"])
        with self.assertRaises(ValueError):
            propor("35%",{**pergunta,"pendente_teto":TETO.replace("3","4")})

    def test_sentido_e_negacao(self):
        a=propor(TETO.replace("menor","maior"))
        confirmar(b:=propor("teto de 37,5% e o restante em caixa",a))
        self.assertEqual(parse(b["codigo"])["cap_bps"],3750)
        self.assertEqual(parse(b["codigo"])["direction"],"desc")
        for txt in ("Não use LTN, quero Ciclo.","Teste Momentum sem custos.","Teste Ciclo em LTN contra a Selic."):
            self.assertNotEqual(propor(txt)["estado"],"PRONTA",txt)
        for op,condicao in (("acima de",">= 1201pb"),("abaixo de","<= 1199pb"),("pelo menos",">= 1200pb")):
            self.assertIn(condicao,propor(f"Simule LTN com taxa {op} 12%.")["codigo"])

    def test_ajuste_com_historico(self):
        p=propor(exemplos()[0]["texto"])
        q=propor("Troque o custo para 8 pb",p)
        self.assertEqual(q["mudancas"],[dict(campo="Tarifa (pb)",antes=2,depois=8)])
        self.assertEqual(q["codigo"],p["codigo"].replace("custo 2pb","custo 8pb"))
        self.assertNotEqual(p["id"],q["id"])
        self.assertEqual(q["pai"],p["id"])
        self.assertEqual(propor("Ciclo")["estado"],"ESCLARECER")
        self.assertEqual(propor("LTN",propor("Ciclo"))["codigo"],p["codigo"])

    def test_itr_nao_depende_de_pontuacao(self):
        self.assertEqual(propor(ITR)["codigo"],propor(ITR[:-1])["codigo"])
        self.assertEqual(propor(ITR[:-1])["perfil"],"documento")
        self.assertEqual(propor("Troque o custo para 7 pb",propor(ITR[:-1]))["perfil"],"documento")

    def test_pedido_de_referencia_nao_suportada(self):
        p=propor("Quero testar uma estratégia que selecione mensalmente as cinco ações brasileiras "
                 "de menor volatilidade, com lucro positivo, liquidez mínima diária de R$ 5 milhões "
                 "e exposição máxima de 25% por ativo. Compare com o Ibovespa e avalie a sensibilidade aos custos.")
        self.assertEqual(p["estado"],"ESCLARECER")
        self.assertIn("Ibovespa",p["resposta"])
        self.assertIn("Liquidez",p["resposta"])
        self.assertEqual(p["codigo"],"")

    def test_consulta_na_data(self):
        m=dict(saldos=[dict(dia="2019-11-29",nav_cent=10806795,caixa_cent=10806795,
                            posicao_cent=0,receber_cent=0)],
               decisoes=[dict(dia="2019-11-29",fonte="2019-11-27",taxa_pb=664,alvo_pb=0)],negocios=[])
        r=dict(memoria=m,resumo=dict(sessoes=1))
        resposta=responder("Por que em 29/11/2019?",r)
        self.assertIn("108.067,95",resposta)
        self.assertIn("27/11/2019",resposta)
        self.assertIn("6,64%",resposta)
        self.assertIsNone(responder("Aumente o custo para 7 pb",r))
        self.assertIn("Sem fechamento",responder("Por que em 30/11/2019?",r))
