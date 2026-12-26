"""Um único destino Azure OpenAI v1. O transporte não escolhe ferramentas nem faz retries."""
from dataclasses import dataclass, field, fields
from importlib.util import find_spec
import os
import re
import ssl
from threading import Event
from time import monotonic
from typing import ClassVar, Protocol

from ..util import bytes_json, exigir, ler

VERSAO = "quantirect.foundry/2"


@dataclass(frozen=True)
class Limites:
    segundos: int = 180
    chamadas: int = 5
    rodadas: int = 4
    tentativas: int = 2
    concorrencia: int = 2
    tokens: int = 64000
    saida: int = 2048
    preco: int | None = None  # micros de USD por milhao de tokens, maior tarifa
    teto: int | None = None   # micros de USD por investigação

    def __post_init__(self):
        for f, teto in zip(fields(self), (900, 12, 8, 3, 4, 500000, 8192, 10**10, 10**9), strict=True):
            v = getattr(self, f.name)
            if v is None and f.name in ("preco", "teto"):
                continue
            exigir(type(v) is int and 0 < v <= teto, "Limite fora da faixa.")
        exigir(self.teto is None or self.preco is not None, "Um teto monetário exige tarifa.")

    @classmethod
    def ambiente(cls):
        return cls(**{f.name: int(v) for f in fields(cls)
                      if (v := os.getenv("QUANTIRECT_AZURE_" + f.name.upper()))})

    def custo(self, tokens):
        if self.preco is not None:
            return (tokens * self.preco + 999999) // 1000000


@dataclass(frozen=True)
class Configuracao:
    endpoint: str
    implantacao: str
    auth: str
    limites: Limites
    chave: str = field(default="", repr=False)

    def __post_init__(self):
        exigir(re.fullmatch(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.(?:openai|services\.ai)\.azure\.com/openai/v1/",
                            self.endpoint), "Use o endpoint HTTPS do recurso Azure OpenAI v1.")
        exigir(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", self.implantacao)
               and self.auth in ("entra", "chave"), "Revise a implantação e a autenticação.")
        if self.auth == "chave":
            exigir(re.fullmatch(r"[!-~]{8,512}", self.chave) and self.chave not in self.implantacao,
                   "Credencial ausente ou inválida.")

    @classmethod
    def painel(cls, dados, limites):
        exigir(type(dados) is dict and set(dados) == {"endpoint","implantacao","auth","chave"}
               and all(type(v) is str for v in dados.values()), "Configuração inválida.")
        endpoint = dados["endpoint"].strip()
        recurso = re.fullmatch(
            r"(https://[a-z0-9.-]+)(?:/openai/v1(?:/responses|/chat/completions)?)?/?", endpoint)
        exigir(recurso, "Confira o endpoint HTTPS do recurso Azure OpenAI ou Foundry.")
        endpoint = recurso[1] + "/openai/v1/"
        chave = dados["chave"].strip()
        exigir(dados["auth"] == "chave" or not chave, "Remova a chave para usar o Entra ID.")
        exigir(not chave or chave not in endpoint, "Endpoint inválido.")
        return cls(endpoint, dados["implantacao"].strip(), dados["auth"], limites, chave)

    @classmethod
    def ambiente(cls):
        def ler_env(k, padrao=""):
            return os.getenv("QUANTIRECT_AZURE_" + k.upper(), padrao)
        limites = Limites.ambiente()
        return cls(ler_env("endpoint"), ler_env("implantacao"), ler_env("auth", "entra"), limites,
                   ler_env("chave"))


@dataclass(frozen=True)
class Capacidades:
    contrato: str = VERSAO
    operacao: str = "chat/completions"
    esquema_estrito: bool = True
    paralelas: bool = False
    confirmadas_no_recurso: bool = False


@dataclass(frozen=True)
class Pedido:
    corpo: dict
    ate: float
    cancelado: Event
    contrato: ClassVar[str] = VERSAO

    def restante(self):
        t = self.ate - monotonic()
        if self.cancelado.is_set():
            raise Falha("cancelada")
        if t <= 0:
            raise Falha("tempo")
        return t


@dataclass(frozen=True)
class Uso:
    entrada: int
    saida: int
    contrato: ClassVar[str] = VERSAO

    def __post_init__(self):
        exigir(all(type(v) is int and 0 <= v <= 10**7 for v in (self.entrada, self.saida))
               and self.entrada > 0, "Uso inválido.")


@dataclass(frozen=True)
class Retorno:
    uso: Uso
    nome: str = ""
    argumentos: dict | None = None
    chamada: str = ""
    final: dict | None = None
    modelo: str | None = None
    contrato: ClassVar[str] = VERSAO


class Provedor(Protocol):
    config: Configuracao
    simulado: bool

    def chamar(self, pedido: Pedido) -> Retorno: ...


class Falha(ValueError):
    contrato = VERSAO
    mensagens = {
        "401": "Azure 401. Confira autenticação e validade da credencial.",
        "403": "Azure 403. Confira permissão e rede do recurso.",
        "429": "Azure 429. Cota ou limite de frequência atingido.",
        "5xx": "Serviço Azure temporariamente indisponível.",
        "http": "Resposta HTTP recusada. Confira o deployment, operação e suporte ao esquema.",
        "sdk": "O Entra ID requer o extra azure no Python do servidor. Você também pode usar uma chave de API.",
        "entra": "Não foi possível obter identidade Microsoft Entra.",
        "rede": "Falha de transporte. O envio pode ter ocorrido.",
        "cancelada": "Investigação cancelada ou substituída.",
        "tempo": "Tempo esgotado. Uma chamada enviada pode ter sido cobrada.",
        "recusa": "O provedor recusou a solicitação.",
        "truncada": "Saída incompleta ou acima do limite.",
        "formato": "Resposta inválida ou incompatível com o contrato.",
        "permissao": "Ferramenta, argumentos ou referência fora do escopo autorizado.",
        "orcamento": "Limite da investigação atingido. Nenhum plano autorizado.",
        "ocupado": "Limite de chamadas simultâneas atingido.",
        "divergencia": "A leitura assistida diverge da interpretação local. Revise os campos em modo local.",
        "duvida": "O interpretador local conseguiu compilar, mas o assistente pediu esclarecimento. Especifique as condições ou revise em modo local.",
        "educacao": "A resposta saiu do escopo educativo. Peça uma explicação conceitual ou use o estudo para conferir valores.",
        "privado": "Conteúdo restrito ou privado. Continue no modo local.",
    }

    def __init__(self, codigo, uso=None):
        self.codigo = codigo
        self.uso = uso
        super().__init__(self.mensagens[codigo])


def interpretar(raw: bytes) -> Retorno:
    uso = None
    try:
        exigir(len(raw) <= 65536, "Tamanho")
        pacote = ler(raw)
        modelo = pacote.get("model")
        if not isinstance(modelo,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", modelo):
            modelo = None
        u = pacote["usage"]
        uso = Uso(u["prompt_tokens"], u["completion_tokens"])
        exigir(u["total_tokens"] == uso.entrada + uso.saida, "Total")
        escolha, = pacote["choices"]
        motivo, msg = escolha["finish_reason"], escolha["message"]
        if msg.get("refusal") or motivo == "content_filter":
            raise Falha("recusa", uso)
        if motivo == "length":
            raise Falha("truncada", uso)
        exigir(msg["role"] == "assistant" and not msg.get("function_call"), "Papel")
        if motivo == "tool_calls":
            chamada, = msg["tool_calls"]
            exigir(not msg.get("content") and chamada["type"] == "function"
                   and re.fullmatch("[a-zA-Z0-9_-]{1,100}", chamada["id"]), "Chamada")
            f = chamada["function"]
            exigir(set(f) == {"name","arguments"} and len(f["arguments"]) <= 12000, "Função")
            return Retorno(uso, f["name"], ler(f["arguments"]), chamada["id"], modelo=modelo)
        exigir(motivo == "stop" and not msg.get("tool_calls"), "Fim")
        final = ler(msg["content"])
        exigir(type(final) is dict, "JSON")
        return Retorno(uso, final=final, modelo=modelo)
    except Falha:
        raise
    except (KeyError, TypeError, ValueError, RecursionError, AttributeError):
        raise Falha("formato", uso) from None


class Azure:
    """REST v1 explícito para controlar host, tamanho, prazo, redirects e corpo pré-visualizado."""
    simulado = False

    def __init__(self, config: Configuracao):
        self.httpx = bool(find_spec("httpx"))
        if config.auth == "entra" and (not find_spec("azure") or not find_spec("azure.identity")):
            raise Falha("sdk")
        self.config = config

    @staticmethod
    def _conferir(status):
        if status != 200:
            raise Falha(str(status) if status in (401,403,429) else
                        "5xx" if 500 <= status < 600 else "http")

    def _https(self, pedido, headers):
        """Transporte do Python básico. Nunca segue Location nem usa proxies."""
        from http.client import HTTPSConnection, HTTPException
        from urllib.parse import urlsplit
        url = urlsplit(self.config.endpoint + Capacidades.operacao)
        conexao = HTTPSConnection(url.hostname, context=ssl.create_default_context(),
                                  timeout=pedido.restante())
        try:
            pedido.restante()
            conexao.request("POST", url.path, body=bytes_json(pedido.corpo), headers=headers)
            r = conexao.getresponse()
            self._conferir(r.status)
            dados = r.read(65537)
            pedido.restante()
            if len(dados) > 65536 or r.length:
                raise Falha("truncada")
            return interpretar(dados)
        except TimeoutError:
            raise Falha("tempo") from None
        except (HTTPException, OSError):
            raise Falha("rede") from None
        finally:
            conexao.close()

    def chamar(self, pedido):
        c = self.config
        pedido.restante()
        if c.auth == "entra":
            try:
                from azure.identity import DefaultAzureCredential
                with DefaultAzureCredential() as identidade:
                    token = identidade.get_token("https://ai.azure.com/.default").token
                headers = {"Authorization": "Bearer " + token}
            except Exception:
                raise Falha("entra") from None
        else:
            headers = {"api-key": c.chave}
        headers.update({"Content-Type":"application/json", "Accept-Encoding":"identity"})
        if not self.httpx:
            return self._https(pedido, headers)
        import httpx
        try:
            with httpx.Client(verify=ssl.create_default_context(),trust_env=False, follow_redirects=False) as cliente:
                with cliente.stream("POST", c.endpoint + Capacidades.operacao, headers=headers,
                                    content=bytes_json(pedido.corpo), timeout=pedido.restante()) as r:
                    self._conferir(r.status_code)
                    dados = bytearray()
                    for b in r.iter_bytes(chunk_size=8192):
                        pedido.restante()
                        dados.extend(b)
                        if len(dados) > 65536:
                            raise Falha("truncada")
            return interpretar(bytes(dados))
        except httpx.TimeoutException:
            raise Falha("tempo") from None
        except httpx.HTTPError:
            raise Falha("rede") from None
