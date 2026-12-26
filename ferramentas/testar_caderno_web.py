"""Caderno local no Chromium com leitura de um estudo de teste e sem rede externa."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from crivoq import Auditor, exemplos
from crivoq.conversa import TETO
from tests.simulador import criar


def conferir(browser, url, largura, estudo):
    pagina = browser.new_page(viewport={"width": largura, "height": 780}, reduced_motion="reduce")
    erros = []
    chamadas = []
    pagina.on("pageerror", lambda e: erros.append(str(e)))

    def verificar(rota):
        req = rota.request
        if not req.url.startswith(url + "/"):
            erros.append("Requisição externa")
            return rota.abort()
        if req.method == "POST":
            chamadas.append(req.url.split("/api/")[-1])
        rota.continue_()

    pagina.route("**/*", verificar)
    pagina.goto(url)
    el = pagina.locator
    campo = el("#text")

    def caderno():
        expect(el("#send")).to_be_enabled(timeout=30000)
        if largura < 850:
            el("#toggle").click()
        el("#caderno").click()
        expect(el("#notebookItems")).not_to_have_text("Consultando o caderno…")
        assert el("#dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1")

    def salvar(titulo):
        caderno()
        el("#noteTitle").fill(titulo)
        el("#noteTitle").press("Enter")
        expect(el("#dialog")).not_to_be_visible()

    def retomar(titulo):
        pagina.reload()
        caderno()
        aba = el(".notebookEntry").filter(has_text=titulo)
        aba.locator("[data-a=retomar]").first.click()
        expect(el("#talk")).to_contain_text("Conversa retomada localmente")
        expect(el("#mode")).to_have_text("Português local")
        expect(el("[data-a=run]")).to_have_count(0)

    campo.fill("Quais bases estão disponíveis?")
    campo.press("Enter")
    expect(el("#talk")).to_contain_text("Ibovespa")
    campo.fill(TETO)
    campo.press("Enter")
    expect(el('#review [data-a=teto]')).to_have_count(2)
    campo.fill("40% e saldo em caixa")
    salvar("Volatilidade")
    retomar("Volatilidade")
    expect(el("#talk")).to_contain_text("Ibovespa")
    expect(campo).to_have_value("40% e saldo em caixa")
    campo.press("Enter")
    expect(el(".plan")).to_contain_text("40,00%")
    el('[data-a="universo"]').click()
    expect(el(".plan")).to_contain_text("SIMA3, SIMB3")
    salvar("Recorte")
    retomar("Recorte")
    el("[data-a=reopen]").click()
    expect(el(".plan")).to_contain_text("SIMA3, SIMB3")
    campo.fill("Mantenha o resto, mas altere o limite para 35%.")
    campo.press("Enter")
    expect(el(".plan")).to_contain_text("35,00%")
    expect(el(".plan")).not_to_contain_text("SIMC3")
    if largura < 850:
        el("#toggle").click()
    el('#hist').click()
    el('#matches [data-a=open][data-v="'+estudo+'"]').first.click()
    expect(el("#plot")).to_be_visible(timeout=25000)
    el('#tabs [data-v=talk]').click()
    campo.fill("Qual foi o saldo final?")
    campo.press("Enter")
    expect(el("#talk .assistant").last.locator(".evidence")).to_be_visible(timeout=30000)
    salvar("Análise do saldo")
    retomar("Análise do saldo")
    expect(el("#talk")).to_contain_text("Qual foi o saldo final?")
    expect(el("#talk .assistant").last.locator(".evidence")).to_be_visible(timeout=30000)
    caderno()
    aba = el(".notebookEntry").filter(has_text="Análise do saldo")
    aba.locator("[data-a=excluir-conversa]").click()
    el("#deleteNote").click()
    expect(el("#notebookItems")).to_contain_text("Recorte")
    expect(aba).to_have_count(0)
    assert not set(chamadas).intersection(("executar","autorizar","assistir","asof/executar"))
    assert not erros, erros
    pagina.close()
    print("OK", largura, "rascunho, correção, recorte, leitura e exclusão.")


def principal():
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        app = Auditor(tmp, lean=False)
        plano = app.preparar(exemplos()[4]["texto"])
        estudo = app.executar(plano, confirmado=plano["id"], lean=False)
        elo = app.diario.verificar()
        with criar(tmp) as servidor, ExitStack() as fim:
            worker = Thread(target=servidor.serve_forever, daemon=True)
            worker.start()
            fim.callback(worker.join)
            fim.callback(servidor.shutdown)
            browser = pw.chromium.launch()
            fim.callback(browser.close)
            for largura in (1366,320):
                conferir(browser, "http://127.0.0.1:"+str(servidor.server_port), largura, estudo["id"])
        assert app.obter(estudo["id"]) == estudo and app.diario.verificar() != elo
        assert (Path(tmp)/"caderno.sqlite3").exists()


if __name__ == "__main__":
    principal()
