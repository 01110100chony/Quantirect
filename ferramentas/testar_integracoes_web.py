"""Fluxo do gestor sem serviços externos. A aprovação também é exercitada via cliente MCP."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from crivoq.servidor import criar
from ferramentas.testar_inteligencia_web import pagina, dimensoes
from quantirect import Integracao
from tests.simulador import Simulador
from tests.test_integracao import preparar


def conferir(browser, pasta, pool, largura):
    app,mercado,ids = preparar(pasta)
    diario = Path(pasta)/"diario"
    with ExitStack() as fim:
        server = fim.enter_context(criar(diario,provedor=Simulador(),mercado=pasta))
        worker = Thread(target=server.serve_forever,daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(server.shutdown)
        erros = []
        page,posts = pagina(browser,f"http://127.0.0.1:{server.server_port}",erros,largura,780)
        page.set_default_timeout(20000)
        fim.callback(page.close)
        el = page.locator
        botao = lambda s: el('[data-int^="'+s+'"]')
        if largura<850:
            el("#toggle").click()
        el("#integrations").click()
        botao("new").click()
        el("#accessOrg").fill("Mesa local")
        caixas = el("#accessForm input[type=checkbox]")
        expect(caixas).to_have_count(2)
        assert not caixas.first.is_checked()
        caixas.first.check()
        expect(el("#shareCount")).to_contain_text("1 de 20")
        el("#grantAccess").click()
        expect(el("#integrationKey")).to_have_attribute("type","password")
        chave = el("#integrationKey").input_value()
        api = Integracao(diario,chave)
        def rodar(coro):
            return pool.submit(asyncio.run,coro).result()
        lista = rodar(api.listar_estudos())["estudos"]
        assert len(lista)==1
        p = rodar(api.solicitar_reproducao(lista[0]["id"]))
        botao("reload").click()
        expect(el("#localAccess")).to_contain_text("Para sua revisão")
        expect(el("#integrationKey")).to_have_count(0)
        assert chave not in el("#localAccess").inner_text()
        assert el("#dialog").evaluate("d=>d.scrollWidth<=d.clientWidth+1")
        botao("no-").click()
        expect(el("#localAccess")).to_contain_text("Pedido recusado.")
        assert rodar(api.consultar_pedido(p["pedido"]))["estado"]=="NEGADA"
        botao("revoke-").click()
        expect(el("#localAccess")).to_contain_text("Acesso revogado")
        try:
            rodar(api.listar_estudos())
        except ValueError:
            pass
        else:
            raise AssertionError("Acesso ainda ativo")
        assert not erros and not {"assistir","executar"} & set(posts), erros
        dimensoes(page)
        print("OK",largura,"seleção, chave única, pedido, recusa e revogação",flush=True)


if __name__=="__main__":
    with sync_playwright() as pw, ThreadPoolExecutor(1) as pool:
        browser=pw.chromium.launch()
        for w in (1366,390,320):
            with TemporaryDirectory() as tmp:
                conferir(browser,tmp,pool,w)
        browser.close()
