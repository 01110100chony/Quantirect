"""Chrome local contra servidor e reabertura em processos Python separados.

O Python que chama este script precisa de Playwright. Informe --python com o
interpretador da roda limpa, ou --fonte com a raiz do código. A bateria completa
requer Lean 4.19.0 e Lake. Apenas --rapido permite cobertura parcial sem Lean.
"""
import argparse
from contextlib import contextmanager, nullcontext
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch
from zipfile import ZipFile


def exigir(ok, mensagem):
    if not ok:
        raise AssertionError(mensagem)


def modulos(fonte):
    raiz = fonte.resolve() if fonte else Path(sys.prefix).resolve()
    if fonte:
        sys.path.insert(0, str(raiz))
    import crivoq, crivo, quantb3
    paths = {m.__name__: str(Path(m.__file__).resolve()) for m in (crivoq, crivo, quantb3)}
    exigir(all(Path(p).is_relative_to(raiz) for p in paths.values()), paths)
    return crivoq, dict(versao=crivoq.__version__, modulos=paths, pid=os.getpid())


def enviar(obj):
    print(json.dumps(obj, ensure_ascii=True), flush=True)


def injecao(modo, prova, chamadas):
    """Falhas controladas somente no processo descartável de teste."""
    from crivoq import estudo
    if modo == "peso":
        original = estudo.construir

        def adulterar(*args, **kw):
            memoria = deepcopy(original(*args, **kw))
            alvos = next(d["alvos_pb"] for d in memoria["decisoes"] if d["dia"] == "2024-03-01")
            exigir(alvos["SIMB3"] == 3500, alvos)
            alvos["SIMB3"] = 3000
            chamadas.append(dict(camada="publicação", dia="2024-03-01", campo="alvos_pb.SIMB3",
                                antes=3500, depois=3000, unidade="pb"))
            return memoria
        return patch.object(estudo, "construir", side_effect=adulterar)
    if modo == "referencia":
        original = estudo.experiment

        def adulterar(*args, **kw):
            r = deepcopy(original(*args, **kw))
            curva = r["review"]["benchmark_equity"]
            antes = curva[2]
            curva[2] += 1
            chamadas.append(dict(camada="referência", dia=r["equity"][2]["date"],
                                campo="benchmark_equity", antes=antes, depois=curva[2], unidade="centavos"))
            return r
        return patch.object(estudo, "experiment", side_effect=adulterar)
    if modo == "recusa":
        original = estudo.replay.compare

        def adulterar(source, bars, fundamentals, decisions, *args, **kw):
            fita = deepcopy(decisions)
            linha = next(d for d in fita if d["date"] == "2024-03-01")
            nota = next(x["score"] for x in linha["audit"] if x["symbol"] == "SIMB3")
            exigir(nota["exact"] != "999", nota)
            chamadas.append(dict(camada="replay", dia=linha["date"], campo="SIMB3.score",
                                antes=nota["exact"], depois="999"))
            nota.update(exact="999", value=999.0)
            return original(source, bars, fundamentals, fita, *args, **kw)
        return patch.object(estudo.replay, "compare", side_effect=adulterar)
    if modo == "cruzada":
        exigir(prova["lean"]["estado"] == "PASSOU", "Controle formal ausente")

        def trocar(*args, **kw):
            chamadas.append(dict(camada="atestado", origem=prova["id"], campo="lean"))
            return deepcopy(prova["lean"])
        return patch.object(estudo, "_lean", side_effect=trocar)
    if modo == "ausente":
        return patch.dict(os.environ, {"PATH": ""})
    return nullcontext()


def servir(args):
    _, ambiente = modulos(args.fonte)
    from crivoq.servidor import criar
    chamadas = []
    estrangeira = json.loads(sys.stdin.readline()) if args.modo == "cruzada" else None
    with tempfile.TemporaryDirectory() as tmp, criar(tmp) as servidor:
        with injecao(args.modo, estrangeira, chamadas):
            t = threading.Thread(target=servidor.serve_forever, daemon=True)
            t.start()
            try:
                enviar(dict(ambiente, porta=servidor.server_port,
                            ferramentas=bool(shutil.which("lean") and shutil.which("lake"))))
                sys.stdin.readline()
            finally:
                servidor.shutdown()
                t.join()
                enviar(chamadas)


def reabrir(args):
    c, ambiente = modulos(args.fonte)
    e = c.reabrir(args.reabrir)
    enviar(dict(ambiente, estudo=e["id"], recibo=c.recibo(e)["id"], apresentacao=e["apresentacao"]))


def comando(args):
    cmd = [args.python, "-I", "-B", "-X", "utf8", str(Path(__file__).resolve())]
    if args.fonte:
        cmd += ["--fonte", str(args.fonte.resolve())]
    return cmd


@contextmanager
def local(args, modo, resumo, controle):
    with subprocess.Popen(comando(args) + ["--modo", modo], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, encoding="utf-8") as processo:
        if modo == "cruzada":
            processo.stdin.write(json.dumps(controle) + "\n")
            processo.stdin.flush()
        info = json.loads(processo.stdout.readline())
        resumo["servidor"] = info
        try:
            yield "http://127.0.0.1:" + str(info["porta"])
        finally:
            if processo.poll() is None:
                processo.stdin.write("\n")
                processo.stdin.flush()
                resumo["injecoes"] = json.loads(processo.stdout.readline())
                exigir(processo.wait(timeout=60) == 0, "Servidor interrompido")


class Painel:
    def __init__(self, browser, args, url, dados):
        self.args, self.dados = args, dados
        pagina = self.pagina = browser.new_page(accept_downloads=True, locale="pt-BR",
                                                viewport=dict(width=1366, height=970))
        pagina.set_default_timeout(45000)
        self.loc = pagina.locator

        def interceptar(rota):
            req = rota.request
            if not req.url.startswith((url + "/", "data:", "blob:")):
                dados["erros"].append("Chamada externa bloqueada")
                return rota.abort()
            if req.url.endswith("/api/executar"):
                dados["execucoes"].append(req.post_data_json)
            rota.continue_()

        pagina.route("**/*", interceptar)
        pagina.on("pageerror", lambda e: dados["erros"].append(str(e)[:220]))
        print("  Abrindo painel", flush=True)
        with pagina.expect_response(lambda r: r.url.endswith("/api/status"), timeout=120000) as status:
            pagina.goto(url, wait_until="domcontentloaded", timeout=120000)
        metadados = status.value.json()
        exigir(metadados["lean"] == dados["servidor"]["ferramentas"], metadados)
        exigir(metadados["versao"] == self.loc(".version").inner_text(), "Versão do painel")
        if dados["modo"] == "ausente":
            exigir(not metadados["lean"], "Ferramenta presente no cenário de ausência")
        elif not args.rapido:
            exigir(metadados["lean"], "Lean e Lake exigidos para a bateria integral")

    def botao(self, acao, valor=None):
        valor = "" if valor is None else f'[data-v="{valor}"]'
        return self.loc(f'[data-a="{acao}"]' + valor).first

    def obter(self, endpoint, acao):
        from playwright.sync_api import expect
        inicio = time.monotonic()
        with self.pagina.expect_response(lambda r: r.url.endswith("/api/" + endpoint),
                                         timeout=480000) as captura:
            acao()
        res = captura.value
        corpo = res.body()
        if not res.ok:
            raise AssertionError(corpo.decode("utf-8", "replace")[:500])
        if endpoint == "executar":
            self.dados.setdefault("respostas", []).append(dict(
                codificacao=res.headers.get("content-encoding", "identity"),
                bytes_transferidos=int(res.headers["content-length"]), bytes_json=len(corpo)))
        expect(self.loc("#send")).to_be_enabled(timeout=45000)
        print(" ", endpoint, round(time.monotonic()-inicio, 2), "s", flush=True)
        return json.loads(corpo)

    def escrever(self, texto):
        self.loc("#text").fill(texto)
        self.loc("#send").click()

    def aba(self, indice):
        if indice==4:
            self.loc('#tabs [data-a=compare]').click()
        else:
            self.botao("tab", ("result","book","risks","proof")[indice]).click()

    def executar(self, teto, formal):
        self.botao("new").click()
        n = len(self.dados["execucoes"])
        q = self.obter("propor", lambda: self.escrever(
            "Teste as 3 ações de menor volatilidade em 20 pregões, com lucro positivo, todo mês."))
        exigir(q["proposta"]["estado"] == "ESCLARECER" and q["plano"] is None and
               self.loc("[data-a=run]").count() == 0, "Execução disponível antes da resolução")
        inicial = self.obter("propor", self.botao("teto", 75 - teto).click)["plano"]
        revisao = self.obter("propor", lambda: self.escrever(f"Troque o teto para {teto}% por ação."))["plano"]
        exigir(revisao["politicas"]["limite_pb"] == teto * 100, "Correção ignorada")
        exigir(revisao["politicas"]["caixa"] == "RESIDUAL", "Política de caixa")
        plano = self.obter("propor", self.botao("universo").click)["plano"]
        exigir(plano["politicas"]["universo"] == ["SIMA3", "SIMB3"], plano["politicas"]["universo"])
        exigir(plano["ir"] == revisao["ir"], "Recorte alterou a regra")
        ids = [x["id"] for x in (inicial, revisao, plano)]
        exigir(len(set(ids)) == 3 and self.botao("run").get_attribute("data-v") == ids[-1], ids)
        exigir(len(self.dados["execucoes"]) == n, "Simulação prematura")
        caixa = self.loc("#lean")
        if self.dados["modo"] == "ausente":
            exigir("indisponível" in self.loc(".confirmbar").inner_text(), "Ausência de Lean não sinalizada")
        if formal:
            caixa.check()
        elif caixa.is_enabled():
            caixa.uncheck()
        inicio = time.monotonic()
        e = self.obter("executar", self.botao("run").click)
        duracao = time.monotonic() - inicio
        exigir(self.dados["execucoes"][n:] == [dict(confirmado=plano["id"], lean=formal)], "Envio incorreto")
        exigir(e["plano"]["id"] == plano["id"], "Resposta de outro plano")
        exigir(e["resumo"]["final_cent"] == {35: 9345613, 40: 9232718}[teto], "Resultado alterado")
        registro = dict(id=e["id"], teto=teto, plano_inicial_corrigido_recortado=ids, antes_de_confirmar=0,
                        segundos=duracao, lean=e["lean"]["estado"], detalhe_lean=e["lean"]["detalhe"][:350],
                        garantias=e["garantias"]["estado"], referencia=e["controles"]["referencia"]["estado"],
                        conclusao=e["conclusao"], apresentacao=e["apresentacao"], final_cent=e["resumo"]["final_cent"])
        self.dados["resultados"].append(registro)
        self.conferir(e, registro)
        self.exportar(e, registro)
        return e

    def conferir(self, e, registro):
        partes = {}
        for nome, seletor in (("cabecalho", "#head"), ("chat", "#talk .chat:last-child"), ("auditoria", "#body")):
            if nome=="chat":
                self.botao("tab","talk").click()
            elif nome=="auditoria":
                self.aba(3)
            else:
                self.loc("#head summary").click()
            item = self.loc(f'{seletor} .situacao[data-estudo="{e["id"]}"]')
            item.wait_for(state="visible")
            texto = " ".join(item.inner_text().split())
            for campo in ("geral", "lean", "publicacao", "referencia", "detalhe", "proximo"):
                valor = e["apresentacao"][campo]
                exigir(valor and " ".join(valor.split()) in texto, (nome, campo, texto))
            partes[nome] = texto
        registro["telas"] = partes
        exigir(len(set(partes.values())) == 1, "Conclusões inconsistentes")
        self.pagina.screenshot(path=str(self.args.saida / f'{self.dados["modo"]}-{registro["teto"]}.png'))
        self.aba(0)
        exigir("03/03/2025" in self.loc("#body").inner_text(), "Último sinal sem data")

    def exportar(self, e, registro):
        with self.pagina.expect_download(timeout=60000) as dl:
            self.botao("export").click()
        exigir(dl.value.suggested_filename == "Quantirect-" + e["id"][:12] + ".zip", "Nome de outro estudo")
        falha = dl.value.failure()
        exigir(not falha, f"O navegador não concluiu o download. {falha}")
        arquivo = dl.value.path()
        with ZipFile(arquivo) as z:
            original = json.loads(z.read("estudo.json"))
            recibo = json.loads(z.read("recibo.json"))
        exigir(original["id"] == e["id"] and original["apresentacao"] == e["apresentacao"], "ZIP de outro estudo")
        saida = subprocess.check_output(comando(self.args) + ["--reabrir", str(arquivo)], timeout=180)
        leitura = json.loads(saida)
        exigir(leitura["pid"] != self.dados["servidor"]["pid"], "Reabertura no mesmo processo")
        exigir(leitura["modulos"] == self.dados["servidor"]["modulos"], "Reabertura em outra instalação")
        exigir(leitura["estudo"] == e["id"] and leitura["recibo"] == recibo["id"] and
               leitura["apresentacao"] == e["apresentacao"], "Divergência após reabrir")
        registro["download"] = dict(sha256=hashlib.sha256(arquivo.read_bytes()).hexdigest(), **leitura)

    def consultar(self, e, teto):
        self.botao("tab","talk").click()
        for pergunta, marcadores in [
            ("O que ocorreu em 04/03/2024?", ["04/03/2024", "100.367,19" if teto == 35 else "100.410,38"]),
            ("Qual foi o último sinal?", ["03/03/2025", "SIMA3", "SIMB3", f"{teto},00%"]),
            ("O que foi verificado?", [e["apresentacao"]["geral"], e["apresentacao"]["lean"]]),
        ]:
            resposta = self.obter("consultar", lambda: self.escrever(pergunta))
            exigir(resposta["estudo"] == e["id"], "Consulta sobre estudo inativo")
            exigir(all(m in resposta["resposta"] for m in marcadores), resposta)
            texto = self.loc("#talk .chat").last.inner_text()
            exigir(" ".join(resposta["resposta"].split()) in " ".join(texto.split()) and e["id"][:12] in texto,
                   texto)
            self.dados["consultas"].append(dict(pergunta=pergunta, **resposta))

    def comparar(self, a, b, impacto):
        self.aba(4)
        self.botao("selectother").click()
        d = self.obter("comparar", self.botao("other", b["id"]).click)
        exigir(d["estudo"] == a["id"] and d["segundo"] == b["id"], "Comparação com outro par")
        exigir(d["final"]["impacto_cent"] == impacto and d["primeiro_nav"]["dia"] == "2024-03-04", d["final"])
        texto = self.loc("#body").inner_text()
        exigir(a["id"][:12] in texto and b["id"][:12] in texto and "04/03/2024" in texto, texto)
        self.dados["comparacoes"].append(dict(base=a["id"], segundo=b["id"], final=d["final"],
                                             primeira=d["primeiro_nav"]))
        self.botao("second").click()
        exigir(self.loc("#head .situacao").get_attribute("data-estudo") == b["id"], "Alternância incorreta")
        self.botao("tab","talk").click()
        exigir(self.loc("#talk .situacao").last.get_attribute("data-estudo") == b["id"] and
               self.loc(f'#talk .situacao:not([data-estudo="{b["id"]}"])').count()==0,
               "Chat de outro estudo")


def validar(dados):
    modo = dados["modo"]
    exigir(not dados["erros"], dados["erros"])
    falha = modo in ("peso", "referencia", "cruzada", "recusa")
    exigir(len(dados["injecoes"]) == int(falha), "Injeção ausente ou repetida")
    for x, req in zip(dados["resultados"], dados["execucoes"], strict=True):
        exigir((x["conclusao"] == "DIVERGENTE") == falha, x["conclusao"])
        if modo == "recusa":
            exigir(x["lean"] == "FALHOU" and "SIMB3" in x["detalhe_lean"], x["detalhe_lean"])
        elif modo == "cruzada":
            exigir(x["lean"] == "FALHOU" and x["id"] != dados["injecoes"][0]["origem"], x["lean"])
        elif req["lean"] and modo != "ausente":
            exigir(x["lean"] == "PASSOU", x["detalhe_lean"])
        else:
            exigir(x["lean"] == "NAO_EXECUTADO", x["lean"])
        if modo == "peso":
            exigir(x["garantias"] == "FALHOU" and "Lean recusou" not in x["telas"]["cabecalho"], x["garantias"])
        elif not falha and req["lean"] and modo != "ausente":
            exigir(x["garantias"] == "PASSOU", x["garantias"])
        exigir(x["referencia"] == ("FALHOU" if modo == "referencia" else "PASSOU"), x["referencia"])
        if modo in ("peso", "referencia"):
            dia = dados["injecoes"][0]["dia"]
            exigir(any(d in x["apresentacao"]["detalhe"] for d in (dia, "/".join(reversed(dia.split("-"))))),
                   x["apresentacao"])


def testar(args):
    from playwright.sync_api import sync_playwright
    args.saida.mkdir(parents=True, exist_ok=True)
    resultado = args.saida / "fluxo.json"
    exigir(not resultado.exists(), "Escolha uma nova saída para preservar a execução anterior")
    modos = ["normal", "ausente", "peso", "referencia"]
    if not args.rapido:
        modos.extend(["recusa", "cruzada"])
    rel = dict(estado="EM_CURSO", escopo="PARCIAL_SEM_LEAN" if args.rapido else "INTEGRAL", cenarios={})
    controle = None
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-proxy-server"],executable_path=os.getenv("CRIVO_CHROME"))
        rel["chromium"] = browser.version
        try:
            for modo in modos:
                print("Fluxo", modo, flush=True)
                dados = rel["cenarios"][modo] = dict(modo=modo, erros=[], execucoes=[], resultados=[],
                                                     comparacoes=[], consultas=[])
                with local(args, modo, dados, controle) as url:
                    p = Painel(browser, args, url, dados)
                    try:
                        teto = 40 if modo == "cruzada" else 35
                        a = p.executar(teto, not args.rapido or modo == "ausente")
                        p.consultar(a, teto)
                        if modo == "normal":
                            controle = dict(id=a["id"], lean=a["lean"])
                            b = p.executar(40, False)
                            p.consultar(b, 40)
                            p.comparar(b, a, 112895)
                            p.consultar(a, 35)
                            p.comparar(a, b, -112895)
                            p.consultar(b, 40)
                    finally:
                        p.pagina.close()
                validar(dados)
                dados["estado"] = "PASSOU"
                resultado.write_text(json.dumps(rel, indent=2, ensure_ascii=False), encoding="utf-8")
            rel["estado"] = "PARCIAL" if args.rapido else "PASSOU"
        except Exception as exc:
            rel.update(estado="FALHOU", motivo=str(exc)[:500])
            raise
        finally:
            resultado.write_text(json.dumps(rel, indent=2, ensure_ascii=False), encoding="utf-8")
            browser.close()
    print(rel["estado"], resultado)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--python", default=sys.executable, help="Python do ambiente da roda instalada.")
    ap.add_argument("--fonte", type=Path, help="Raiz da fonte, quando o alvo não for a roda.")
    ap.add_argument("--saida", type=Path, default=Path("validacao-painel"))
    ap.add_argument("--rapido", action="store_true", help="Ensaio parcial sem Lean.")
    ap.add_argument("--modo", help=argparse.SUPPRESS)
    ap.add_argument("--reabrir", type=Path, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.modo:
        servir(args)
    elif args.reabrir:
        reabrir(args)
    else:
        testar(args)
