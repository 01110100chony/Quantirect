"""Provedor determinístico exclusivo dos testes. Sem configuração de produção ou I/O remoto."""
from crivoq import Auditor, exemplos
from crivoq.inteligencia.azure import Configuracao, Limites, interpretar
from crivoq.inteligencia.sessao import Assistencia
from crivoq.util import ler, bytes_json


class Simulador:
    config = Configuracao("https://exemplo.openai.azure.com/openai/v1/", "contrato-local", "entra", Limites())
    simulado = True

    def chamar(self, pedido):
        d = pedido.corpo
        usuario = ler(d["messages"][1]["content"])
        lotes = [ler(m["content"]) for m in d["messages"] if m["role"]=="tool"]
        msg = {"role":"assistant"}
        if "orientacao" in usuario:
            guia = dict(usuario["orientacao"])
            if guia["tema"] == "inferir":
                guia["tema"] = "incerto"
            msg["content"] = bytes_json(guia).decode()
            motivo = "stop"
        elif d.get("tools") and not lotes:
            assert d["parallel_tool_calls"] is False
            f = d["tools"][0]["function"]
            args = {"alvo": f["parameters"]["properties"]["alvo"]["enum"][0]}
            if f["name"] == "analyze_study":
                args["temas"] = usuario["obrigatorios"] or ["desempenho","maior_queda","parecer"]
            if "campos" in f["parameters"]["properties"]:
                from crivoq.inteligencia.intencao import extrair
                args["campos"] = [dict(ref=f"T{i}",campo=t["campo"])
                                  for i,t in enumerate(extrair(usuario["texto"]),1)]
            msg["tool_calls"] = [dict(type="function",id="call_teste",
                function=dict(name=f["name"], arguments=bytes_json(args).decode()))]
            motivo = "tool_calls"
        else:
            acao = "teste" if not lotes else "responder" if lotes[-1]["disponivel"] else "esclarecer"
            final = dict(acao=acao, referencias=[l["lote"] for l in lotes])
            if not lotes:
                final["campos"] = []
            msg["content"] = bytes_json(final).decode()
            motivo = "stop"
        entrada, saida = len(bytes_json(d))//3, len(bytes_json(msg))//3
        return interpretar(bytes_json(dict(usage=dict(prompt_tokens=entrada,completion_tokens=saida,
            total_tokens=entrada+saida),choices=[dict(finish_reason=motivo,message=msg)])))


def criar(pasta):
    from crivoq.servidor import criar as servidor
    return servidor(pasta, provedor=Simulador())


def bancada(modo, pasta):
    app = Auditor(pasta, lean=False)
    s = Assistencia(app,Simulador()).abrir()

    def chamar(x):
        r = {}
        try:
            r = s.local(x) if modo=="local" else s.iniciar(x)
            while "consentimento" in r:
                r = s.autorizar(r["consentimento"])
        except ValueError as erro:
            r = dict(falha=str(erro))
        recibo = r.get("recibo", {})
        r["_metricas"] = {k:recibo.get(k,0) for k in ("tokens","chamadas")}
        return r

    def estudo(filtrar):
        pl = app.preparar(exemplos()[0]["texto"], filtrar=filtrar)
        e = app.executar(pl, confirmado=pl["id"])
        s.permitir(e)
        return e["id"]

    chamar.app = app
    chamar.estudo = estudo(False)
    chamar.outro = estudo(True)
    return chamar
