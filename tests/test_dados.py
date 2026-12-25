"""Aceite C1/C2. Originais serializados em processos separados, nunca importados aqui."""
from copy import deepcopy
from dataclasses import replace
import gzip
import os
from pathlib import Path
import unittest

from crivoq import fontes as f, memoria as mm
from crivoq.util import ler, sha
from crivoq.contratos import plano, estudo
from crivoq.conversa import exemplos, propor
from crivoq.estudo import _simular
from crivo import formal, linguagem, motor


BASE = Path(__file__).resolve().parents[1]
PILOTO = Path(os.environ.get("CRIVO_PILOTO", BASE.parent/"real"))
PASTA = BASE/"tests"/"casos_dados"


def legado(nome):
    return ler(gzip.decompress((PASTA/(nome+".json.gz")).read_bytes()))


def montar(i, base=None, lean=False):
    p = propor(exemplos()[i]["texto"])
    if base is None:
        base = f.documento() if i == 10 else f.padrao(p["mercado"])
    return estudo(plano(p,base), _simular(p,base=base,lean=lean))


# Mesmos campos e novos valores do repasse original. Também se retira a coluna
# apenas de um dos lados para testar a explicitação do escopo.
MUTACOES = (
    ("itr","entradas","documentos","2025-08-06","0"*64),
    ("itr","decisoes","corte","2025-08-04","2025-08-04T19:00:00-03:00"),
    ("itr","negocios","fluxo_cent","2025-08-05",-4999999),
    ("itr","negocios","deslizamento_cent","2025-08-05",1),
    ("itr","saldos","defasados","2025-08-05",["TEST3"]),
    ("itr","saldos","nav_cent","2025-08-05",10000001),
    ("ciclo","entradas","taxa_pb","2018-12-28",840),
    ("ciclo","negocios","spread_cent","2019-01-02",1),
    ("ciclo","saldos","referencia_cent","2019-01-02",10000001),
)


class Confronto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.estudos = {"ciclo": montar(0), "itr": montar(10)}
        cls.m = cls.estudos["ciclo"]["memoria"]

    def test_p0_04_heranca_e_misto(self):
        b = f.padrao("acoes")
        z = f.padrao("acoes",simbolos=("SIMA3","SIMB3"))
        self.assertEqual(b.origem["classe"],"SINTETICO")
        self.assertEqual(z.origem["classe"],"SINTETICO")
        self.assertEqual(b.origem["linhagem"],z.origem["linhagem"])
        self.assertNotEqual(z.identidade,b.identidade)
        self.assertEqual(z.origem["transformacao"]["simbolos"],["SIMA3","SIMB3"])
        o = f.documento().origem
        self.assertEqual(o["classe"],"MISTO")
        self.assertTrue({"HISTORICO_DOCUMENTADO","SINTETICO"} <= {x["natureza"] for x in o["linhagem"]})
        fraude = dict(z.origem,classe="HISTORICO_DOCUMENTADO",perfil="piloto")
        with self.assertRaisesRegex(ValueError,"catálogo"):
            replace(z,origem=fraude,identidade=sha(fraude)).conferir()
        z.dados.bars[0]["close_cents"] += 1
        with self.assertRaisesRegex(ValueError,"Dados alterados"):
            z.conferir()

    def test_p0_06_ausencia_sem_cascata(self):
        for m in (self.m,legado("b_ciclo")):
            copia = deepcopy(m)
            copia["saldos"].pop(0)
            c = mm.comparar(m,copia)
            self.assertFalse(c["coincide"])
            self.assertEqual(c["comuns"],1759)
            self.assertEqual(c["camadas"]["entradas"]["divergentes"],0)
            a = c["camadas"]["saldos"]
            self.assertEqual(a["divergentes"],1)
            self.assertEqual(a["primeira"]["dia"],"2019-01-02")
            self.assertEqual(a["primeira"]["motivo"],"REMOVIDA")

    def test_p0_06_duplicada_incluida_invertida(self):
        ops = self.m["negocios"]
        i = next(j for j,x in enumerate(ops) if x["dia"]=="2019-10-30")
        self.assertTrue(mm.comparar(self.m,self.m)["coincide"])
        for tipo in ("INCLUIDA","DUPLICADA","REORDENADA","REMOVIDA"):
            with self.subTest(tipo=tipo):
                x = deepcopy(self.m)
                l = x["negocios"]
                if tipo=="INCLUIDA":
                    l.insert(i+2,dict(l[i+1],seq=3,registro_id=sha("operação extra")))
                elif tipo=="DUPLICADA":
                    l.insert(i,deepcopy(l[i]))
                elif tipo=="REORDENADA":
                    l[i],l[i+1] = l[i+1],l[i]
                else:
                    l.pop(i)
                res = mm.comparar(self.m,x)
                self.assertFalse(res["coincide"])
                self.assertEqual(res["camadas"]["negocios"]["primeira"]["motivo"],tipo)
                self.assertEqual(res["camadas"]["negocios"]["primeira"]["dia"],"2019-10-30")
                self.assertEqual(res["camadas"]["saldos"]["divergentes"],0)

    def test_p0_07_mutacoes_e_ausencias(self):
        for caso,camada,campo,dia,valor in MUTACOES:
            for origem,m in (("v2",self.estudos[caso]["memoria"]), ("B",legado("b_"+caso))):
                with self.subTest(origem=origem,caso=caso,camada=camada,campo=campo):
                    x = deepcopy(m)
                    r = next(a for a in x[camada] if a["dia"]==dia)
                    self.assertNotEqual(r[campo],valor)
                    r[campo] = valor
                    c = mm.comparar(m,x)
                    self.assertFalse(c["coincide"])
                    desvio = c["camadas"][camada]["primeira"]
                    self.assertEqual(desvio["dia"],dia)
                    self.assertEqual(desvio["campo"].split(".")[0],campo)
                    if origem=="v2":
                        with self.assertRaisesRegex(ValueError,"ID"):
                            mm.migrar(dict(self.estudos[caso],memoria=x))
                    del r[campo]
                    parcial = mm.comparar(m,x)
                    self.assertTrue(parcial["parcial"])
                    self.assertIn(camada+"."+campo,parcial["fora_escopo"])
                    self.assertFalse(parcial["coincide"])

    def test_p0_07_escopo_legado(self):
        ca, cb = legado("a_ciclo"), legado("b_ciclo")
        a = mm.migrar(ca)
        b = mm.migrar(cb)
        self.assertEqual(a["migracao"]["sha256"],sha(ca))
        self.assertFalse(a["migracao"]["aceite_herdado"])
        self.assertIn("cdi_cent",b["metricas"][0])
        self.assertNotIn("selic_cent",b["metricas"][0])
        self.assertIn("selic_cent",cb["metricas"][0])
        self.assertEqual(len(a["entradas"]),1760)
        self.assertEqual(len(b["entradas"]),2010)
        parcial = mm.comparar(a,b)
        self.assertTrue(parcial["parcial"])
        self.assertIn("negocios.spread_cent",parcial["fora_escopo"])
        self.assertEqual(parcial["final"]["impacto_cent"],0)
        acao = mm.migrar(legado("a_momentum"))
        self.assertIn("entradas.documentos",acao["migracao"]["ausencias"])
        self.assertIn("saldos.referencia_cent",acao["migracao"]["ausencias"])
        self.assertEqual(acao["saldos"][-1]["nav_cent"],10815914)
        self.assertTrue(acao["decisoes"][1]["leituras"])

    def test_p0_08_curvas_ordenadas(self):
        for m,n,nav in ((self.m,1760,19172109),
                        (montar(0,f.padrao("ltn",filtrar=True))["memoria"],1746,18097092)):
            c = mm.conferir_referencia(m)
            self.assertEqual((c["taxas"],c["fechamentos"],c["final_cent"]),(1759,n,18300081))
            self.assertEqual(len(m["negocios"]),53)
            self.assertEqual(m["saldos"][-1]["nav_cent"],nav)
            for i in (0,71):
                x = deepcopy(m)
                r = x["saldos"][i]
                r["referencia_cent"] += 1
                with self.assertRaisesRegex(ValueError,r["dia"]):
                    mm.conferir_referencia(x)
            x = deepcopy(m)
            x["metricas"][0]["retorno_selic"] = 0
            with self.assertRaisesRegex(ValueError,"ambíguos"):
                mm.conferir_referencia(x)
        td = montar(3)["memoria"]
        self.assertEqual(mm.conferir_referencia(td)["referencia"],"Selic")
        self.assertIn("selic_cent",td["metricas"][0])
        self.assertNotIn("cdi_cent",td["metricas"][0])

    def test_p0_10_identidades_direito_e_tentativas(self):
        m = self.estudos["itr"]["memoria"]
        self.assertEqual(m["eventos"][0]["direito_id"],m["eventos"][1]["direito_id"])
        for n,t in zip(m["negocios"],m["tentativas"],strict=True):
            self.assertEqual(n["decisao_id"],t["decisao_id"])
            self.assertEqual(n["tentativa_id"],t["registro_id"])

    def test_p1_02_curta_e_inviavel(self):
        b = f.juros_cliente(BASE/"exemplos/cliente_pu.csv",BASE/"exemplos/cliente_cdi.csv",
                            inicio="2025-01-07")
        r = montar(1,b)
        self.assertEqual(r["resumo"]["sessoes"],7)
        self.assertEqual(r["resumo"]["final_cent"],10024936)
        self.assertEqual(r["estatistica"]["estado"],"INCONCLUSIVO")
        self.assertEqual(r["origem"]["classe"],"LOCAL_DESCONHECIDO")
        self.assertEqual(f.janela(b,r["ir"])["aquecimento_exigido"],3)
        with self.assertRaisesRegex(ValueError,"Aquecimento insuficiente"):
            plano(propor(exemplos()[0]["texto"]),b)
        with self.assertRaisesRegex(ValueError,"Início da carteira"):
            f.juros_cliente(BASE/"exemplos/cliente_pu.csv",BASE/"exemplos/cliente_cdi.csv",
                            inicio="2025-01-04")
        with self.assertRaisesRegex(ValueError,"duas sessões"):
            f.juros_cliente(BASE/"exemplos/cliente_pu.csv",BASE/"exemplos/cliente_cdi.csv",
                            inicio="2025-01-15")

    @unittest.skipUnless(os.getenv("CRIVO_TESTAR_LEAN")=="1","Ative CRIVO_TESTAR_LEAN=1 para a janela curta.")
    def test_p1_02_curta_lean_recusa(self):
        pu = BASE/"exemplos/cliente_pu.csv"
        cdi = BASE/"exemplos/cliente_cdi.csv"
        b = f.juros_cliente(pu,cdi,inicio="2025-01-07")
        e = montar(1,b,True)
        self.assertEqual(e["lean"]["estado"],"PASSOU")
        self.assertEqual(e["garantias"]["estado"],"PASSOU")
        p = linguagem.compilar(e["codigo"])
        r = motor.executar(p,b.dados)
        # Mesmo testemunho de sete sessões mas uma regra que requer 44 sessões prévias.
        outro = linguagem.compilar(propor(exemplos()[0]["texto"])["codigo"])
        with self.assertRaisesRegex(ValueError,"warmup"):
            formal.verificar(outro,b.dados,r)

    @unittest.skipUnless((PILOTO/"COTAHIST_M052024.ZIP").is_file(),"Forneça os três arquivos em CRIVO_PILOTO")
    def test_p1_04_tres_originais(self):
        b = f.piloto(PILOTO/"COTAHIST_M052024.ZIP",PILOTO)
        p = propor((f.QB/"examples/piloto.qb").read_text(encoding="utf8"))
        executar_lean = os.getenv("CRIVO_TESTAR_LEAN")=="1"
        e = estudo(plano(p,b),_simular(p,base=b,lean=executar_lean))
        if executar_lean:
            self.assertEqual(e["lean"]["estado"],"PASSOU")
            self.assertEqual(e["garantias"]["estado"],"PASSOU")
        s = e["resumo"]
        self.assertEqual((s["sessoes"],s["negocios"],s["pendentes"],s["final_cent"],s["referencia_cent"]),
                         (21,26,2,9754443,9589561))
        self.assertEqual(e["origem"]["classe"],"HISTORICO_DOCUMENTADO")
        self.assertEqual(e["origem"]["cobertura"]["barras"],84)
        self.assertEqual(e["origem"]["cobertura"]["documentos"],16)

if __name__=="__main__":
    unittest.main()
