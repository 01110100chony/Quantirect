"""Transporte stdio opcional. Nenhuma ferramenta administrativa é anunciada."""
import asyncio
import os

from . import FERRAMENTAS, Integracao, esquema
from ..asoflab.identidade import VERSAO
from ..util import bytes_json


def servir(pasta):
    try:
        from mcp import types
        from mcp.server import Server
        from mcp.server.stdio import stdio_server
    except ImportError:
        raise ValueError("Instale o extra quantirect[mcp] no ambiente do servidor.") from None

    chave = os.environ.pop("QUANTIRECT_CHAVE","")
    if not chave:
        raise ValueError("Defina QUANTIRECT_CHAVE com a autorização emitida no painel.")
    api = Integracao(pasta,chave)
    servidor = Server("Quantirect",version=VERSAO,
                      instructions="Use apenas estudos autorizados. A reprodução exige decisão humana no painel.")

    @servidor.list_tools()
    async def listar():
        return [types.Tool(name=k,description=v[0],inputSchema=esquema(k)) for k,v in FERRAMENTAS.items()]

    # O mesmo validador fechado da API recusa e registra também argumentos extras.
    @servidor.call_tool(validate_input=False)
    async def chamar(name, arguments):
        try:
            saida = await api.chamar(name,arguments)
            return types.CallToolResult(content=[types.TextContent(type="text",text=bytes_json(saida).decode())],
                                        structuredContent=saida)
        except Exception:
            return types.CallToolResult(isError=True,content=[types.TextContent(type="text",
                text="Operação recusada. Confira a autorização, os estudos, os argumentos e os limites.")])

    async def executar():
        async with stdio_server() as (leitura, escrita):
            await servidor.run(leitura, escrita, servidor.create_initialization_options())

    asyncio.run(executar())
