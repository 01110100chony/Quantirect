"""Exercita inspeção, confirmação e download no servidor local do Quantirect."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

from crivoq import Auditor, recibo, reabrir
from crivoq.contratos import validar
from crivoq.servidor import criar

RAIZ = Path(__file__).resolve().parents[1]


def main():
    with TemporaryDirectory() as tmp:
        app = Auditor(tmp)
        estudos = []
        for nome in ("itr", "premio"):
            e = reabrir(RAIZ / "exemplos/dossies" / (nome + ".zip"))
            estudos.append(e)
            app.diario.registrar("ESTUDO", e["id"], e, titulo=e["proposta"]["titulo"],
                                 classe=e["origem"]["classe"], final_cent=e["resumo"]["final_cent"],
                                 lean=e["lean"]["estado"], recibo=recibo(e)["id"])
        with criar(tmp) as servidor, sync_playwright() as pw:
            thread = Thread(target=servidor.serve_forever, daemon=True)
            thread.start()
            chrome = pw.chromium.launch(executable_path=os.environ.get("CRIVO_CHROME"))
            try:
                for largura, e in zip((390, 1366), estudos):
                    page = chrome.new_page(viewport={"width": largura, "height": 850})
                    erros = []
                    page.on("pageerror", lambda erro: erros.append(str(erro)))
                    page.goto(f"http://127.0.0.1:{servidor.server_port}")
                    if largura == 390:
                        page.locator("#toggle").click()
                    page.locator("#hist").click()
                    page.locator(f'#modal [data-a="open"][data-v="{e["id"]}"]').click()
                    page.get_by_role("button", name="AsOf Lab", exact=True).click()
                    if largura == 390:
                        page.locator("#asof-corte").fill("2025-08-06")
                        page.get_by_role("button", name="Inspecionar corte").click()
                        page.get_by_text("R$ 397.478.000").wait_for()
                        formato = "crivo.asof.inspecao/1"
                    else:
                        page.get_by_role("button", name="Revisar plano de cenários").click()
                        botao = page.get_by_role("button", name="Confirmar e calcular 28 cenários")
                        botao.wait_for()
                        assert not any(x["tipo"] == "ASOF_RELATORIO" for x in app.diario.eventos())
                        botao.click()
                        page.get_by_text("28 de 28 calendários").wait_for(timeout=60000)
                        formato = "crivo.asof/1"
                    with page.expect_download() as download:
                        page.get_by_role("button", name="Baixar", exact=False).click()
                    x = validar(json.loads(download.value.path().read_bytes()), formato)
                    assert x["estudo"] == e["id"] and not erros
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.close()
                    print("OK", largura, formato)
            finally:
                chrome.close()
                servidor.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
