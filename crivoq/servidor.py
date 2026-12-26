"""Servidor de pesquisa no loopback. Sem execução de código de usuários na API HTTP."""
import gzip
import re
import secrets
import shutil
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs,urlsplit
from threading import BoundedSemaphore, RLock
from .inteligencia.sessao import Assistencia, TermoInvalido
from .inteligencia.piloto import Piloto
from .mercado import Mercado, publico
from .mercado.analise import radar, comparar_ativos
from .integracao.controle import Controle
from .inteligencia.caderno import Caderno
from . import Auditor, exemplos, asoflab
from .pagina import html, leitura_comparacao
from .util import ler,bytes_json,exigir

def criar(pasta=".crivo",porta=0,*,provedor=None,piloto=None,mercado=None):
    app=Auditor(pasta)
    fonte=Piloto(piloto)
    bolsa=Mercado(mercado or piloto)
    inteligencia=Assistencia(app,provedor,piloto=fonte,mercado=bolsa)
    caderno=Caderno(app)
    sessoes={}
    trava=RLock()

    def pagina():
        token=secrets.token_urlsafe(32)
        with trava:
            if len(sessoes)>=64:
                sessoes.pop(next(iter(sessoes))).cancelar()
            sessoes[token]=inteligencia.abrir()
        return html(token=token).encode()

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
            with trava:
                sessao=sessoes.get(self.headers.get("X-Crivo",""))
            if not post:
                if path=="/":return self.enviar(pagina(),tipo="text/html; charset=utf-8")
                if path=="/favicon.ico":return self.enviar(b"",204)
                if path=="/api/status":
                    info = sessao.status() if sessao else inteligencia.status()
                    return self.enviar(dict(versao=asoflab.VERSAO,inteligencia=info,lean=bool(shutil.which("lean") and shutil.which("lake"))))
                if path=="/api/exemplos":return self.enviar(dict(exemplos=exemplos()))
                if path=="/api/historico":return self.enviar(dict(estudos=app.historico()))
                id=parse_qs(u.query).get("id",[""])[0]
                if path=="/api/estudo":
                    exigir(sessao is not None,"Abra o painel local para escolher o estudo.")
                    e=app.obter(id)
                    sessao.permitir(e)
                    return self.enviar(e)
                if path=="/api/exportar":
                    exigir(sessao is not None,"Abra o estudo no painel local.")
                    sessao.conferir_acesso(id)
                    return self.enviar(app.exportar(id),tipo="application/zip",anexo="Quantirect-"+id[:12]+".zip")
            else:
                exigir(self.headers.get_content_type()=="application/json" and
                       sessao is not None,"Solicitação sem vínculo com a sessão local")
                n=int(self.headers.get("Content-Length","0"))
                if path.startswith("/api/caderno/"):
                    exigir(self.headers.get("Origin")=="http://"+esperado and not u.query and n<=96*1024,
                           "Abra o caderno no painel local e envie até 96 KiB.")
                if path=="/api/azure/configurar":
                    exigir(self.headers.get("Origin")=="http://"+esperado and not u.query and n<=4096,
                           "Use a configuração do painel local.")
                exigir(0<n<=4*1024*1024,"Entrada vazia ou maior que 4 MiB")
                try:
                    x=ler(self.rfile.read(n))
                except (ValueError,RecursionError):
                    raise ValueError("Envie JSON válido sem campos duplicados.") from None
                exigir(type(x) is dict,"Envie um objeto")
                if path.startswith("/api/integracoes/"):
                    exigir(self.headers.get("Origin")=="http://"+esperado and not u.query and n<=4096,
                           "Use o painel local para gerenciar integrações.")
                    controle = Controle(app)
                    if path=="/api/integracoes/painel" and not x:
                        return self.enviar(controle.painel())
                    if path=="/api/integracoes/autorizar" and set(x)=={"organizacao","estudos"}:
                        return self.enviar(controle.emitir(**x))
                    if path=="/api/integracoes/revogar" and set(x)=={"acesso"}:
                        return self.enviar(controle.revogar(**x))
                    if path=="/api/integracoes/decidir" and set(x)=={"pedido","estudo","aprovar"}:
                        exigir(vagas.acquire(blocking=False),"Aguarde o encerramento do estudo em andamento.")
                        try:
                            return self.enviar(controle.decidir(**x,piloto=fonte,mercado=bolsa))
                        finally:
                            vagas.release()
                    raise ValueError("Operação de gestão indisponível.")
                if path.startswith("/api/mercado/"):
                    exigir(self.headers.get("Origin")=="http://"+esperado and not u.query and n<=4096,
                           "Use o painel local para consultar o mercado.")
                    if path=="/api/mercado/catalogo" and not x:
                        return self.enviar(dict(publicas=publico.CATALOGO, acoes=publico.ACOES, local=bool(bolsa.pasta)))
                    if path=="/api/mercado/previa" and set(x)=={"codigo"}:
                        return self.enviar(sessao.previa_serie(x["codigo"]))
                    if path=="/api/mercado/serie" and set(x)=={"consentimento"}:
                        return self.enviar(sessao.consultar_serie(x["consentimento"]))
                    if path=="/api/mercado/local" and set(x)<={"codigo","ate","janela","minimo_cent"}:
                        return self.enviar(bolsa.consultar(**x))
                    if path=="/api/mercado/radar" and set(x)<={"ate","janela","minimo_cent"}:
                        return self.enviar(radar(bolsa,**x))
                    if path=="/api/mercado/comparar" and set(x)=={"codigos","ate","janela"}:
                        return self.enviar(comparar_ativos(bolsa,**x))
                    if path=="/api/mercado/recorte" and set(x)=={"codigos","ate","janela"}:
                        return self.enviar(sessao.recortar(x))
                    raise ValueError("Consulta de mercado inválida.")
                if path=="/api/piloto":
                    exigir(not x and not u.query and self.headers.get("Origin")=="http://"+esperado,
                           "Consulte o piloto pelo painel local, sem enviar arquivos ou caminhos.")
                    return self.enviar(fonte.info())
                if path=="/api/caderno/listar":
                    exigir(not x, "Listagem inválida.")
                    return self.enviar(dict(conversas=caderno.listar()))
                if path=="/api/caderno/salvar":
                    return self.enviar(caderno.salvar(sessao,x))
                if path=="/api/caderno/abrir":
                    exigir(set(x)=={"id","estudo"}, "Informe a conversa e o estudo selecionados.")
                    return self.enviar(caderno.abrir(sessao,x["id"],x["estudo"]))
                if path=="/api/caderno/excluir":
                    exigir(set(x)=={"id"}, "Selecione a conversa a excluir.")
                    return self.enviar(caderno.excluir(x["id"]))
                if path=="/api/azure/configurar":
                    return self.enviar(sessao.configurar(x))
                if path in ("/api/propor","/api/consultar"):
                    exigir(("id" in x)==(path=="/api/consultar"),"Operação inválida.")
                    return self.enviar(sessao.local(x))
                if path=="/api/assistir":
                    exigir(set(x)=={"modo","pedido"} and x["modo"]=="azure","Escolha o modo Azure.")
                    return self.enviar(sessao.iniciar(x["pedido"]))
                if path=="/api/pesquisar":
                    exigir(self.headers.get("Origin")=="http://"+esperado and not u.query and n<=2048
                           and set(x) in ({"consentimento","termo","idioma"},{"consentimento","termo","idioma","origens"})
                           and ("origens" not in x or type(x["origens"]) is list), "Revise a pesquisa no painel.")
                    return self.enviar(sessao.pesquisar(x["consentimento"],x["termo"],x["idioma"],x.get("origens")))
                if path=="/api/autorizar":
                    exigir(set(x)=={"consentimento"},"Autorize a prévia exata.")
                    return self.enviar(sessao.autorizar(x["consentimento"]))
                if path=="/api/cancelar":
                    exigir(not x,"Cancelamento inválido.")
                    return self.enviar(sessao.cancelar())
                if path=="/api/executar":
                    exigir(set(x)=={"confirmado","lean"} and type(x["confirmado"]) is str and type(x["lean"]) is bool,
                           "Confirme somente o identificador do plano e o modo de conferência.")
                    exigir(vagas.acquire(blocking=False),"Aguarde o encerramento do estudo em andamento.")
                    try:
                        revisao=sessao.consumir(x["confirmado"])
                        plano=app.diario.obter(x["confirmado"],"PLANO")
                        dados=plano["dados"]
                        base=sessao.base_local(dados["id"]) if dados["origem"]["perfil"] in ("piloto","mercado") else None
                        e=app.executar(x["confirmado"],confirmado=x["confirmado"],lean=x["lean"],base=base)
                        sessao.permitir(e,revisao)
                    finally:vagas.release()
                    return self.enviar(e)
                if path=="/api/asof/inspecionar":
                    exigir(set(x)=={"id","quando","simbolo"}, "Informe estudo, corte e instrumento.")
                    sessao.conferir_acesso(x["id"])
                    sessao.cancelar()
                    return self.enviar(asoflab.inspecionar(app.obter(x["id"]), x["quando"], x["simbolo"]))
                if path=="/api/asof/planejar":
                    exigir(set(x)=={"id"}, "Informe o estudo pai.")
                    sessao.conferir_acesso(x["id"])
                    sessao.cancelar()
                    plano=asoflab.planejar(app, app.obter(x["id"]))
                    sessao.revisar_asof(x["id"], plano["id"])
                    return self.enviar(plano)
                if path=="/api/asof/executar":
                    exigir(set(x)=={"id","confirmado"}, "Confirme o identificador completo do plano AsOf.")
                    exigir(vagas.acquire(blocking=False), "Aguarde o encerramento da análise em andamento.")
                    try:
                        sessao.consumir_asof(x["id"], x["confirmado"])
                        resultado=asoflab.executar(app, app.obter(x["id"]), x["confirmado"],
                                                   confirmado=x["confirmado"])
                    finally:
                        vagas.release()
                    return self.enviar(resultado)
                if path=="/api/comparar":
                    exigir(set(x) in ({"id","outro"},{"id","csv"}) and all(type(v) is str for v in x.values()),
                           "Informe dois estudos do histórico ou um estudo e um CSV.")
                    sessao.conferir_acesso(x["id"],x.get("outro",x["id"]))
                    sessao.cancelar()
                    relatorio=app.comparar(x["id"],x.get("outro"),csv=x.get("csv"))
                    if self.headers.get("X-Quantirect-Leitura") == "1":
                        return self.enviar(dict(relatorio,leitura=leitura_comparacao(relatorio)))
                    return self.enviar(relatorio)
            self.enviar({"erro":"Recurso indisponível"},404)

        def processar(self,post):
            try:self.atender(post)
            except (BrokenPipeError,ConnectionResetError):pass
            except TermoInvalido as e:
                self.enviar({"erro":str(e),"campo":"termo"},400)
            except Exception as e:
                self.enviar({"erro":str(e)[:500]},400)
        def do_GET(self): self.processar(False)
        def do_POST(self): self.processar(True)

    return ThreadingHTTPServer(("127.0.0.1",porta),Handler)
