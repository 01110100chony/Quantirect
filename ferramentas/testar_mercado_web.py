"""Mercado, gráfico e plano isolado. Chromium, loopback e série pública simulada."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from crivoq.servidor import criar
from ferramentas.testar_inteligencia_web import pagina, selecionar, enviar, acao, dimensoes
from tests.simulador import Simulador
from tests.test_mercado import amostra


def amostra_publica(p, *, simulado):
    assert simulado
    pontos = [dict(dia=f"2024-01-{i:02}", valor=20+i/10) for i in range(1,11)]
    return dict(**p, pontos=pontos, sha256="a"*64, obtido_em="2024-01-10T23:00:00Z", uso="Simulado")


def conferir(browser, url, largura):
    erros = []
    page, posts = pagina(browser, url, erros, largura, 780)
    page.set_default_timeout(16000)
    el = page.locator

    def abrir():
        if largura < 850:
            el("#toggle").click()
        el("#market").click()
        expect(el("#loadSeries")).to_be_visible()
        assert el("#dialog").evaluate("d=>d.scrollWidth<=d.clientWidth+1")

    with patch("crivoq.mercado.publico.buscar", side_effect=amostra_publica) as rede:
        abrir()
        el("#quoteCode").select_option("IPCA")
        expect(el("#loadSeries")).to_contain_text("api.bcb.gov.br")
        rede.assert_not_called()
        el("#loadSeries").click()
        expect(el("#marketData")).to_contain_text("IPCA mensal")
        plot=el(".marketPlot")
        plot.press("Home")
        expect(plot).to_have_attribute("aria-valuenow","1")
        expect(el("#marketData .quoteLine")).to_contain_text("01/01/2024")
        plot.press("ArrowRight")
        expect(plot).to_have_attribute("aria-valuenow","2")
        acao(page,"close").click()
        enviar(page,"Gráfico da Selic")
        expect(acao(page,"fetchSeries")).to_be_visible()
        acao(page,"cancel").click()
        expect(el("#send")).to_be_enabled()
        assert rede.call_count==1
        selecionar(page)
        enviar(page,"Mostre o gráfico de PETR4")
        expect(acao(page,"authorize")).to_be_visible()
        acao(page,"authorize").click()
        expect(el(".permission")).to_contain_text("brapi.dev")
        assert rede.call_count==1
        acao(page,"fetchSeries").click()
        expect(el("#talk .publicReport")).to_contain_text("PETR4")
        expect(el("#send")).to_be_enabled()
        assert rede.call_count==2 and posts.count("autorizar")==1 and "executar" not in posts
    abrir()
    el("#localTab").click()
    expect(el("#marketBasket")).to_be_visible()
    el("#marketCode").fill("TEST3")
    el("#marketCode").press("Enter")
    expect(el("#marketData")).to_contain_text("TEST3 · fechamento")
    expect(el("#marketData")).to_contain_text("abaixo do piso")
    assert el("#dialog").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
    el("#marketBasket").fill("AUXI4, TEST3")
    el("#useMarket").click()
    expect(el("#mode")).to_have_text("Português local")
    expect(el("#talk")).to_contain_text("AUXI4, TEST3")
    with page.expect_response("**/api/propor") as resp:
        el("#text").press("Enter")
    p=resp.value.json()["plano"]
    assert p["dados"]["origem"]["perfil"]=="mercado" and p["dados"]["universo"]==["AUXI4","TEST3"]
    expect(el("[data-a=universo]")).to_have_count(0)
    el("#lean").uncheck()
    with page.expect_response("**/api/executar") as resp:
        acao(page,"run").click()
    e=resp.value.json()
    assert e["plano"]["id"]==p["id"] and e["origem"]["classe"]=="LOCAL_DESCONHECIDO"
    expect(el("#plot")).to_be_visible()
    assert posts.count("assistir")==posts.count("autorizar")==posts.count("executar")==1
    assert not erros, erros
    dimensoes(page)
    page.close()
    print("OK",largura,"gráficos, prévias independentes, corte e execução local",flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, ExitStack() as fim:
        amostra(tmp)
        servidor = fim.enter_context(criar(Path(tmp)/"app", provedor=Simulador(), mercado=tmp))
        worker = Thread(target=servidor.serve_forever,daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(servidor.shutdown)
        pw=fim.enter_context(sync_playwright())
        browser=pw.chromium.launch()
        fim.callback(browser.close)
        for largura in (1366,390,320):
            conferir(browser,f"http://127.0.0.1:{servidor.server_port}",largura)
