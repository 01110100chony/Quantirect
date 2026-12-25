import os,tempfile,sys,json,threading
from pathlib import Path
from crivoq.servidor import criar
from playwright.sync_api import sync_playwright,expect
with tempfile.TemporaryDirectory() as tmp, criar(tmp) as server:
    t=threading.Thread(target=server.serve_forever,daemon=True)
    t.start()
    try:
        with sync_playwright() as pw:
            n=pw.chromium.launch(args=["--no-proxy-server"],executable_path=os.getenv("CRIVO_CHROME"))
            print("Chromium",n.version)
            for w in (1366,390,320):
                page=n.new_page(viewport={"width":w,"height":920})
                page.set_default_timeout(120000)
                expect.set_options(timeout=60000)
                errs=[]
                page.on("pageerror",lambda e:errs.append(str(e)))
                page.on("console",lambda msg:errs.append(msg.text) if msg.type=="error" else None)
                page.goto(f"http://127.0.0.1:{server.server_port}")
                assert page.title().startswith("Quantirect")
                assert "Quantirect" in page.locator(".brand").inner_text()
                def check():
                    assert not errs,errs
                    assert page.evaluate('''document.documentElement.scrollWidth<=innerWidth'''),(w,page.evaluate('document.documentElement.scrollWidth'))
                def click(a,v=None):
                    loc=f'[data-a="{a}"]'+(f'[data-v="{v}"]' if v!=None else "")
                    page.locator(loc).first.click()
                def post(a,v=None):
                    with page.expect_response(lambda resp:'/api/propor' in resp.url) as r:
                        click(a,v)
                    assert r.value.ok,r.value.text()
                    expect(page.locator("#send")).to_be_enabled()
                    check()
                    return r.value.json()
                def run():
                    page.locator("#lean").uncheck()
                    assert not page.locator("#lean").is_checked()
                    with page.expect_response(lambda resp:'/api/executar' in resp.url,timeout=120000) as r:
                        click("run")
                    assert r.value.ok,r.value.text()
                    expect(page.locator("#send")).to_be_enabled(timeout=120000)
                    check()
                    return r.value.json()
                def example(index):
                    if index == 11:
                        click("ideas")
                    with page.expect_response("**/api/propor") as result:
                        click("prompt",index)
                        assert page.locator("#text").input_value()
                        assert page.locator("[data-a=run]").count()==0
                        page.locator("#text").press("Enter")
                    assert result.value.ok
                    expect(page.locator("#send")).to_be_enabled()
                    check()
                    return result.value.json()
                page.locator('[data-a=prompt]').first.wait_for()
                check()
                x=example(11)
                assert x["plano"]==None
                assert not page.locator("[data-a=run]").count()
                x=post("teto",35)
                assert 3500==x["plano"]["politicas"]["limite_pb"]
                y=post("universo")
                assert x["plano"]["id"]!=y["plano"]["id"] and len(y["plano"]["politicas"]["universo"])==2
                u=run()
                assert u["resumo"]["final_cent"]==9345613
                print("ok teto",w,flush=True)
                if w!=1366:
                    page.close()
                    continue
                click("new")
                example(0)
                u=run()
                assert u["resumo"]["final_cent"]==19172109
                click("tab","talk")
                page.locator("#text").fill("Por que em 29/11/2019?")
                page.locator("#send").click()
                expect(page.locator("#talk")).to_contain_text("108.067,95")
                with page.expect_download() as download:
                    click("export")
                from crivoq import reabrir
                assert reabrir(download.value.path())["id"]==u["id"]
                print("Exportação e reabertura confirmadas")
                click("tab","result")
                post("calendar")
                v=run()
                assert v["resumo"]["final_cent"]==18097092
                expect(page.locator("#body")).to_contain_text("Qual mudança explica a diferença?")
                expect(page.locator("#body")).to_contain_text("Só a agenda de decisão")
                for delta in (-1075016,-1075017):
                    rows=u['memoria']['saldos']
                    csv="dia,nav_cent\n"+"".join(f"{z['dia']},{z['nav_cent']+(delta if i==len(rows)-1 else 0)}\n" for i,z in enumerate(rows))
                    with page.expect_response(lambda resp: '/api/comparar' in resp.url) as received:
                        page.locator("#file").set_input_files(dict(name="base.csv",mimeType="text/csv",buffer=csv.encode()))
                    d=received.value.json()
                    assert d["explicacao"] is None and d["modo"]=="SOMENTE_SALDOS"
                    assert d["primeiro_nav"]["impacto_cent"]==delta and d["primeiro_nav"]["dia"]=="2025-12-31"
                    assert d["camadas"]["saldos"]["divergentes"]==1 and d["comuns"]==1760
                    print("CSV",delta,d["primeiro_nav"],flush=True)
                    expect(page.locator("#body")).to_contain_text("Somente saldos")
                    text=page.locator("#body").inner_text()
                    assert "31/12/2025" in text and "Qual mudança" not in text and 'Só a agenda' not in text,text[:300]
                print("ok calendario",w,flush=True)
                click("back")
                for tab in (1,2,3,4,0):
                    page.locator("#tabs button").nth(tab).click()
                    check()
                page.close()
            n.close()
    finally:
        server.shutdown()
        t.join()
