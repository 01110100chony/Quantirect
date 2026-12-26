"""Uma sessão por página, uma investigação por vez, um consentimento por envio."""
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from itertools import zip_longest
from queue import Queue, Empty
import re
from secrets import token_urlsafe, compare_digest
from threading import Event, RLock, BoundedSemaphore, Thread
from time import monotonic

from .azure import Azure, Capacidades, Configuracao, Falha, Limites, Pedido, Provedor, VERSAO
from .evidencias import investigar, rota
from .analise import prazo, selecao
from ..nl_regras import normalizar
from . import guia, pesquisa
from ..mercado.analise import pares
from .piloto import Piloto, cobertura
from ..contratos import dados
from .protocolo import (ESTRATEGIA, Ferramenta, corpo, esquema_final, esquema_guia,
                        conferir_prosa, instrucao, lote, seguro, validar)
from .intencao import leitura, propor
from ..util import bytes_json, exigir, sha
from ..contratos import copia


class TermoInvalido(ValueError):
    """A busca ainda não foi enviada e a prévia continua pendente."""


class Assistencia:
    def __init__(self, app, provedor: Provedor | None = None, *, piloto=None, mercado=None):
        self.piloto = piloto or Piloto(None)
        self.mercado = mercado
        self.app = app
        self.diagnostico = ""
        self.editavel = provedor is None
        if provedor is None:
            try:
                provedor = Azure(Configuracao.ambiente())
            except Falha as e:
                self.diagnostico = str(e)
            except (ValueError, ImportError):
                self.diagnostico = "Azure desativado. Confira endpoint, implantação, autenticação e limites."
        self.provedor = provedor
        self.config = provedor.config if provedor else None
        try:
            self.limites = self.config.limites if self.config else Limites.ambiente()
        except ValueError:
            self.editavel = False
            self.limites = Limites()
            self.diagnostico = "Corrija os limites de uso do servidor antes de configurar o Azure."
        self.vagas = BoundedSemaphore(self.limites.concorrencia)
        self.escrita = RLock()
        if self.editavel:
            from .cofre import Cofre
            self.cofre = Cofre(app.diario.arquivo, self.limites)

    def abrir(self):
        return Sessao(self)

    def status(self):
        return dict(disponivel=bool(self.config), simulado=bool(self.provedor and self.provedor.simulado),
                    implantacao=self.config.implantacao if self.config else "", limites=asdict(self.limites),
                    diagnostico=self.diagnostico or "Configurado. Conectividade e suporte ainda não verificados.",
                    capacidades=asdict(Capacidades()))

    def registrar(self, recibo):
        with self.escrita, self.app.diario.arquivo.with_name("assistencia.jsonl").open("ab") as saida:
            saida.write(bytes_json(recibo)+b"\n")

    def chamar(self, pedido, provedor):
        # Um transporte lento pode sobreviver ao cancelamento. Retém sua vaga até sair.
        if not self.vagas.acquire(False):
            raise Falha("ocupado")
        fila = Queue(maxsize=1)

        def trabalho():
            try:
                pedido.restante()
                fila.put(provedor.chamar(pedido))
            except Falha as erro:
                fila.put(erro)
            except Exception:
                fila.put(Falha("rede"))
            finally:
                self.vagas.release()
        Thread(target=trabalho, daemon=True).start()
        while True:
            try:
                retorno = fila.get(timeout=min(.1, pedido.restante()))
                if isinstance(retorno, Falha):
                    raise retorno
                return retorno
            except Empty:
                continue


@dataclass
class Investigacao:
    x: dict
    envio: dict
    opcoes: list[Ferramenta]
    recibo: dict
    ate: float
    inicio: float = field(default_factory=monotonic)
    cancelado: Event = field(default_factory=Event)
    resultados: list = field(default_factory=list)
    resultado: dict | None = None
    consentimento: str = ""
    corpo: dict | None = None
    anterior: tuple | dict | None = None
    tentativa: int = 0
    reservado: int = 0
    fontes: list | None = None
    aviso: str = ""


def validar_pedido(x):
    exigir(type(x) is dict, "Pedido inválido.")
    if set(x) == {"teste"} and x["teste"] is True:
        return
    exigir(type(x.get("texto")) is str and 0<len(x["texto"].strip())<=8000, "Informe uma mensagem válida.")
    if "id" in x:
        exigir(set(x) in ({"texto","id"},{"texto","id","fundo"},{"texto","id","outro"},{"texto","id","csv"}) and
               all(type(v) is str for v in x.values()), "Consulta inválida.")
    else:
        exigir(set(x) <= {"texto","contexto","filtrar","dois","piloto"} and
               ("piloto" not in x or type(x["piloto"]) is str and re.fullmatch("[0-9a-f]{64}",x["piloto"])) and
               all(type(x.get(k,False)) is bool for k in ("filtrar","dois")) and
               (x.get("contexto") is None or type(x["contexto"]) is str), "Proposta inválida.")


class Sessao:
    def __init__(self, servico):
        self.servico = servico
        self.app = servico.app
        self.limites = servico.limites
        self.lock = RLock()
        self.atual = None
        self.plano = None
        self.asof = None
        self.revisao = 0
        self.contextos = {}
        self.restritos = set()
        self.estudos = {}
        self.recortes = {}
        self.publica = None
        self.personalizado = None
        self.assunto = None
        self.conversa = []
        self.episodio = None

    @property
    def config(self):
        return self.personalizado.config if self.personalizado else self.servico.config

    def status(self):
        with self.lock:
            info = self.servico.status()
            info.update(editavel=self.servico.editavel, personalizado=bool(self.personalizado))
            if self.servico.editavel:
                info["cofre"] = self.servico.cofre.status()
            if self.config:
                info.update(endpoint=self.config.endpoint, auth=self.config.auth)
            if self.personalizado:
                info.update(disponivel=True, implantacao=self.config.implantacao,
                            diagnostico="Configuração desta aba. Teste a conexão com uma prévia.")
            return info

    def configurar(self, dados):
        with self.lock:
            exigir(self.servico.editavel, "O servidor não permite alterar esta configuração.")
            exigir(type(dados) is dict, "Configuração inválida.")
            cofre = self.servico.cofre
            novo = None
            if set(dados) == {"carregar"}:
                novo = Azure(cofre.usar(dados["carregar"]))
            elif set(dados) == {"esquecer"}:
                cofre.usar(dados["esquecer"], esquecer=True)
            elif not (set(dados) == {"remover"} and dados["remover"] is True):
                cfg = Configuracao.painel({k:v for k,v in dados.items() if k != "salvar"}, self.limites)
                novo = Azure(cfg)
                if "salvar" in dados:
                    cofre.salvar(cfg, dados["salvar"])
            self.cancelar()
            self.personalizado = novo
            return self.status()

    def permitir(self, e, revisao=None):
        with self.lock:
            if revisao is not None and revisao != self.revisao:
                return
            self.cancelar()
            perfil = e["origem"]["perfil"]
            self.estudos[e["id"]] = (e["economia"], perfil)
            if perfil not in ("ltn","ltn_filtrada","tesouro","acoes","documento"):
                self.restritos.add(e["proposta"]["id"])
            self.contextos[e["proposta"]["id"]] = dict(filtrar=perfil=="ltn_filtrada",
                dois=perfil=="acoes" and len(e["plano"]["politicas"]["universo"])==2)
            if perfil=="mercado":
                self.recortes[e["plano"]["dados"]["id"]] = copia(e["origem"]["mercado_br"]["recorte"])
            if perfil in ("piloto","mercado"):
                self.contextos[e["proposta"]["id"]]["piloto"] = e["plano"]["dados"]["id"]

    def conferir_acesso(self, *ids):
        with self.lock:
            exigir(all(type(k) is str and k in self.estudos for k in ids),
                   "Abra o estudo nesta sessão antes de consultá-lo.")

    def revisar_asof(self, estudo, plano):
        with self.lock:
            self.conferir_acesso(estudo)
            self.asof = (estudo, plano)

    def consumir_asof(self, estudo, plano):
        with self.lock:
            exigir(self.asof == (estudo, plano), "Revise e confirme a grade AsOf nesta sessão.")
            self.asof = None

    def _pedido(self, x, remoto):
        validar_pedido(x)
        if "piloto" in x:
            if remoto:
                raise Falha("privado")
            exigir(not x.get("filtrar") and not x.get("dois"), "Recorte incompatível com o piloto.")
        for config in (self.config, self.servico.config):
            if config and config.chave and config.chave in x.get("texto",""):
                raise Falha("privado")
        for k in ("id","outro"):
            if k in x:
                self.conferir_acesso(x[k])
                if remoto and self.estudos[x[k]][1] not in ("ltn","ltn_filtrada","tesouro","acoes","documento"):
                    raise Falha("privado")
        if x.get("contexto") is not None:
            exigir(x["contexto"] in self.contextos, "Proposta fora desta sessão.")
            if remoto and x["contexto"] in self.restritos:
                raise Falha("privado")
            anterior = self.contextos[x["contexto"]]
            exigir(anterior.get("piloto")==x.get("piloto"), "A base da proposta mudou. Abra outra hipótese.")
            x = {**anterior, **x}
        return copia(x)

    def _publicar(self, resultado, x):
        if "proposta" in resultado:
            p = resultado["proposta"]
            if x.get("contexto") in self.restritos:
                self.restritos.add(p["id"])
            self.contextos[p["id"]] = dict(filtrar=bool(x.get("filtrar") and p.get("mercado")=="ltn"),
                                           dois=bool(x.get("dois") and p.get("perfil")=="acoes"))
            if "piloto" in x:
                self.restritos.add(p["id"])
                self.contextos[p["id"]]["piloto"] = x["piloto"]
            if resultado["plano"]:
                self.plano = resultado["plano"]["id"]
        if "estudo" in resultado:
            exigir(self.estudos[resultado["estudo"]][0]==resultado["memoria"], "Mudança de memória.")
            if dia := resultado.get("fundo"):
                exigir(any(r.get("dia")==dia and r["campo"].startswith("memoria.saldos.")
                           for r in resultado["referencias"]), "Fundo sem fechamento.")
                self.episodio = (resultado["estudo"], resultado["memoria"], dia)
        if "guia" in resultado:
            self.assunto = (x.get("id"), x.get("contexto"), resultado["guia"], x.get("piloto"))
        return resultado

    def consumir(self, plano):
        with self.lock:
            exigir(self.plano is not None and plano == self.plano,
                   "Plano ausente, já confirmado ou substituído. Revise a proposta atual.")
            self.plano = None
            return self.revisao

    def _continuar(self, x, remoto):
        anterior, assunto = self.episodio, self.assunto
        self.cancelar()
        x = self._pedido(x, remoto)
        if (assunto and assunto[3]==x.get("piloto") and assunto[:2] == (x.get("id"), x.get("contexto"))
                and rota(x)[0]=="conversar"):
            return x, assunto[2]
        if (anterior and x.get("id")==anterior[0] and x.get("fundo", anterior[2])==anterior[2]
                and prazo(normalizar(x["texto"])) and rota(x)[0]=="retrieve_evidence"):
            return x, anterior
        return x, None

    def recortar(self, consulta):
        base = self.servico.mercado.base(**consulta)
        d = dados(base)
        with self.lock:
            self.recortes[d["id"]] = copia(base.origem["mercado_br"]["recorte"])
        return d

    def base_local(self, identificador):
        with self.lock:
            recorte = self.recortes.get(identificador)
        if recorte is None:
            return self.servico.piloto.base(identificador)
        base = self.servico.mercado.base(**recorte)
        exigir(dados(base)["id"] == identificador, "O recorte mudou. Revise novamente a base.")
        return base

    def previa_serie(self, codigo, investigacao=None):
        with self.lock:
            exigir(self.atual is investigacao, "Conclua ou cancele a investigação anterior.")
            ficha = pares.previa(codigo)
            chave = token_urlsafe(32)
            self.publica = (chave, ficha, monotonic()+180, investigacao)
            return dict(consentimento=chave, previa=dict(serie=copia(ficha)))

    def consultar_serie(self, chave):
        with self.lock:
            exigir(self.publica and type(chave) is str and chave.isascii() and compare_digest(self.publica[0], chave),
                   "Autorização da consulta ausente ou já utilizada.")
            _, ficha, ate, i = self.publica
            self.publica = None
            revisao = self.revisao
            simulado = bool(getattr(self.personalizado or self.servico.provedor, "simulado", False))
        try:
            exigir(monotonic() < ate, "Prévia expirada. Revise a consulta novamente.")
            if i:
                self._vigente(i)
            exigir(self.servico.vagas.acquire(False), "Aguarde a consulta em andamento.")
            try:
                def conferir():
                    with self.lock:
                        exigir(self.revisao==revisao and monotonic()<ate, "Consulta cancelada ou expirada.")
                        if i:
                            self._vigente(i)
                serie = pares.buscar(ficha,simulado,conferir)
            finally:
                self.servico.vagas.release()
            with self.lock:
                exigir(revisao == self.revisao, "Consulta substituída.")
                resultado = dict(resposta=ficha["nome"]+" · "+ficha["fonte"], serie=serie)
                if i:
                    self._vigente(i)
                    i.recibo["ferramentas"].append(dict(nome="get_public_series", alvo=ficha["codigo"],
                                                         sha256=serie["sha256"]))
                    self._fechar(i,"CONCLUIDA","")
                    resultado["recibo"] = i.recibo
                return resultado
        except ValueError as erro:
            with self.lock:
                if i and self.atual is i:
                    self._fechar(i,"SERIE_INDISPONIVEL","Revise a consulta pública.")
                    return dict(falha=str(erro), recibo=i.recibo)
            raise

    def local(self, x):
        with self.lock:
            x, anterior = self._continuar(x, False)
            revisao = self.revisao
            exigir("teste" not in x, "Teste exige modo Azure.")
            if codigo := pares.pedido(x):
                return self.previa_serie(codigo)
        tipo, alvo = rota(x)
        if "piloto" in x:
            base = self.base_local(x["piloto"])
            if tipo in ESTRATEGIA:
                pedido = {k:v for k,v in x.items() if k!="piloto"}
                resultado = propor(self.app,pedido,base_piloto=base)
            elif tipo=="conversar":
                resultado = investigar(self.app,x,anterior=anterior,piloto=dados(base))
            else:
                resultado = dict(resposta=cobertura(dados(base)), referencias=[])
        else:
            resultado = propor(self.app,x) if tipo in ESTRATEGIA else investigar(self.app,x,anterior=anterior)
        with self.lock:
            exigir(self.revisao == revisao, "Revisão substituída.")
            return self._publicar(resultado,x)

    def cancelar(self):
        with self.lock:
            self.revisao += 1
            self.publica = None
            self.episodio = self.assunto = None
            self.conversa = []
            self.plano = None
            self.asof = None
            if self.atual:
                return self._falhar(self.atual,Falha("cancelada"))
            return {"estado":"CANCELADA"}

    def iniciar(self,x):
        with self.lock:
            conversa = self.conversa
            x, anterior = self._continuar(x, True)
            c = self.config
            exigir(c is not None, self.servico.diagnostico)
            texto = x.get("texto","Teste de conexão. Responda teste.")
            seguro(texto,c.chave)
            exigir(len(texto)<=2048, "Use até 2.048 caracteres para assistência.")
            codigo = pares.pedido(x)
            tipo, alvo = ("get_public_series", codigo) if codigo else rota(x)
            envio = dict(texto=texto)
            if anterior and tipo=="retrieve_evidence":
                envio["fundo"] = anterior[2]
            opcoes = [] if tipo=="teste" else [Ferramenta(tipo,alvo)]
            if tipo=="conversar":
                orientacao = guia.leitura(texto, alvo, anterior)
                if orientacao["tema"] in {"inicio","obrigado","conselho","ativos","papel","sem_estudo"}:
                    return self._publicar(investigar(self.app,x,anterior=anterior),x)
                if orientacao["tema"] in {"incerto","fora","contraste"}:
                    orientacao["tema"] = "inferir"
                envio["orientacao"] = orientacao
                if anterior and conversa:
                    envio["conversa"] = conversa
                opcoes = []
            if tipo=="retrieve_evidence":
                pedidos, aberta = selecao(normalizar(texto))
                if (pedidos or aberta) and len(pedidos) <= 3:
                    envio.update(obrigatorios=list(pedidos), aberta=aberta)
                    # Ofereça a mesma seleção que o servidor aceitará.
                    opcoes = [Ferramenta("analyze_study",alvo,temas=() if aberta else pedidos)]
            if tipo in ESTRATEGIA:
                envio.update(leitura=leitura(texto))
                if len(envio["leitura"]) > 64:
                    raise Falha("truncada")
                if x.get("contexto"):
                    p = self.app.diario.obter(x["contexto"],"PROPOSTA")
                    envio["contexto"] = dict(perfil=p.get("perfil"), estado=p["estado"],
                                             filtrar=x["filtrar"], dois=x["dois"])
                refs = tuple(t["ref"] for t in envio["leitura"])
                opcoes = [Ferramenta(n,alvo,refs) for n in ESTRATEGIA]
            if alvo == "catalogo":
                opcoes = [Ferramenta(n,alvo) for n in ("list_capabilities","search_datasets")]
            recibo = dict(formato="quantirect.assistencia/1", contrato=VERSAO, instrucoes=sha(instrucao(envio).encode()),
                preco_micro_usd_milhao=self.limites.preco, uso_completo=True,
                investigacao=token_urlsafe(16), utc=datetime.now(timezone.utc).isoformat(),
                implantacao=c.implantacao, simulado=(self.personalizado or self.servico.provedor).simulado, pedido=sha(x),
                correcao=x.get("contexto"), chamadas=0, entrada=0, saida=0, tokens=0, custo_estimado=None,
                ferramentas=[], evidencias=[], envios=[], estado="PREVIA", pendente="Autorizar envio.")
            self.atual = Investigacao(x, envio, opcoes, recibo, monotonic()+self.limites.segundos, anterior=anterior)
            return self._previa(self.atual)

    def _previa(self,i):
        c, l, r = self.config, self.limites, i.recibo
        i.corpo = corpo(c,i.envio,i.resultados,i.opcoes)
        if c.chave and c.chave in str(i.corpo):
            return self._falhar(i,Falha("privado"))
        # Limite conservador em bytes UTF-8, com margem para o enquadramento da API.
        i.reservado = len(bytes_json(i.corpo))+512+l.saida
        total = r.get("orcado",0)+i.reservado
        if (total>l.tokens or r["chamadas"]>=l.chamadas or len(i.resultados)>=l.rodadas
                or (l.teto is not None and l.custo(total)>l.teto)):
            return self._falhar(i,Falha("orcamento"))
        if monotonic()>=i.ate:
            return self._falhar(i,Falha("tempo"))
        i.consentimento = token_urlsafe(32)
        r.update(estado="PREVIA", pendente="Autorizar rodada ou cancelar.", reserva_tokens=total,
                 custo_max_usd=l.custo(total)/1e6 if l.preco else None)
        previa = dict(implantacao=c.implantacao,endpoint=c.endpoint,envio=i.envio, ferramentas=[f.nome for f in i.opcoes],
                      resultados=i.resultados, corpo=i.corpo)
        if "orientacao" in i.envio and "id" not in i.x:
            if i.fontes is None and not r["chamadas"]:
                tema = guia.TEMAS.get(i.envio["orientacao"]["tema"])
                previa["busca"] = dict(termo=pesquisa.sugestao(i.x["texto"],tema.nome if tema else ""),
                                       solicitada=guia.pesquisa_pedida(normalizar(i.x["texto"])),
                                       selecionadas=pesquisa.selecao(i.x["texto"]),
                                       destinos={k:v[1] for k,v in pesquisa.SITES.items()})
            elif i.fontes is not None:
                previa["fontes"] = i.fontes
        q = dict(consentimento=i.consentimento,previa=previa,recibo=r)
        if i.aviso:
            q["aviso"] = i.aviso
        return copia(q)

    def _fechar(self,i,estado,pendente):
        if self.atual is i:
            self.atual = None
            i.cancelado.set()
            i.recibo["uso_completo"] = all("uso" in item for item in i.recibo["envios"])
            if not i.recibo["uso_completo"]:
                i.recibo.update(custo_estimado=None)
            i.recibo.update(estado=estado,pendente=pendente,ms=round(1000*(monotonic()-i.inicio)))
            self.servico.registrar(i.recibo)

    def _falhar(self,i,erro):
        pendente = ("Revise a pergunta ou continue em modo local." if "orientacao" in i.envio else
                    "Leitura assistida incompleta. Revise o pedido sem reutilizar esta autorização.")
        self._fechar(i,erro.codigo.upper(),pendente)
        return dict(falha=str(erro),recibo=i.recibo)

    def _uso(self,i,uso):
        r = i.recibo
        if uso:
            r["entrada"] += uso.entrada
            r["saida"] += uso.saida
            r["tokens"] = r["entrada"] + r["saida"]
            r["envios"][-1]["uso"] = asdict(uso)
            if self.limites.preco:
                r["custo_estimado"] = self.limites.custo(r["tokens"])/1e6
            if uso.saida>self.limites.saida or uso.entrada+uso.saida>i.reservado:
                raise Falha("orcamento")

    def _pendente(self, chave):
        i = self.atual
        exigir(i and i.consentimento and type(chave) is str and chave.isascii()
               and compare_digest(chave,i.consentimento), "Consentimento inválido ou já consumido.")
        return i

    def pesquisar(self, chave, termo, idioma, origens=None):
        """Consome só a prévia da busca. Os trechos exigem nova prévia antes do Azure."""
        with self.lock:
            i = self._pendente(chave)
            exigir("orientacao" in i.envio and "id" not in i.x and i.fontes is None
                   and not i.recibo["chamadas"], "Pesquisa indisponível neste contexto.")
            sites = pesquisa.destinos(idioma,["wiki"] if origens is None else origens)
            try:
                pesquisa.validar(termo,idioma,self.config.chave)
            except ValueError as erro:
                raise TermoInvalido(str(erro)) from erro
            if monotonic()>=i.ate:
                return self._falhar(i,Falha("tempo"))
            if not self.servico.vagas.acquire(False):
                raise Falha("ocupado")
            i.consentimento = ""
            auditoria = i.recibo["pesquisa"] = dict(termo_sha256=sha(termo),consultas=[],fontes=[])
            if len(sites)==1:
                auditoria["destino"] = pesquisa.SITES[sites[0]][1]
        grupos, avisos = [], []
        try:
            for site in sites:
                nome, dominio = pesquisa.SITES[site]
                with self.lock:
                    self._vigente(i)
                    registro = dict(destino=dominio,estado="INICIADA")
                    auditoria["consultas"].append(registro)
                try:
                    itens = pesquisa.consultar(termo,site,simulado=i.recibo["simulado"])
                    estado = "OK" if itens else "SEM_TRECHOS"
                    grupos.append(itens)
                    if not itens:
                        avisos.append(f"{nome} não retornou trechos utilizáveis.")
                except ValueError as erro:
                    estado = "INDISPONIVEL"
                    avisos.append(str(erro))
                with self.lock:
                    self._vigente(i)
                    registro["estado"] = estado
        finally:
            self.servico.vagas.release()
        with self.lock:
            self._vigente(i)
            fontes = pesquisa.combinar(grupos)
            i.fontes, i.aviso = fontes, " ".join(avisos)
            i.envio["fontes"] = [{k:f[k] for k in ("id","origem","ano","titulo","trecho") if k in f}
                                  for f in fontes]
            auditoria["fontes"] = [sha(f) for f in fontes]
            return self._previa(i)

    def autorizar(self, chave):
        with self.lock:
            i = self._pendente(chave)
            exigir(not ("orientacao" in i.envio and "id" not in i.x and i.fontes is None
                        and guia.pesquisa_pedida(normalizar(i.x["texto"]))),
                   "Revise o termo e autorize a pesquisa antes do envio ao Azure.")
            i.consentimento = ""
            if monotonic()>=i.ate:
                return self._falhar(i,Falha("tempo"))
            r = i.recibo
            i.tentativa += 1
            r.update(chamadas=r["chamadas"]+1, orcado=r["reserva_tokens"])
            r["envios"].append(dict(hash=sha(i.corpo), tentativa=i.tentativa,rodada=len(i.resultados)+1))
            provedor = self.personalizado or self.servico.provedor
        try:
            inicio = monotonic()
            resposta = self.servico.chamar(Pedido(i.corpo,i.ate,i.cancelado), provedor)
            with self.lock:
                self._vigente(i)
                r["envios"][-1]["ms"] = round(1000*(monotonic()-inicio))
                if resposta.modelo:
                    r["envios"][-1]["modelo_sha256"] = sha(resposta.modelo)
                self._uso(i,resposta.uso)
                i.tentativa = 0
                if resposta.final is not None:
                    return self._final(i,resposta)
                ferramenta = next((f for f in i.opcoes if f.nome==resposta.nome),None)
                if not ferramenta or not re.fullmatch("[a-zA-Z0-9_-]{1,100}",resposta.chamada) or any(
                        res["id"]==resposta.chamada for res in i.resultados):
                    raise Falha("permissao")
                ferramenta.validar(resposta)
                if ferramenta.nome == "get_public_series":
                    # Destino fixado pelo servidor. O modelo não ganha permissão de rede.
                    return self.previa_serie(ferramenta.alvo, i)
            if ferramenta.nome in ESTRATEGIA:
                original = leitura(i.x["texto"])
                esperados = [dict(ref=t["ref"], campo=t["campo"]) for t in original]
                if not original or original != i.envio["leitura"] or resposta.argumentos["campos"] != esperados:
                    # Não ecoar fragmentos produzidos pelo modelo. Mostrar somente
                    # os campos da mensagem que o servidor não pôde reconciliar.
                    difs = [local["trecho"] if local else "(campo adicional)"
                            for local, remoto in zip_longest(i.envio["leitura"], resposta.argumentos["campos"])
                            if not local or not remoto or any(local[k] != remoto[k] for k in ("ref","campo"))]
                    with self.lock:
                        self._vigente(i)
                        falha = self._falhar(i,Falha("divergencia"))
                        falha["falha"] += " Confira " + ", ".join(difs[:4])[:300] + "."
                        return falha
                resultado = propor(self.app,i.x,registrar=False)
            elif ferramenta.nome == "analyze_study":
                temas = resposta.argumentos["temas"]
                obrigatorios = set(i.envio["obrigatorios"])
                if not obrigatorios.issubset(temas) or (not i.envio["aberta"] and set(temas)!=obrigatorios):
                    raise Falha("divergencia")
                resultado = investigar(self.app,i.x,temas=temas)
            else:
                resultado = investigar(self.app,i.x,anterior=i.anterior)
            dados = lote(resultado, ferramenta.nome)
            with self.lock:
                self._vigente(i)
                if len(bytes_json(dados))>12000:
                    raise Falha("truncada")
                i.resultado = resultado
                i.resultados.append(dict(nome=resposta.nome,id=resposta.chamada,
                                         argumentos=resposta.argumentos,dados=dados))
                r["ferramentas"].append(dict(nome=resposta.nome,alvo=ferramenta.alvo,sha256=sha(dados)))
                if ferramenta.nome == "analyze_study":
                    r["ferramentas"][-1]["temas"] = temas
                r["evidencias"].append(dados["lote"])
                if ferramenta.nome in ("validate_strategy","compile_strategy"):
                    i.opcoes.remove(ferramenta)
                else:
                    i.opcoes.clear()
                return self._previa(i)
        except Falha as erro:
            with self.lock:
                if self.atual is i:
                    r["envios"][-1]["ms"] = round(1000*(monotonic()-inicio))
                    r["envios"][-1]["falha"] = erro.codigo
                    if erro.uso:
                        try:
                            self._uso(i,erro.uso)
                        except Falha as limite:
                            return self._falhar(i,limite)
                    if erro.codigo=="429" and i.tentativa<self.limites.tentativas:
                        nova = self._previa(i)
                        nova["aviso"] = str(erro)
                        return nova
                return self._falhar(i,erro)
        except Exception:
            with self.lock:
                return self._falhar(i,Falha("formato"))

    def _vigente(self,i):
        if self.atual is not i:
            raise Falha("cancelada")
        if monotonic() >= i.ate:
            raise Falha("tempo")

    def _final(self,i,resposta):
        f = resposta.final
        if "orientacao" in i.envio:
            # O simulador de contrato anterior só devolve seletores locais.
            local = i.recibo["simulado"] and type(f) is dict and "explicacao" not in f
            validar(f,esquema_guia(i.envio["orientacao"],i.fontes,local=local))
            if resposta.nome or i.resultados or i.opcoes:
                raise Falha("permissao")
            if local:
                resultado = investigar(self.app,i.x,anterior=i.anterior,escolha=f)
            else:
                # Um rascunho ou exemplo só pode vir da interpretação local da pergunta.
                resultado = investigar(self.app,i.x,anterior=i.anterior)
                g = resultado["guia"]
                try:
                    texto = conferir_prosa(f,self.config.chave)
                except Falha as erro:
                    if erro.codigo!="educacao" or not g.get("titulo") or g["foco"] not in ("calculo","exemplo"):
                        raise
                    # Descartar a prosa inteira. Não reutilizar uma frase ou fonte dela.
                    self._vigente(i)
                    resultado["aviso"] = "O exemplo é local. A resposta do modelo não passou pela validação educativa."
                    i.recibo.update(acao="exemplo_local",tema=g["tema"],foco=g["foco"])
                    self._fechar(i,"RESPOSTA_LOCAL","")
                    return dict(self._publicar(resultado,i.x),recibo=i.recibo)
                if g["tema"] in ("hipotese","acoes"):
                    # Os exemplos genéricos de momentum podem contradizer a ideia discutida.
                    g.pop("rascunho",None)
                if g.get("titulo") and g["foco"] in ("calculo","exemplo"):
                    resultado["exemplo_local"] = resultado["resposta"]
                g.update(modelo=True)
                if not g.get("titulo"):
                    g["titulo"] = "Conversa"
                resultado["resposta"] = texto
                if i.fontes:
                    resultado["fontes"] = [item for item in i.fontes if item["id"] in f["citacoes"]]
                if i.aviso:
                    resultado["aviso"] = i.aviso
                self._vigente(i)
                self.conversa = [*i.envio.get("conversa",[])[-1:],
                                 dict(pergunta=i.envio["texto"][:480],explicacao=texto[:720])]
            self._vigente(i)
            i.recibo.update(acao="orientar", tema=f["tema"], foco=f["foco"])
            self._fechar(i,"CONCLUIDA","")
            return dict(self._publicar(resultado,i.x),recibo=i.recibo)
        validar(f,esquema_final(i.recibo["evidencias"], teste=bool(i.x.get("teste"))))
        i.recibo["acao"] = f["acao"]
        if f["acao"]=="recusar":
            raise Falha("recusa")
        if f["referencias"]!=i.recibo["evidencias"] or resposta.nome or f.get("campos"):
            raise Falha("permissao")
        if i.x.get("teste") and f["acao"]=="teste":
            resultado = dict(resposta="Conexão e resposta estruturada conferidas.")
        elif i.resultado is not None and f["acao"] in ("responder","esclarecer"):
            resultado = i.resultado
            if "proposta" in resultado:
                if i.resultados[-1]["nome"]!="prepare_backtest":
                    raise Falha("divergencia")
                if resultado["plano"] and f["acao"]!="responder":
                    raise Falha("duvida")
                if propor(self.app,i.x) != resultado:
                    raise Falha("divergencia")
                self._vigente(i)
                i.recibo.update(proposta=resultado["proposta"]["id"],intencao=sha(resultado["intencao"]),
                                plano=resultado["intencao"].get("plano"))
        else:
            raise Falha("formato")
        self._fechar(i,"CONCLUIDA","")
        return dict(self._publicar(resultado,i.x),recibo=i.recibo)
