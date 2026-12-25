"""Regressões do editor, corridas de rede, leitura do gráfico e integridade da demo."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from crivoq import Auditor, reabrir, recibo
from crivoq.servidor import criar
from crivoq.util import bytes_json

ROOT = Path(__file__).resolve().parents[1]
PORTATIL = ROOT / "Quantirect-0.4.0a2.html"
TAMANHOS = [(320, 640), (390, 844), (768, 1024), (1024, 768), (1366, 768), (1920, 1080)]


def dimensoes(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("document.documentElement.clientWidth <= innerWidth")
    assert page.evaluate("""() => [...document.querySelectorAll("button")].every(b=>
        !b.getClientRects().length || !!(b.innerText.trim() || b.getAttribute("aria-label")))""")


def acao(page, name, value=None):
    sel = f'[data-a="{name}"]'
    if value is not None:
        sel += f'[data-v="{value}"]'
    return page.locator(sel).first


def registrar(app, key):
    e = reabrir(ROOT / "exemplos" / "dossies" / (key + ".zip"))
    app.diario.registrar("ESTUDO", e["id"], e, titulo=e["proposta"]["titulo"],
                         classe=e["origem"]["classe"], final_cent=e["resumo"]["final_cent"],
                         lean=e["lean"]["estado"], recibo=recibo(e)["id"])
    return e


def exercitar(page, url, ciclo, itr):
    erros, posts = [], []
    page.on("pageerror", lambda e: erros.append(str(e)))
    page.on("request", lambda req: posts.append((req.url.split("/")[-1], req.post_data_json))
            if req.method == "POST" else None)
    page.goto(url)
    texto = page.locator("#text")
    executar = acao(page, "run")

    def enviar(regra):
        texto.fill(regra)
        texto.press("Enter")
        expect(page.locator("#send")).to_be_enabled()

    def abrir(estudo):
        page.keyboard.press("Control+k")
        page.locator("#query").fill(estudo["id"])
        page.locator("#matches [data-a=open]").click()
        expect(page.locator("#head .situacao")).to_have_attribute("data-estudo", estudo["id"])

    def nova():
        acao(page, "new").click()

    def conversa():
        acao(page, "tab", "talk").click()

    acao(page, "prompt", 0).click()
    exemplo = texto.input_value()
    texto.press("Shift+Enter")
    assert texto.input_value() == exemplo + "\n"
    texto.dispatch_event("keydown", dict(key="Enter", isComposing=True))
    assert not posts
    texto.evaluate("e=>e.setSelectionRange(3,6)")
    nova()
    acao(page, "resume").click()
    assert texto.evaluate("e=>[e.selectionStart,e.selectionEnd]") == [3, 6]
    assert texto.input_value() == exemplo + "\n"
    enviar("Teste Ciclo em LTN com alvo de 160% e limite de 70%.")
    expect(page.locator("#talk")).to_contain_text("Pedido recusado")
    assert "160%" in texto.input_value() and executar.count() == 0
    nova()
    enviar(exemplo)
    expect(executar).to_be_visible()
    plano = executar.get_attribute("data-v")
    texto.fill("Troque o custo para 8 pb.")
    assert executar.count() == 0
    page.route("**/api/propor", lambda route: route.fulfill(status=400, json={"erro": "Falha recuperável"}), times=1)
    texto.press("Enter")
    expect(page.locator("#review")).to_contain_text("Falha recuperável")
    assert texto.input_value() == "Troque o custo para 8 pb." and executar.count() == 0
    texto.press("Enter")
    expect(executar).to_be_visible()
    assert plano != executar.get_attribute("data-v")
    assert posts[-1][1]["contexto"] == posts[-2][1]["contexto"]
    assert all(rota != "executar" for rota, _ in posts)
    executar_id = executar.get_attribute("data-v")
    page.locator("#lean").uncheck()
    with page.expect_response("**/api/executar") as resultado:
        executar.evaluate("b=>{b.click();b.click()}")
    assert resultado.value.ok
    expect(page.locator("#plot")).to_be_visible()
    assert [x for k, x in posts if k == "executar"] == [{"confirmado": executar_id, "lean": False}]
    assert resultado.value.json()["plano"]["id"] == executar_id
    print("Editor, recusa, correção recuperável e confirmação única passaram.", flush=True)

    # O servidor gera a resposta real. A rota segura a entrega até a navegação terminar.
    pendentes = []
    page.route("**/api/propor", lambda route: pendentes.append(route), times=1)
    nova()
    texto.fill(exemplo)
    texto.press("Enter")
    expect(page.locator("#pending")).to_be_visible()
    rota = pendentes.pop()
    resposta = rota.fetch(headers={**rota.request.headers, "connection": "close"})
    abrir(itr)
    assert resposta.ok
    with page.expect_response("**/api/propor"):
        rota.fulfill(response=resposta)
    expect(page.locator("#head .situacao")).to_have_attribute("data-estudo", itr["id"])
    assert executar.count() == 0

    abrir(ciclo)
    grafico = page.locator("#plot")
    grafico.focus()
    grafico.press("Home")
    expect(grafico).to_have_attribute("aria-valuenow", "1")
    grafico.press("ArrowRight")
    expect(grafico).to_have_attribute("aria-valuenow", "2")
    i = next(i for i, x in enumerate(ciclo["memoria"]["saldos"]) if x["dia"] == "2019-11-29")
    grafico.press("Home")
    for _ in range(i // 21):
        grafico.press("PageUp")
    for _ in range(i % 21):
        grafico.press("ArrowRight")
    expect(page.locator("#tip")).to_contain_text("108.067,95")
    acao(page, "question").click()
    assert texto.input_value() == "Por que em 29/11/2019?"
    texto.press("Enter")
    expect(page.locator("#talk")).to_contain_text("108.067,95")
    acao(page, "day", "2019-11-29").click()
    livro = page.locator("#body")
    for valor in ("27/11/2019", "28/11/2019", "29/11/2019", "01/07/2023"):
        expect(livro).to_contain_text(valor)
    acao(page, "trace").click()
    expect(livro).to_contain_text(ciclo["economia"])
    acao(page, "tab", "result").click()
    expect(page.locator("#selection")).to_contain_text("29/11/2019")
    acao(page, "span", 6).click()
    expect(acao(page, "span", 6)).to_have_attribute("aria-pressed", "true")
    acao(page, "tab", "risks").press("Enter")
    expect(acao(page, "tab", "risks")).to_be_focused()
    conversa()
    page.route("**/api/consultar", lambda route: pendentes.append(route), times=1)
    texto.fill("Por que em 29/11/2019?")
    texto.press("Enter")
    expect(page.locator("#pending")).to_be_visible()
    rota = pendentes.pop()
    resposta = rota.fetch(headers={**rota.request.headers, "connection": "close"})
    abrir(itr)
    assert resposta.json()["estudo"] == ciclo["id"]
    with page.expect_response("**/api/consultar"):
        rota.fulfill(response=resposta)
    conversa()
    expect(page.locator("#talk")).not_to_contain_text("108.067,95")
    for campo in ("estudo", "memoria"):
        q = dict(estudo=itr["id"], memoria=itr["economia"], resposta="Resposta de outro estudo")
        q[campo] = "0" * 64
        page.route("**/api/consultar", lambda route: route.fulfill(json=q), times=1)
        enviar("O que ocorreu em 06/08/2025?")
        expect(page.locator("#review")).to_contain_text("não pertence")
        expect(page.locator("#talk")).not_to_contain_text(q["resposta"])
    texto.fill("Rascunho do ITR")
    abrir(ciclo)
    conversa()
    assert texto.input_value() != "Rascunho do ITR"
    abrir(itr)
    conversa()
    assert texto.input_value() == "Rascunho do ITR"
    assert len([k for k, _ in posts if k == "executar"]) == 1
    assert not erros, erros
    print("Respostas obsoletas, vínculos, cursor e sessão com teclado passaram.", flush=True)


def responsivo(browser, url):
    for w, height in TAMANHOS:
        page = browser.new_page(viewport={"width": w, "height": height}, reduced_motion="reduce")
        erros = []
        page.on("pageerror", lambda err: erros.append(str(err)))
        page.goto(url)
        expect(page.locator("#welcome")).to_be_visible()
        assert not page.locator("canvas").count()
        dimensoes(page)
        if w <= 850:
            page.locator("#toggle").click()
            expect(page.locator("#hist")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.locator("#toggle")).to_be_focused()
        page.locator("#text").fill("Texto <img src=x onerror=alert(1)>")
        page.locator("#text").press("Enter")
        expect(page.locator("#send")).to_be_enabled()
        assert page.locator("#talk img").count() == 0
        expect(page.locator("#talk")).to_contain_text("<img")
        dimensoes(page)
        page.context.set_offline(True)
        page.on("request", lambda req: erros.append(req.url) if req.url.startswith("http") else None)
        page.goto(PORTATIL.as_uri())
        page.locator("#plot").wait_for()
        assert "'none'" in page.locator('meta[http-equiv]').get_attribute('content').split("connect-src ")[1].split(";")[0]
        for tab in ["book","risks","proof","talk","result"]:
            acao(page,"tab",tab).click()
            dimensoes(page)
        acao(page,"calendar").click()
        expect(page.locator("#body")).to_contain_text("−10,75 p.p.")
        dimensoes(page)
        assert not erros, erros
        print("Sem overflow global ou rede na demo", w, flush=True)
        page.close()


def main():
    expect.set_options(timeout=60000)
    with TemporaryDirectory() as tmp, criar(tmp) as servidor, sync_playwright() as pw:
        app = Auditor(tmp, lean=False)
        ciclo, itr = (registrar(app, k) for k in ("ciclo","itr"))
        t = Thread(target=servidor.serve_forever, daemon=True)
        t.start()
        br = pw.chromium.launch(executable_path=os.getenv("CRIVO_CHROME"))
        try:
            url = f"http://127.0.0.1:{servidor.server_port}/"
            page = br.new_page(viewport={"width":1366,"height":920})
            exercitar(page,url,ciclo,itr)
            page.close()
            responsivo(br,url)
            page = br.new_page()
            page.add_init_script("HTMLCanvasElement.prototype.getContext=()=>null")
            page.goto(url)
            page.locator("#text").fill("Campo sem renderização")
            assert not page.locator("canvas").count()
            assert page.locator("#text").input_value() == "Campo sem renderização"
            page.locator("#text").fill(ciclo["proposta"]["codigo"])
            with page.expect_response("**/api/propor") as enviada:
                page.locator("#text").press("Enter")
            primeira = enviada.value.json()
            pergunta = primeira["proposta"]
            assert pergunta["estado"] == "ESCLARECER" and primeira["plano"] is None
            assert pergunta["pendente_dsl"] == ciclo["proposta"]["codigo"].strip()
            expect(page.locator("#talk")).to_contain_text(pergunta["resposta"])
            assert "LTN" in pergunta["resposta"] and "Tesouro Direto" in pergunta["resposta"]
            assert acao(page, "run").count() == 0
            page.locator("#text").fill("LTN")
            with page.expect_response("**/api/propor") as resposta:
                page.locator("#text").press("Enter")
            assert resposta.value.request.post_data_json["contexto"] == pergunta["id"]
            plano = resposta.value.json()["plano"]
            assert plano["proposta"]["mercado"] == "ltn"
            assert plano["proposta"]["codigo"].strip() == pergunta["pendente_dsl"]
            expect(acao(page, "run")).to_have_attribute("data-v", plano["id"])
            assert not page.locator("canvas").count()
            page.close()
            page = br.new_page()
            page.context.set_offline(True)
            page.goto(PORTATIL.as_uri())
            for k in ("ciclo","filtrada","premio","itr","momentum","piloto","dois35","dois40","oito35","oito40"):
                raw = bytes_json(reabrir(ROOT / "exemplos" / "dossies" / (k + ".zip")))
                assert page.evaluate("k=>cfg.registros.canonicos[k]",k).encode()==raw
            page.close()
            print("DSL enviada sem canvas e dez JSON canônicos idênticos aos dossiês.")
        finally:
            br.close()
            servidor.shutdown()
            t.join()


if __name__ == "__main__":
    main()
