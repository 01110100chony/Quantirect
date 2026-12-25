"""F4. Casos independentes de curva, liquidação, eventos, publicação e reabertura."""
from copy import deepcopy
from functools import lru_cache
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from crivoq import Auditor, contratos, estudo, fontes, memoria, reabrir
from crivoq.util import sha
from quantb3.lab import experiment
from quantb3.review import _benchmark


PILOTO = Path(os.environ.get("CRIVO_PILOTO", "real"))
TEM_PILOTO = (PILOTO / "COTAHIST_M052024.ZIP").is_file()
LEAN = os.environ.get("CRIVO_TESTAR_LEAN") == "1"
DIAS = ["2024-12-30", "2024-12-31", "2025-01-02", "2025-01-03", "2025-01-06", "2025-01-07"]


@lru_cache(None)
def caso(nome):
    if nome == "itr":
        base = fontes.documento()
        arq = fontes.DADOS / "documento.qb"
    elif nome == "momentum":
        base = fontes.padrao("acoes")
        arq = fontes.QB / "examples/momentum.qb"
    else:
        base = fontes.piloto(PILOTO / "COTAHIST_M052024.ZIP", PILOTO)
        arq = fontes.QB / "examples/piloto.qb"
    codigo = arq.read_text(encoding="utf-8")
    return base, experiment(codigo, base.dados)


def publicacao(b, r):
    from crivoq import equiponderada
    m = memoria.construir(b, r, r["source"], r["strategy"])
    s = estudo._resumo(m)
    z = equiponderada.conferir(b, r, m, s)
    assert equiponderada.checar(m, s, z)
    return m, s, z


def barra(i, papel, valor, **mudancas):
    b = dict(date=DIAS[i], symbol=papel, open_cents=valor, close_cents=valor,
             dividend_cents=0, split_num=1, split_den=1)
    b.update(mudancas)
    return b


def montar(barras, eventos=(), **ajustes):
    """Prepara o lado produtivo antes de isolar o conferidor."""
    s = dict(cash_cents=100_000, lot=100, fee_bps=0, slippage_bps=0,
             rebalance="daily", execution="next_open")
    s.update(ajustes)
    dados = SimpleNamespace(calendar=DIAS, bars=barras, actions=eventos)
    sessoes = {dia: {} for dia in DIAS}
    for b in barras:
        sessoes[b["date"]][b["symbol"]] = b
    nativo = _benchmark(s, barras, sessoes, eventos)
    revisao = dict(benchmark_ledger=nativo, benchmark_return=nativo["metrics"]["total_return"],
                   benchmark_equity=[x["equity_cents"] for x in nativo["equity"]])
    return dados, dict(strategy=s, review=revisao)


class APIReferencia(unittest.TestCase):
    def _executar(self, nome, lean):
        base, r = caso(nome)
        with TemporaryDirectory() as pasta:
            app = Auditor(pasta, lean=lean)
            p = app.preparar(r["source"], base=base)

            def executar():
                return app.executar(p, confirmado=p["id"], base=base)

            integro = executar()
            esperado = 9_589_561 if nome == "piloto" else 10_100_000
            self.assertEqual(integro["resumo"]["referencia_cent"], esperado)
            self.assertNotEqual(integro["conclusao"], "DIVERGENTE")
            self.assertEqual(integro["lean"]["estado"], "PASSOU" if lean else "NAO_EXECUTADO")
            self.assertEqual(reabrir(app.exportar(integro["id"]))["id"], integro["id"])
            aplicado = []

            def adulterar(*args, **kwargs):
                x = experiment(*args, **kwargs)
                v = x["review"]
                i = -1 if nome == "piloto" else 2
                self.assertEqual(v["benchmark_equity"][i], esperado)
                v["benchmark_equity"][i] = 10_000_000 if nome == "piloto" else esperado + 1
                if nome == "piloto":
                    v["benchmark_return"] = 0.0
                aplicado.append(i)
                return x

            with patch.object(estudo, "experiment", side_effect=adulterar):
                alterado = executar()
            self.assertTrue(aplicado)
            self.assertEqual(alterado["conclusao"], "DIVERGENTE")
            self.assertEqual(integro["controles"]["referencia"]["estado"], "PASSOU")
            controle = alterado["controles"]["referencia"]
            self.assertEqual(controle["estado"], "FALHOU")
            self.assertEqual(controle["primeira"]["dia"], "2024-05-31" if nome == "piloto" else "2025-08-06")
            self.assertEqual(controle["primeira"]["campo"], "benchmark_equity")
            self.assertEqual(alterado["estatistica"]["estado"], "INCONCLUSIVO")
            self.assertEqual(alterado["adversario"]["estado"], "FALHOU")
            self.assertEqual(alterado["resumo"]["final_cent"], integro["resumo"]["final_cent"])
            if nome == "piloto":
                self.assertEqual(alterado["resumo"]["final_cent"], 9_754_443)
                self.assertAlmostEqual(integro["resumo"]["excesso_pp"], 1.64882)
                self.assertAlmostEqual(alterado["resumo"]["excesso_pp"], -2.45557)
                self.assertAlmostEqual(controle["excesso_pp"], 1.64882)
            relido = reabrir(app.exportar(alterado["id"]))
            self.assertEqual(relido["controles"]["referencia"], controle)
            self.assertEqual(relido["conclusao"], "DIVERGENTE")
            if not lean:
                # A primeira falha não depende de esperar a reexecução limpa.
                limpo = app.reproduzir(relido, base=base, estrito=True)
                self.assertEqual(limpo["estado"], "RECUSADO")
                self.assertIn("ORIGINAL_REFERENCIA", limpo["motivos"])
                self.assertIn("MEMORIA", limpo["motivos"])
                self.assertEqual(limpo["referencia"], "PASSOU")
                with patch.object(estudo, "experiment", side_effect=adulterar):
                    repetido = app.reproduzir(relido, base=base, estrito=True)
                self.assertEqual(repetido["estado"], "RECUSADO")
                self.assertIn("REPETICAO_REFERENCIA", repetido["motivos"])
                self.assertTrue(repetido["mesmo_id"] and repetido["recibos_identicos"])
            with self.assertRaises(ValueError):
                app.aceitar_historico(alterado["id"], "outra pessoa", "Exercício de controle negativo")
            # Trocar só o laudo, inclusive recalculando o identificador do estudo.
            falso = deepcopy(alterado)
            falso["controles"]["referencia"] = integro["controles"]["referencia"]
            from crivoq import checar
            with self.assertRaises(ValueError):
                checar(contratos.selar(falso))

    def test_itr_sem_lean(self):
        self._executar("itr", False)

    @unittest.skipUnless(TEM_PILOTO, "Informe as três fontes em CRIVO_PILOTO")
    def test_piloto_sem_lean(self):
        self._executar("piloto", False)

    @unittest.skipUnless(LEAN, "Ative CRIVO_TESTAR_LEAN=1")
    def test_itr_com_lean(self):
        self._executar("itr", True)

    @unittest.skipUnless(LEAN and TEM_PILOTO, "Ative Lean e informe as três fontes do piloto")
    def test_piloto_com_lean(self):
        self._executar("piloto", True)


class Curva(unittest.TestCase):
    def test_itr_seis_dias_sem_dependencia_do_executor(self):
        b, r = caso("itr")
        with (patch("quantb3.lab.simulate", side_effect=AssertionError),
              patch("quantb3.engine.run", side_effect=AssertionError),
              patch("quantb3.review.run", side_effect=AssertionError),
              patch("quantb3.review._benchmark", side_effect=AssertionError)):
            m, s, z = publicacao(b, r)
        self.assertEqual(z["estado"], "PASSOU", z["detalhe"])
        self.assertEqual(z["fechamentos"], 6)
        self.assertEqual([x["referencia_cent"] for x in z["curva"]], [10_000_000]*2 + [10_100_000]*4)
        self.assertAlmostEqual(z["retorno_ref"], .01)
        self.assertEqual(z["excesso_pp"], -.5)
        self.assertEqual(z["negocios"], 1)
        self.assertEqual(z["pendentes"], 0)
        self.assertIsNone(z["primeira"])
        self.assertEqual(z["final_cent"], s["referencia_cent"])
        self.assertEqual(m["saldos"][3]["receber_cent"], 50_000)

    @unittest.skipUnless(TEM_PILOTO, "Informe as três fontes em CRIVO_PILOTO")
    def test_piloto_21_marcas_e_cinco_negocios_contra_oraculo_externo(self):
        m, s, z = publicacao(*caso("piloto"))
        self.assertEqual(z["estado"], "PASSOU", z["detalhe"])
        self.assertEqual((z["fechamentos"], z["negocios"], z["final_cent"]), (21, 5, 9_589_561))
        # Digest de dia e referencia_cent de oracle_b3.json da auditoria, leitura direta do COTAHIST.
        self.assertEqual(sha(z["curva"]), "a0d76c393ed6aabbe40c45e305e328ec8ca9e4fec7ec5c4ed57121b888533a12")
        self.assertEqual(s["final_cent"], 9_754_443)
        self.assertEqual(len(m["negocios"]), 26)
        self.assertAlmostEqual(z["excesso_pp"], 1.64882)

    def test_momentum_320_e_falhas_compensadas(self):
        b, r = caso("momentum")
        m, s, z = publicacao(b, r)
        self.assertEqual(z["estado"], "PASSOU", z["detalhe"])
        self.assertEqual((z["fechamentos"], z["final_cent"]), (320, 9_366_165))
        alterado = deepcopy(r)
        v = alterado["review"]["benchmark_equity"]
        v[8] += 1
        v[9] -= 1
        _, s2, erro = publicacao(b, alterado)
        self.assertEqual(s, s2)
        self.assertEqual(erro["estado"], "FALHOU")
        self.assertEqual(erro["primeira"]["dia"], m["saldos"][8]["dia"])
        self.assertEqual(erro["primeira"]["unidade"], "centavos")
        self.assertEqual(erro["primeira"]["recebido"] - erro["primeira"]["esperado"], 1)

    def test_curva_correta_mas_retorno_ou_excesso_mentem(self):
        from crivoq import equiponderada as eq
        b, r = caso("itr")
        m, s, original = publicacao(b, r)
        copia = deepcopy(r)
        copia["review"]["benchmark_return"] = 0.0
        _, _, falha = publicacao(b, copia)
        self.assertEqual(falha["estado"], "FALHOU")
        self.assertEqual(falha["primeira"]["campo"], "benchmark_return")
        self.assertEqual(falha["primeira"]["dia"], "2025-08-11")
        for k in ("referencia_cent", "retorno_ref", "excesso_pp"):
            with self.subTest(campo=k):
                errado = {**s, k: s[k] + 1}
                falha = eq.conferir(b, r, m, errado)
                self.assertEqual(falha["estado"], "FALHOU")
                self.assertEqual(falha["primeira"]["lado"], "resumo")
                self.assertEqual(falha["primeira"]["campo"], k)
                with self.assertRaisesRegex(ValueError, "referência|equiponderada"):
                    eq.checar(m, errado, original)

    def test_indicadores_pareados_nao_sao_aceitos_sem_confronto(self):
        from crivoq import contestacao, equiponderada as eq
        m, _, z = publicacao(*caso("momentum"))
        stats = contestacao.estatisticas(m["saldos"])
        self.assertTrue(eq.checar_estatisticas(z, stats))
        self.assertEqual(z["indicadores"]["n"], 319)
        for grupo, chave in (("aritmetica", "media_diaria_pb"), ("composta", "acumulado_relativo"),
                             ("composta", "relativo_anual")):
            with self.subTest(campo=chave):
                falso = deepcopy(stats)
                falso[grupo][chave] += 1e-5
                with self.assertRaisesRegex(ValueError, chave):
                    eq.checar_estatisticas(z, falso)

    def test_persistencia_de_retorno_adulterado_com_serie_intacta(self):
        b, r = caso("itr")
        with TemporaryDirectory() as pasta:
            app = Auditor(pasta, lean=False)
            p = app.preparar(r["source"], base=b)
            limpo = app.executar(p, confirmado=p["id"], base=b)
            falso = deepcopy(r)
            self.assertEqual(falso["review"]["benchmark_return"], 0.01)
            falso["review"]["benchmark_return"] = 0.0
            with patch.object(estudo, "experiment", return_value=falso) as injecao:
                erro = app.executar(p, confirmado=p["id"], base=b)
                injecao.assert_called_once()
            self.assertEqual(erro["resumo"], limpo["resumo"])
            self.assertEqual(erro["economia"], limpo["economia"])
            self.assertEqual(erro["conclusao"], "DIVERGENTE")
            controle = reabrir(app.exportar(erro["id"]))["controles"]["referencia"]
            self.assertEqual(controle["primeira"]["campo"], "benchmark_return")
            self.assertIn("2025-08-11", erro["apresentacao"]["detalhe"])
            repeticao = app.reproduzir(erro["id"], base=b, estrito=True)
            self.assertEqual(repeticao["estado"], "RECUSADO")
            self.assertIn("ORIGINAL_REFERENCIA", repeticao["motivos"])
            self.assertNotIn("MEMORIA", repeticao["motivos"])

    def test_erro_na_publicacao_e_adulteracao_do_laudo(self):
        from crivoq import equiponderada as eq
        b, r = caso("itr")
        m, s, z = publicacao(b, r)
        falso = deepcopy(m)
        falso["saldos"][2]["referencia_cent"] += 1
        falha = eq.conferir(b, r, falso, s)
        self.assertEqual(falha["estado"], "FALHOU")
        self.assertEqual(falha["primeira"]["lado"], "memoria")
        with self.assertRaises(ValueError):
            eq.checar(falso, s, z)
        for k, v in (("estado", "PASSOU"), ("primeira", None), ("final_cent", 0)):
            with self.assertRaises(ValueError):
                eq.checar(falso, s, {**falha, k: v})
        for k in ("curva", "fechamentos", "evidencia"):
            modificado = deepcopy(z)
            del modificado[k]
            with self.assertRaises(ValueError):
                eq.checar(m, s, modificado)

    def test_evento_antecipado_e_tarifa_mesmo_com_nav_correto(self):
        b, r = caso("itr")
        for camada, i, chave, valor, dia in (
            ("events", 1, "date", "2025-08-07", "2025-08-07"),
            ("trades", 0, "fee_cents", 1, "2025-08-05"),
            ("equity", 2, "receivables_cents", 0, "2025-08-06"),
            ("decisions", 0, "planned_qty", {"TEST3": 900}, "2025-08-04"),
        ):
            with self.subTest(campo=chave):
                alterado = deepcopy(r)
                linha = alterado["review"]["benchmark_ledger"][camada][i]
                self.assertNotEqual(linha[chave], valor)
                linha[chave] = valor
                _, _, z = publicacao(b, alterado)
                self.assertEqual(z["estado"], "FALHOU")
                self.assertEqual(z["primeira"]["campo"], camada + "." + chave)
                self.assertEqual(z["primeira"]["dia"], dia)

    def test_custo_errado_na_simulacao_da_cesta(self):
        b, r = caso("momentum")
        dados = b.dados
        sessoes = {x: {} for x in dados.calendar}
        for x in dados.bars:
            sessoes[x["date"]][x["symbol"]] = x
        outro = _benchmark({**r["strategy"], "fee_bps": 8}, dados.bars, sessoes, dados.actions)
        v = deepcopy(r)
        v["review"].update(benchmark_ledger=outro, benchmark_return=outro["metrics"]["total_return"],
                           benchmark_equity=[x["equity_cents"] for x in outro["equity"]])
        self.assertNotEqual(r["review"]["benchmark_equity"], v["review"]["benchmark_equity"])
        _, _, z = publicacao(b, v)
        self.assertEqual(z["estado"], "FALHOU")
        self.assertLessEqual(z["primeira"]["dia"], "2024-01-03")
        self.assertEqual(z["final_cent"], 9_366_165)

    def test_buraco_e_tipo_invalido_na_serie(self):
        from crivoq import equiponderada as eq
        b, r = caso("itr")
        for x in ([10_000_000], [], [10_000_000.0], [True], None):
            v = deepcopy(r)
            v["review"]["benchmark_equity"] = x
            z = eq.auditar(b.dados, v)
            self.assertEqual(z["estado"], "FALHOU")
            self.assertIn("benchmark_equity", z["detalhe"])
        v = deepcopy(r)
        del v["review"]["benchmark_ledger"]
        self.assertEqual(eq.auditar(b.dados, v)["estado"], "FALHOU")


class Liquidacao(unittest.TestCase):
    def test_venda_primeiro_parcial_renomeacao_sem_abertura_desdobramento_e_pendencia(self):
        from crivoq import equiponderada as eq
        barras = [
            barra(0, "ZZZ3", 100),
            barra(1, "ZZZ3", 100), barra(1, "AAA3", 100),
            barra(2, "ZZZ3", 50, split_num=2, dividend_ratio=[1, 2], pay_date=DIAS[5]),
            barra(2, "AAA3", 100, open_cents=120),
            barra(3, "AAA3", 100, ticker="BBB3"),
            barra(5, "AAA3", 80, ticker="BBB3"), barra(5, "CCC3", 100),
        ]
        eventos = [dict(date=DIAS[3], symbol="AAA3", ticker="AAA3", kind="RENAME", new_symbol="BBB3"),
                   dict(date=DIAS[4], symbol="ZZZ3", ticker="ZZZ3", kind="DELIST", delist_cents=55)]
        dados, r = montar(barras, eventos)
        z = eq.auditar(dados, r)
        self.assertEqual(z["estado"], "PASSOU", z["detalhe"])
        esperado = eq.recontar(dados, r["strategy"])
        dias = esperado["equity"]
        self.assertEqual(dias[2]["positions"], {"ZZZ3": 1000, "AAA3": 400})
        self.assertEqual(dias[2]["equity_cents"], 92_500)
        self.assertEqual(dias[3]["stale_symbols"], ["ZZZ3"])
        self.assertEqual(dias[4]["receivables_cents"], 500)
        self.assertEqual(dias[4]["cash_cents"], 57_000)
        self.assertEqual(dias[5]["cash_cents"], 57_500)
        self.assertEqual([o["status"] for o in esperado["orders"]][1:4],
                         ["FILLED", "PARTIAL_CASH", "REJECTED_NO_OPEN"])
        self.assertEqual([t["symbol"] for t in esperado["trades"]][1:], ["ZZZ3", "AAA3"])
        self.assertEqual(esperado["orders"][-1]["status"], "PENDING_END")
        for camada, indice, chave, valor in (("orders", -1, "status", "FILLED"),
                                              ("events", 0, "new_qty", 1000)):
            with self.subTest(campo=chave):
                v = deepcopy(r)
                linha = v["review"]["benchmark_ledger"][camada][indice]
                self.assertNotEqual(linha[chave], valor)
                linha[chave] = valor
                erro = eq.auditar(dados, v)
                self.assertEqual(erro["estado"], "FALHOU")
                self.assertEqual(erro["primeira"]["campo"], camada + "." + chave)

    def test_provento_fracionario_apos_venda_e_pendente_apos_fim(self):
        from crivoq import equiponderada as eq
        barras = [barra(0, "AAA3", 100)]
        for i in range(1, 6):
            extras = dict(dividend_ratio=[3, 2], pay_date=DIAS[4]) if i == 2 else {}
            barras += [barra(i, "AAA3", 100, **extras), barra(i, "BBB3", 10)]
        dados, r = montar(barras, lot=1, cash_cents=100)
        self.assertEqual(eq.auditar(dados, r)["estado"], "PASSOU")
        l = eq.recontar(dados, r["strategy"])
        self.assertEqual(l["equity"][2]["positions"], {"BBB3": 5})
        self.assertEqual(l["equity"][2]["receivables_cents"], 2)
        self.assertEqual(l["equity"][4]["cash_cents"], 52)
        self.assertEqual(l["events"][-1]["paid_cents"], 2)
        self.assertFalse(l["pending_payments"])
        barras[3]["pay_date"] = "2025-01-08"
        dados, r = montar(barras, lot=1, cash_cents=100)
        self.assertEqual(eq.auditar(dados, r)["estado"], "PASSOU")
        l = eq.recontar(dados, r["strategy"])
        self.assertEqual(l["pending_payments"][0]["amount_cents"], 2)

    def test_agendas_residuo_e_empate_na_precificacao_e_tarifa(self):
        from crivoq import equiponderada as eq
        barras = [barra(i, a, 1000) for i in range(6) for a in ("CCC3", "AAA3", "BBB3")]
        for agenda, indices in (("weekly", [0, 4]), ("monthly", [0, 2]), ("daily", range(6))):
            dados, r = montar(barras, rebalance=agenda, lot=1, fee_bps=0, slippage_bps=5)
            self.assertEqual(eq.auditar(dados, r)["estado"], "PASSOU")
            l = eq.recontar(dados, r["strategy"])
            self.assertEqual([d["date"] for d in l["decisions"]], [DIAS[i] for i in indices])
            self.assertEqual(sum(l["decisions"][0]["targets"].values()), 9999)
            self.assertEqual([t["symbol"] for t in l["trades"]][:3], ["AAA3", "BBB3", "CCC3"])
            self.assertEqual(l["trades"][0]["price_cents"], 1001)
        dados, r = montar(barras, cash_cents=3100, lot=1, fee_bps=5)
        self.assertEqual(eq.auditar(dados, r)["estado"], "PASSOU")
        self.assertEqual(eq.recontar(dados, r["strategy"])["trades"][0]["fee_cents"], 1)

    def test_lacuna_explicita(self):
        from crivoq import equiponderada as eq
        dados, r = montar([barra(i, "AAA3", 100) for i in range(6)])
        for evento in ("INO", "RENAME"):
            dados.actions = [dict(kind=evento, date=DIAS[3], ticker="AAA3", symbol="AAA3", new_symbol="BBB3")]
            z = eq.auditar(dados, r)
            self.assertEqual(z["estado"], "FALHOU")
            self.assertIn(DIAS[3], z["detalhe"])
            self.assertIn("cobertura", z["detalhe"].lower())


if __name__ == "__main__":
    unittest.main()
