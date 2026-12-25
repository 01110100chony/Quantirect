from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import crivoq as c
from crivoq.perfil import etapa, medir


class Perfil(TestCase):
    def test_relogio_e_excecao(self):
        with patch("crivoq.perfil.perf_counter_ns", side_effect=[0, 2, 5, 12, 15, 20]):
            with self.assertRaisesRegex(ValueError, "reservado"):
                with c.perfilar() as p:
                    with etapa("a"):
                        with etapa("b"):
                            raise ValueError("reservado")
        r = p.relatorio()
        self.assertEqual(r["total_ns"], 20)
        self.assertEqual(r["fora_ns"], 7)
        self.assertEqual(r["etapas"]["a"], dict(chamadas=1, excecoes=1, inclusivo_ns=13, proprio_ns=6))
        self.assertEqual(r["etapas"]["b"]["proprio_ns"], 7)
        self.assertNotIn("reservado", str(r))
        with patch("crivoq.perfil.perf_counter_ns", side_effect=AssertionError):
            with etapa("sem_relogio"):
                pass

    def test_isolamento(self):
        @medir("externa")
        def outra():
            with c.perfilar() as interna:
                with etapa("interna"):
                    pass
            return interna.relatorio()
        with c.perfilar() as p:
            r = outra()
            with ThreadPoolExecutor(1) as pool:
                self.assertEqual(set(pool.submit(outra).result()["etapas"]), {"interna"})
        self.assertEqual(set(r["etapas"]), {"interna"})
        self.assertEqual(set(p.relatorio()["etapas"]), {"externa"})
        self.assertEqual(p.relatorio()["etapas"]["externa"]["chamadas"], 1)

    def test_identidade_e_cobertura(self):
        def fluxo():
            with TemporaryDirectory() as d:
                a = c.Auditor(d, lean=False)
                p = a.preparar(c.exemplos()[10]["texto"])
                e = a.executar(p, confirmado=p["id"])
                z = a.exportar(e["id"])
                return z, c.recibo(c.reabrir(z))
        controle = fluxo()
        with c.perfilar() as perfil:
            self.assertEqual(fluxo(), controle)
        r = perfil.relatorio()
        self.assertEqual(sum(x["proprio_ns"] for x in r["etapas"].values()) + r["fora_ns"], r["total_ns"])
        self.assertTrue({"fontes.carregar", "motor.acoes", "referencia.acoes", "dados.projetar",
                         "arquivo.recibo", "arquivo.zip", "diario.gravar", "arquivo.reabrir"} <= r["etapas"].keys())
        self.assertNotIn("lean.livro", r["etapas"])
