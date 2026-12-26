"""Integrações sem credenciais externas, SQL livre ou inferência remota."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq.integracao import FERRAMENTAS, esquema
from crivoq.integracao.controle import Controle
from quantirect import Auditor, Integracao, Mercado
if __package__:
    from .test_mercado import REGRA, amostra
else:
    from test_mercado import REGRA, amostra


def preparar(pasta, lean=False):
    pasta = Path(pasta)
    amostra(pasta)
    app = Auditor(pasta/"diario",lean=lean)
    mercado = Mercado(pasta)
    base = mercado.base(["TEST3"])
    ids = []
    for regra in (REGRA,REGRA.replace("25%","35%")):
        plano = app.preparar(regra,base=base)
        e = app.executar(plano,confirmado=plano["id"],base=base)
        ids.append(e["id"])
    return app,mercado,ids


class Acesso(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.app,cls.mercado,cls.ids = preparar(tmp.name)
        cls.pasta = Path(tmp.name)/"diario"
        cls.c = Controle(cls.app)

    def setUp(self):
        self.a,self.b = self.ids
        self.auth = self.c.emitir("Mesa A", self.ids)
        self.api = Integracao(self.pasta,self.auth["chave"])

    def test_proposta_sem_execucao(self):
        antes = self.app.diario.eventos()
        p = asyncio.run(self.api.propor(REGRA))
        self.assertFalse(p["executada"])
        self.assertEqual(p["proposta"]["estado"],"PRONTA")
        self.assertEqual(antes,self.app.diario.eventos())
        self.assertNotIn("confirmar_plano",str(p))

    def test_consulta_comparacao_nativas(self):
        async def verificar():
            a,b = await asyncio.gather(self.api.consultar(self.a,"Quais foram os custos?"),
                                       self.api.comparar(self.a,self.b))
            self.assertEqual(a,self.app.consultar(self.a,"Quais foram os custos?"))
            nativa = self.app.comparar(self.a,self.b)
            self.assertEqual(b,{k:nativa[k] for k in b})
            self.assertTrue({"modo","parcial","equivalencia_integral","final","nota"}<=b.keys())
        asyncio.run(verificar())

    def test_org_e_estudo_fora_da_selecao(self):
        chave = self.c.emitir("Mesa B",[self.a])["chave"]
        outra = Integracao(self.pasta,chave)
        p = asyncio.run(self.api.solicitar_reproducao(self.a))
        self.assertEqual([r["id"] for r in asyncio.run(outra.listar_estudos())["estudos"]],[self.a])
        for tarefa in (outra.consultar(self.b,"Custos?"),outra.comparar(self.a,self.b),
                       outra.solicitar_reproducao(self.b),outra.consultar_pedido(p["pedido"])):
            with self.assertRaises(ValueError):
                asyncio.run(tarefa)
        self.assertNotIn(chave,str(self.c.painel()))

    def test_ferramentas_fechadas(self):
        self.assertEqual(set(FERRAMENTAS),{"listar_estudos","consultar","propor","comparar",
                                             "solicitar_reproducao","consultar_pedido"})
        self.assertFalse(esquema("propor")["additionalProperties"])
        for nome,args in (("executar",{}),("aprovar",{}),("autorizar",{}),("consultar",dict(estudo="../",texto="oi")),
                          ("listar_estudos",dict(organizacao="A")),("propor",dict(texto="x"*2001)),
                          ("solicitar_reproducao",dict(estudo=self.a,aprovar=True))):
            with self.assertRaises(ValueError):
                asyncio.run(self.api.chamar(nome,args))

    def test_revogacao_e_expiracao(self):
        r = asyncio.run(self.api.solicitar_reproducao(self.a))
        self.c.revogar(self.auth["id"])
        with self.assertRaises(ValueError):
            asyncio.run(self.api.listar_estudos())
        with self.assertRaises(ValueError):
            self.c.decidir(r["pedido"],self.a,True,None,self.mercado)
        exp = self.c.emitir("Mesa C",[])
        outra = Integracao(self.pasta,exp["chave"])
        with patch("crivoq.integracao.controle.time",return_value=exp["expira"]):
            with self.assertRaises(ValueError):
                asyncio.run(outra.propor("oi"))

    def test_decisao_separada_e_unica(self):
        with patch.object(self.app,"reproduzir",return_value=dict(estado="RECUSADO",integral=False,
                          escopo="ESTRITO",detalhe="privado")) as executar:
            p = asyncio.run(self.api.solicitar_reproducao(self.a))
            self.assertEqual(p,asyncio.run(self.api.solicitar_reproducao(self.a)))
            self.assertEqual(p["estado"],"PENDENTE")
            with self.assertRaises(ValueError):
                self.c.decidir(p["pedido"],self.b,True,None,self.mercado)
            executar.assert_not_called()
            def decidir(_):
                try:
                    return self.c.decidir(p["pedido"],self.a,True,None,self.mercado)["estado"]
                except ValueError:
                    return "BLOQUEADA"
            with ThreadPoolExecutor(2) as pool:
                self.assertCountEqual(pool.map(decidir,range(2)),["BLOQUEADA","RECUSADA"])
            executar.assert_called_once()
            self.assertTrue(executar.call_args.kwargs["lean"] and executar.call_args.kwargs["estrito"])
            retorno = asyncio.run(self.api.consultar_pedido(p["pedido"]))
            self.assertFalse(retorno["resultado"]["integral"])
            self.assertNotIn("privado",str(retorno))

    def test_recusa_e_limite_de_pedidos(self):
        with patch.object(self.app,"reproduzir") as executar:
            for estudo in self.ids:
                p = asyncio.run(self.api.solicitar_reproducao(estudo))
                self.c.decidir(p["pedido"],estudo,False,None,None)
                self.assertEqual(asyncio.run(self.api.consultar_pedido(p["pedido"]))["estado"],"NEGADA")
            with self.assertRaises(ValueError):
                asyncio.run(self.api.solicitar_reproducao(self.a))
            executar.assert_not_called()

    def test_limite_transacional_e_log_minimo(self):
        texto = "frase que nao deve aparecer"
        outro = Integracao(self.pasta,self.auth["chave"])
        async def concorrer():
            return await asyncio.gather(self.api.propor(texto),outro.propor(texto),return_exceptions=True)
        with patch("crivoq.integracao.controle.CHAMADAS",1):
            saidas = asyncio.run(concorrer())
        self.assertEqual(sum(isinstance(x,dict) for x in saidas),1)
        registros = [r for r in self.c.painel()["acessos"] if r["acesso"]==self.auth["id"]]
        self.assertCountEqual([r["estado"] for r in registros],["ATIVA","OK","NEGADA"])
        self.assertTrue(all(r["custo_externo_cent"]==0 for r in registros))
        self.assertNotIn(texto,str(registros))
        self.assertNotIn(self.auth["chave"].encode(),self.app.diario.arquivo.read_bytes())
