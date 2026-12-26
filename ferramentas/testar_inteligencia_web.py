"""Ponta a ponta no loopback. O provedor de tests/simulador.py nunca usa a rede."""
import csv
import json
import os
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from crivoq import Auditor, reabrir
from crivoq.contratos import validar
from crivoq.inteligencia.azure import Falha
from ferramentas.testar_interface import TAMANHOS, acao, dimensoes, registrar
from tests.simulador import Simulador, criar


def pagina(browser, url, erros, largura, altura, escala=1):
    page = browser.new_page(viewport=dict(width=largura, height=altura), reduced_motion="reduce",
                            device_scale_factor=escala, accept_downloads=True, locale="pt-BR")
    page.set_default_timeout(90000)
    page.on("pageerror", lambda erro: erros.append(str(erro)))
    posts = []

    def interceptar(route):
        r = route.request
        if not r.url.startswith((url + "/", "data:", "blob:")):
            erros.append("Tentativa de rede externa")
            return route.abort()
        if r.method == "POST":
            posts.append(r.url.split("/")[-1])
        route.continue_()

    page.route("**/*", interceptar)
    with page.expect_response("**/api/status") as status:
        page.goto(url)
    assert status.value.json()["inteligencia"]["simulado"] is True
    expect(page.locator("#mode")).to_have_text("Português local")
    return page, posts


def enviar(page, texto):
    campo = page.locator("#text")
    campo.fill(texto)
    campo.press("Enter")


def selecionar(page):
    page.locator("#mode").press("Enter")
    expect(page.locator("#modal")).to_contain_text("Simulado")
    acao(page, "azure").press("Enter")
    expect(page.locator("#mode")).to_contain_text("Simulado")


def previa(page):
    expect(page.locator("#scopeTitle")).to_be_focused()
    assert not page.locator("#pending, canvas, [data-a=run]").count()
    dimensoes(page)


def autorizar(page):
    for i in range(8):
        previa(page)
        with page.expect_response("**/api/autorizar") as resposta:
            acao(page, "authorize").press("Enter")
        result = resposta.value.json()
        assert resposta.value.ok and not result.get("falha"), result
        if "consentimento" not in result:
            expect(page.locator("#send")).to_be_enabled()
            dimensoes(page)
            return result
        assert result["previa"]["resultados"] and "plano" not in result
        expect(page.locator(".permission")).to_contain_text("Resultados a compartilhar")
    raise AssertionError("Excesso de rodadas")


def larguras(browser, url, erros):
    # Refluxo e densidade de 1366 × 768 com zoom de 200%, além das larguras nominais.
    for w, h, scale in [(*size, 1) for size in TAMANHOS] + [(683, 384, 2)]:
        page, posts = pagina(browser, url, erros, w, h, scale)
        selecionar(page)
        enviar(page, "Teste Ciclo em LTN com alvo de 60% e limite de 70%.")
        previa(page)
        assert posts == ["assistir"]
        with page.expect_response("**/api/cancelar"):
            page.keyboard.press("Escape")
        expect(page.locator("#send")).to_be_enabled()
        assert "autorizar" not in posts
        page.locator("#text").press("Enter")
        result = autorizar(page)
        expect(acao(page, "run")).to_have_attribute("data-v", result["plano"]["id"])
        page.locator(".intent > summary").press("Enter")
        expect(page.locator(".intent")).to_contain_text("pedido")
        dimensoes(page)
        acao(page, "rule").press("Enter")
        expect(page.locator("#modal")).to_contain_text("PREFIXADO_LONGO")
        dimensoes(page)
        page.keyboard.press("Escape")
        if scale == 2:
            # Zoom visual de 200% no Chromium, independente do refluxo.
            cdp = page.context.new_cdp_session(page)
            cdp.send("Emulation.setPageScaleFactor", {"pageScaleFactor": 2})
            assert page.evaluate("visualViewport.scale") == 2
            page.locator("#text").press("Tab")
        with page.expect_response("**/api/cancelar"):
            page.locator("#text").fill("Altere o custo para 4 pb.")
        assert not acao(page, "run").count()
        assert "executar" not in posts and not erros, erros
        page.close()
        print("Consentimento, teclado, revisão e movimento reduzido", w, h, scale, flush=True)


def fluxo(browser, url, erros):
    page, posts = pagina(browser, url, erros, 1366, 900)
    talk = page.locator("#talk")
    enviar(page, "O que o Quantirect consegue testar?")
    expect(talk).to_contain_text("Ibovespa")
    assert posts == ["propor"]
    selecionar(page)
    page.locator("#mode").click()
    acao(page, "probe").click()
    previa(page)
    with patch.object(Simulador, "chamar", side_effect=Falha("429")) as sim:
        acao(page, "authorize").click()
        expect(page.locator(".permission [role=alert]")).to_contain_text("429")
        expect(page.locator(".permission")).to_contain_text("Reserva acumulada")
        assert sim.call_count == 1
    teste = autorizar(page)
    assert teste["recibo"]["chamadas"] == 2

    # Resposta válida atrasada após cancelamento. O navegador não volta à prévia.
    pendentes = []
    page.route("**/api/autorizar", lambda rota: pendentes.append(rota), times=1)
    enviar(page, "Quais bases de dados estão disponíveis?")
    previa(page)
    acao(page, "authorize").click()
    expect(page.locator("#pending")).to_be_visible()
    rota = pendentes.pop()
    resposta = rota.fetch(headers={**rota.request.headers, "connection":"close"})
    assert resposta.ok
    with page.expect_response("**/api/cancelar"):
        acao(page, "cancel").click()
    with page.expect_response("**/api/autorizar"):
        rota.fulfill(response=resposta)
    assert not page.locator(".permission, [data-a=run]").count()
    expect(page.locator("#review")).to_contain_text("interrompida")
    page.locator("#text").press("Enter")
    q = autorizar(page)
    assert q["referencias"] and q["recibo"]["ferramentas"]
    expect(talk.locator(".assistant").last).to_contain_text("Ibovespa")

    # Teto, recorte e revisão assistida, sem executar o rascunho.
    acao(page, "new").click()
    acao(page, "ideas").click()
    acao(page, "prompt", 11).click()
    page.locator("#text").press("Enter")
    assert autorizar(page)["proposta"]["estado"] == "ESCLARECER"
    acao(page, "teto", 40).click()
    base = autorizar(page)
    acao(page, "universo").click()
    recorte = autorizar(page)
    assert len(recorte["plano"]["politicas"]["universo"]) == 2
    enviar(page, "Mantenha o resto, mas altere o limite para 35%.")
    mudanca = autorizar(page)
    assert mudanca["plano"]["dados"] == recorte["plano"]["dados"]
    assert mudanca["plano"]["politicas"]["limite_pb"] == 3500
    assert len({r["plano"]["id"] for r in [base, recorte, mudanca]}) == 3
    expect(page.locator(".plan .pos")).to_contain_text("35")
    assert "executar" not in posts

    acao(page, "new").click()
    acao(page, "prompt", 0).click()
    page.locator("#text").press("Enter")
    plano = autorizar(page)["plano"]
    page.locator("#lean").uncheck()
    with page.expect_response("**/api/executar") as recebido:
        acao(page, "run").evaluate("b=>{b.click();b.click()}")
    e = recebido.value.json()
    assert posts.count("executar") == 1 and e["plano"]["id"] == plano["id"]
    assert e["resumo"]["final_cent"] == 19172109
    expect(page.locator("#plot")).to_be_visible()
    acao(page, "tab", "talk").click()
    total = len(posts)
    acao(page, "insight", 1).click()
    expect(page.locator("#text")).to_have_value("Quando foi a maior queda e em quanto tempo se recuperou?")
    assert len(posts) == total
    page.locator("#text").press("Enter")
    q = autorizar(page)
    assert q["recibo"]["ferramentas"][0]["temas"] == ["maior_queda"]
    resposta = talk.locator(".assistant").last
    expect(resposta).to_contain_text("Maior queda")
    expect(resposta.locator(".receipt")).to_contain_text("Chamada 2")
    dias = [r["dia"] for r in q["referencias"] if r.get("dia")]
    assert len(dias) >= 2 and posts.count("executar") == 1
    resposta.locator("[data-a=day]").first.click()
    expect(page.locator("#body")).to_contain_text("/".join(reversed(dias[0].split("-"))))
    acao(page, "tab", "talk").click()
    enviar(page, "Por que o Ciclo recebeu RETER mesmo tendo ganho?")
    q = autorizar(page)
    assert q["estudo"] == e["id"] and q["memoria"] == e["economia"]
    assert all(r["estudo"] == e["id"] for r in q["referencias"])
    resposta = talk.locator(".assistant").last
    expect(resposta).to_contain_text("RETER")
    resposta.locator(".evidence > summary").click()
    expect(resposta).to_contain_text("resumo.final_cent")
    resposta.locator("[data-a=tab][data-v=proof]").click()
    expect(page.locator("#body")).to_contain_text(e["id"])
    acao(page, "tab", "talk").click()
    enviar(page, "Por que em 29/11/2019?")
    assert "108.067,95" in autorizar(page)["resposta"]
    acao(page, "day", "2019-11-29").click()
    expect(page.locator("#body")).to_contain_text("28/11/2019")
    with page.expect_download() as zip_file:
        acao(page, "export").click()
    assert reabrir(zip_file.value.path())["memoria"] == e["memoria"]
    acao(page, "tab", "result").click()
    acao(page, "calendar").click()
    alternativa = autorizar(page)["plano"]
    page.locator("#lean").uncheck()
    with page.expect_response("**/api/executar") as recebido:
        acao(page, "run").click()
    assert recebido.value.json()["plano"]["id"] == alternativa["id"]
    expect(page.locator("#body")).to_contain_text("Só a agenda de decisão")
    acao(page, "pair").click()
    enviar(page, "Compare os calendários.")
    assert "10.750,17" in autorizar(page)["resposta"]
    page.locator("#tabs [data-a=compare]").click()
    with page.expect_download() as saldos:
        acao(page, "csv").click()
    arquivo = saldos.value.path()
    with arquivo.open(encoding="utf8") as stream:
        assert len(list(csv.DictReader(stream))) == len(e["memoria"]["saldos"])
    page.locator("#file").set_input_files(arquivo)
    expect(page.locator("#body")).to_contain_text("Somente saldos")
    acao(page, "pair").click()
    enviar(page, "Qual a causa da diferença?")
    previa(page)
    assert "dia,nav_cent" not in page.locator(".permission").text_content()
    assert "SOMENTE_SALDOS" in autorizar(page)["resposta"]
    page.locator("#mode").click()
    acao(page, "local").click()
    expect(page.locator("#mode")).to_have_text("Português local")
    antes = posts.count("autorizar")
    page.keyboard.press("Control+k")
    page.locator("#query").fill("ITR")
    page.locator("#matches [data-a=open]").first.click()
    acao(page, "asof").click()
    page.locator("#asof-corte").fill("2025-08-06")
    acao(page, "asof-inspecionar").click()
    with page.expect_download() as inspecao:
        acao(page, "asof-baixar").click()
    validar(json.loads(inspecao.value.path().read_bytes()), "crivo.asof.inspecao/1")
    page.keyboard.press("Escape")
    acao(page, "tab", "talk").click()
    enviar(page, "O que estava disponível em 06/08/2025?")
    expect(talk.locator(".assistant").last).to_contain_text("corte")
    assert posts.count("autorizar") == antes and not erros, erros
    page.close()
    print("Simulação, correção, evidências, calendários, CSV, AsOf, JSON e ZIP passaram.", flush=True)


def main():
    expect.set_options(timeout=90000)
    with TemporaryDirectory() as pasta, criar(pasta) as servidor, sync_playwright() as pw:
        registrar(Auditor(pasta, lean=False), "itr")
        thread = Thread(target=servidor.serve_forever, daemon=True)
        thread.start()
        browser = pw.chromium.launch(executable_path=os.getenv("CRIVO_CHROME"), args=["--no-proxy-server"])
        try:
            url = f"http://127.0.0.1:{servidor.server_port}"
            erros = []
            fluxo(browser, url, erros)
            larguras(browser, url, erros)
        finally:
            browser.close()
            servidor.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
