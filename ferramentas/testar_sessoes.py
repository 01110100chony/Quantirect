"""Navegação local, filtros, estados, valores e responsividade do painel de sessões."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    nav = pw.chromium.launch(executable_path=os.environ.get("CRIVO_CHROME"))
    print("Chromium", nav.version)
    for w in (1366, 820, 390, 320):
        pag = nav.new_page(viewport={"width":w,"height":980}, offline=True)
        erros = []
        pag.on("pageerror", lambda e: erros.append(str(e)))
        pag.on("request",lambda req: erros.append(req.url) if req.url.startswith("http") else None)
        pag.goto((root/"evidencias/Sessoes.html").as_uri())
        assert pag.title().startswith("Quantirect")
        def validar():
            assert not erros and pag.evaluate("document.documentElement.scrollWidth<=innerWidth"), (w, erros)
        validar()
        assert "105,02" in pag.inner_text("#situacao")
        for filtro, total in (("todos",11), ("COINCIDE",4), ("FORA_DO_MODELO",7)):
            pag.select_option("#filtro", filtro)
            assert pag.locator("#lista button").count() == total
            for b in pag.locator("#lista button").all():
                b.click()
                assert b.get_attribute("aria-pressed") == "true"
                assert pag.inner_text("#nome") in b.inner_text()
                assert len(pag.inner_text("#ident")) == 64
                validar()
        for i,v in enumerate(("34.159,83","100.078,19","100.367,19")):
            pag.select_option("#passo",str(i))
            assert v in pag.inner_text("#saldos")
            validar()
        pag.click("#aba2")
        assert "38,4%" in pag.inner_text("#medidas")
        for i, v in enumerate(("46,1%", "30,3%"),1):
            pag.select_option("#rodada",str(i))
            assert v in pag.inner_text("#diferenca")
            validar()
        for nome,v in (("ciclo","11,99"),("momentum","21,69")):
            pag.select_option("#estudo",nome)
            assert v in pag.inner_text("#fases")
            validar()
        pag.click("#aba1")
        assert pag.is_visible("#sessoes") and not pag.is_visible("#tempos")
        pag.close()
        print("OK",w,"11 sessões, 3 filtros, 3 estados, 2 lotes e 2 perfis, sem rede")
    nav.close()
