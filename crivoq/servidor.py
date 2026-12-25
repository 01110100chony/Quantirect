"""Servidor de pesquisa no loopback. Sem execução de código de usuários na API HTTP."""
import gzip
import re
import secrets
import shutil
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs,urlsplit
from threading import BoundedSemaphore
from . import Auditor, exemplos, asoflab
from .pagina import html, leitura_comparacao
from .util import ler,bytes_json,exigir

def criar(pasta=".crivo",porta=0):
    token=secrets.token_urlsafe(32)
    app=Auditor(pasta)
    vagas=BoundedSemaphore(2)

    class Handler(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.1"
        disable_nagle_algorithm=True
        def log_message(self,*args):
            return

        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def enviar(self,obj,codigo=200,tipo="application/json; charset=utf-8",anexo=None):
            data=obj if isinstance(obj,bytes) else bytes_json(obj)
            # O corpo de um estudo pode ter vários MiB. Reduzir a transferência
            # no loopback sem alterar os bytes canônicos do JSON nem do ZIP.
            aceita = self.headers.get("Accept-Encoding","").lower().split(",")
            compactar = (tipo.startswith("application/json") and len(data) >= 16*1024
                         and any(re.fullmatch(r"gzip(?:\s*;\s*q=(?:1(?:\.0{0,3})?|0\.\d{0,2}[1-9]\d{0,2}))?",
                                              item.strip()) for item in aceita))
            if compactar:
                data=gzip.compress(data,compresslevel=1,mtime=0)
            self.send_response(codigo)
            self.send_header("Content-Type",tipo)
            self.send_header("Content-Length",str(len(data)))
            if compactar:
                self.send_header("Content-Encoding","gzip")
                self.send_header("Vary","Accept-Encoding")
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Cross-Origin-Resource-Policy","same-origin")
            if anexo:self.send_header("Content-Disposition",'attachment; filename="'+anexo+'"')
            self.end_headers()
            self.wfile.write(data)

        def atender(self,post):
            esperado=f"127.0.0.1:{self.server.server_port}"
            exigir(self.headers.get("Host")==esperado,"Endereço local inválido")
            exigir(self.headers.get("Origin") in (None,"http://"+esperado),"Origem não reconhecida")
            u=urlsplit(self.path)
            path=u.path
            if not post:
                if path=="/":return self.enviar(html(token=token).encode(),tipo="text/html; charset=utf-8")
                if path=="/favicon.ico":return self.enviar(b"",204)
                if path=="/api/status":
                    return self.enviar(dict(versao=asoflab.VERSAO,lean=bool(shutil.which("lean") and shutil.which("lake"))))
                if path=="/api/exemplos":return self.enviar(dict(exemplos=exemplos()))
                if path=="/api/historico":return self.enviar(dict(estudos=app.historico()))
                id=parse_qs(u.query).get("id",[""])[0]
                if path=="/api/estudo":return self.enviar(app.obter(id))
                if path=="/api/exportar":return self.enviar(app.exportar(id),tipo="application/zip",anexo="Quantirect-"+id[:12]+".zip")
            else:
                exigir(self.headers.get_content_type()=="application/json" and
                       secrets.compare_digest(self.headers.get("X-Crivo",""),token),"Solicitação sem vínculo com a sessão local")
                n=int(self.headers.get("Content-Length","0"))
                exigir(0<n<=4*1024*1024,"Entrada vazia ou maior que 4 MiB")
                x=ler(self.rfile.read(n))
                exigir(type(x) is dict,"Envie um objeto")
                if path=="/api/propor":
                    exigir(set(x)<={"texto","contexto","dois","filtrar"} and
                           all(type(x.get(k,False)) is bool for k in ["dois","filtrar"]),"Parâmetros inesperados")
                    exigir(x.get("contexto") is None or type(x["contexto"]) is str,"Informe o ID do contexto")
                    p=app.propor(x["texto"],x.get("contexto"))
                    pl=None
                    if p["estado"]=="PRONTA":
                        # A correção de uma regra conserva o recorte do mesmo perfil.
                        # Ao trocar de mercado, descarte somente o contexto incompatível.
                        filtrar, dois = x.get("filtrar",False), x.get("dois",False)
                        if x.get("contexto"):
                            filtrar = filtrar and p["mercado"] == "ltn"
                            dois = dois and p["perfil"] == "acoes"
                        pl=app.preparar(p,filtrar=filtrar,simbolos=("SIMA3","SIMB3") if dois else ())
                    return self.enviar(dict(proposta=p,plano=pl))
                if path=="/api/executar":
                    exigir(set(x)=={"confirmado","lean"} and type(x["confirmado"]) is str,
                           "Confirme somente o identificador do plano e o modo de conferência.")
                    exigir(vagas.acquire(blocking=False),"Aguarde o encerramento do estudo em andamento.")
                    try:
                        e=app.executar(x["confirmado"],confirmado=x["confirmado"],lean=x["lean"])
                    finally:vagas.release()
                    return self.enviar(e)
                if path=="/api/asof/inspecionar":
                    exigir(set(x)=={"id","quando","simbolo"}, "Informe estudo, corte e instrumento.")
                    return self.enviar(asoflab.inspecionar(app.obter(x["id"]), x["quando"], x["simbolo"]))
                if path=="/api/asof/planejar":
                    exigir(set(x)=={"id"}, "Informe o estudo pai.")
                    return self.enviar(asoflab.planejar(app, app.obter(x["id"])))
                if path=="/api/asof/executar":
                    exigir(set(x)=={"id","confirmado"}, "Confirme o identificador completo do plano AsOf.")
                    exigir(vagas.acquire(blocking=False), "Aguarde o encerramento da análise em andamento.")
                    try:
                        resultado=asoflab.executar(app, app.obter(x["id"]), x["confirmado"],
                                                   confirmado=x["confirmado"])
                    finally:
                        vagas.release()
                    return self.enviar(resultado)
                if path=="/api/consultar":return self.enviar(app.consultar(x["id"],x["texto"]))
                if path=="/api/comparar":
                    exigir(set(x) in ({"id","outro"},{"id","csv"}) and all(type(v) is str for v in x.values()),
                           "Informe dois estudos do histórico ou um estudo e um CSV.")
                    relatorio=app.comparar(x["id"],x.get("outro"),csv=x.get("csv"))
                    if self.headers.get("X-Quantirect-Leitura") == "1":
                        return self.enviar(dict(relatorio,leitura=leitura_comparacao(relatorio)))
                    return self.enviar(relatorio)
            self.enviar({"erro":"Recurso indisponível"},404)

        def processar(self,post):
            try:self.atender(post)
            except (BrokenPipeError,ConnectionResetError):pass
            except Exception as e:
                self.enviar({"erro":str(e)[:500]},400)
        def do_GET(self): self.processar(False)
        def do_POST(self): self.processar(True)

    return ThreadingHTTPServer(("127.0.0.1",porta),Handler)
