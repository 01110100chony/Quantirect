"""Testes de fronteira independentes. Os valores fixos vêm da matriz de aceite."""
from copy import deepcopy
from functools import lru_cache
import shutil
import unittest

from crivoq import fontes, conversa, memoria, garantias, adversario, livro
from crivoq import mandato, compromisso_lean, ordens, juros_lean, metricas_lean
from crivo import agentes, motor, estatistica
from quantb3.lab import experiment

lean = unittest.skipUnless(shutil.which("lean"), "Lean 4.19.0 ausente")


@lru_cache(None)
def simular(indice, filtrar=False):
    p = conversa.propor(conversa.exemplos()[indice]["texto"])
    b = fontes.documento() if indice==10 else fontes.padrao(p["mercado"],filtrar=filtrar)
    if b.mercado=="acoes":
        r = experiment(p["codigo"],b.dados)
        ir = r["strategy"]
    else:
        plano = agentes.preparar(p["codigo"],b.dados)
        r = motor.executar(plano,b.dados)
        r.update(programa=plano,resumo=estatistica.resumo(r))
        ir = plano.ir()
    mem = memoria.construir(b,r,p["codigo"],ir)
    return b,r,mem


class Financeiro(unittest.TestCase):
    def test_P0_07_publicacao_nativa_ponte_completa(self):
        for i,camada,campo,dia,novo in [
            (10,"entradas","documentos","2025-08-06","0"*64),
            (10,"decisoes","corte","2025-08-04","2025-08-04T19:00:00-03:00"),
            (10,"negocios","fluxo_cent","2025-08-05",1),
            (10,"negocios","deslizamento_cent","2025-08-05",1),
            (10,"saldos","defasados","2025-08-05",["TEST3"]),
            (10,"saldos","nav_cent","2025-08-05",1),
            (0,"entradas","taxa_pb","2018-12-28",1),
            (0,"negocios","spread_cent","2019-01-02",1),
            (0,"saldos","referencia_cent","2019-01-02",1),
        ]:
            with self.subTest(campo=campo):
                base,r,m = simular(i)
                garantias.confrontar(base,r,m)
                adulterada = deepcopy(m)
                x = next(v for v in adulterada[camada] if v["dia"]==dia)
                x[campo] = novo if type(novo) is not int else x[campo]+novo
                with self.assertRaisesRegex(ValueError, campo):
                    garantias.confrontar(base,r,adulterada)

    def test_P0_08_dois_calendarios(self):
        for filtrar,n,fim in [(False,1760,19172109),(True,1746,18097092)]:
            b,r,m = simular(0,filtrar)
            met = garantias.confrontar(b,r,m)
            self.assertEqual((len(r["dias"]),met["final_cent"],met["cdi_cent"]),(n,fim,18300081))
            self.assertEqual(ordens.auditar_juros(r,b.dados,r["programa"])["negocios"],53)

    def test_P0_10_rotacao_com_fechamento_preservado(self):
        b,r,_ = simular(0)
        dia = "2019-10-30"
        antes = [t for t in r["ordens"] if t["dia"]==dia]
        self.assertEqual(len(antes),2)
        original = mandato.caixa_rotacao(antes,4306656)
        alterada = mandato.caixa_rotacao(list(reversed(antes)),4306656)
        self.assertEqual(original["saldos_cent"],[4306656,10882997,4352399])
        self.assertEqual(alterada["saldos_cent"],[4306656,-2223942,4352399])
        self.assertEqual(alterada["primeira_falha"],1)
        reversa = deepcopy(r)
        i = reversa["ordens"].index(antes[0])
        reversa["ordens"][i:i+2] = list(reversed(antes))
        with self.assertRaisesRegex(ValueError,"2019-10-30.*caixa negativo -2223942"):
            ordens.auditar_juros(reversa,b.dados,r["programa"])

    def test_P0_10_ITR_recebivel_e_adversario(self):
        b,r,m = simular(10)
        dados = {s["dia"]:s for s in m["saldos"]}
        self.assertEqual(dados["2025-08-07"]["posicoes"],{})
        self.assertEqual(dados["2025-08-07"]["receber_cent"],50000)
        self.assertEqual(dados["2025-08-08"]["receber_cent"],0)
        self.assertEqual(dados["2025-08-08"]["caixa_cent"],10050000)
        a = adversario.auditar("acoes", b.dados,r)
        self.assertEqual(a["estado"],"PASSOU")
        self.assertEqual(a["causalidade"]["estado"],"PASSOU")
        self.assertGreater(a["causalidade"]["alterados"],0)
        casos = [e for e in a["mutacoes"] if e["controle"]=="DIREITO_A_RECEBER"]
        self.assertEqual([c["estado"] for c in casos],["DETECTADA"]*3)

    @lean
    def test_P0_10_Lean_pagamentos(self):
        b,r,_ = simular(10)
        prova = livro.verificar(b.dados,r)
        self.assertEqual(prova["estado"],"PASSOU",prova)
        self.assertIn("pago_sai_por_chave",prova["teoremas"])
        direito,pago = r["events"]
        for nome,ev in [
            ("repetir",[direito,pago,pago]),
            ("adiantar",[direito,{**pago,"date":"2025-08-07"}]),
            ("omitir",[direito]),
        ]:
            with self.subTest(nome=nome):
                erro = livro.verificar(b.dados,{**r,"events":ev})
                self.assertEqual(erro["estado"],"FALHOU",erro)
                self.assertRegex(erro["detalhe"], "2025-08-0[78]")

    @lean
    def test_P0_10_Lean_centavo_sem_negocio_e_metricas(self):
        b,r,_ = simular(4)
        original = livro.verificar(b.dados,r)
        self.assertEqual(original["estado"],"PASSOU",original)
        fake = deepcopy(r)
        self.assertEqual(fake["equity"][-1]["date"],"2025-03-24")
        self.assertFalse(any(e["date"]=="2025-03-24" for e in fake["trades"]))
        fake["equity"][-1]["equity_cents"] += 1
        erro = livro.verificar(b.dados,fake)
        self.assertEqual(erro["estado"],"FALHOU")
        self.assertIn("2025-03-24",erro["detalhe"])
        self.assertEqual(len(metricas_lean.verificar(r)["campos"]),15)
        fake = deepcopy(r)
        fake["metrics"]["volatility_annualized"] = 0.0
        with self.assertRaisesRegex(ValueError,"volatility_annualized"):
            metricas_lean.verificar(fake)

    @lean
    def test_P0_08_Lean_dois_calendarios_metricas(self):
        for filtro in (False,True):
            b,r,m = simular(0,filtro)
            met = garantias.confrontar(b,r,m)
            prova = juros_lean.verificar(b.dados,r["programa"],r,met)
            self.assertEqual(len(prova["campos"]),12)
            self.assertIn("cdi_cent",prova["campos"])
            with self.assertRaisesRegex(ValueError,"tarifa_cent"):
                juros_lean.verificar(b.dados,r["programa"],r,{**met,"tarifa_cent":met["tarifa_cent"]+1})

    def test_P0_13_sem_lean_ou_replay_recusado(self):
        b,r,m = simular(10)
        for estado in ["NAO_EXECUTADO","FALHOU"]:
            controle = garantias.verificar(b,r,m,{"estado":estado},True)
            self.assertEqual(controle["estado"],estado)
            self.assertEqual(controle["vinculo"]["estado"],"PASSOU")

    def test_P1_controle_temporal_injecao_futura(self):
        b,r,m = simular(10)
        alterada = deepcopy(m)
        perfil = deepcopy(r)
        hora = "2025-08-04T20:00:01-03:00"
        for a in (perfil["decisions"][0]["audit"],alterada["decisoes"][0]["leituras"]):
            a[0]["inputs"]["profit"]["available_at"] = hora
        with self.assertRaisesRegex(ValueError,"2025-08-04.*indisponível"):
            garantias.confrontar(b,perfil,alterada)

    def test_P1_sem_sessao_lag_e_observacao_ausente(self):
        b,r,m = simular(5)
        garantias.confrontar(b,r,m)
        self.assertIsNone(r["decisions"][0]["audit"][0]["inputs"]["lag(roe,1)"]["session"])


def precos():
    original = dict(instrumento="LTN-TESTE",metrica="PU",observado_em="2019-01-02T17:00:00-03:00",
                    conhecido_em="2019-01-02T18:00:00-03:00",versao=1,pu_cent=50000)
    revisao = dict(original, conhecido_em="2019-01-03T16:00:00-03:00",versao=2,pu_cent=60000)
    return original,revisao


def pedido(vs,**kwargs):
    return mandato.comprometer(vs,corte_em="2019-01-02T18:10:00-03:00",
        comprometido_em="2019-01-02T18:11:00-03:00",emissor="TESTE",**kwargs)


def parciais(c,ultimo=2800):
    momento = c["comprometido_em"]
    cab = dict(contrato="evento/0.3",estudo=c["estudo"],instrumento=c["instrumento"],emissor=c["emissor"],
              sessao=momento[:10],ocorrido_em=momento,registrado_em=momento,compromisso_id=c["id"],
              quantidade=None,pu_cent=None,tarifa_cent=None,fluxo_cent=None,unidade_q=1,receber_cent=0,
              caixa_cent=10000000,posicao_cent=0,nav_cent=10000000,fonte_sha256=c["dados_disponiveis_sha256"])
    ev = [mandato.identificar(dict(cab,tipo=t,seq=i)) for i,t in enumerate(["COMPROMISSO","TENTATIVA"],1)]
    for i,(q,pu,taxa) in enumerate([(1200,1100,50),(ultimo,1200,70)],3):
        ant = ev[-1]
        total = pu*q
        ev.append(mandato.identificar(dict(cab, tipo="NEGOCIO",seq=i,negocio_id=str(i),
             tentativa_id=ev[1]["id"], quantidade=q,pu_cent=pu,tarifa_cent=taxa,fluxo_cent=-total-taxa,
             caixa_cent=ant["caixa_cent"]-total-taxa,posicao_cent=ant["posicao_cent"]+total,
             nav_cent=ant["nav_cent"]-taxa)))
    return ev


class Mandatos(unittest.TestCase):
    def test_P0_12_retificacao_antes_e_apos(self):
        x,y = precos()
        compromisso = pedido([x],q=8000)
        self.assertEqual(compromisso,pedido([y,x],q=8000))
        self.assertEqual(mandato.verificar_disponibilidade(compromisso,[y,x]),x)
        ate = dict(y,conhecido_em=compromisso["corte_em"])
        antes = mandato.versao_no_corte([ate,x],compromisso["corte_em"])
        self.assertEqual(mandato.quantidade_por_valor(4000000,antes["pu_cent"]),6666)
        self.assertEqual(compromisso["q"],8000)
        with self.assertRaisesRegex(ValueError,"divergente no corte"):
            mandato.verificar_disponibilidade(compromisso,[x,ate])

    @lean
    def test_P0_12_Lean_retificacao_e_quantidade(self):
        x,y = precos()
        c = pedido([x],q=8000)
        for verba,estado in [(4000000,"PASSOU"),(3999999,"FALHOU")]:
            r=compromisso_lean.verificar(c,versoes=[y,x],valor_bruto_cent=verba)
            self.assertEqual(r["estado"],estado,r)
        ontem = dict(y, conhecido_em=c["corte_em"])
        r = compromisso_lean.verificar(pedido([x,ontem],q=6666),versoes=[x,ontem],valor_bruto_cent=4000000)
        self.assertEqual(r["estado"],"PASSOU",r)

    @lean
    def test_P0_12_Lean_parciais(self):
        x,_ = precos()
        c = pedido([x],q=4000,unidade_q=1,lote=100)
        trilha = parciais(c)
        p = compromisso_lean.verificar(c,eventos=trilha)
        self.assertEqual(p["estado"],"PASSOU",p)
        self.assertIn("prefixo_valido",p["axiomas"])
        self.assertEqual(p["instancias"],["parcial_1","parcial_2"])
        with self.assertRaisesRegex(ValueError,"cumulativa"):
            mandato.conferir_trilha(parciais(c,2900),[c])

    @staticmethod
    def carteira():
        ps = [dict(instrumento=nome+"3",emissor=nome,pu_cent=1200,q=q,de="2023-12-01") for nome,q in
              [("ABC",4000),("DEF",3000)]]
        kw = dict(nav_cent=10000000,caixa_cent=4000000,teto_pb=4000,sessao="2024-01-05",
                  posicoes=[dict(instrumento="ABC4",emissor="ABC",valor_cent=1000000,de="2023-12-01")])
        return ps,kw

    def test_P0_12_emissor_e_caixa_compartilhado(self):
        ps,kw = self.carteira()
        grupos = mandato.dimensionar_compras(ps,**kw)
        self.assertEqual([x["q"] for x in grupos["reservas"]],[2500,800])
        self.assertEqual(grupos["caixa_cent"],40000)
        instrumentos = mandato.dimensionar_compras(ps,escopo="INSTRUMENTO",**kw)
        self.assertEqual([x["q"] for x in instrumentos["reservas"]],[3300,0])
        with self.assertRaisesRegex(ValueError,"vigência"):
            mandato.dimensionar_compras([dict(ps[0],ate="2024-01-04")],**kw)

    @lean
    def test_P0_12_Lean_prefixo_simultaneo(self):
        ps,kw = self.carteira()
        kw.update(tarifa_pb=1)
        r = mandato.dimensionar_compras(ps,**kw)
        self.assertEqual([x["q"] for x in r["reservas"]],[2400,900])
        self.assertEqual((r["nav_cent"],r["caixa_cent"]),(9999604,39604))
        p = compromisso_lean.verificar_reservas(ps,r,**kw)
        self.assertEqual(p["estado"],"PASSOU",p)
        self.assertIn("prefixo_reservas",p["axiomas"])
        # O total final permanece idêntico e somente o primeiro caixa muda.
        falso = deepcopy(r)
        falso["reservas"][0]["caixa_cent"] += 1
        neg = compromisso_lean.verificar_reservas(ps,falso,**kw)
        self.assertEqual(neg["estado"],"FALHOU",neg)
        self.assertIn("1119713",neg["detalhe"])
