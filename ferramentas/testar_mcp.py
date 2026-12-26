"""Teste de transporte com o cliente oficial, diário temporário e dois estudos sintéticos."""
import argparse
import asyncio
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from crivoq.integracao import FERRAMENTAS
from crivoq.integracao.controle import Controle
from tests.test_integracao import preparar, REGRA


async def testar(pasta, lean=False, instalado=False):
    app, mercado, ids = preparar(pasta,lean=lean)
    controle = Controle(app)
    auth = controle.emitir("Mesa de teste",ids)
    params = StdioServerParameters(command=sys.executable,
        args=["-IB" if instalado else "-B","-X","utf8","-m","quantirect","--pasta",str(Path(pasta)/"diario"),"mcp"],
        env={"QUANTIRECT_CHAVE":auth["chave"]})
    async with stdio_client(params) as canais, ClientSession(*canais) as sessao:
        init = await sessao.initialize()
        assert init.serverInfo.name=="Quantirect"
        assert {x.name for x in (await sessao.list_tools()).tools}==set(FERRAMENTAS)
        print("MCP",init.protocolVersion,"Quantirect",init.serverInfo.version,flush=True)

        async def pedir(nome, recusado=False, **args):
            r = await sessao.call_tool(nome,args)
            assert r.isError==recusado, nome
            assert auth["chave"] not in str(r)
            return r.structuredContent

        estudos = await pedir("listar_estudos")
        assert {x["id"] for x in estudos["estudos"]}==set(ids)
        p = await pedir("propor",texto=REGRA)
        assert not p["executada"] and p["proposta"]["estado"]=="PRONTA"
        q = await pedir("consultar",estudo=ids[0],texto="Quais os custos?")
        assert q==app.consultar(ids[0],"Quais os custos?")
        c = await pedir("comparar",estudo=ids[0],segundo=ids[1])
        r = app.comparar(*ids)
        assert c=={k:r[k] for k in c}
        await pedir("consultar",True,estudo="f"*64,texto="Quais os custos?")
        await pedir("solicitar_reproducao",True,estudo=ids[0],aprovar=True)
        await pedir("aprovar",True,estudo=ids[0])
        p = await pedir("solicitar_reproducao",estudo=ids[0])
        assert p["estado"]=="PENDENTE"
        # O gestor decide fora do cliente. Nenhum comando administrativo passa pelo transporte.
        await asyncio.to_thread(controle.decidir,p["pedido"],ids[0],lean,None,mercado)
        fim = await pedir("consultar_pedido",pedido=p["pedido"])
        print("Pedido",fim["estado"],flush=True)
        if lean:
            r = fim["resultado"]
            assert r["integral"] and r["mesmo_id"] and r["recibos_identicos"] and r["lean"]=="PASSOU",r
        else:
            assert fim["estado"]=="NEGADA"
        controle.revogar(auth["id"])
        await pedir("listar_estudos",True)
        print("OK · escopo, proposta, memória, comparação, pedido, decisão humana e revogação",flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lean",action="store_true")
    parser.add_argument("--instalado",action="store_true",help="Usar o servidor da roda instalada no ambiente atual.")
    opt = parser.parse_args()
    with TemporaryDirectory() as tmp:
        asyncio.run(testar(tmp,opt.lean,opt.instalado))
