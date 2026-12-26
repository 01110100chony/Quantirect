"""Piloto histórico local no painel. Somente os testes com originais exigem CRIVO_PILOTO."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from crivoq import Auditor, contratos, fontes
from crivoq.inteligencia.azure import Falha
from crivoq.inteligencia.sessao import Assistencia
from crivoq.inteligencia.piloto import Piloto
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador


PASTA = os.getenv("CRIVO_PILOTO")
PEDIDO = ("Escolha 2 ações por menor volatilidade de 3 pregões, lucro positivo e ROE maior que 0%, "
          "rebalanceamento diário, limite de 45% e saldo em caixa.")


class Limites(TestCase):
    def test_ausente_e_arquivos_divergentes(self):
        with TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            with self.assertRaisesRegex(ValueError,"--piloto"):
                Piloto(None).info()
            with self.assertRaisesRegex(ValueError,"arquivos"):
                Piloto(raiz).info()
            for nome in ("COTAHIST_M052024.ZIP","dfp_cia_aberta_2023.zip","itr_cia_aberta_2024.zip"):
                (raiz/nome).write_bytes(b"invalido")
            with self.assertRaisesRegex(ValueError,"recibo"):
                Piloto(raiz).info()

    def test_sem_base_nao_substitui(self):
        with TemporaryDirectory() as tmp:
            s = Assistencia(Auditor(tmp),Simulador()).abrir()
            for id in ("x", "../insumos", True, "f"*64):
                with self.assertRaises(ValueError):
                    s.local(dict(texto=PEDIDO,piloto=id))
            self.assertFalse(s.app.diario.eventos())
            self.assertEqual(s.local(dict(texto=PEDIDO))["plano"]["dados"]["origem"]["classe"],"SINTETICO")


@skipUnless(PASTA, "Originais locais não configurados")
class PilotoLocal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fonte = Piloto(PASTA)
        cls.info = cls.fonte.info()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Auditor(temp.name,lean=False)
        self.sim = Simulador()
        self.s = Assistencia(self.app,self.sim,piloto=self.fonte).abrir()
        self.id = self.info["id"]

    def propor(self, texto=PEDIDO, **kw):
        return self.s.local(dict(texto=texto,piloto=self.id,**kw))

    def test_procedencia_janela_e_privacidade(self):
        self.assertEqual(self.info["universo"],["ABEV3","PETR4","VALE3","WEGE3"])
        self.assertEqual(self.info["sessoes"],21)
        self.assertNotIn(str(PASTA),str(self.info))
        self.assertIn("faz parte",self.propor("Dá pra testar PETR4?")["resposta"])
        self.assertIn("não faz parte",self.propor("Dá pra testar BBAS3?")["resposta"])
        with self.assertRaises(ValueError):
            self.s.local(dict(texto=PEDIDO,piloto="0"*64))
        with self.assertRaises(ValueError):
            self.propor(dois=True)
        with self.assertRaises(ValueError):
            self.propor("Teste Ciclo em LTN com alvo de 60% e limite de 70%.")
        r=self.propor(PEDIDO.replace("3 pregões","42 pregões"))
        self.assertIsNone(r["plano"])
        self.assertIn("43",r["proposta"]["resposta"])
        with patch.object(self.sim,"chamar",side_effect=AssertionError):
            with self.assertRaises(Falha):
                self.s.iniciar(dict(texto=PEDIDO,piloto=self.id))

    def test_hipotese_na_janela_curta(self):
        self.propor("O que é momentum?")
        r = self.propor("Como testo isso?")["guia"]["rascunho"]
        self.assertIn("3 pregões",r)
        self.assertIn("diário",r)
        self.assertEqual(self.propor(r)["plano"]["dados"]["id"],self.id)
        self.assertNotIn("rascunho",self.propor("Como testar momentum de 42 pregões?")["guia"])

    def test_revisao_unica_e_isolamento(self):
        pl=self.propor()["plano"]
        self.assertEqual(pl["dados"]["id"],self.id)
        self.assertNotIn("sintétic",str(pl["proposta"]).lower())
        ctx=pl["proposta"]["id"]
        with self.assertRaises(ValueError):
            self.s.local(dict(texto="Troque o custo para 4 pb",contexto=ctx))
        with self.assertRaises(Falha):
            self.s.iniciar(dict(texto="Troque o custo para 4 pb",contexto=ctx))
        nova=self.propor("Troque a tarifa para 4 pb.",contexto=ctx)["plano"]
        self.assertEqual(nova["dados"],pl["dados"])
        self.assertEqual(nova["ir"],dict(pl["ir"],fee_bps=4))
        with self.assertRaises(ValueError):
            self.s.consumir(pl["id"])
        self.s.consumir(nova["id"])
        with self.assertRaises(ValueError):
            self.s.consumir(nova["id"])
        sintetico=self.s.local(dict(texto=PEDIDO))["plano"]
        self.assertNotEqual(sintetico["proposta"]["id"],ctx)
        with self.assertRaises(ValueError):
            self.propor(contexto=sintetico["proposta"]["id"])

    def test_memoria_e_arquivo_alterado(self):
        pl=self.propor()["plano"]
        base=self.fonte.base(self.id)
        with patch("crivoq.inteligencia.piloto.arquivo",return_value="0"*64):
            with self.assertRaisesRegex(ValueError,"alterados"):
                self.fonte.base(self.id)
        self.assertEqual(contratos.dados(base),pl["dados"])
        ref=self.app.preparar((fontes.QB/"examples/piloto.qb").read_text(encoding="utf-8"),base=base)
        self.assertEqual(dict(pl["ir"],name=ref["ir"]["name"]),ref["ir"])
        self.assertFalse(self.app.historico())
        e=self.app.executar(pl,confirmado=pl["id"],base=base)
        self.assertEqual(e["resumo"]["final_cent"],9754443)
        self.assertEqual(e["resumo"]["negocios"],26)
        self.s.permitir(e)
        with self.assertRaises(Falha):
            self.s.iniciar(dict(id=e["id"],texto="Quanto custou?"))
        self.assertTrue(self.s.local(dict(id=e["id"],texto="Quanto custou?"))["referencias"])

