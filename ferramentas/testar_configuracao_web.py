"""Configuração em Chromium. Toda a inferência é interceptada em memória."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from crivoq.servidor import criar
from crivoq.util import bytes_json

CHAVE = "marcador-ficticio-azure-4321"


def exercitar(browser, url, cliente, largura):
    page = browser.new_page(viewport={"width": largura, "height": 820})
    erros = []
    page.on("pageerror", lambda e: erros.append(str(e)))
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url+"/")
               else route.abort())
    with page.expect_response("**/api/status"):
        page.goto(url)
    if largura > 760:
        page.locator("#azureShortcut").click()
    else:
        page.locator("#mode").click()
        page.locator('#modal [data-a="azure-config"]').click()
    expect(page.locator("#azureEndpoint")).to_be_focused()
    page.locator("#azureDeployment").fill("gpt-6-luna")
    chave = page.locator("#azureKey")
    chave.fill(CHAVE)
    page.locator("#azureAuth").select_option("entra")
    expect(chave).to_be_hidden()
    expect(chave).to_have_value("")
    page.locator("#azureAuth").select_option("chave")
    page.locator("#azureEndpoint").fill("https://example.org/")
    chave.fill(CHAVE)
    page.locator("#azureForm .solid").click()
    expect(page.locator("#azureError")).to_contain_text("endpoint")
    expect(chave).to_have_value("")
    page.locator("#azureEndpoint").fill("https://exemplo.openai.azure.com/openai/v1/responses")
    chave.fill(CHAVE)
    assert page.locator("#dialog").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
    with page.expect_response("**/api/azure/configurar") as resp:
        chave.press("Enter")
    assert resp.value.ok and CHAVE not in resp.value.text()
    expect(page.locator("#mode")).to_contain_text("Azure")
    expect(page.locator("#modal")).to_contain_text("gpt-6-luna")
    assert CHAVE not in page.content()
    assert not page.evaluate("v=>[localStorage,sessionStorage].some(s=>JSON.stringify(s).includes(v))",CHAVE)
    page.locator('[data-a="probe"]').click()
    expect(page.locator(".permission")).to_contain_text("exemplo.openai.azure.com")
    cliente.assert_not_called()
    page.locator('[data-a="authorize"]').click()
    expect(page.locator("#talk")).to_contain_text("Conexão e resposta estruturada conferidas")
    assert cliente.call_count == 1
    cliente.reset_mock()
    page.locator("#mode").click()
    page.locator('[data-a="azure-clear"]').click()
    expect(page.locator("#mode")).to_have_text("Português local")
    expect(page.locator("#modal")).not_to_contain_text("gpt-6-luna")
    page.locator('#modal [data-a="azure-config"]').click()
    chave.fill(CHAVE)
    chave.press("Escape")
    expect(page.locator("#azureKey")).to_have_count(0)
    page.goto(url+"/#azure")
    page.reload()
    expect(page.locator("#azureEndpoint")).to_be_focused()
    expect(page.locator("#azureKey")).to_have_value("")
    expect(page.locator("#mode")).to_have_text("Português local")
    assert not erros, erros
    page.close()
    print("OK", largura, "configuração, destino, consentimento, teste simulado e remoção")


def principal():
    with TemporaryDirectory() as tmp, patch.dict("os.environ", QUANTIRECT_AZURE_ENDPOINT=""), \
            criar(tmp) as servidor, sync_playwright() as pw:
        worker = Thread(target=servidor.serve_forever, daemon=True)
        worker.start()
        try:
            browser = pw.chromium.launch()
            with patch("crivoq.inteligencia.azure.find_spec", return_value=None), \
                    patch("http.client.HTTPSConnection") as cliente:
                resposta = cliente.return_value.getresponse.return_value
                resposta.status, resposta.length = 200, 0
                resposta.read.return_value = bytes_json(dict(
                    choices=[dict(finish_reason="stop", message=dict(role="assistant",
                        content=json.dumps(dict(acao="teste", campos=[], referencias=[]))))],
                    usage=dict(prompt_tokens=10,completion_tokens=5,total_tokens=15)))
                for largura in (1366, 320):
                    exercitar(browser, "http://127.0.0.1:"+str(servidor.server_port), cliente, largura)
                assert CHAVE.encode() not in (Path(tmp)/"assistencia.jsonl").read_bytes()
            browser.close()
        finally:
            servidor.shutdown()
            worker.join()


if __name__ == "__main__":
    principal()
