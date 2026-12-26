"""Radar e pares. Referência independente e nenhuma chamada externa."""
from decimal import Decimal
from pathlib import Path
import statistics
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from quantirect import Mercado, Auditor, radar, comparar_ativos
from crivoq.inteligencia.sessao import Assistencia
from crivoq.mercado.analise import pares
from crivoq.mercado import publico
if __package__:
    from .test_mercado import amostra
    from .simulador import Simulador
else:
    from test_mercado import amostra
    from simulador import Simulador


def serie(p, *, simulado):
    assert simulado
    valores = [100,110,99,108.90,108.90] if p["codigo"]=="PETR4" else [80,72,79.20,71.28,71.28]
    return dict(**p,pontos=[dict(dia=f"2024-01-0{i}",valor=x) for i,x in enumerate(valores,1)],
                sha256="a"*64,obtido_em="2024-01-06T14:00:00Z")


class Radar(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.d = amostra(tmp.name)
        self.m = Mercado(self.p)

    def test_consistencia_e_ausencias(self):
        for janela in (0,5,21):
            for piso in (499999999,500000000):
                r = radar(self.m,janela=janela,minimo_cent=piso)
                for linha in r["linhas"]:
                    info = self.m.consultar(linha["codigo"],janela=janela,minimo_cent=piso)
                    for campo in ("barras","variacao","fechamento_cent"):
                        self.assertEqual(info[campo],linha[campo])
                    self.assertEqual(info["liquidez"]["cumpre"],linha["cumpre"])
                    self.assertEqual(info["liquidez"]["minimo_cent"],linha["minimo_cent"])
        aux,test = radar(self.m)["linhas"]
        self.assertIsNone(aux["cumpre"])
        self.assertFalse(test["cumpre"])
        self.assertTrue(all(x["cumpre"] for x in radar(self.m,janela=5)["linhas"]))

    def test_corte_e_fechamento_ausente(self):
        with (self.p/"precos.csv").open("a") as f:
            f.write("\n"+self.d[-1]+",DEPO3,40,40,400")
        r = radar(self.m,ate=self.d[2])
        self.assertNotIn("DEPO3",[v["codigo"] for v in r["linhas"]])
        self.assertIsNone(r["linhas"][0]["fechamento_cent"])
        self.assertEqual(r["linhas"][1]["fechamento_cent"],10200)

    def test_pares_locais_e_identidade(self):
        p = comparar_ativos(self.m,["TEST3","AUXI4"],janela=5)
        self.assertEqual(p["pontos"][0]["indices"],[100,100])
        self.assertEqual(p["pontos"][-1]["fechos"],[109,70])
        self.assertEqual(p["ativos"][0]["queda"],0)
        self.assertAlmostEqual(p["diferenca_pp"],-4/105*100)
        self.assertIsNone(p["correlacao"])
        self.assertEqual(p["covariancia"],0)
        self.assertEqual(p["sha256"],comparar_ativos(self.m,["TEST3","AUXI4"],janela=5)["sha256"])
        with (self.p/"precos.csv").open("a") as f:
            f.write("\n")
        with self.assertRaisesRegex(ValueError,"mudaram"):
            comparar_ativos(self.m,["TEST3","AUXI4"],janela=5)

    def test_recusa_janela_distinta_e_faltas(self):
        for par,n in [(["TEST3","TEST3"],5),(["TEST3","AUXI4"],0),(["TEST3","AUXI4"],21),
                      (["TEST3","AUXI4"],1),(["TEST3","XXXX3"],5)]:
            with self.assertRaises(ValueError):
                comparar_ativos(self.m,par,janela=n)
        with self.assertRaises(ValueError):
            radar(self.m,minimo_cent=-1)


class Pares(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app=Auditor(tmp.name,lean=False)
        self.s=Assistencia(self.app,Simulador()).abrir()

    def test_referencia_independente(self):
        alvo=pares.previa("PETR4+VALE3")
        with patch.object(publico,"buscar",side_effect=serie):
            p=pares.buscar(alvo,True,lambda:None)
        a,b=[.1,-.1,.1,0],[-.1,.1,-.1,0]
        self.assertAlmostEqual(p["correlacao"],statistics.correlation(a,b))
        self.assertAlmostEqual(p["covariancia"],statistics.covariance(a,b))
        self.assertAlmostEqual(p["ativos"][0]["volatilidade"],statistics.stdev(a))
        self.assertAlmostEqual(p["ativos"][0]["queda"],-.1)
        self.assertEqual(p["ativos"][0]["pico"],"2024-01-02")
        self.assertEqual(p["ativos"][0]["fundo"],"2024-01-03")
        self.assertEqual(p["pontos"][0]["retornos"],[None,None])
        self.assertEqual(p["pontos"][-1]["indices"],[108.9,89.1])
        self.assertAlmostEqual(p["diferenca_pp"],-19.8)

    def test_cobertura_e_amostra_curta(self):
        x=list(map(Decimal,[1,2,6]))
        with self.assertRaisesRegex(ValueError,"Datas diferentes"):
            pares._comparar(["A","B"],[[1,2,3],[1,3,4]],[x,x])
        for n in (2,3):
            p=pares._comparar(["A","B"],[list(range(n))]*2,[x[:n]]*2)
            self.assertIsNone(p["correlacao"])
            if n==2:
                self.assertIsNone(p["covariancia"])
                self.assertIsNone(p["ativos"][0]["volatilidade"])

    def test_consentimento_e_isolamento(self):
        for t in ("Compare PETR4 e VALE3","Qual a correlação entre PETR4 e VALE3?",
                  "Covariância dos retornos de PETR4 com VALE3"):
            self.assertEqual(pares.pedido(dict(texto=t)),"PETR4+VALE3")
        for t in ("Compare PETR4 e VALE3 e ITUB4","Compare PETR4 e VALE3 em 2019",
                  "Teste PETR4 e VALE3","Compare IPCA e PETR4","Mostre PETR4 e VALE3"):
            self.assertIsNone(pares.pedido(dict(texto=t)))
        for k in ("piloto","contexto","id"):
            self.assertIsNone(pares.pedido(dict(texto="Compare PETR4 e VALE3",**{k:"1"*64})))
        for codigo in ("PETR4+IPCA","MGLU3+MGLU3","ABEV3+PETR4","VALE3+ITUB4+PETR4"):
            with self.assertRaises(ValueError):
                self.s.previa_serie(codigo)
        with patch.object(publico,"buscar",side_effect=serie) as rede:
            a=self.s.iniciar(dict(texto="Compare PETR4 e VALE3"))
            b=self.s.autorizar(a["consentimento"])
            self.assertEqual(len(b["previa"]["serie"]["consultas"]),2)
            rede.assert_not_called()
            r=self.s.consultar_serie(b["consentimento"])
            self.assertNotIn("plano",r)
            self.assertEqual(r["recibo"]["chamadas"],1)
            self.assertEqual(r["serie"]["sha256"],r["recibo"]["ferramentas"][-1]["sha256"])
            self.assertEqual([c.args[0]["codigo"] for c in rede.call_args_list],["PETR4","VALE3"])
            with self.assertRaises(ValueError):
                self.s.consultar_serie(b["consentimento"])
        self.assertFalse(self.app.diario.eventos())

    def test_cancelar_entre_as_leituras(self):
        def interromper(p,*,simulado):
            self.s.cancelar()
            return serie(p,simulado=simulado)
        with patch.object(publico,"buscar",side_effect=interromper) as rede:
            q=self.s.local(dict(texto="Compare VALE3 e ITUB4"))
            with self.assertRaises(ValueError):
                self.s.consultar_serie(q["consentimento"])
            rede.assert_called_once()
