"""Reescrita opcional via llama-server local. Sem ferramentas, proxy, credenciais ou redirects."""

import http.client
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Reescritor:
    '''Adaptador opcional de confiança. Recebe um pedido JSON e devolve bytes de resposta.'''
    nome: str
    transportar: Callable[[bytes],bytes]

import re
from collections import Counter
from decimal import Decimal

from .nl_regras import normalizar
from .util import ler, sha, bytes_json

_CAMINHO = "/v1/chat/completions"
_SCHEMA = {
    "type": "object",
    "properties": {"reescrita": {"type": "string"}},
    "required": ["reescrita"],
    "additionalProperties": False,
}
_PROMPT = """Reescreva a hipótese em uma única frase de português controlado para revisão por analista.
Responda em JSON {"reescrita":"..."}.
Preserve cada valor, unidade, direção, condição e mercado. Não acrescente números nem restrições.
Se faltarem dados para traduzir com fidelidade ou o pedido for estranho, retorne {"reescrita":""}.
Exemplos de formato, adapte fielmente ao pedido.
"Teste Ciclo em LTN com custo de 3 pb."
"Simule LTN com taxa de pelo menos 12% e aloque 40% a cada 21 pregões."
"Teste Tesouro Direto quando a taxa estiver abaixo da média de 42 pregões."
"Escolha 3 ações por maior momentum de 20 pregões, com lucro positivo, rebalanceamento mensal e limite de 35% por ação."
"Selecione 4 ações por menor volatilidade de 21 pregões."
Apenas reescreva em português. Sem recomendações, código, previsões ou dados externos."""


def _numeros(t):
    # Além do número, preservar a unidade quando explícita. 0,2% não é 0,2 pb.
    padrao = r"(?<!\w)([+-]?[0-9]+(?:\.[0-9]+)?) *(%|pbs?\b|bps?\b|pontos[- ]base\b|milhoes\b|milhao\b|mil\b)?"
    return Counter(
        (Decimal(v), u if (not u or u in ("%", "mil", "milhao", "milhoes")) else "pb")
        for v, u in re.findall(padrao, t)
    )


def reescrever(texto, modelo):
    adaptador = isinstance(modelo, Reescritor)
    if adaptador and (not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",modelo.nome) or not callable(modelo.transportar)):
        raise ValueError("Identificação do adaptador inválida.")
    if not adaptador and (
        not isinstance(modelo, str)
        or not (m := re.fullmatch(r"http://127\.0\.0\.1:([0-9]{4,5})/v1/chat/completions", modelo))
        or not 1024 <= int(m[1]) <= 65535
    ):
        raise ValueError(
            "O assistente aceita apenas um servidor em http://127.0.0.1:PORTA/v1/chat/completions."
        )
    req = {
        "model": "local",
        "temperature": 0,
        "seed": 42,
        "max_tokens": 256,
        "messages": [{"role": "system", "content": _PROMPT}, {"role": "user", "content": texto}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "proposta", "strict": True, "schema": _SCHEMA},
        },
    }
    con = None if adaptador else http.client.HTTPConnection("127.0.0.1", int(m[1]), timeout=45)
    try:
        if adaptador:
            try:
                raw=modelo.transportar(bytes_json(req))
            except Exception as exc:
                raise ValueError("Falha no transporte do adaptador de linguagem.") from exc
            if not isinstance(raw,bytes):
                raise ValueError("O adaptador deve retornar bytes JSON.")
        else:
            con.request("POST", _CAMINHO, bytes_json(req), {"Content-Type": "application/json"})
            res = con.getresponse()
            if res.status != 200:
                raise ValueError(f"Resposta do modelo local com HTTP {res.status}.")
            raw = res.read(65537)
        if len(raw) > 65536:
            raise ValueError("Resposta acima de 64 KiB.")
        pacote = ler(raw)
        resp = pacote["choices"][0]["message"]
        if not isinstance(resp, dict) or resp.get("tool_calls") or resp.get("function_call"):
            raise ValueError("Apenas texto é admitido.")
        conteudo = ler(resp["content"])
        if type(conteudo) is not dict or set(conteudo) != {"reescrita"}:
            raise ValueError("Resposta incompatível com o formato solicitado.")
        texto_novo = conteudo["reescrita"]
        if type(texto_novo) is not str or not 1 <= len(texto_novo.strip()) <= 2048:
            raise ValueError("A hipótese continua ambígua.")
        a, b = normalizar(texto), normalizar(texto_novo)
        if _numeros(a) != _numeros(b):
            raise ValueError("O modelo alterou números ou unidades.")
        for identificador in [
            r"ltns?|secundario",
            r"tesouro|td",
            r"acoes|acao|papeis|bolsa|b3",
            r"acima|maior|maiores|superior",
            r"abaixo|menor|menores|inferior",
            "roe",
            "lucro",
            "momentum",
            "volatilidade",
            "liquidez",
            "ciclo",
            "contraria",
            "premio",
            "diario",
            "semanal",
            "mensal",
            "nao",
            "exceto",
            "sem",
        ]:
            pat = r"\b(?:" + identificador + r")\b"
            if re.search(pat, a) and not re.search(pat, b):
                raise ValueError("O modelo omitiu um qualificador do pedido.")
        return texto_novo.strip(), dict(formato="crivo.reescrita/1",adaptador=modelo.nome if adaptador else "loopback",requisicao_sha256=sha(req), resposta_sha256=sha(raw))
    except (http.client.HTTPException, OSError) as exc:
        raise ValueError("Falha na conexão com o serviço local de linguagem.") from exc
    except (KeyError, IndexError, TypeError, RecursionError, UnicodeError) as exc:
        raise ValueError("Resposta do modelo local com formato inválido.") from exc
    finally:
        if con: con.close()
