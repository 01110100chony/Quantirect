from copy import deepcopy
from datetime import datetime, timedelta, timezone
import os
from unittest import TestCase, skipUnless
from unittest.mock import patch
from crivoq import ciclo_ordens as co


def exemplo():
    t = datetime(2025, 8, 5, 18, tzinfo=timezone(timedelta(hours=-3)))
    def hora(n):
        return (t + timedelta(minutes=n)).isoformat()
    def papel(nome, emissor, q, pu):
        v = dict(instrumento=nome, metrica="PU", observado_em=hora(-2), conhecido_em=hora(-1),
                 versao=1, pu_cent=pu)
        return dict(instrumento=nome, emissor=emissor, lote=10, q=q,
                    versoes=[v, dict(v, conhecido_em=hora(1), versao=2, pu_cent=pu+101)])
    plano = dict(corte_em=hora(0), caixa_cent=100000, teto_pb=6000, tarifa_pb=10,
                 pedidos=[papel("ALFA3","A",40,1000), papel("BETA3","B",80,1000)])
    eventos = [
        dict(tipo="NEGOCIO", instrumento="ALFA3", tentativa=1, negocio=101, q=10, pu_cent=990),
        dict(tipo="CANCELAR", instrumento="ALFA3", tentativa=1),
        dict(tipo="NEGOCIO", instrumento="BETA3", tentativa=1, negocio=102, q=20, pu_cent=1000),
        dict(tipo="REENVIAR", instrumento="ALFA3", tentativa=2),
        dict(tipo="MARCA", instrumento="ALFA3", pu_cent=1100),
        dict(tipo="NEGOCIO", instrumento="ALFA3", tentativa=2, negocio=103, q=30, pu_cent=1000),
        dict(tipo="MARCA", instrumento="BETA3", pu_cent=700),
    ]
    for i, e in enumerate(eventos, 1):
        e.update(seq=i, ocorrido_em=hora(i+1))
    return plano, eventos


class Ciclo(TestCase):
    def setUp(self):
        self.p, self.es = exemplo()

    def test_caixa_taxas_marca_e_reenvio(self):
        r = co.simular(self.p, self.es)
        self.assertEqual([v["q"] for v in r["reserva"]["reservas"]], [40, 50])
        self.assertEqual(r["inicial"]["reservado_cent"], 90090)
        self.assertEqual(r["prefixos"][1]["reservado_cent"], 50050)
        # Reenvio de ALFA sem repor o dinheiro já gasto nos dois negócios.
        self.assertEqual(r["prefixos"][3]["reservado_cent"], (40040-9910) + (50050-20020))
        self.assertEqual(r["prefixos"][3]["livre_cent"], 9910)
        self.assertEqual(r["prefixos"][-1]["reservado_cent"], 30030)
        for x in r["prefixos"]:
            self.assertEqual(x["caixa_cent"] + x["gasto_cent"], 100000)
            self.assertEqual(x["nav_cent"] + x["tarifas_cent"] + x["perdas_cent"], 100000+x["ganhos_cent"])
            self.assertGreaterEqual(x["livre_cent"], 0)
        fim = r["prefixos"][-1]
        self.assertEqual((fim["caixa_cent"],fim["nav_cent"],fim["tarifas_cent"]), (40040,98040,60))
        self.assertEqual((fim["ganhos_cent"],fim["perdas_cent"]), (4100,6000))
        self.assertFalse(r["envio_ordens"])

    def test_revisao_e_vinculo_com_tentativa(self):
        inicial = co.simular(self.p,self.es)
        versao = self.p["pedidos"][0]["versoes"][1]
        versao["pu_cent"] += 1
        self.assertEqual(inicial, co.simular(self.p,self.es))
        versao["conhecido_em"] = self.p["corte_em"]
        self.assertNotEqual(inicial["id"], co.simular(self.p,self.es)["id"])

    def test_erros_localizados(self):
        for i, kw, msg in [(0,dict(q=11),"lote"), (0,dict(q=50),"quantidade"), (0,dict(pu_cent=5000),"orçamento"),
                           (2,dict(negocio=101),"duplicado"), (2,dict(seq=4),"sequência"),
                           (3,dict(tentativa=1),"reenvio"), (5,dict(tentativa=1),"tentativa"),
                           (6,dict(ocorrido_em=self.p["corte_em"]),"cronologia")]:
            es=deepcopy(self.es)
            es[i].update(kw)
            with self.subTest(i=i,kw=kw), self.assertRaisesRegex(ValueError,f"Evento {i+1}.*{msg}"):
                co.simular(self.p,es)

    def test_teto_na_marcacao_e_nova_compra(self):
        self.es[4]["pu_cent"]=20000
        marca=co.simular(self.p,self.es[:5])["prefixos"][-1]
        self.assertEqual(marca["acima_do_teto"],["A"])
        with self.assertRaisesRegex(ValueError,"Evento 6.*teto"):
            co.simular(self.p,self.es)

    def test_papeis_do_mesmo_emissor(self):
        self.p["pedidos"][1]["emissor"]="A"
        r=co.simular(self.p,self.es[:2])
        self.assertEqual([v["q"] for v in r["reserva"]["reservas"]],[40,10])

    def test_limites_e_rejeicoes(self):
        for erro in [dict(q=True), dict(negocio=0), dict(pu_cent=0), dict(extra=""),
                     dict(instrumento="GAMA3"), dict(ocorrido_em="2025-08-05T21:01:00")]:
            with self.subTest(erro=erro), self.assertRaisesRegex(ValueError, "Evento 1"):
                co.simular(self.p, [dict(self.es[0], **erro)])
        for es in ([], self.es * 5):
            with self.assertRaises(ValueError):
                co.simular(self.p, es)
        eventos = [dict(self.es[4], seq=i+1) for i in range(32)]
        self.assertEqual(len(co.simular(self.p, eventos)["prefixos"]), 32)
        for erro in [dict(instrumento="ALFA3"), dict(lote=0), dict(q=0), dict(emissor="")]:
            p = deepcopy(self.p)
            p["pedidos"][1].update(erro)
            with self.subTest(erro=erro), self.assertRaises(ValueError):
                co.simular(p, self.es)

    def test_taxa_por_negocio_e_saldo_encerrado(self):
        # 0,5 centavo arredonda para cima em cada parcial. A segunda não cabe.
        self.p["pedidos"] = [self.p["pedidos"][0]]
        x = self.p["pedidos"][0]
        x.update(q=20)
        x["versoes"][0]["pu_cent"] = 50
        e = dict(self.es[0], pu_cent=50)
        r = co.simular(self.p, [e])
        self.assertEqual(r["prefixos"][0]["tarifas_cent"], 1)
        with self.assertRaisesRegex(ValueError, "Evento 2.*orçamento"):
            co.simular(self.p, [e, dict(e, seq=2, negocio=102)])
        with self.assertRaisesRegex(ValueError, "Evento 2.*reenvio"):
            co.simular(self.p, [dict(e, q=20), dict(self.es[3], seq=2)])
        with self.assertRaisesRegex(ValueError, "Evento 3.*tentativa"):
            co.simular(self.p, [e, self.es[1], dict(e, seq=3, negocio=102, ocorrido_em=self.es[2]["ocorrido_em"])])

    def test_contrato_imutavel_e_identidade(self):
        p, es = deepcopy(self.p), deepcopy(self.es)
        r = co.simular(self.p, self.es)
        self.assertEqual((p, es), (self.p, self.es))
        r["eventos"][0]["q"] = 100
        self.assertEqual(es, self.es)
        with self.assertRaisesRegex(ValueError, "Ciclo"):
            co.verificar(self.p, self.es, r)
        r = co.simular(self.p, self.es)
        r["prefixos"][0]["papeis"][1]["ativa"] = 1
        with self.assertRaisesRegex(ValueError, "prefixo 1"):
            co.verificar(self.p, self.es, r)

    def test_sem_lean_e_mutacao_compensada(self):
        r=co.simular(self.p,self.es)
        with patch("shutil.which", return_value=None):
            self.assertEqual(co.verificar(self.p,self.es,r)["estado"],"NAO_EXECUTADO")
        r["prefixos"][1]["livre_cent"]+=1
        with self.assertRaisesRegex(ValueError,"prefixo 2"):
            co.verificar(self.p,self.es,r)

    @skipUnless(os.getenv("CRIVO_TESTAR_LEAN")=="1","Lean 4.19.0")
    def test_lean_todos_os_prefixos(self):
        r=co.simular(self.p,self.es)
        v=co.verificar(self.p,self.es,r)
        self.assertEqual(v["estado"],"PASSOU",v)
        self.assertIn("conservacao_prefixo",v["axiomas"])
        self.assertEqual(v["prefixos"],7)
        falso=deepcopy(r)
        falso["prefixos"][2]["caixa_cent"]+=1
        # Mesmo se o produtor Python repetir o erro em um saldo intermediário,
        # o cálculo independente em Lean deve recusá-lo.
        with patch.object(co,"simular",return_value=falso):
            self.assertEqual(co.verificar(self.p,self.es,falso)["estado"],"FALHOU")
