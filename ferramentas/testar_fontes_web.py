"""Seleção de fontes públicas no painel. Nenhum acesso de rede fora do loopback."""
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from crivoq.inteligencia.azure import Retorno, Uso
from crivoq.util import ler
from ferramentas.testar_inteligencia_web import pagina, selecionar, enviar, autorizar, acao, dimensoes
from tests.simulador import Simulador, criar


def responder(self,pedido):
    assert "tools" not in pedido.corpo
    envio=ler(pedido.corpo["messages"][1]["content"])
    assert "url" not in str(envio["fontes"])
    assert [f["origem"] for f in envio["fontes"]]==["Crossref","arXiv"]
    return Retorno(Uso(250,25),final=dict(tema="covariancia",foco="conceito",
        explicacao="A dependência entre retornos influencia a diversificação.",citacoes=["F2"]))


def consulta(termo,site,*,simulado):
    assert simulado and termo=="portfolio covariance"
    return dict(crossref=[dict(id="F1",titulo="Covariance for portfolios",ano="2020",origem="Crossref",
                               url="https://doi.org/10.1234/exemplo",trecho="A publication on portfolio covariance and allocation.")],
                arxiv=[dict(id="F1",titulo="Portfolio covariance estimation",ano="2022",origem="arXiv",
                            url="https://arxiv.org/abs/2202.12345v1",trecho="A preprint about asset returns and their dependence.")])[site]


def conferir(browser,url,largura):
    erros=[]
    page,posts=pagina(browser,url,erros,largura,800)
    selecionar(page)
    fontes=lambda k:page.locator('input[name="webSource"][value="'+k+'"]')
    enviar(page,"Pesquise sobre covariância")
    expect(fontes("ipea")).to_be_checked()
    expect(fontes("wiki")).to_be_checked()
    expect(fontes("arxiv")).not_to_be_checked()
    fontes("ipea").uncheck()
    fontes("wiki").uncheck()
    acao(page,"lookup").click()
    expect(page.locator("#searchError")).to_contain_text("pelo menos uma")
    assert "pesquisar" not in posts
    fontes("crossref").check()
    fontes("arxiv").check()
    page.locator("#webTerm").fill("portfolio covariance")
    dimensoes(page)
    with page.expect_response("**/api/pesquisar") as resposta:
        acao(page,"lookup").click()
    r=resposta.value.json()
    assert [item["destino"] for item in r["recibo"]["pesquisa"]["consultas"]]==[
        "api.crossref.org","export.arxiv.org"]
    assert not posts.count("autorizar")
    preview=page.locator(".permission .publicSources")
    expect(preview).to_contain_text("Crossref · 2020")
    expect(preview).to_contain_text("arXiv · 2022")
    expect(preview).not_to_contain_text("Wikipédia")
    expect(preview.locator("a")).to_have_count(2)
    assert not autorizar(page)["referencias"]
    link=page.locator("#talk .publicSources a")
    expect(link).to_have_count(1)
    expect(link).to_have_attribute("href","https://arxiv.org/abs/2202.12345v1")
    expect(page.locator("#talk .publicSources")).not_to_contain_text("Crossref")
    enviar(page,"Pesquise no Ipea sobre inflação")
    expect(page.locator("#webTerm")).to_have_value("inflação")
    expect(fontes("ipea")).to_be_checked()
    expect(page.locator(".sourceList input:checked")).to_have_count(1)
    acao(page,"cancel").click()
    expect(page.locator("#send")).to_be_enabled()
    assert posts.count("pesquisar")==1 and posts.count("autorizar")==1 and "executar" not in posts
    dimensoes(page)
    assert not erros,erros
    page.close()
    print("OK",largura,"seleção, validação, identificação da origem, citação parcial e cancelamento",flush=True)


if __name__=="__main__":
    with TemporaryDirectory() as tmp, criar(tmp) as servidor, sync_playwright() as pw, ExitStack() as fim:
        worker=Thread(target=servidor.serve_forever,daemon=True)
        worker.start()
        fim.callback(worker.join)
        fim.callback(servidor.shutdown)
        browser=pw.chromium.launch()
        fim.callback(browser.close)
        with patch.object(Simulador,"chamar",responder), patch("crivoq.inteligencia.pesquisa.consultar",consulta):
            for largura in (320,390,1366):
                conferir(browser,f"http://127.0.0.1:{servidor.server_port}",largura)
