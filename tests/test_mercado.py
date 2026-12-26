"""Casos de mercado com valores construídos neste teste, sem rede."""
from datetime import date, timedelta
from tempfile import TemporaryDirectory
from unittest import TestCase
from pathlib import Path
import json

from quantirect import Mercado, Auditor, reabrir
from crivoq.util import arquivo
from crivoq.contratos import dados


REGRA = """strategy RecorteBR {
 universe B3;
 rebalance daily;
 where liquidity(1) >= 0;
 rank momentum(2) desc;
 top 1;
 weight equal;
 cap 25%;
 execution next_open;
 fee 0 bps;
 slippage 0 bps;
 lot 1;
 cash 100000;
}"""


def gravar(pasta, nome, valor):
    (Path(pasta)/nome).write_text(json.dumps(valor), encoding="utf8")


def amostra(pasta, n=10):
    pasta = Path(pasta)
    dias = [(date(2024, 1, 1)+timedelta(days=i)).isoformat() for i in range(n)]
    linhas = ["date,symbol,open,close,volume_brl"]
    for i, d in enumerate(dias):
        linhas.append(f"{d},TEST3,{100+i},{100+i},{'4999999.99' if i == 3 else '6000000'}")
        if i != 2:
            linhas.append(f"{d},AUXI4,70,70,5000000")
    (pasta/"precos.csv").write_text("\n".join(linhas), encoding="utf8")
    (pasta/"calendario.csv").write_text("date\n"+"\n".join(dias), encoding="utf8")
    return dias


def evento(**kw):
    return dict(dict(id="D1", codigo="TEST3", versao=1, conhecido_em="2024-01-04T10:00:00-03:00",
                     tipo="DIVIDENDO", data="2024-01-06", valor="0.125", pagamento="2024-01-09"), **kw)


class MercadoLocal(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.d = amostra(self.p)

    def test_liquidez_e_corte(self):
        m = Mercado(self.p)
        r = m.consultar("TEST3", ate=self.d[5], janela=5)
        self.assertEqual(r["liquidez"]["minimo_cent"], 499999999)
        self.assertEqual(r["liquidez"]["abaixo"], [self.d[3]])
        self.assertFalse(r["liquidez"]["cumpre"])
        self.assertEqual(r["fechamento_cent"], 10500)
        self.assertEqual(m.consultar("AUXI4", janela=10)["faltas"], [self.d[2]])
        self.assertIsNone(m.consultar("AUXI4", janela=10)["liquidez"]["cumpre"])
        self.assertTrue(m.consultar("AUXI4", janela=5)["liquidez"]["cumpre"])
        self.assertIsNone(m.consultar("TEST3", janela=21)["variacao"])
        with self.assertRaises(ValueError):
            m.base(["TEST3"], janela=21)
        amostra(self.p, 320)
        with self.assertRaises(ValueError):
            m.base(["TEST3"], janela=5)
        self.assertEqual(Mercado(self.p).consultar("TEST3", janela=252)["sessoes"], 252)

    def test_correcoes(self):
        v2 = evento(versao=2, valor="0.15", conhecido_em="2024-01-05T23:00:00Z")
        gravar(self.p, "eventos.json", [v2, evento()])
        m = Mercado(self.p)
        self.assertEqual(m.consultar("TEST3", self.d[3])["eventos"][0]["valor"], "0.125")
        self.assertEqual(m.consultar("TEST3", self.d[4])["eventos"][0]["valor"], "0.15")
        self.assertEqual(m.base(["TEST3"]).dados.bars[5]["dividend_cents"], 15)
        v2["conhecido_em"] = "2024-01-06T08:00:00-03:00"
        gravar(self.p, "eventos.json", [v2, evento()])
        with self.assertRaisesRegex(ValueError, "posterior"):
            Mercado(self.p).base(["TEST3"])
        gravar(self.p, "eventos.json", [evento(), evento()])
        with self.assertRaises(ValueError):
            Mercado(self.p).consultar("TEST3")

    def test_referencia(self):
        arq = self.p/"referencia.csv"
        linhas = ["data,nivel,conhecido_em,versao"]+[f"{d},{i+100},{d}T19:00:00-03:00,1" for i,d in enumerate(self.d)]
        linhas.append(f"{self.d[0]},150,2024-01-10T20:00:01-03:00,2")
        arq.write_text("\n".join(linhas), encoding="utf8")
        with self.assertRaises(ValueError):
            Mercado(self.p).consultar("TEST3")
        gravar(self.p, "licenca.json", dict(nome="Teste", provedor="Simulação", autorizacao="Caso interno",
                     sha256=arquivo(arq), uso="consulta_local"))
        ref = Mercado(self.p).consultar("TEST3")["referencia"]
        self.assertEqual(ref["variacao"], .09)
        self.assertFalse(ref["homologada"])
        arq.write_text("\n".join(linhas[0:-2]), encoding="utf8")
        with self.assertRaises(ValueError):
            Mercado(self.p).consultar("TEST3")

    def test_estudo_e_reproducao(self):
        gravar(self.p, "eventos.json", [evento()])
        base = Mercado(self.p).base(["TEST3"])
        self.assertEqual(dados(base)["origem"]["classe"], "LOCAL_DESCONHECIDO")
        self.assertEqual(base.dados.bars[5]["dividend_ratio"], [25, 2])
        app = Auditor(self.p/"diario", lean=False)
        plano = app.preparar(REGRA, base=base)
        with self.assertRaises(ValueError):
            app.executar(plano, confirmado="0"*64, base=base)
        e = app.executar(plano, confirmado=plano["id"], base=base)
        self.assertTrue(e["memoria"]["negocios"])
        self.assertNotEqual(e["conclusao"], "DIVERGENTE")
        self.assertEqual(e, reabrir(app.exportar(e["id"])))
        copia = Auditor(self.p/"copia", lean=False)
        r = copia.reproduzir(app.exportar(e["id"]), base=Mercado(self.p).base(["TEST3"]), lean=False)
        self.assertTrue(r["mesmo_id"] and r["recibos_identicos"] and not r["aceite_herdado"])

    def test_deslistagem_troca_e_desdobramento(self):
        tabela = self.p / "precos.csv"
        linhas = tabela.read_text().splitlines()
        saida = dict(id="S", codigo="TEST3", tipo="SAIDA", versao=1, valor="102.34",
                     conhecido_em="2024-01-04T12:00:00-03:00", data=self.d[7])
        gravar(self.p, "eventos.json", [saida])
        with self.assertRaises(ValueError):
            Mercado(self.p).base(["TEST3"])
        tabela.write_text("\n".join(r for r in linhas if ",TEST3," not in r or r[:10] < self.d[7]))
        m = Mercado(self.p).base(["TEST3", "AUXI4"])
        self.assertEqual(m.dados.actions[0]["delist_cents"], 10234)
        self.assertIn("TEST3",dados(m)["universo"])
        troca = dict(saida, tipo="TROCA", destino="NOVO3")
        del troca["valor"]
        tabela.write_text("\n".join(r.replace("TEST3","NOVO3") if r[:10] >= self.d[7] else r for r in linhas))
        split = dict(id="A", codigo="TEST3", tipo="DESDOBRAMENTO", versao=1, num=2, den=1,
                     conhecido_em=saida["conhecido_em"], data=self.d[5])
        gravar(self.p, "eventos.json", [troca,split])
        m = Mercado(self.p).base(["TEST3", "NOVO3"])
        self.assertEqual(m.dados.actions[0]["kind"],"RENAME")
        self.assertEqual(m.dados.bars[-1]["ticker"],"NOVO3")
        self.assertEqual(m.dados.bars[5]["split_num"],2)
        self.assertEqual(dados(m)["universo"],["TEST3"])

    def test_fca_e_anuncio_no_corte(self):
        from crivoq.mercado.cvm import cadastro
        vinculo = dict(codigo="TEST3", inicio=self.d[0], fim=None)
        doc = dict(cvm="001234", cnpj="00.000.000/0001-00", emissor="Teste", documento="1",
                   disponivel=self.d[1], referencia=self.d[0], versao=1, vinculos=[vinculo])
        docs = [doc, dict(doc, documento="2", disponivel=self.d[4],versao=2,vinculos=[]),
                dict(doc, documento="3", disponivel=self.d[7], versao=3,vinculos=[dict(vinculo,fim=self.d[6])])]
        avisos = [dict(cvm=doc["cvm"], cnpj=doc["cnpj"], disponivel=self.d[4],versao=1)]
        for i,estado in [(0,"SEM_VINCULO"), (3,"VIGENTE"), (4,"SEM_DETALHE"), (7,"ENCERRADO")]:
            c = cadastro(docs,avisos,"TEST3", self.d[i])
            self.assertEqual(c["estado"],estado)
            self.assertEqual(bool(c["avisos"]),i>=4)
            self.assertTrue(all(x["disponivel"]<=self.d[i] for x in c["historico"]))

    def test_caderno_recorte_e_isolamento(self):
        from crivoq.inteligencia.sessao import Assistencia
        s = Assistencia(Auditor(self.p/"app",lean=False),mercado=Mercado(self.p)).abrir()
        d = s.recortar(dict(codigos=["TEST3"], ate=self.d[-1], janela=5))
        pedido = dict(texto=REGRA,piloto=d["id"])
        with self.assertRaises(ValueError):
            s.iniciar(pedido)
        a = s.local(pedido)
        self.assertEqual(a["plano"]["dados"], d)
        with self.assertRaises(ValueError):
            s.local(dict(texto=REGRA,contexto=a["proposta"]["id"]))
        bloqueio = s.local(dict(texto="Teste 5 ações contra o Ibovespa com teto de 25%.",piloto=d["id"]))
        self.assertIsNone(bloqueio["plano"])
        self.assertEqual(bloqueio["proposta"]["indisponivel"],["Ibovespa"])
        with self.assertRaises(ValueError):
            s.consumir(a["plano"]["id"])


class Series(TestCase):
    def setUp(self):
        from crivoq.inteligencia.sessao import Assistencia
        if __package__:
            from .simulador import Simulador
        else:
            from simulador import Simulador
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Auditor(tmp.name, lean=False)
        self.s = Assistencia(self.app,Simulador()).abrir()

    def test_ferramenta_de_leitura_e_dois_consentimentos(self):
        from unittest.mock import patch
        from crivoq.mercado import publico
        with patch.object(publico,"buscar",return_value=dict(sha256="a"*64,pontos=[])) as rede:
            a = self.s.iniciar(dict(texto="Me mostre o gráfico de PETR4"))
            self.assertEqual(a["previa"]["ferramentas"],["get_public_series"])
            with self.assertRaises(ValueError):
                self.s.consultar_serie(a["consentimento"])
            b = self.s.autorizar(a["consentimento"])
            self.assertEqual(b["previa"]["serie"]["codigo"],"PETR4")
            rede.assert_not_called()
            with self.assertRaises(ValueError):
                self.s.autorizar(b["consentimento"])
            q = self.s.consultar_serie(b["consentimento"])
            self.assertEqual(q["recibo"]["chamadas"],1)
            self.assertEqual(q["recibo"]["ferramentas"][0]["alvo"],"PETR4")
            self.assertNotIn("plano",q)
            with self.assertRaises(ValueError):
                self.s.consultar_serie(b["consentimento"])
            rede.assert_called_once()
            a = self.s.local(dict(texto="Gráfico da Selic"))
            self.s.cancelar()
            with self.assertRaises(ValueError):
                self.s.consultar_serie(a["consentimento"])
            self.assertFalse(self.app.diario.eventos())

    def test_alvo_invalido_e_ambiguidade(self):
        from crivoq.mercado import publico
        for texto in ("Teste PETR4", "Mostre PETR4 e VALE3","Pesquise IPCA de 2019", "Mostre meu saldo"):
            self.assertIsNone(publico.pedido(dict(texto=texto)))
        with self.assertRaises(ValueError):
            self.s.previa_serie("https://outro.invalid")
        self.assertIsNone(publico.pedido(dict(texto="Pesquise PETR4",piloto="1"*64)))
        self.assertIsNone(publico.pedido(dict(texto="Pesquise PETR4",id="1"*64)))

    def test_dados_publicos_inconsistentes(self):
        from crivoq.mercado import publico
        from unittest.mock import patch
        ficha=publico.previa("PETR4")
        item=dict(date=1715904000, close=12.50, adjustedClose=27)
        registro=dict(symbol="PETR4", currency="BRL", historicalDataPrice=[item])
        self.assertEqual(publico._pontos(ficha,dict(results=[registro]))[0]["valor"],12.50)
        for troca in [dict(currency="USD"),dict(symbol="VALE3"),dict(historicalDataPrice=[item,item]),
                      dict(historicalDataPrice=[dict(item,close=None)])]:
            with self.assertRaises(ValueError):
                publico._pontos(ficha,dict(results=[dict(registro,**troca)]))
        with patch.object(publico,"HTTPSConnection") as conn:
            with self.assertRaises(ValueError):
                publico.buscar(dict(ficha,host="exemplo.invalid"))
            conn.assert_not_called()
            conn.return_value.getresponse.return_value.__enter__.return_value.status=302
            with self.assertRaises(ValueError):
                publico.buscar(ficha)
            conn.return_value.request.assert_called_once()

