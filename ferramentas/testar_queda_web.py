"""Fluxo da maior queda ao experimento, em Chromium sem acesso externo."""
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from ferramentas.testar_inteligencia_web import pagina, selecionar, autorizar, acao
from tests.simulador import criar


def conferir(browser, url, simulado):
    erros = []
    page, posts = pagina(browser, url, erros, 1366, 800)
    campo = page.locator("#text")

    def enviar(rota):
        if simulado:
            campo.press("Enter")
            return autorizar(page)
        with page.expect_response("**/api/" + rota) as resp:
            campo.press("Enter")
        return resp.value.json()

    def executar():
        page.locator("#lean").uncheck()
        with page.expect_response("**/api/executar") as resp:
            acao(page, "run").click()
        expect(page.locator("#plot")).to_be_visible(timeout=60000)
        acao(page, "tab", "talk").click()
        return resp.value.json()

    if simulado:
        selecionar(page)
    acao(page, "prompt", 0).click()
    enviar("propor")
    estudo = executar()
    acao(page, "insight", 4).click()
    q = enviar("consultar")
    assert q["fundo"] == "2019-07-19" and "causa" in q["resposta"]
    expect(page.locator("#talk .assistant").last).to_contain_text("19/07/2019")
    acao(page, "recovery").click()
    r = enviar("consultar")
    assert r["memoria"] == estudo["economia"] and r["fundo"] == q["fundo"]
    assert "22/07/2019" in r["resposta"] and "uma sessão" in r["resposta"]
    acao(page, "experiment").click()
    expect(campo).to_have_value(r["sugestao"]["texto"])
    assert posts.count("executar") == 1 and not page.locator("[data-a=run]").count()
    campo.fill(r["sugestao"]["texto"].replace("3 pb","4 pb"))
    plano = enviar("propor")["plano"]
    assert plano["ir"] == dict(estudo["plano"]["ir"], custo=4)
    assert posts.count("executar") == 1
    assert executar()["plano"]["id"] == plano["id"]
    with page.expect_response("**/api/comparar") as resp:
        acao(page,"compareBase").click()
    assert resp.value.ok and posts.count("executar") == 2
    assert posts.count("autorizar") == (8 if simulado else 0)
    assert not erros, erros
    page.close()
    print("OK", "simulado" if simulado else "local", "queda, prazo, edição, revisão e comparação", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, criar(tmp) as servidor, sync_playwright() as pw, ExitStack() as fim:
        worker = Thread(target=servidor.serve_forever, daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(servidor.shutdown)
        browser = pw.chromium.launch()
        fim.callback(browser.close)
        for simulado in (False,True):
            conferir(browser, f"http://127.0.0.1:{servidor.server_port}", simulado)
