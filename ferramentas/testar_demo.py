"""Exercita o HTML arquivado sem rede, sem serviços e sem a biblioteca da aplicação."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os,sys,json,hashlib

def menu(page):
    if not page.locator("#hist").is_visible():
        page.locator("#toggle").click()
    page.locator("#hist").click()
demo=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"Quantirect-0.4.0a2.html")
with sync_playwright() as pw:
    n=pw.chromium.launch(args=["--no-proxy-server"],executable_path=os.getenv("CRIVO_CHROME"))
    print("Chromium",n.version)
    for w in (1366,1024,390,320):
        page=n.new_page(viewport={"width":w,"height":920},offline=True)
        page.set_default_timeout(120000)
        errs=[]
        page.on("pageerror",lambda e:errs.append(str(e)))
        page.on("request",lambda req:errs.append(req.url) if req.url.startswith("http") else None)
        page.goto(demo.resolve().as_uri())
        assert page.title().startswith("Quantirect")
        assert "Quantirect" in page.locator(".brand").inner_text()
        def check():
            assert not errs,errs
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),w
        page.locator("#plot").wait_for()
        check()
        page.click("[data-a=offlineAnswer]")
        assert "108.067,95" in page.locator("#talk").inner_text()
        page.click("[data-a=calendar]")
        check()
        assert "10.750,17" in page.inner_text("#body")
        keys="ciclo filtrada premio itr momentum piloto dois35 dois40 oito35 oito40".split()
        for k in keys:
            menu(page)
            page.locator(f"#modal [data-a=open][data-v={k}]").click()
            page.locator("#plot").wait_for()
            check()
            assert page.locator("#mode").inner_text()=="Demonstração offline"
            assert not page.locator("#text").is_visible()
            assert page.locator("#head .metadata").inner_text().strip()
            page.click("[data-a=offlineAnswer]")
            assert page.evaluate("(k)=>document.querySelector('#talk').innerText.includes(cfg.registros.consultas[k])",k)
            page.click('#tabs [data-v=result]')
            if w==1366:
                with page.expect_download() as f:
                    page.click("[data-a=export]")
                raw=f.value.path().read_bytes()
                assert raw==page.evaluate("(k)=>cfg.registros.canonicos[k]",k).encode()
                x=json.loads(raw)
                identificador=x.pop("id")
                assert identificador==hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
                print("Exportação JSON idêntica",identificador)
            for t in (1,2,3,4,0):
                page.locator("#tabs button").nth(t).click()
                check()
            check()
        print("OK",w,len(keys),"estudos e cinco abas, sem rede",flush=True)
        page.close()
    n.close()
