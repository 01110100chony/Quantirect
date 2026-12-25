"""Contraprovas independentes de integração. Usam a API pública e um diário novo por caso."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from tempfile import TemporaryDirectory
import unicodedata
import unittest

from crivoq import Auditor, Mandato, comparar_sinais, exemplos, exportar, reabrir, sinais


def texto(i):
    return exemplos()[i]["texto"]


def nova_identidade(estudo):
    obj = {k: v for k, v in estudo.items() if k != "id"}
    blob = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    return {**obj, "id": sha256(blob).hexdigest()}


class IntegracaoIndependente(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.a = Auditor(pasta.name, lean=False)

    def rodar(self, i, **kw):
        p = self.a.preparar(texto(i), **kw)
        return self.a.executar(p, confirmado=p["id"])

    def test_P0_01_02_recusa_negacao_e_troca_de_plano(self):
        ctx = self.a.propor("Teste as 3 ações de menor volatilidade em 20 pregões, com lucro positivo, todo mês.")
        self.assertEqual(ctx["estado"], "ESCLARECER")
        self.assertNotEqual(self.a.propor("35% sem caixa", ctx)["estado"], "PRONTA")
        p = self.a.propor("35% e saldo em caixa", ctx)
        reduzido = self.a.preparar(p, simbolos=["SIMB3", "SIMA3"])
        todos = self.a.preparar(p)
        with self.assertRaises(ValueError):
            self.a.executar(todos, confirmado=reduzido["id"])
        self.assertFalse(self.a.historico())
        e = self.a.executar(reduzido["id"], confirmado=reduzido["id"])
        self.assertEqual(e["resumo"]["final_cent"], 9345613)
        self.assertEqual(e["origem"]["classe"], "SINTETICO")

    def test_P0_03_colisao_de_saldo_e_direcao(self):
        full = self.rodar(0)
        curto = self.rodar(0, filtrar=True)
        c = self.a.comparar(curto["id"], full["id"])
        self.assertEqual(c["vinculo"]["direcao"], [curto["id"], full["id"]])
        self.assertEqual(c["final"]["impacto_cent"], 1075017)
        self.assertIn("20/11/2019", c["explicacao"])
        saldos = full["memoria"]["saldos"]
        for fim in [18097092, 18097093]:
            csv = "dia,nav_cent\n" + "".join(f"{x['dia']},{x['nav_cent']}\n" for x in saldos[:-1])
            r = self.a.comparar(full["id"], csv=csv + f"2025-12-31,{fim}\n")
            self.assertEqual((r["comuns"], r["camadas"]["saldos"]["divergentes"]), (1760, 1))
            self.assertEqual(r["primeiro_nav"]["dia"], "2025-12-31")
            self.assertIsNone(r["explicacao"])
            self.assertNotIn("vinculo", r)

    def test_P0_07_11_identidade_da_fita(self):
        e = self.rodar(4)
        data = "2024-02-01"
        fita = sinais(e)
        self.assertEqual(fita[data]["notas"]["SIMA3"], "19/447")
        fita[data]["notas"]["SIMA3"] = "999"
        self.assertEqual(comparar_sinais(e, fita)["estado"], "DIVERGENTE")
        b = deepcopy(e)
        d = next(item for item in b["memoria"]["decisoes"] if item["dia"] == data)
        s = next(item for item in d["leituras"] if item["symbol"] == "SIMA3")
        s["score"]["exact"] = "999"
        with self.assertRaises(ValueError):
            comparar_sinais(b, fita)

    def test_P0_13_estrutura_minima_do_dossie(self):
        e = self.rodar(10)
        self.assertEqual(e["id"], nova_identidade(e)["id"])
        for campo in ["lean", "garantias", "controles", "adversario"]:
            alterado = nova_identidade({**e, campo: {}})
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                reabrir(exportar(alterado))

    def test_P1_01_acesso_externo_antes_da_reserva(self):
        janelas = []
        def callback(janela):
            janelas.append(janela.taxa_pb)
            return False
        self.a.preparar_externo(callback, Mandato())
        self.assertTrue(janelas)
        p = self.a.preparar(texto(0))
        r = self.a.congelar("outra família", p, "2024-10-24")
        resultado = self.a.avaliar(r, confirmado=p["id"])
        self.assertEqual(resultado["uso"], "RETROSPECTIVO")

    @unittest.skipUnless(os.getenv("CRIVO_TESTAR_LEAN") == "1", "Requer Lean 4.19")
    def test_P0_05_nome_acentuado_em_duas_formas_unicode(self):
        self.a.lean = True
        e = self.rodar(0)
        self.assertTrue(self.a.reproduzir(e["id"])["mesmo_id"])
        nome = "Ana João"
        motivo = "Conferi a origem das taxas históricas."
        self.a.revisar_origem(e["id"], nome, motivo)
        with self.assertRaises(ValueError):
            self.a.aceitar_historico(e["id"], unicodedata.normalize("NFD", nome), motivo)
        self.a.aceitar_historico(e["id"], "Bia Reis", motivo)
        self.assertFalse(self.a.diario.eventos()[0]["promocao"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
