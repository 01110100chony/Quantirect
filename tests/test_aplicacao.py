"""P0 e P1 pela API pública. Entradas externas ficam em diários isolados."""
import json, sys, tempfile, unittest, os, shutil
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
from zipfile import ZipFile
from io import BytesIO
from dataclasses import replace
import crivoq as c
from crivoq import contratos, fontes
from crivoq.util import sha,bytes_json
from crivoq.contestacao import estatisticas

ROOT=Path(__file__).resolve().parents[1]
def frase(i):return c.exemplos()[i]["texto"]

def trocar(m,dia,valor):
    return "dia,nav_cent\n"+"".join(f"{s['dia']},{s['nav_cent']+(valor if s['dia']==dia else 0)}\n" for s in m["saldos"])

class Integracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.a=c.Auditor(cls.temp.name,lean=False)
        cls.resultados={}
        for i in [0,4,10,12]:
            p=cls.a.preparar(frase(i if i!=12 else 0),filtrar=i==12)
            cls.resultados[i]=cls.a.executar(p,confirmado=p["id"])
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_P0_01_09_ambiguidade_e_trajetorias(self):
        a=self.a
        ctx=a.propor(frase(11))
        self.assertEqual(ctx["estado"],"ESCLARECER")
        with self.assertRaises(ValueError):a.preparar(ctx)
        ir=[]
        por={}
        for cap in [35,40]:
            p=a.propor(str(cap)+"% e saldo em caixa",ctx)
            for dois in (False,True):
                pl=a.preparar(p,simbolos=("SIMA3","SIMB3") if dois else ())
                self.assertEqual(pl["politicas"]["limite_pb"],cap*100)
                self.assertEqual(pl["politicas"]["caixa"],"RESIDUAL")
                ir.append({k:v for k,v in pl["ir"].items() if k!="cap_bps"})
                e=a.executar(pl,confirmado=pl["id"])
                self.assertEqual(e["origem"]["classe"],"SINTETICO")
                self.assertEqual(e["resumo"]["final_cent"],({35:9345613,40:9232718}[cap] if dois else 9222031))
                por[cap,dois]=e
        self.assertTrue(all(v==ir[0] for v in ir))
        x,y=por[40,True],por[35,True]
        with self.assertRaises(ValueError):a.executar(y["plano"],confirmado=x["plano"]["id"])
        with self.assertRaises(ValueError):
            a.executar(x["plano"],confirmado=x["plano"]["id"],base=fontes.padrao("acoes"))
        d=a.comparar(x["id"],y["id"])
        self.assertEqual(d["camadas"]["decisoes"]["primeira"]["dia"],"2024-03-01")
        self.assertEqual(d["camadas"]["negocios"]["primeira"]["dia"],"2024-03-04")
        self.assertEqual(d["primeiro_nav"]["impacto_cent"],-4319)
        self.assertEqual(d["final"]["impacto_cent"],112895)
        self.assertIsNone(d["explicacao"])

    def test_P0_02_quatro_contratos(self):
        s=self.resultados[0];p=s["plano"]
        self.assertEqual([x["formato"] for x in (p["dados"],p,s["memoria"],s)],
                         ["crivo.dados/1","crivo.plano/2","crivo.memoria/2","crivo.estudo/2"])
        for k,val in dict(universo=[],periodo=["2025-01-01","2025-12-30"],calendario="ltn_filtrada",
                        custo_pb=0,limite_pb=5000,agenda=20,referencia="Selic",caixa="livre",
                        encerramento="antecipado",execucao="anterior",fonte=1,mandato=1).items():
            q=deepcopy(p)
            if k=="fonte":q["dados"]["origem"]["fonte"]="outra"
            elif k=="mandato":q[k]={"tipo":"SINAL_EXTERNO"}
            else:q["politicas"][k]=val
            for alt in [q,contratos.selar(q)]:
                with self.subTest(k=k),self.assertRaises(ValueError):self.a.executar(alt,confirmado=p["id"])
        with self.assertRaises(ValueError):self.a.executar(p,confirmado=p["id"],base=fontes.padrao("ltn",filtrar=True))
        b=fontes.padrao("ltn")
        b.dados.juros[-1]=[0]
        with self.assertRaises(ValueError):self.a.executar(p,confirmado=p["id"],base=b)
        x=self.a.executar(p,confirmado=p["id"])
        self.assertEqual(x["economia"],s["economia"])
        self.assertEqual(x["id"],s["id"])
        self.assertEqual(c.exportar(s),c.exportar(x))

    def test_P0_03_causalidade(self):
        x,y=[self.resultados[i] for i in (0,12)]
        for delta in [-1075016,-1075017]:
            d=self.a.comparar(x["id"],csv=trocar(x["memoria"],"2025-12-31",delta))
            self.assertIsNone(d["explicacao"])
            self.assertNotIn("vinculo",d)
            self.assertEqual(d["modo"],"SOMENTE_SALDOS")
            self.assertEqual(d["comuns"],1760)
            self.assertEqual(d["primeiro_nav"]["dia"],"2025-12-31")
            self.assertEqual(d["camadas"]["saldos"]["divergentes"],1)
            self.assertEqual(d["final"]["impacto_cent"],delta)
        for a,b,delta in [(x,y,-1075017),(y,x,1075017)]:
            r=self.a.comparar(a["id"],b["id"])
            self.assertIn("20/11/2019",r["explicacao"])
            self.assertIn("02/12/2019",r["explicacao"])
            self.assertEqual(r["vinculo"]["direcao"],[a["id"],b["id"]])
            self.assertEqual(r["final"]["impacto_cent"],delta)
            self.assertEqual(r["camadas"]["entradas"]["primeira"]["dia"],"2019-11-20")
        self.assertIn("108.067,95",self.a.consultar(x["id"],"O que ocorreu em 29/11/2019?")["resposta"])

    def test_P0_11_pesos_e_sinais(self):
        r=self.resultados[4]; t=c.sinais(r)
        d="2024-02-01"
        self.assertEqual(t[d]["notas"]["SIMA3"],"19/447")
        self.assertEqual(t[d]["planejado"]["SIMA3"],2300)
        self.assertEqual(t[d]["pesos_pb"]["SIMA3"],3333)
        for modo in ["pesos","detalhado"]:
            v=c.comparar_sinais(r,t,modo=modo)
            self.assertEqual(v["estado"],"COINCIDE")
            self.assertEqual(v["cortes"],15)
            self.assertGreater(v["datas_caixa"],0)
            for campo,valor in [("notas",999),("pesos_pb",3332),("planejado",2301),("corte","2024-02-01")]:
                m=deepcopy(t)
                if campo=="corte":m[d][campo]=valor
                else:m[d][campo]["SIMA3"]=valor
                res=c.comparar_sinais(r,m,modo=modo)
                if modo=="pesos" and campo!="pesos_pb":
                    self.assertEqual(res["estado"],"COINCIDE")
                    self.assertIn("Nota",res["escopo"])
                else:self.assertEqual(res["primeira"]["dia"],d)
        inicio=min(t);t.pop(inicio)
        self.assertEqual(c.comparar_sinais(r,t)["primeira"]["dia"],inicio)
        fita=c.sinais(r)
        def calc(j):
            self.assertTrue(all(b["date"]<=j.corte[:10] for b in j.barras))
            return c.Selecao(fita[j.corte[:10]]["pesos_pb"])
        pl=r["plano"]
        p=self.a.executar(pl,confirmado=pl["id"],comparar_python=calc)
        self.assertEqual(p["comparacao_python"]["estado"],"COINCIDE")

    def test_P0_02_fita_externa(self):
        a=self.a
        p=a.preparar_externo(lambda j:j.taxa_pb>=1200,c.Mandato())
        q=a.preparar_externo(lambda j:j.taxa_pb>=1200,c.Mandato(custo_pb=5))
        self.assertNotEqual(p["id"],q["id"])
        with self.assertRaises(ValueError):a.executar(q,confirmado=p["id"])
        x=a.executar(p,confirmado=p["id"])
        self.assertEqual(x["memoria"]["sinal_externo"],sha(p["mandato"]["fita"]))
        self.assertEqual(a.reproduzir(c.exportar(x),lean=False)["estado"],"COINCIDE")

    def test_P0_05_classes_pendencias(self):
        for i in (0,4,10):
            e=self.resultados[i]
            for pessoa in ("Pesquisador A","Pesquisador B"):
                with self.assertRaises(ValueError):self.a.revisar_origem(e["id"],pessoa,"Teste de elegibilidade.")
                with self.assertRaises(ValueError):self.a.aceitar_historico(e["id"],pessoa,"Teste de elegibilidade.")
        b=fontes.juros_cliente(ROOT/"exemplos/cliente_pu.csv",ROOT/"exemplos/cliente_cdi.csv",inicio="2025-01-07")
        p=self.a.preparar(frase(1),base=b)
        e=self.a.executar(p,confirmado=p["id"],base=b)
        self.assertEqual(e["origem"]["classe"],"LOCAL_DESCONHECIDO")
        with self.assertRaisesRegex(ValueError,"Procedência"):self.a.revisar_origem(e["id"],"Declarante","Declaro ter conferido esta base.")

    def test_P0_13_integridade(self):
        e=self.resultados[4]
        for k in ["lean","garantias","resumo","plano","auditoria","origem","memoria"]:
            t=deepcopy(e);t[k]["extra"]=True
            with self.assertRaises(ValueError):c.checar(t)
        raw=c.exportar(e)
        for alvo in ("recibo.json","decisoes.jsonl","saldos.csv","SHA256SUMS"):
            alt=BytesIO()
            with ZipFile(BytesIO(raw)) as z,ZipFile(alt,"w") as novo:
                for k in z.namelist():novo.writestr(k,z.read(k)+(b" " if k==alvo else b""))
            with self.assertRaises(ValueError):c.reabrir(alt.getvalue())
        with patch("shutil.which",return_value=None):
            pl=e["plano"]
            r=self.a.executar(pl,confirmado=pl["id"],lean=True)
            self.assertEqual(r["lean"]["estado"],"NAO_EXECUTADO")
            self.assertEqual(r["garantias"]["estado"],"NAO_EXECUTADO")
        with patch("crivoq.estudo._lean",return_value={"estado":"FALHOU","detalhe":"Recusa induzida"}):
            r=self.a.executar(pl,confirmado=pl["id"],lean=True)
            self.assertEqual(r["conclusao"],"DIVERGENTE")

    @unittest.skipUnless(os.getenv("CRIVO_TESTAR_LEAN")=="1","Requer Lean no PATH")
    def test_P0_05_13_14_governanca_positiva(self):
        a=self.a
        p=self.resultados[0]["plano"]
        e=a.executar(p,confirmado=p["id"],lean=True);id=e["id"]
        m="Conferência dos documentos de origem do recorte."
        with self.assertRaisesRegex(ValueError,"Reexecute"):a.revisar_origem(id,"Mesa um",m)
        self.assertTrue(a.reproduzir(id,lean=True)["mesmo_id"])
        a.revisar_origem(id,"Mesa um",m)
        with self.assertRaisesRegex(ValueError,"distintos"):a.aceitar_historico(id,"MESA  UM",m)
        a.aceitar_historico(id,"Analista dois",m)
        evento=a.diario.eventos()[0]
        self.assertEqual(evento["tipo"],"ACEITE_HISTORICO")
        self.assertFalse(evento["promocao"] or evento["envio_ordens"])
        with tempfile.TemporaryDirectory() as t:
            z=c.Auditor(t,lean=False)
            novo=z.reproduzir(a.exportar(id))
            self.assertFalse(novo["aceite_herdado"])
            with self.assertRaises(ValueError):z.aceitar_historico(id,"Analista três",m)
        self.assertTrue(a.diario.verificar())

    def test_P1_01_reserva(self):
        p=self.resultados[4]["plano"]; a=self.a
        for f in ("grupo1","grupo2"):
            x=a.congelar(f,p,"2024-10-24")
            res=a.avaliar(x,confirmado=p["id"])
            self.assertEqual(res["pares"],107)
            self.assertEqual(res["uso"],"RETROSPECTIVO")
            self.assertFalse(res["inedito_comprovado"])
            with self.assertRaisesRegex(ValueError,"já aberta"):a.avaliar(x,confirmado=p["id"])
        with tempfile.TemporaryDirectory() as t:
            z=c.Auditor(t,lean=False);pl=z.preparar(frase(4))
            res=z.avaliar(z.congelar("livre",pl,"2024-10-24"),confirmado=pl["id"])
            self.assertFalse(res["acesso_anterior"])
            self.assertFalse(res["inedito_comprovado"])

    def test_P1_02_metodos(self):
        n=10_000_000
        x=[dict(dia=0,nav_cent=n,referencia_cent=n)]
        for i,coef in enumerate([1100,905]*126,1):
            n=(n*coef+500)//1000
            x.append(dict(dia=i,nav_cent=n,referencia_cent=10_000_000))
        s=estatisticas(x)
        self.assertAlmostEqual(s["aritmetica"]["media_diaria_pb"],25,places=3)
        self.assertAlmostEqual(s["composta"]["relativo_anual"],-.4335,places=4)
        self.assertEqual(estatisticas(x[:10])["estado"],"INCONCLUSIVO")

    def test_P1_03_amostra_separada(self):
        base=ROOT/"tests/amostra_reservada.json"
        self.assertEqual(sha(base.read_bytes()),(ROOT/"evidencias/amostra.pre.sha256").read_text().split()[0])
        for tipo,txt,esperado in json.loads(base.read_bytes()):
            with self.subTest(tipo=tipo):
                p=self.a.propor(txt)
                if esperado is None:self.assertNotEqual(p["estado"],"PRONTA")
                else:
                    ir=self.a.preparar(p)["ir"]
                    for k,v in esperado.items():self.assertEqual(ir[k] if k in ir else ir["regras"][0][k],v)

if __name__=="__main__":unittest.main()
