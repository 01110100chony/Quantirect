"""Piloto B3 e CVM em Chromium no loopback. Requer originais em CRIVO_PILOTO."""
from contextlib import ExitStack
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from crivoq import reabrir
from crivoq.servidor import criar
from ferramentas.testar_inteligencia_web import pagina, selecionar, acao, dimensoes
from tests.simulador import Simulador


def conferir(browser, url, pasta, largura):
    erros = []
    page, posts = pagina(browser, url, erros, largura, 820)
    campo = page.locator("#text")

    def enviar(texto=""):
        if texto:
            campo.fill(texto)
        with page.expect_response("**/api/propor") as resp:
            campo.press("Enter")
        expect(page.locator("#send")).to_be_enabled()
        assert resp.value.ok,resp.value.json()
        return resp.value.json()

    selecionar(page)
    if largura < 850:
        page.locator("#toggle").click()
    with page.expect_response("**/api/piloto") as resposta:
        page.locator("#pilot").click()
    d = resposta.value.json()
    assert d["sessoes"] == 21 and d["barras"] == 84 and d["documentos"] == 16
    expect(page.locator("#modal")).to_contain_text("PETR4")
    assert page.locator("#dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    acao(page,"startPilot").click()
    expect(page.locator("#mode")).to_have_text("Português local")
    inicial = campo.input_value()
    assert "3 pregões" in inicial and "executar" not in posts
    assert "faz parte" in enviar("Dá pra testar PETR4?")["resposta"]
    curta = enviar(inicial.replace("3 pregões","42 pregões"))
    assert not curta["plano"] and "43" in curta["proposta"]["resposta"]
    pl = enviar(inicial)["plano"]
    assert pl["dados"]["id"] == d["id"]
    expect(page.locator(".plan")).to_contain_text("ABEV3, PETR4, VALE3, WEGE3")
    assert not page.locator("[data-a=universo]").count() and "executar" not in posts
    dimensoes(page)
    page.locator("#lean").uncheck()
    if largura < 850:
        with patch("crivoq.inteligencia.piloto.arquivo",return_value="0"*64):
            with page.expect_response("**/api/executar") as bloqueio:
                acao(page,"run").click()
            assert bloqueio.value.status == 400 and "alterados" in bloqueio.value.json()["erro"]
        expect(page.locator("#review")).to_contain_text("alterados")
        expect(page.locator("[data-a=run]")).to_have_count(0)
    else:
        with page.expect_response("**/api/executar") as resp:
            acao(page,"run").click()
        e = resp.value.json()
        assert e["plano"]["id"] == pl["id"] and e["resumo"]["final_cent"] == 9754443
        expect(page.locator("#plot")).to_be_visible(timeout=60000)
        with page.expect_download() as exportado:
            acao(page,"export").click()
        arq = pasta / "estudo.zip"
        exportado.value.save_as(arq)
        assert reabrir(arq)["id"]==e["id"]
        acao(page,"tab","talk").click()
        acao(page,"variant").click()
        variante = enviar("Troque a tarifa para 4 pb.")["plano"]
        assert variante["dados"]==pl["dados"] and variante["ir"]==dict(pl["ir"],fee_bps=4)
        assert posts.count("executar")==1
    assert not erros and "assistir" not in posts and "autorizar" not in posts
    page.close()
    print("OK",largura,"cobertura, revisão, uso local", "recusa de troca" if largura<850 else "execução, ZIP e variante",flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, criar(tmp,provedor=Simulador(),piloto=os.environ["CRIVO_PILOTO"]) as servidor, sync_playwright() as pw, ExitStack() as fim:
        worker = Thread(target=servidor.serve_forever,daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(servidor.shutdown)
        browser=pw.chromium.launch()
        fim.callback(browser.close)
        for largura in (1366,390):
            conferir(browser, f"http://127.0.0.1:{servidor.server_port}", Path(tmp),largura)
