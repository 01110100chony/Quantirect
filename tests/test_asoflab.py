"""Controles independentes da primeira integração temporal."""
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from quantirect import Auditor, asoflab, fontes, reabrir
from crivo.linguagem import compilar
from crivo.motor import executar as executar_nativo
from crivo.auditoria import avaliar_livro
from quantb3.signals import Market
from crivoq.asoflab.temporal import corte_de, _selecionar
from crivoq.contratos import selar, validar
from crivoq.util import sha

PASTA = Path(__file__).resolve().parents[1] / "exemplos/dossies"


class Temporal(unittest.TestCase):
    def test_cvm_retorna_documento_versao_e_execucao_vinculada(self):
        with TemporaryDirectory() as tmp:
            app = Auditor(tmp, lean=False)
            # Um diário já aberto não sofre qualquer gravação no caminho de inspeção.
            antes = sha(app.diario.arquivo.read_bytes())
            e = reabrir(PASTA / "itr.zip")
            anterior = asoflab.inspecionar(e, "2025-08-05T23:00:00Z", "TEST3")
            atual = asoflab.inspecionar(e, "2025-08-06", "TEST3")
            validar(atual, "crivo.asof.inspecao/1")
            self.assertEqual(sha(app.diario.arquivo.read_bytes()), antes)
            self.assertEqual(anterior["documento"]["lucro_brl"], "470895000")
            self.assertEqual(atual["classe"], "MISTO")
            self.assertEqual(atual["documento"]["documento"], "150615")
            self.assertEqual(atual["documento"]["lucro_brl"], "397478000")
            self.assertEqual(atual["documento"]["acumulado_ano_brl"], "868372000")
            self.assertIn("150587", atual["avisos_do_recorte"][0])
            d = atual["decisao"]
            self.assertEqual((d["alvo_anterior_pb"], d["alvo_pb"], d["quantidade_planejada"]), (5000, 0, -500))
            self.assertEqual([(n["dia"], n["q"]) for n in d["execucoes"]], [("2025-08-07", -500)])

    def test_corte_entre_sessoes_e_atualizacao_intradiaria(self):
        e = PASTA / "itr.zip"
        expediente = asoflab.inspecionar(e, "2025-08-06T00:00:00-03:00", "TEST3")
        sabado = asoflab.inspecionar(e, "2025-08-09", "TEST3")
        self.assertIsNone(expediente["decisao"])
        self.assertEqual(expediente["documento"]["versao"], 2)
        self.assertFalse(sabado["sessao"])
        self.assertIsNone(sabado["decisao"])
        self.assertEqual(asoflab.inspecionar(e, "2025-08-12", "TEST3")["estado"], "INCONCLUSIVO")
        self.assertEqual(asoflab.inspecionar(e, "2025-08-05", "TEST3", base=fontes.padrao("acoes"))["estado"], "INCONCLUSIVO")

    def test_sintetico_retificacao_futura_exercicio_velho_e_empate(self):
        def fato(ts, period, valor):
            return dict(symbol="NOVO3", ts=corte_de(ts), period=period, profit=Fraction(valor))
        a = fato("2024-03-01", "2023-12-31", 17)
        b = fato("2024-05-05T20:00:00.000001-03:00", "2024-03-31", 21)
        c = fato("2024-05-06", "2023-12-31", 9)
        mercado = Market([], [c, b, a], [])
        self.assertEqual(_selecionar(mercado, "NOVO3", corte_de("2024-05-05")), a)
        self.assertEqual(_selecionar(mercado, "NOVO3", corte_de("2024-05-07")), b)
        empate = Market([], [a, dict(a, profit=Fraction(18))], [])
        with self.assertRaisesRegex(ValueError, "desempate"):
            _selecionar(empate, "NOVO3", corte_de("2024-05-05"))
        with self.assertRaises(ValueError):
            corte_de("2024-05-05T20:00:00.0000001-03:00")


class Cenarios(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = Auditor(self.tmp.name, lean=False)
        self.pai = reabrir(PASTA / "premio.zip")
        self.p = asoflab.planejar(self.app, self.pai)

    def test_recusa_sem_confirmacao_e_com_outro_pai(self):
        antes = self.app.diario.eventos()
        with self.assertRaisesRegex(ValueError, "Confirme"):
            asoflab.executar(self.app, self.pai, self.p["id"], confirmado="")
        with self.assertRaisesRegex(ValueError, "divergente"):
            asoflab.executar(self.app, PASTA / "ciclo.zip", self.p["id"], confirmado=self.p["id"])
        self.assertEqual(self.app.diario.eventos(), antes)
        with self.assertRaisesRegex(ValueError, "LTN integral"):
            asoflab.planejar(self.app, PASTA / "filtrada.zip")

    def test_conferencia_centavo_adulterado_e_mascara_repetida(self):
        self.app = Auditor(self.tmp.name, lean=False)
        r = asoflab.executar(self.app, self.pai, self.p["id"], confirmado=self.p["id"], limite=1)
        self.assertEqual(r["estado"], "PARCIAL")
        self.assertEqual(r["verificacao"]["lean"], "NAO_EXECUTADO")
        self.assertIsNone(r["verificacao"]["aceite"])
        self.assertEqual(r["cenarios"][0]["excesso_cent"], 269802)
        self.app = Auditor(self.tmp.name, lean=False)
        self.assertIsNotNone(self.app.diario.verificar())
        self.assertEqual(self.app.historico(), [])
        self.assertEqual(asoflab.conferir(self.app, self.pai, r, confirmado=self.p["id"]), r)
        modificado = selar(dict(r, cenarios=[dict(r["cenarios"][0], excesso_cent=269803)]))
        with self.assertRaisesRegex(ValueError, "recálculo"):
            asoflab.conferir(self.app, self.pai, modificado, confirmado=self.p["id"])
        repetido = selar(dict(r, cenarios=r["cenarios"] * 2))
        with self.assertRaisesRegex(ValueError, "máscara"):
            asoflab.conferir(self.app, self.pai, repetido, confirmado=self.p["id"])

    def test_interrupcao_e_registro_de_acesso(self):
        r = asoflab.executar(self.app, self.pai, self.p["id"], confirmado=self.p["id"], cancelar=lambda: True)
        self.assertEqual(r["cobertura"]["avaliados"], 0)
        self.assertEqual(len(r["cobertura"]["pendentes"]), 28)
        self.assertIsNone(r["custo_minimo"])
        self.assertTrue(any(x["tipo"] == "ACESSO" and x["modo"] == "ASOF_RETROSPECTIVO"
                            for x in self.app.diario.eventos()))

    def test_reserva_sobreposta_recusa_exploracao(self):
        plano = self.app.preparar(self.pai["proposta"])
        reserva = self.app.congelar("controle AsOf", plano, "2023-05-02")
        n = len(self.app.diario.eventos())
        with self.assertRaisesRegex(ValueError, "reserva ainda fechada"):
            asoflab.executar(self.app, self.pai, self.p["id"], confirmado=self.p["id"], limite=1)
        self.assertEqual(len(self.app.diario.eventos()), n)
        self.assertEqual(self.app.diario.obter(reserva["id"], "RESERVA"), reserva)

    def test_tarifa_muda_resposta_e_identidade_cobre_codigo_material(self):
        programa = compilar(self.pai["codigo"])
        m = fontes.padrao("ltn").dados
        sinais = []
        for custo in (programa.custo, 100):
            revisao = replace(programa, custo=custo)
            r = executar_nativo(revisao, m)
            self.assertEqual(avaliar_livro(revisao, m, r)["divergencias"], 0)
            fim = r["dias"][-1]
            sinais.append(fim["nav"] > fim["selic"])
        self.assertEqual(sinais, [True, False])
        original = asoflab.identidade()
        ler = Path.read_bytes
        def alterar(p):
            return ler(p) + (b"\n# alterado\n" if p.name == "temporal.py" else b"")
        with patch.object(Path, "read_bytes", alterar):
            self.assertNotEqual(asoflab.identidade()["fontes_sha256"], original["fontes_sha256"])
            self.assertEqual(asoflab.identidade()["motor"], original["motor"])
