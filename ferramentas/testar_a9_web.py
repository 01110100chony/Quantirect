"""Retomada, edição e consentimento no painel. Apenas loopback e simulador."""
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from crivoq.conversa import TETO
from ferramentas.testar_inteligencia_web import pagina, selecionar, enviar, acao, dimensoes
from tests.simulador import criar


def pesquisa(page, posts, rede):
    el = page.locator
    selecionar(page)
    campo = el("#text")
    campo.fill("covariância")
    for _ in range(2):
        acao(page, "research").click()
    expect(campo).to_have_value("Pesquise sobre covariância")
    campo.press("Enter")
    termo = el("#webTerm")
    expect(termo).to_have_value("covariância")
    el('[name=webSource][value=ipea]').uncheck()
    el("#webLang").select_option("en")
    termo.fill("   ")
    acao(page, "lookup").click()
    expect(el("#searchError")).not_to_be_empty()
    assert "pesquisar" not in posts
    termo.fill("covariância?")
    with page.expect_response("**/api/pesquisar") as rejeitada:
        acao(page, "lookup").click()
    assert rejeitada.value.status == 400 and rejeitada.value.json()["campo"] == "termo"
    expect(termo).to_be_focused()
    expect(termo).to_have_value("covariância?")
    expect(termo).to_have_attribute("aria-invalid", "true")
    expect(el("#webLang")).to_have_value("en")
    expect(el("[name=webSource]:checked")).to_have_count(1)
    expect(el("#searchError")).not_to_be_empty()
    rede.assert_not_called()
    termo.fill("covariance")
    expect(el("#searchError")).to_be_empty()
    with page.expect_response("**/api/pesquisar") as pesquisa:
        acao(page, "lookup").click()
    assert pesquisa.value.ok
    rede.assert_called_once_with("covariance", "en", simulado=True)
    expect(acao(page, "authorize")).to_be_visible()
    assert posts == ["assistir", "pesquisar", "pesquisar"]
    acao(page, "cancel").click()
    expect(campo).to_have_value("Pesquise sobre covariância")
    expect(el("#send")).to_be_enabled()
    dimensoes(page)


def retomada(page, posts, largura):
    el = page.locator

    def caderno():
        if largura < 850:
            el("#toggle").click()
        el("#caderno").click()
        expect(el("#notebookItems")).not_to_have_text("Consultando o caderno…")

    def propor(texto):
        with page.expect_response("**/api/propor") as resposta:
            enviar(page, texto)
        expect(el("#send")).to_be_enabled()
        return resposta.value.json()

    assert propor("O que é covariância?")["guia"]["tema"] == "covariancia"
    assert el("#talk .assistant").last.bounding_box()["y"] >= -1
    caderno()
    titulo = f"Covariância em {largura}"
    el("#noteTitle").fill(titulo)
    el("#noteTitle").press("Enter")
    expect(el("#dialog")).not_to_be_visible()
    assert propor("Teste Ciclo em LTN com alvo de 60% e limite de 70%.")["plano"]
    caderno()
    el(".notebookEntry").filter(has_text=titulo).locator("[data-a=retomar]").click()
    expect(el("#talk")).to_contain_text("Conversa retomada")
    expect(el("[data-a=run]")).to_have_count(0)
    guia = propor("Como se calcula?")["guia"]
    assert (guia["tema"], guia["foco"]) == ("covariancia", "calculo")
    assert posts[-2:] == ["abrir", "propor"]
    assert not propor(TETO)["plano"]
    campo = el("#text")
    campo.fill("Meu limite é outro")
    expect(acao(page, "teto")).to_be_disabled()
    expect(campo).to_have_value("Meu limite é outro")
    campo.fill("")
    acao(page, "teto", 35).click()
    expect(el(".plan")).to_contain_text("35,00%")
    assert propor("O que é momentum?")["guia"]["tema"] == "momentum"
    campo.fill("Não apague meu texto")
    expect(acao(page, "reopen")).to_be_disabled()
    expect(el("[data-a=run]")).to_have_count(0)
    campo.fill("")
    acao(page, "reopen").click()
    expect(el(".plan")).to_contain_text("35,00%")
    assert not set(posts).intersection(("assistir", "autorizar", "executar"))
    dimensoes(page)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, criar(tmp) as servidor, sync_playwright() as pw, ExitStack() as fim:
        worker = Thread(target=servidor.serve_forever, daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(servidor.shutdown)
        browser = pw.chromium.launch()
        fim.callback(browser.close)
        url = f"http://127.0.0.1:{servidor.server_port}"
        for largura in (320, 390, 1366):
            erros = []
            page, posts = pagina(browser, url, erros, largura, 520 if largura == 320 else 800)
            retomada(page, posts, largura)
            page.close()
            page, posts = pagina(browser, url, erros, largura, 800)
            with patch("crivoq.inteligencia.pesquisa.consultar", return_value=[]) as rede:
                pesquisa(page, posts, rede)
            assert not erros and not set(posts).intersection(("autorizar", "executar")), erros
            page.close()
            print("OK", largura, "retomada, rascunho, leitura, pesquisa e cancelamento", flush=True)
