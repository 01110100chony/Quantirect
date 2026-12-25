"""Testes adicionais fixados a partir das constatações da segunda leitura C5."""
import json
from tempfile import TemporaryDirectory
import unittest
import crivoq as c
from crivoq.contratos import selar

class Revisao(unittest.TestCase):
    def test_P0_13_autodeclaracoes(self):
        with TemporaryDirectory() as t:
            app=c.Auditor(t,lean=False)
            p=app.preparar(c.exemplos()[10]["texto"])
            e=app.executar(p,confirmado=p["id"])
            self.assertEqual(c.reabrir(c.exportar(e)),e)
            for k,v in [("lean",{**e["lean"],"estado":"PASSOU"}),
                        ("adversario",{"estado":"PASSOU","detalhe":"Declaração avulsa"}),
                        ("conclusao","APROVADO"),("conclusao","REVISAR")]:
                with self.subTest(chave=k),self.assertRaises(ValueError):
                    c.reabrir(c.exportar(selar({**e,k:v})))

    def test_adaptador_opcional(self):
        chamadas=[]
        texto="Gostaria de investigar a dinâmica do ciclo em LTN"
        def testar(frase,**extras):
            def responder(payload):
                chamadas.append(json.loads(payload))
                m={"content":json.dumps({"reescrita":frase}),**extras}
                return json.dumps({"choices":[{"message":m}]}).encode()
            return c.propor(texto,modelo=c.Reescritor("simulador",responder))
        self.assertNotEqual(c.propor(texto)["estado"],"PRONTA")
        r=testar("Teste Ciclo em LTN.")
        self.assertEqual(chamadas[0]["messages"][-1]["content"],texto)
        self.assertEqual(r["modelo"]["formato"],"crivo.reescrita/1")
        self.assertEqual(r["codigo"],c.propor("Teste Ciclo em LTN.")["codigo"])
        self.assertEqual(testar("Teste Ciclo em LTN com custo de 8 pb.")["estado"],"RECUSADA")
        self.assertEqual(testar("Teste Ciclo em Tesouro Direto.")["estado"],"RECUSADA")
        self.assertEqual(testar("Teste Ciclo em LTN.",tool_calls=[{}])["estado"],"RECUSADA")

    def test_grade_premio_e_janelas(self):
        with TemporaryDirectory() as t:
            a=c.Auditor(t,lean=False)
            p=a.preparar(c.exemplos()[1]["texto"])
            e=a.executar(p,confirmado=p["id"])
            audit=e["adversario"]["robustez"]
            self.assertEqual(audit["estado"],"RETROSPECTIVO")
            self.assertEqual(len(audit["calendario"]["fases"]),21)
            self.assertEqual(audit["calendario"]["positivas"],3)
            self.assertEqual(len(audit["walk_forward"]),3)
            self.assertTrue(all(x["treino_ate"]<x["teste_inicio"] for x in audit["walk_forward"]))
            self.assertEqual(audit["cscv"]["particoes"],70)
            self.assertEqual(audit["dsr"]["tentativas"],6)
            self.assertEqual(audit["placebo"]["amostras"],32)

    def test_callback_janela_curta_sem_indice_negativo(self):
        from crivoq import fontes
        from pathlib import Path
        base=Path(__file__).resolve().parents[1]/"exemplos"
        b=fontes.juros_cliente(base/"cliente_pu.csv",base/"cliente_cdi.csv",inicio="2025-01-07")
        acessos=[]
        def sinal(j):
            acessos.append((j.dia,len(j.taxas_pb)))
            return j.taxa_pb>=1200
        with TemporaryDirectory() as t:
            a=c.Auditor(t,lean=False)
            p=a.preparar(c.exemplos()[1]["texto"],base=b)
            e=a.executar(p,confirmado=p["id"],base=b,comparar_python=sinal)
            self.assertEqual(acessos,[(d,i+1) for i,d in enumerate(b.dados.dias[:-2])]*2)
            self.assertEqual(e["comparacao_python"]["estado"],"COINCIDE")
            self.assertNotIn("robustez",e["adversario"])
