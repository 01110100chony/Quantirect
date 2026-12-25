import os
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import crivoq as c
from crivoq import sessao
from crivoq.util import sha


def estudo(a, i):
    proposta = a.propor(c.exemplos()[i]["texto"])
    if i == 11:
        proposta = a.propor("35% e saldo em caixa", proposta)
    plano = a.preparar(proposta, simbolos=("SIMA3", "SIMB3") if i == 11 else ())
    return a.executar(plano, confirmado=plano["id"])


class Sessao(TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.app = c.Auditor(temp.name, lean=False)
        cls.dois = estudo(cls.app, 11)
        cls.dia = "2024-03-04"

    def test_fechamento_sem_mudar_diario(self):
        e = self.dois
        antes = sha(e), sha(self.app.diario.eventos())
        r = c.conferir_sessao(e, self.dia)
        self.assertEqual(r["estado"], "COINCIDE")
        self.assertEqual(r["formal"]["estado"], "NAO_EXECUTADO")
        self.assertEqual(r["corte_em"], "2024-03-01T20:00:00-03:00")
        self.assertEqual(r["estudo"], e["id"])
        self.assertEqual(r["ciclo"]["inicial"]["papeis"][0]["marca_cent"], 2009)
        self.assertEqual([s["caixa_cent"] for s in r["ciclo"]["prefixos"]], [6592519, 6592519])
        self.assertEqual(r["ciclo"]["prefixos"][-1]["nav_cent"], 10036719)
        self.assertEqual(r["vinculos"][0]["negocio_id"], e["memoria"]["negocios"][0]["registro_id"])
        self.assertFalse(r["envio_ordens"])
        self.assertEqual(antes, (sha(e), sha(self.app.diario.eventos())))

    def test_chave_e_isolamento_do_lote(self):
        from crivoq import modulos_lean as ml
        with TemporaryDirectory() as pasta:
            exe = Path(pasta) / "lean"
            exe.write_bytes(b"exe")
            def chave(codigo=b"fonte", versao="4.19.0"):
                return ml._chave("Mandato", codigo, str(exe), versao)
            k = chave()
            self.assertNotEqual(k, chave(b"outra"))
            self.assertNotEqual(k, chave(versao="outra"))
            exe.write_bytes(b"exe2")
            self.assertNotEqual(k, chave())
        with self.assertRaisesRegex(ValueError, "interrompido"):
            with c.reutilizar_modelos():
                externo = ml._modulos.get()
                externo["teste"] = True
                with c.reutilizar_modelos():
                    self.assertEqual(ml._modulos.get(), {})
                self.assertIs(ml._modulos.get(), externo)
                raise ValueError("interrompido")
        self.assertIsNone(ml._modulos.get())
        self.assertEqual(externo, {})

    def test_gap_e_sessao_sem_cobertura(self):
        m = estudo(self.app, 4)
        r = c.conferir_sessao(m, "2024-02-02", lean=True)
        self.assertEqual((r["estado"], r["motivo"], r["instrumento"]),
                         ("FORA_DO_MODELO", "VERBA_INDIVIDUAL", "SIMC3"))
        self.assertEqual(r["excesso_cent"], 10502)
        self.assertEqual(r["formal"]["estado"], "NAO_EXECUTADO")
        self.assertNotIn("ciclo", r)
        self.assertEqual(c.conferir_sessao(self.dois, "2024-03-05")["estado"], "FORA_DO_MODELO")
        with self.assertRaisesRegex(ValueError, "calendário"):
            c.conferir_sessao(self.dois, "2024-03-03")
        with self.assertRaises(ValueError):
            c.conferir_sessao(self.dois, self.dia, base=c.fontes.padrao("acoes"))

    def test_alteracoes_em_registro_e_entre_etapas(self):
        x = deepcopy(self.dois)
        x["memoria"]["negocios"][0]["caixa_cent"] += 1
        with self.assertRaises(ValueError):
            c.conferir_sessao(x, self.dia)
        for camada, campo, valor in [("negocios", "caixa_cent", 6592520),
                                      ("negocios", "tentativa_id", "f"*64),
                                      ("tentativas", "filled_qty", True),
                                      ("saldos", "nav_cent", 10036718)]:
            x = deepcopy(self.dois)
            linha = next(t for t in x["memoria"][camada] if t["dia"] == self.dia)
            linha[campo] = valor
            with self.subTest(campo=campo), patch.object(sessao.arquivo, "checar", return_value=x):
                with self.assertRaisesRegex(ValueError, camada+".*"+campo):
                    c.conferir_sessao(x, self.dia)
        real = sessao.co.simular
        def alterado(*args):
            ciclo = real(*args)
            ciclo["prefixos"][0]["caixa_cent"] += 1
            return ciclo
        with patch.object(sessao.co, "simular", side_effect=alterado):
            with self.assertRaisesRegex(ValueError, "Evento 1.*caixa_cent"):
                c.conferir_sessao(self.dois, self.dia)

    @skipUnless(os.getenv("CRIVO_TESTAR_LEAN")=="1", "Lean 4.19.0")
    def test_prova_fechamento_e_reuso(self):
        with c.perfilar() as p, c.reutilizar_modelos():
            r = c.conferir_sessao(self.dois, self.dia, lean=True)
            self.assertEqual(r["formal"]["estado"], "PASSOU", r["formal"])
            self.assertIn("plano_diario_1", r["formal"]["instancias"])
            outro = c.conferir_sessao(self.dois, self.dia, lean=True)
            self.assertEqual(r, outro)
            # A mesma regra compilada deve recusar a troca do PU de abertura do diário.
            from crivoq import ciclo_lean as cl
            original = cl._diario
            def errado(fonte, nomes, pedidos, limites, eventos, diario):
                diario = deepcopy(diario)
                diario[0]["abertura_cent"] += 1
                return original(fonte, nomes, pedidos, limites, eventos, diario)
            with patch.object(cl, "_diario", side_effect=errado):
                falso = c.conferir_sessao(self.dois, self.dia, lean=True)
            self.assertEqual(falso["estado"], "FALHOU")
            self.assertEqual(falso["formal"]["estado"], "FALHOU")
        etapas = p.relatorio()["etapas"]
        self.assertEqual(etapas["lean.instancia.compilar"]["chamadas"], 2)
        self.assertEqual(etapas["lean.instancia.reusar"]["chamadas"], 4)
        self.assertEqual(etapas["lean.instancia.conferir"]["chamadas"], 6)
        with patch("shutil.which", return_value=None):
            sem = c.conferir_sessao(self.dois, self.dia, lean=True)
            self.assertEqual(sem["formal"]["estado"], "NAO_EXECUTADO")
            self.assertNotEqual(sem["estado"], "COINCIDE")

    @skipUnless(os.getenv("CRIVO_PILOTO") and os.getenv("CRIVO_TESTAR_LEAN")=="1", "Piloto e Lean")
    def test_piloto_duas_compras(self):
        pasta = Path(os.environ["CRIVO_PILOTO"])
        b = c.fontes.piloto(pasta/"COTAHIST_M052024.ZIP", pasta)
        p = self.app.preparar((c.QB/"examples/piloto.qb").read_text(encoding="utf8"), base=b)
        e = self.app.executar(p, confirmado=p["id"], base=b)
        r = c.conferir_sessao(e, "2024-05-08", base=b, lean=True)
        self.assertEqual(r["formal"]["estado"], "PASSOU", r)
        self.assertEqual(r["formal"]["prefixos"], 4)
        self.assertEqual([v["instrumento"] for v in r["vinculos"]], ["ABEV3", "VALE3"])
        self.assertEqual(r["ciclo"]["prefixos"][-1]["nav_cent"],
                         next(x["nav_cent"] for x in e["memoria"]["saldos"] if x["dia"] == r["dia"]))
