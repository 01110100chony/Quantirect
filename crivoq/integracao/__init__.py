"""Interface assíncrona local. A mesma política atende Python e MCP."""
import asyncio
import re
from time import monotonic

from ..aplicacao import Auditor
from ..conversa import propor
from ..util import exigir, sha
from .controle import Controle, NEGADO, identificador, resumir

FERRAMENTAS = {
    "listar_estudos": ("Lista somente os estudos selecionados pelo gestor, com valores em centavos.", ()),
    "propor": ("Interpreta uma hipótese em português local. Não cria nem executa um plano.", ("texto",)),
    "consultar": ("Responde sobre um estudo autorizado com base na memória local.", ("estudo","texto")),
    "comparar": ("Compara dois estudos autorizados. Diferenças do segundo em relação ao primeiro.", ("estudo","segundo")),
    "solicitar_reproducao": ("Solicita ao gestor uma reprodução estrita. Aguarde a decisão no painel.", ("estudo",)),
    "consultar_pedido": ("Consulta o estado e o resultado de um pedido desta autorização.", ("pedido",)),
}


def esquema(nome):
    campos = FERRAMENTAS[nome][1]
    propriedades = {}
    for k in campos:
        if k=="texto":
            propriedades[k] = dict(type="string",minLength=1,maxLength=2000)
        else:
            n = 32 if k=="pedido" else 64
            propriedades[k] = dict(type="string",pattern=f"^[0-9a-f]{{{n}}}$")
    return dict(type="object",properties=propriedades,required=list(campos),additionalProperties=False)


def _executar(c, acesso, estudos, nome, x):
    exigir(nome in FERRAMENTAS and type(x) is dict and set(x)==set(FERRAMENTAS[nome][1]),NEGADO)
    for campo,valor in x.items():
        if campo=="texto":
            exigir(type(valor) is str and 0<len(valor)<=2000 and valor.strip(),NEGADO)
        elif campo=="pedido":
            exigir(identificador(valor,32),NEGADO)
        else:
            exigir(identificador(valor) and valor in estudos,NEGADO)
    if nome=="listar_estudos":
        return dict(estudos=[resumir(e,"id","titulo","classe","final_cent","lean")
                             for e in c.app.historico() if e["id"] in estudos])
    if nome=="propor":
        p = propor(x["texto"])
        return dict(executada=False, proposta=resumir(p,"id","estado","resposta","codigo","perguntas",
                    "premissas","base_aviso","indisponivel"))
    if nome=="consultar":
        return c.app.consultar(x["estudo"],x["texto"])
    if nome=="comparar":
        rel = c.app.comparar(x["estudo"],x["segundo"])
        return resumir(rel,"estudo","segundo","modo","parcial","fora_escopo","equivalencia_integral",
                       "coincide","comuns","primeiro_nav","final","economicas","estruturais","nota")
    if nome=="solicitar_reproducao":
        c.app.obter(x["estudo"])
        return c.solicitar(acesso,x["estudo"])
    if nome=="consultar_pedido":
        return c.consultar_pedido(acesso,x["pedido"])
    raise ValueError(NEGADO)


class Integracao:
    """Cliente com uma chave de escopo fixo. A pasta é configurada pelo operador local."""
    def __init__(self, pasta, chave):
        exigir(type(chave) is str and re.fullmatch(r"[a-zA-Z0-9_-]{43}",chave),NEGADO)
        self._digest = sha(chave)
        self._controle = Controle(Auditor(pasta))
        self._vaga = asyncio.Lock()

    async def listar_estudos(self):
        return await self.chamar("listar_estudos",{})

    async def propor(self, texto):
        return await self.chamar("propor",dict(texto=texto))

    async def consultar(self, estudo, texto):
        return await self.chamar("consultar",dict(estudo=estudo,texto=texto))

    async def comparar(self, estudo, segundo):
        return await self.chamar("comparar",dict(estudo=estudo,segundo=segundo))

    async def solicitar_reproducao(self, estudo):
        return await self.chamar("solicitar_reproducao",dict(estudo=estudo))

    async def consultar_pedido(self, pedido):
        return await self.chamar("consultar_pedido",dict(pedido=pedido))

    async def chamar(self, nome, argumentos):
        async with self._vaga:
            return await asyncio.to_thread(self._chamar,nome,argumentos)

    def _chamar(self, nome, argumentos):
        inicio = monotonic()
        c = self._controle
        acesso, estudos = c.reservar(self._digest)
        ferramenta = nome if type(nome) is str and nome in FERRAMENTAS else "desconhecida"
        estado, resposta = "NEGADA", None
        try:
            exigir(estudos is not None, NEGADO)
            resposta = _executar(c,acesso,estudos,ferramenta,argumentos)
            estado = "OK"
        except ValueError:
            pass
        except Exception:
            estado = "ERRO"
        # Registrar apenas campos de contrato em formato simples. Nada de texto ou chave no log.
        campos = FERRAMENTAS.get(ferramenta,("",()))[1]
        dados = {k:v for k,v in argumentos.items() if k in campos and type(v) is str
                 and len(v)<=2000 and v.isprintable()} if type(argumentos) is dict else {}
        if not c.registrar_chamada(acesso,ferramenta,dados,estado,inicio,resposta):
            raise ValueError(NEGADO if estado=="NEGADA" or estudos is None else "Operação indisponível.")
        return resposta
