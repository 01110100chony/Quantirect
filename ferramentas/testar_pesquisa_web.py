"""Pesquisa pública e resposta livre no navegador, com rede externa simulada."""
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from crivoq.inteligencia.azure import Retorno, Uso
from crivoq.util import ler
from ferramentas.testar_inteligencia_web import pagina, selecionar, enviar, autorizar, acao, dimensoes
from tests.simulador import Simulador, criar


def responder(self, pedido):
    corpo = pedido.corpo
    assert "tools" not in corpo
    envio = ler(corpo["messages"][1]["content"])
    resposta = dict(tema="covariancia",foco="conceito",explicacao="Os retornos tendem a variar juntos.")
    if "fontes" in envio:
        assert len(envio["conversa"]) == 1 and "url" not in envio["fontes"][0]
        resposta["citacoes"] = ["F1"]
    return Retorno(Uso(180,35),final=resposta)


def conferir(browser, url, largura):
    erros = []
    page, posts = pagina(browser,url,erros,largura,800)
    selecionar(page)
    enviar(page,'Oque e "Covariancia" Em quant?')
    expect(page.locator(".webLookup")).to_be_visible()
    assert not posts.count("pesquisar")
    r = autorizar(page)
    assert r["guia"]["modelo"] and not r["referencias"]
    expect(page.locator("#talk")).to_contain_text("Explicação educativa")
    expect(page.locator("#talk")).to_contain_text("Os retornos tendem a variar juntos.")
    acao(page,"research").click()
    expect(page.locator("#text")).to_have_value("Pesquise sobre Covariância")
    page.locator("#text").press("Enter")
    expect(page.locator("#webTerm")).to_have_value("Covariância")
    assert not acao(page,"authorize").count() and not posts.count("pesquisar")
    page.locator("#webTerm").fill("covariance")
    page.locator("#webLang").select_option("en")
    dimensoes(page)
    with page.expect_response("**/api/pesquisar") as busca:
        acao(page,"lookup").click()
    assert busca.value.ok
    expect(page.locator(".permission")).to_contain_text("Trechos para enviar")
    expect(page.locator(".permission")).to_contain_text("Contexto enviado")
    assert posts.count("autorizar")==1 and posts.count("pesquisar")==1
    r = autorizar(page)
    assert not r["referencias"] and r["fontes"][0]["id"]=="F1"
    link=page.locator("#talk .publicSources a")
    expect(link).to_have_attribute("href","https://en.wikipedia.org/w/index.php?oldid=123")
    expect(link).to_have_attribute("rel","noopener noreferrer")
    expect(page.locator("#talk .publicSources")).to_contain_text("Covariance")
    enviar(page,"Pesquise sobre covariância")
    acao(page,"cancel").click()
    expect(page.locator("#send")).to_be_enabled()
    assert posts.count("pesquisar")==1 and posts.count("autorizar")==2
    assert not page.locator("[data-a=run]").count() and "executar" not in posts
    dimensoes(page)
    assert not erros,erros
    page.close()
    print("OK",largura,"conversa, termo editável, duas prévias, citações, cancelamento",flush=True)


if __name__=="__main__":
    fontes = [dict(id="F1",titulo="Covariance",trecho="A measure of joint variability.",
                   url="https://en.wikipedia.org/w/index.php?oldid=123")]
    with TemporaryDirectory() as tmp, criar(tmp) as servidor, sync_playwright() as pw, ExitStack() as fim:
        worker=Thread(target=servidor.serve_forever,daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(servidor.shutdown)
        browser=pw.chromium.launch()
        fim.callback(browser.close)
        with patch.object(Simulador,"chamar",responder), patch(
                "crivoq.inteligencia.pesquisa.consultar",return_value=fontes) as rede:
            for largura in (390,1366):
                conferir(browser,f"http://127.0.0.1:{servidor.server_port}",largura)
                rede.assert_called_with("covariance","en",simulado=True)
