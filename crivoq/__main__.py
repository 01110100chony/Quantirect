"""Ponto de entrada único."""
import argparse
import json
import webbrowser
import sys
from . import Auditor, exemplos, fontes
from .asoflab.identidade import VERSAO
from .util import exigir

def main():
    ap=argparse.ArgumentParser(prog="quantirect",description="Quantirect · pesquisa e reconciliação histórica local")
    ap.add_argument("--versao",action="version",version=VERSAO)
    ap.add_argument("--pasta",default=".crivo",help="Espaço de pesquisa local")
    sub=ap.add_subparsers(dest="acao")
    s=sub.add_parser("painel",help="Abrir o aplicativo no navegador")
    s.add_argument("--porta",type=int,default=0)
    s.add_argument("--sem-abrir",action="store_true")
    s.add_argument("--piloto",help="Pasta autorizada com os três originais do piloto B3 e CVM de maio de 2024")
    s.add_argument("--mercado",help="Pasta local com preços, cadastro e eventos de ações")
    sub.add_parser("mcp",help="Integração local via stdio e QUANTIRECT_CHAVE")
    sub.add_parser("exemplos")
    s=sub.add_parser("propor")
    s.add_argument("texto")
    s.add_argument("--contexto",help="ID da proposta anterior")
    s.add_argument("--dois",action="store_true")
    s.add_argument("--filtrar",action="store_true")
    for nome in ["executar","reproduzir"]:
        s=sub.add_parser(nome)
        s.add_argument("id" if nome=="executar" else "arquivo",help="ID do plano a confirmar" if nome=="executar" else "Dossiê ZIP")
        s.add_argument("--lean",action="store_true")
        if nome=="reproduzir":
            s.add_argument("--estrito",action="store_true")
            grupo=s.add_mutually_exclusive_group()
            grupo.add_argument("--piloto",help="Pasta com os originais do piloto")
            grupo.add_argument("--mercado",help="Originais do recorte de mercado")
    sub.add_parser("historico")
    for nome,campo in [("consultar","texto"),("exportar","destino"),("comparar","outro")]:
        s=sub.add_parser(nome); s.add_argument("id"); s.add_argument(campo)
    from .asoflab.cli import configurar
    configurar(sub)
    a=ap.parse_args()
    if a.acao=="mcp":
        from .integracao.mcp import servir
        return servir(a.pasta)
    if a.acao=="asof":
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        from .asoflab.cli import chamar
        return chamar(a, imprimir)
    if a.acao in (None,"painel"):
        from .servidor import criar
        import os
        pasta = getattr(a,"piloto",None) or os.getenv("CRIVO_PILOTO")
        with criar(a.pasta,getattr(a,"porta",0),piloto=pasta,
                   mercado=getattr(a,"mercado",None) or os.getenv("QUANTIRECT_MERCADO")) as srv:
            url=f"http://127.0.0.1:{srv.server_port}/"
            print("Quantirect",VERSAO,url,"• Ctrl+C para encerrar.",flush=True)
            if not getattr(a,"sem_abrir",False):webbrowser.open(url)
            try:srv.serve_forever()
            except KeyboardInterrupt:pass
        return
    if a.acao=="exemplos":return imprimir(exemplos())
    app=Auditor(a.pasta)
    if a.acao=="historico":return imprimir(app.historico())
    if a.acao=="propor":
        p=app.propor(a.texto,a.contexto)
        if p["estado"]!="PRONTA":return imprimir(p)
        pl=app.preparar(p,filtrar=a.filtrar,simbolos=("SIMA3","SIMB3") if a.dois else ())
        return imprimir(dict(proposta=p["id"],mensagem=p["resposta"],premissas=p["premissas"],codigo=p["codigo"],
                           politicas=pl["politicas"],classe=pl["dados"]["origem"]["classe"],dados=pl["dados"]["id"],
                           confirmar_plano=pl["id"]))
    if a.acao=="executar":
        e=app.executar(a.id,confirmado=a.id,lean=a.lean)
        imprimir({**{k:e[k] for k in ("id","conclusao","resumo","sinal","alertas","apresentacao")},
                  "lean":e["lean"]["estado"],"garantias":e["garantias"]["estado"]})
        return int(e["conclusao"]=="DIVERGENTE" or (a.lean and e["garantias"]["estado"]!="PASSOU"))
    if a.acao=="reproduzir":
        from pathlib import Path
        b=fontes.piloto(Path(a.piloto)/"COTAHIST_M052024.ZIP",Path(a.piloto)) if a.piloto else None
        if a.mercado:
            from . import reabrir
            from .mercado import Mercado
            origem=reabrir(a.arquivo)["origem"]
            exigir(origem["perfil"]=="mercado", "O estudo não usa um recorte de mercado.")
            b=Mercado(a.mercado).base(**origem["mercado_br"]["recorte"])
        res=app.reproduzir(a.arquivo,base=b,lean=a.lean,estrito=a.estrito)
        imprimir(res)
        if a.estrito:return int(not res["integral"])
        return int(a.lean and res["garantias"]!="PASSOU")
    if a.acao=="consultar":return imprimir(app.consultar(a.id,a.texto))
    if a.acao=="exportar":return imprimir(dict(arquivo=str(app.exportar(a.id,a.destino))))
    if a.acao=="comparar":return imprimir(app.comparar(a.id,a.outro))

def imprimir(x):
    print(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False))

def entrada():
    try:return main()
    except Exception as exc:
        if "--estrito" in sys.argv:
            imprimir(dict(estado="RECUSADO",integral=False,motivos=["ENTRADA"],detalhe=str(exc)))
        else:
            print("Quantirect •",str(exc),file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(entrada())
