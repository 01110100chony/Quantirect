"""Da dúvida à revisão e às evidências do estudo. Chromium no loopback."""
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from ferramentas.testar_inteligencia_web import pagina, selecionar, autorizar, acao, dimensoes
from tests.simulador import criar


def conferir(browser, url, simulado):
    erros = []
    page, posts = pagina(browser, url, erros, 390 if simulado else 1366, 800)
    campo = page.locator("#text")

    def enviar(texto="", rota="propor", local=False):
        if texto:
            campo.fill(texto)
        if simulado and not local:
            campo.press("Enter")
            return autorizar(page)
        with page.expect_response("**/api/" + ("assistir" if simulado else rota)) as resp:
            campo.press("Enter")
        expect(page.locator("#send")).to_be_enabled()
        return resp.value.json()

    if simulado:
        selecionar(page)
    assert enviar("ola",local=True)["guia"]["tema"] == "inicio"
    expect(page.locator("#talk")).to_contain_text("Olá!")
    assert "autorizar" not in posts
    assert enviar("ola, me explique oque eh momentum?")["guia"]["tema"] == "momentum"
    expect(page.locator("#talk")).to_contain_text("10,00%")
    assert not page.locator("[data-a=run]").count()
    dimensoes(page)
    campo.fill("rascunho meu")
    acao(page,"askGuide","Como se calcula?").click()
    acao(page,"replaceGuide").click()
    expect(campo).to_have_value("Como se calcula?")
    assert "÷" in enviar()["resposta"]
    acao(page,"askGuide","Me dá um exemplo?").click()
    assert "segunda" in enviar()["resposta"]
    acao(page,"askGuide","Como testar isso?").click()
    guia = enviar()["guia"]
    expect(page.locator(".idea")).to_have_text(guia["rascunho"])
    dimensoes(page)
    acao(page,"editIdea").click()
    expect(campo).to_have_value(guia["rascunho"])
    assert "executar" not in posts and posts.count("autorizar") == (4 if simulado else 0)
    plano = enviar(guia["rascunho"].replace("20 pregões","42 pregões"))["plano"]
    assert plano["ir"]["rank"] == dict(op="momentum",n=42)
    assert "executar" not in posts
    page.locator("#lean").uncheck()
    with page.expect_response("**/api/executar") as resp:
        acao(page,"run").click()
    expect(page.locator("#plot")).to_be_visible()
    estudo = resp.value.json()
    assert estudo["plano"]["id"] == plano["id"]
    acao(page,"tab","talk").click()
    r = enviar("O que é drawdown?", "consultar")
    assert not r["referencias"] and r["memoria"] == estudo["economia"]
    acao(page,"askGuide","Quando foi a maior queda e o que aconteceu naquele pregão?").click()
    q = enviar(rota="consultar")
    assert q["referencias"] and q["memoria"] == estudo["economia"]
    assert posts.count("executar") == 1
    dimensoes(page)
    assert not erros, erros
    page.close()
    print("OK", "simulado" if simulado else "local", "saudação, cálculo, exemplo, edição, confirmação e evidências", flush=True)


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
