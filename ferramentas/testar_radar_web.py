"""Navegador de ponta a ponta, sem chaves ou rede externa."""
import csv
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
from tests.test_radar import serie


def conferir(browser, url, largura):
    erros = []
    page,posts = pagina(browser,url,erros,largura,820)
    page.set_default_timeout(22000)
    el = page.locator

    def abrir():
        if largura<850:
            el("#toggle").click()
        el("#market").click()
        expect(el("#quoteCode")).to_be_visible()

    def verificar():
        assert el("#dialog").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
        assert not erros,erros

    with patch("crivoq.mercado.publico.buscar",side_effect=serie) as rede:
        abrir()
        el("#quoteCode").select_option("IPCA")
        expect(el("#compareQuoteLabel")).to_be_hidden()
        el("#quoteCode").select_option("PETR4")
        el("#compareQuote").select_option("VALE3")
        expect(el("#marketData")).to_contain_text("Duas consultas")
        rede.assert_not_called()
        el("#loadSeries").click()
        graph=el("#marketData .pairPlot")
        expect(graph).to_be_visible()
        graph.press("Home")
        expect(graph).to_have_attribute("aria-valuenow","1")
        expect(el(".pairLegend")).to_contain_text("100,00")
        graph.press("ArrowRight")
        expect(graph).to_have_attribute("aria-valuenow","2")
        expect(el(".pairLegend")).to_contain_text("110,00")
        with page.expect_download() as down:
            el("[data-pair-csv]").click()
        with down.value.path().open(encoding="utf-8-sig",newline="") as arq:
            rows=list(csv.reader(arq,delimiter=";"))
        assert len(rows)==6 and rows[1][-2:]==["",""] and rows[2][-2:]==["0,1","-0,1"]
        assert rows[0][1:3]==["PETR4_BRL","VALE3_BRL"]
        assert rede.call_count==2
        verificar()
        acao(page,"close").click()
        selecionar(page)
        enviar(page,"Qual a correlação entre PETR4 e VALE3?")
        acao(page,"authorize").click()
        expect(el(".permission")).to_contain_text("Duas consultas")
        assert rede.call_count==2
        acao(page,"fetchSeries").click()
        expect(el("#talk .pairReport")).to_contain_text("Covariância amostral")
        expect(el("#send")).to_be_enabled()
        assert rede.call_count==4 and "executar" not in posts

    abrir()
    el("#radarTab").click()
    expect(el("#radarFound")).to_contain_text("2 de 2")
    el("#radarFilter").select_option("missing")
    expect(el("#radarFound")).to_contain_text("1 de 2")
    expect(el("#radarGrid")).to_contain_text("AUXI4")
    el("#radarGrid [data-open]").click()
    expect(el("#marketData")).to_contain_text("AUXI4 · fechamento")
    el("#radarTab").click()
    el("#radarWindow").select_option("5")
    el("#radarForm button").click()
    el("#radarFilter").select_option("liquid")
    el("#radarOrder").select_option("up")
    expect(el("#radarGrid button").first).to_have_text("TEST3")
    el("#radarGrid input[value=TEST3]").check()
    el("#radarFind").fill("aux")
    el("#radarGrid input[value=AUXI4]").check()
    expect(el("#picked")).to_contain_text("TEST3")
    verificar()
    el("#compareAssets").click()
    expect(el("#radarPair")).to_contain_text("Correlação indisponível")
    el("#backToRadar").click()
    expect(el("#radarFind")).to_have_value("aux")
    el("#compareAssets").click()
    el("#pairStudy").click()
    expect(el("#mode")).to_have_text("Português local")
    expect(el("#talk")).to_contain_text("AUXI4, TEST3")
    expect(el("#talk")).to_contain_text("5 pregões")
    with page.expect_response("**/api/propor") as resp:
        el("#text").press("Enter")
    assert resp.value.json()["plano"]["dados"]["universo"]==["AUXI4","TEST3"]
    assert posts.count("autorizar")==1 and "executar" not in posts and not erros,erros
    dimensoes(page)
    page.close()
    print("OK",largura,"duas séries, conversa, CSV, radar, seleção, revisão sem execução",flush=True)


if __name__=="__main__":
    with TemporaryDirectory() as tmp, ExitStack() as fim:
        amostra(tmp)
        srv=fim.enter_context(criar(Path(tmp)/"app",provedor=Simulador(),mercado=tmp))
        worker=Thread(target=srv.serve_forever,daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(srv.shutdown)
        pw=fim.enter_context(sync_playwright())
        browser=pw.chromium.launch()
        fim.callback(browser.close)
        for largura in (1366,390,320):
            conferir(browser,f"http://127.0.0.1:{srv.server_port}",largura)
