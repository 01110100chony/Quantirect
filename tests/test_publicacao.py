"""Erros deliberados na fronteira anterior ao selo. A trilha nativa não recebe a mutação."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import tempfile
import crivoq as c
from crivoq import estudo
from crivoq.util import sha


def alterar(m, campo):
    if campo=="nota":
        linha=next(x for x in m["decisoes"] if x["dia"]=="2024-02-01")
        nota=next(x for x in linha["leituras"] if x["symbol"]=="SIMA3")["score"]
        assert nota["exact"]=="19/447"
        nota.update(exact="999",value=999.0)
    elif campo=="alvos_pb":
        m["decisoes"][0][campo]["TEST3"]=4900
    elif campo=="corte":
        m["decisoes"][0][campo]="2025-08-04T19:00:00-03:00"
    elif campo=="documentos":
        next(x for x in m["entradas"] if x["dia"]=="2025-08-06")[campo]="0"*64
    elif campo=="futura":
        m["decisoes"][0]["leituras"][0]["inputs"]["profit"]["available_at"]="2025-08-04T20:00:01-03:00"
    elif campo=="total_return":
        m["metricas"][0][campo]=0.5
    elif campo=="deslizamento_cent":
        m["negocios"][0][campo]+=1
    elif campo=="tentativa_id":
        m["negocios"][0][campo]="f"*64


class Publicação(TestCase):
    def test_sete_e_vinculo(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=c.Auditor(tmp,lean=False)
            for n,campos in [(10,("alvos_pb","corte","documentos","futura","total_return",
                                   "deslizamento_cent","tentativa_id")),(4,("nota",))]:
                p=a.preparar(c.exemplos()[n]["texto"])
                e=a.executar(p,confirmado=p["id"])
                self.assertNotEqual(e["conclusao"],"DIVERGENTE")
                fn=estudo.construir
                for campo in campos:
                    with self.subTest(campo=campo):
                        y=deepcopy(e)
                        alterar(y["memoria"],campo)
                        self.assertNotEqual(sha(y["memoria"]),e["economia"])
                        with self.assertRaisesRegex(ValueError,"Conteúdo alterado"):
                            c.checar(y)
                        def mutar(*args):
                            m=deepcopy(fn(*args))
                            alterar(m,campo)
                            self.assertEqual(m,y["memoria"])
                            return m
                        with patch.object(estudo,"construir",side_effect=mutar) as inj:
                            if campo=="futura":
                                with self.assertRaisesRegex(ValueError,"Informação futura"):
                                    a.executar(p,confirmado=p["id"])
                            else:
                                x=a.executar(p,confirmado=p["id"])
                                self.assertEqual(x["garantias"]["estado"],"FALHOU")
                                self.assertEqual(c.reabrir(c.exportar(x))["conclusao"],"DIVERGENTE")
                                esperado={"nota":"leituras","tentativa_id":"Memória"}.get(campo,campo)
                                self.assertIn(esperado,x["garantias"]["detalhe"])
                        if campo!="futura":
                            self.assertIn("MEMORIA",a.reproduzir(x,estrito=True)["motivos"])
                        self.assertEqual(inj.call_count,1)
