"""M2, M3 e F6. Casos congelados no limite de publicação e no diário."""
from copy import deepcopy
from datetime import datetime
from fractions import Fraction
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import crivoq as c
from crivoq import contratos, fontes, sdk


def texto(i):
    return c.exemplos()[i]["texto"]


class Fita(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.a = c.Auditor(cls.tmp.name, lean=False)
        cls.p = cls.a.preparar(texto(4))
        cls.e = cls.a.executar(cls.p, confirmado=cls.p["id"])
        cls.tabela = c.sinais(cls.e)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def executar(self, funcao):
        return self.a.executar(self.p, confirmado=self.p["id"], comparar_python=funcao)

    def test_M2_nota_declarada_repeticao_sem_funcao(self):
        notas = deepcopy(self.tabela)
        datas = []

        def regra(j):
            dia = j.corte[:10]
            datas.append(dia)
            self.assertTrue(all(x["date"] <= dia for x in j.barras))
            self.assertTrue(all(x["ts"] <= datetime.fromisoformat(j.corte) for x in j.documentos))
            x = notas[dia]
            return c.Selecao(x["pesos_pb"], x["notas"])

        z = self.executar(regra)
        self.assertEqual(z["economia"], self.e["economia"])
        self.assertEqual(z["comparacao_python"]["estado"], "COINCIDE")
        self.assertEqual(len(datas), 30)
        with patch.object(sdk, "conferir_python", side_effect=AssertionError("callback reinjetado")):
            replay = self.a.reproduzir(c.exportar(z))
        self.assertTrue(replay["mesmo_id"] and replay["recibos_identicos"])
        self.assertEqual(len(datas), 30)
        notas["2024-02-01"]["notas"]["SIMA3"] = "999"
        ruim = self.executar(regra)
        self.assertEqual(ruim["conclusao"], "DIVERGENTE")
        self.assertEqual(ruim["economia"], self.e["economia"])
        primeira = ruim["comparacao_python"]["primeira"]
        self.assertEqual((primeira["dia"], primeira["campo"], primeira["modelo"]),
                         ("2024-02-01", "notas.SIMA3", "19/447"))
        self.assertTrue(self.a.reproduzir(ruim)["mesmo_id"])

    def test_M2_fita_completa_caixa_nota_peso_venda_e_corte(self):
        fevereiro = "2024-02-01"
        marco = "2024-03-01"
        self.assertEqual(self.tabela[marco]["planejado"]["SIMA3"], -2300)
        self.assertEqual(self.tabela[fevereiro]["pesos_pb"]["SIMA3"], 3333)
        t = deepcopy(self.tabela)
        t[fevereiro]["notas"]["SIMA3"] = Fraction(19, 447)
        z = self.executar(lambda j: c.Selecao(**t[j.corte[:10]]))
        v = z["comparacao_python"]
        self.assertEqual(v["estado"], "COINCIDE")
        self.assertEqual(v["modo"], "detalhado")
        self.assertEqual(v["fita"], self.tabela)
        self.assertEqual((v["cortes"], v["datas_caixa"]), (15, 3))
        for dia, campo, novo in [
            (fevereiro, "notas", "999"), (fevereiro, "pesos_pb", 3332),
            (marco, "planejado", 2300), (marco, "corte", "2024-03-01T19:00:00-03:00")
        ]:
            with self.subTest(campo=campo):
                f = deepcopy(self.tabela)
                if campo == "corte":
                    f[dia][campo] = novo
                else:
                    f[dia][campo]["SIMA3"] = novo
                r = self.executar(lambda j: c.Selecao(**f[j.corte[:10]]))
                self.assertEqual(r["conclusao"], "DIVERGENTE")
                a = r["comparacao_python"]["primeira"]
                self.assertEqual((a["dia"], a["campo"].split(".")[0]), (dia, campo))
                self.assertEqual(a["python"], novo)
                self.assertEqual(r["economia"], self.e["economia"])
        f = deepcopy(self.tabela)
        self.assertEqual(f.pop("2024-01-02")["pesos_pb"], {})
        with self.assertRaisesRegex(ValueError, "2024-01-02"):
            self.executar(f)
        p = self.executar(lambda j: self.tabela[j.corte[:10]]["pesos_pb"])
        self.assertEqual(p["comparacao_python"]["modo"], "pesos")
        self.assertIn("Nota", p["comparacao_python"]["escopo"])
        self.assertTrue(self.a.reproduzir(p)["recibos_identicos"])

    def test_M2_rejeita_instabilidade_e_fita_reidentificada(self):
        chamadas = []

        def instavel(j):
            x = deepcopy(self.tabela[j.corte[:10]])
            chamadas.append(j.corte)
            if j.corte.startswith("2024-02-01") and len(chamadas) % 2 == 0:
                x["notas"]["SIMA3"] = "999"
            return c.Selecao(x["pesos_pb"], x["notas"])

        with self.assertRaisesRegex(ValueError, "instável em 2024-02-01"):
            self.executar(instavel)
        z = self.executar(self.tabela)
        for campo in ("fita", "estado", "cortes"):
            alterado = deepcopy(z)
            v = alterado["comparacao_python"]
            if campo == "fita":
                v["fita"]["2024-02-01"]["notas"]["SIMA3"] = "999"
                v["fita_sha256"] = contratos.sha(v["fita"])
            else:
                v[campo] = "DIVERGENTE" if campo == "estado" else 14
            with self.subTest(campo=campo), self.assertRaisesRegex(ValueError, "fita|Fita|comparação"):
                c.checar(contratos.selar(alterado))

    def test_M2_juros_em_outra_pasta(self):
        p = self.a.preparar(texto(1))
        z = self.a.executar(p, confirmado=p["id"], comparar_python=lambda j: j.taxa_pb >= 1200)
        self.assertEqual(z["comparacao_python"]["estado"], "COINCIDE")
        with tempfile.TemporaryDirectory() as local, patch.object(sdk, "_entrada", side_effect=AssertionError):
            out = c.Auditor(local, lean=False).reproduzir(c.exportar(z))
        self.assertTrue(out["mesmo_id"] and out["recibos_identicos"])

    def test_M2_modo_explicito_e_reabertura_sem_codigo_em_novo_processo(self):
        from quantb3.lab import experiment
        base = fontes.padrao("acoes")
        r = experiment(self.p["proposta"]["codigo"], base.dados)
        falso = deepcopy(self.tabela)
        falso["2024-02-01"]["notas"]["SIMA3"] = "999"
        self.assertEqual(sdk.conferir_python(falso, base, r, modo="pesos")["estado"], "COINCIDE")
        self.assertEqual(sdk.conferir_python(falso, base, r, modo="detalhado")["estado"], "DIVERGENTE")
        with self.assertRaisesRegex(ValueError, "incompleta em 2024-01-02"):
            sdk.conferir_python(lambda j: {}, base, r, modo="detalhado")
        z = self.executar(lambda j: c.Selecao(**self.tabela[j.corte[:10]]))
        with tempfile.TemporaryDirectory() as dir_:
            zip_ = Path(dir_) / "comparacao.zip"
            c.exportar(z, zip_)
            programa = """
from pathlib import Path
import json, sys
sys.path.insert(0, sys.argv[1])
import crivoq as c
from crivoq import sdk
from unittest.mock import patch
with patch.object(sdk, "conferir_python", side_effect=AssertionError):
    a = c.Auditor(".", lean=False)
    e = c.reabrir(sys.argv[2])
    r = a.reproduzir(e)
    print(json.dumps(dict(arquivo=str(Path(c.__file__).resolve()), replay=r, recibo=c.recibo(e)["id"])))
"""
            modulo = Path(c.__file__).resolve()
            proc = subprocess.run([sys.executable, "-IBc", programa, str(modulo.parents[1]), zip_],
                                  cwd=dir_, check=True, stdout=subprocess.PIPE)
            visto = json.loads(proc.stdout)
            self.assertEqual(visto["arquivo"], str(modulo))
            self.assertEqual(visto["recibo"], c.recibo(z)["id"])
            self.assertEqual(visto["replay"]["id_novo"], z["id"])
            self.assertTrue(visto["replay"]["recibos_identicos"])


class Prefixo(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.dir = Path(pasta.name)
        self.a = c.Auditor(self.dir, lean=False)

    def test_M3_ITR_posicao_direito_pedido_e_futuro(self):
        p = self.a.preparar(texto(10))
        x = self.a.congelar("ITR", p, "2025-08-06")
        fixo = x["prefixo"]
        self.assertEqual(fixo["saldo_corte"]["posicoes"], {"TEST3": 500})
        self.assertEqual(fixo["saldo_corte"]["caixa_cent"], 5000000)
        self.assertEqual(fixo["direitos"][0]["dividend_cents"], 50000)
        self.assertEqual(fixo["compromissos"][0]["q"], -500)
        self.assertNotIn("status", fixo["compromissos"][0])
        r = self.a.avaliar(x, confirmado=p["id"])
        self.assertTrue(r["prefixo_conferido"])
        self.assertFalse(r["acesso_anterior"] or r["inedito_comprovado"])
        self.assertEqual(r["estado_inicial"], fixo["saldo_corte"])
        self.assertEqual(r["pares"], 3)
        from crivoq import prefixo
        e = self.a.obter(r["estudo"])
        # Trocar o resultado que a abertura futura trouxe não afeta o pedido já assinado.
        e["memoria"]["tentativas"][-1]["status"] = "REJECTED_CASH"
        e["memoria"]["saldos"][-1]["nav_cent"] += 1
        prefixo.conferir(fixo, e, x["corte"])
        for camada, campo in [("eventos", "dividend_cents"), ("saldos", "caixa_cent"),
                              ("tentativas", "planned_qty"), ("decisoes", "planejado")]:
            with self.subTest(camada=camada):
                alterado = deepcopy(e)
                row = alterado["memoria"][camada][-1 if camada == "tentativas" else 0]
                if campo == "planejado":
                    row[campo]["TEST3"] += 1
                else:
                    row[campo] += 1
                with self.assertRaisesRegex(ValueError, "prefixo"):
                    prefixo.conferir(fixo, alterado, x["corte"])

    def test_M3_juros_nao_liquida_prefixo_e_bloqueia_troca(self):
        p = self.a.preparar(texto(0))
        x = self.a.congelar("Ciclo", p, "2019-10-30")
        self.assertGreater(x["prefixo"]["saldo_corte"]["posicao_cent"], 0)
        alterado = deepcopy(x)
        alterado["prefixo"]["saldo_corte"]["caixa_cent"] += 1
        with self.assertRaisesRegex(ValueError, "alterad|divergente"):
            self.a.avaliar(alterado, confirmado=p["id"])
        r = self.a.avaliar(x, confirmado=p["id"])
        self.assertTrue(r["prefixo_conferido"])
        self.assertEqual(r["estado_inicial"], x["prefixo"]["saldo_corte"])
        self.assertFalse(r["acesso_anterior"])
        with self.assertRaisesRegex(ValueError, "já aberta"):
            self.a.avaliar(x, confirmado=p["id"])

    def test_M3_fita_externa_ja_gravada_e_apenas_registros_no_corte(self):
        p = self.a.preparar_externo(lambda j: j.taxa_pb >= 1200, c.Mandato())
        with patch.object(sdk, "_entrada", side_effect=AssertionError):
            x = self.a.congelar("Comparativa", p, "2024-10-24")
            r = self.a.avaliar(x["id"], confirmado=p["id"])
        self.assertTrue(r["prefixo_conferido"])
        self.assertTrue(r["acesso_anterior"])

    def test_M3_revisao_antes_no_e_apos_corte(self):
        orig = c.QB / "examples"
        path = self.dir / "notas.csv"
        anterior = self.a.propor(texto(11))
        proposta = self.a.propor("35% e saldo em caixa", anterior)
        hashes = {}
        for hora in [None, "19:59:59", "20:00:00", "20:00:00.000001", "20:00:01"]:
            csv = (orig / "fundamentals.csv").read_text(encoding="utf-8").rstrip()+"\n"
            if hora:
                csv += f"2024-03-01T{hora}-03:00,2023-12-31,SIMB3,-250000,0.12,Fictício SIMB3 v2\n"
            path.write_text(csv, encoding="utf-8")
            b = fontes.acoes(orig / "prices.csv", path, simbolos=["SIMA3", "SIMB3"])
            p = self.a.preparar(proposta, base=b)
            x = self.a.congelar("V", p, "2024-03-01", base=b)
            hashes[hora] = x["prefixo"]["sha256"]
            r = self.a.avaliar(x, confirmado=p["id"], base=b)
            self.assertTrue(r["prefixo_conferido"])
        self.assertEqual(hashes[None], hashes["20:00:00.000001"])
        self.assertEqual(hashes[None], hashes["20:00:01"])
        self.assertNotEqual(hashes[None], hashes["19:59:59"])
        self.assertNotEqual(hashes[None], hashes["20:00:00"])

    def test_F6_falha_callback_reproducao_e_sobreposicao(self):
        def quebrar(janela):
            self.assertEqual(self.a.diario.eventos()[0]["tipo"], "ACESSO")
            raise ValueError("interrompido pelo teste")

        with self.assertRaisesRegex(ValueError, "interrompido pelo teste"):
            self.a.preparar_externo(quebrar, c.Mandato())
        p = self.a.preparar(texto(0))
        x = self.a.congelar("Ciclo", p, "2024-10-24")
        r = self.a.avaliar(x, confirmado=p["id"])
        self.assertTrue(r["acesso_anterior"])
        self.assertEqual(r["pares"], 297)
        b = c.Auditor(self.dir / "repeticao", lean=False)
        with patch.object(b, "_executar", side_effect=ValueError("falha de execução")):
            with self.assertRaisesRegex(ValueError, "falha de execução"):
                b.reproduzir(self.a.exportar(r["estudo"]))
        self.assertIn("REPRODUCAO", [x.get("modo") for x in b.diario.eventos() if x["tipo"] == "ACESSO"])
        q = b.preparar(texto(0))
        self.assertTrue(b.avaliar(b.congelar("outra", q, "2024-10-24"), confirmado=q["id"])["acesso_anterior"])
        a = c.Auditor(self.dir / "sobrepostas", lean=False)
        p = a.preparar(texto(4))
        # Conhecer o prefixo longo expõe parte de uma reserva mais curta.
        a.congelar("até novembro", p, "2024-11-14")
        for familia in ("A", "B"):
            r = a.avaliar(a.congelar(familia, p, "2024-10-24"), confirmado=p["id"])
            self.assertEqual((r["uso"], r["pares"]), ("RETROSPECTIVO", 107))
            self.assertFalse(r["inedito_comprovado"])

