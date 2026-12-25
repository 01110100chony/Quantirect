"""Uma API de aplicação para o chat, a CLI e notebooks."""
from .perfil import medir
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from . import fontes, contratos, memoria, conversa, arquivo, sdk
from .util import sha, exigir
from .diario import Diario
from .estudo import _simular
from .contratos import copia, selar
from .consulta import responder

@medir("fontes.carregar")
def selecionar(proposta, *, filtrar=False, simbolos=()):
    exigir(type(filtrar) is bool,"Calendário inválido")
    if proposta["perfil"]=="documento":
        exigir(not filtrar and not simbolos,"O caso ITR tem base própria")
        return fontes.documento()
    if simbolos:
        exigir(proposta["mercado"]=="acoes" and not filtrar,"Recorte disponível em ações")
        return fontes.padrao("acoes",simbolos=tuple(sorted(set(simbolos))))
    return fontes.padrao(proposta["mercado"],filtrar=filtrar)

@medir("fontes.restaurar")
def restaurar(p):
    d=p["dados"]
    perfil=d["origem"]["perfil"]
    if perfil=="documento":return fontes.documento()
    if perfil=="acoes":
        base=fontes.padrao("acoes")
        if base.identidade!=d["identidade"]:
            base=fontes.padrao("acoes",simbolos=tuple(d["universo"]))
        return base
    if perfil in ("ltn","tesouro","ltn_filtrada"):
        return fontes.padrao(p["mercado"],filtrar=perfil=="ltn_filtrada")
    raise ValueError("Reprodução requer a base local autorizada com os mesmos hashes.")

def _elegivel(e):
    arquivo.checar(e)
    v=e["auditoria"]
    exigir(e["origem"]["classe"]=="HISTORICO_DOCUMENTADO","Procedência inelegível para o aceite histórico.")
    exigir(e["plano"]["mandato"]["tipo"]=="DSL","Sinal externo não elegível para aceite histórico.")
    exigir(e["conclusao"]!="DIVERGENTE" and v["livro"]==v["reexecucao"]=="PASSOU" and
           all(e[k]["estado"]=="PASSOU" for k in ("lean","garantias","adversario")),
           "Verificação obrigatória ausente ou divergente.")
    exigir(e["garantias"]["vinculo"]["memoria_sha256"]==e["economia"],"Vínculo formal divergente")
    exigir(not e["garantias"].get("indefinidas"),"Métrica sem cobertura")
    if e["memoria"]["mercado"]=="acoes":
        exigir(v["prefixo"]=="PASSOU","Prefixo sem cobertura")
    exigir(e["controles"]["referencia"]["estado"]=="PASSOU","Curva de referência pendente")

def _assinante(nome,motivo):
    import unicodedata
    exigir(isinstance(nome,str),"Identificação ausente")
    nome=unicodedata.normalize("NFKC",nome)
    exigir(all(unicodedata.category(c)!="Cf" for c in nome),"Identificação com caracteres invisíveis")
    exigir(type(nome) is str and len(nome.strip())>=2 and type(motivo) is str and len(motivo.strip())>=10,
           "Identifique o responsável e documente a revisão.")
    return " ".join(nome.casefold().split())

def _pessoa(valor,motivo="Identidade declarada localmente"):
    if isinstance(valor,tuple) and len(valor)==2:
        identificador, nome=valor
    else:
        nome=valor
        identificador=sha(_assinante(nome,motivo))
    return dict(id=_assinante(identificador,motivo),nome=_assinante(nome,motivo))

def _exposicao(p,apos=None):
    d=p["dados"]
    return dict(mercado=p["mercado"],dados=d["id"],universo=d["universo"],
                fontes=sorted(x["sha256"] for x in d["origem"]["brutos"]),
                intervalo=[apos or d["cobertura"][0],p["politicas"]["periodo"][1]])

def _anteriores(eventos,escopo):
    achados=[]
    for x in eventos:
        if x["tipo"] not in ("ACESSO","RESERVA_ABERTA"):continue
        a=x["escopo"]
        mesmo=a["dados"]==escopo["dados"] or (
              set(a["fontes"]) & set(escopo["fontes"]) and set(a["universo"]) & set(escopo["universo"]))
        if mesmo and a["mercado"]==escopo["mercado"] and max(a["intervalo"][0],escopo["intervalo"][0]) <= min(a["intervalo"][1],escopo["intervalo"][1]):
            achados.append(x["seq"])
    return sorted(achados)

class Auditor:
    """Diário de um espaço de pesquisa. Instancie com uma pasta e mantenha o id confirmado."""
    def __init__(self,pasta=".crivo",*,lean=True,modelo=None,autor=None,executor=None):
        import getpass
        local=getpass.getuser()
        self.autor=_pessoa(local if autor is None else autor)
        self.executor=_pessoa(local if executor is None else executor)
        self.diario=pasta if isinstance(pasta,Diario) else Diario(pasta)
        self.lean=lean
        self.modelo=modelo

    @contextmanager
    def _tentar(self,tipo,ref):
        try:
            yield
        except Exception as exc:
            self.diario.registrar("FALHA",ref,operacao=tipo,motivo=str(exc)[:380])
            raise

    @medir("api.propor")
    def propor(self,texto,anterior=None):
        if isinstance(anterior,str):
            anterior=self.diario.obter(anterior,"PROPOSTA")
        with self._tentar("INTERPRETAR",None):
            p=conversa.propor(texto,anterior,modelo=self.modelo)
            self.diario.registrar("PROPOSTA",p["id"],p,estado=p["estado"],pai=p.get("pai"))
            return p

    @medir("api.preparar")
    def preparar(self,proposta,*,base=None,filtrar=False,simbolos=()):
        if isinstance(proposta,str):proposta=self.propor(proposta)
        p=copia(proposta)
        with self._tentar("PREPARAR",p.get("id")):
            conversa.confirmar(p)
            exigir(not (base is not None and (filtrar or simbolos)),"Escolha base própria ou recorte de demonstração.")
            if base is None:base=selecionar(p,filtrar=filtrar,simbolos=simbolos)
            self.diario.registrar("PROPOSTA",p["id"],p,estado=p["estado"],pai=p.get("pai"))
            return self._guardar(contratos.plano(p,base))

    def _guardar(self,p):
        self.diario.registrar("PLANO",p["id"],p,proposta=p["proposta"]["id"],dados_id=p["dados"]["id"])
        return p

    def preparar_externo(self,sinal,mandato,*,base=None,parametros=None):
        with self._tentar("MANDATO",None):
            if base is None:base=fontes.padrao("ltn")
            if callable(sinal):
                d=contratos.dados(base)
                escopo=_exposicao(dict(mercado=d["mercado"],dados=d,politicas={"periodo":d["cobertura"]}))
                self.diario.registrar("ACESSO",d["id"],escopo=escopo,modo="CALLBACK_EXTERNO")
            p,m=sdk.preparar_externo(sinal,mandato,base,parametros)
            self.diario.registrar("PROPOSTA",p["id"],p,estado=p["estado"])
            return self._guardar(contratos.plano(p,base,mandato=m))

    def _executar(self,p,confirmado,base,lean,comparar_python=None,parametros=None,gravacao=None,modo_python="declarado"):
        exigir(type(lean) is bool,"lean deve ser booleano")
        if base is None:base=restaurar(p)
        contratos.checar_plano(p,base,confirmado)
        res=_simular(p["proposta"],base=base,lean=lean,comparar_python=comparar_python,
                     parametros=parametros,fita_externa=p["mandato"].get("fita"),confirmado=p,gravacao=gravacao,modo_python=modo_python)
        contratos.checar_plano(p,base,confirmado)
        return arquivo.checar(contratos.estudo(p,res))

    @medir("api.executar")
    def executar(self,plano,*,confirmado,base=None,lean=None,comparar_python=None,parametros=None,modo_python="declarado"):
        with self._tentar("EXECUTAR",confirmado):
            if isinstance(plano,str):plano=self.diario.obter(plano,"PLANO")
            p=copia(plano)
            contratos.validar(p,"crivo.plano/2")
            exigir(p["id"]==confirmado,"O plano mudou. Revise a nova proposta antes de confirmar.")
            self.diario.obter(confirmado,"PLANO")
            if base is None:base=restaurar(p)
            contratos.checar_plano(p,base,confirmado)
            self.diario.registrar("ACESSO",confirmado,escopo=_exposicao(p),modo="EXPLORACAO")
            e=self._executar(p,confirmado,base,self.lean if lean is None else lean,comparar_python,parametros,modo_python=modo_python)
            self.diario.registrar("ESTUDO",e["id"],e,plano=confirmado,titulo=e["proposta"]["titulo"],
                classe=e["origem"]["classe"],final_cent=e["resumo"]["final_cent"],
                lean=e["lean"]["estado"],recibo=arquivo.recibo(e)["id"],autor=self.autor,executor=self.executor)
            return e

    verificar=executar

    def obter(self,id):
        return arquivo.checar(self.diario.obter(id,"ESTUDO"))

    def historico(self):
        vistos={}
        for e in self.diario.eventos():
            if e["tipo"]=="ESTUDO" and e["ref"] not in vistos:
                vistos[e["ref"]]=dict(id=e["ref"],**{k:e[k] for k in ("titulo","classe","final_cent","lean","utc")})
        return list(vistos.values())

    def consultar(self,id,texto):
        e=self.obter(id)
        resposta=responder(texto,e)
        return dict(estudo=id,memoria=e["economia"],resposta=resposta or
                    "Não há evidência para essa pergunta. Consulte uma data, os custos ou o último sinal.")

    def comparar(self,id,outro=None,*,csv=None):
        a=self.obter(id)
        exigir((csv is None)!=(outro is None),"Use CSV de saldos ou um segundo estudo.")
        if csv is not None:
            d=memoria.comparar_saldos(a["memoria"],csv)
            d.update(estudo=id,arquivo_sha256=sha(csv.encode()),explicacao=None,
                     nota="A comparação cobre somente os saldos fornecidos. A causa exige a memória de operações.")
        elif isinstance(outro,str):
            b=self.obter(outro)
            d=memoria.comparar(a["memoria"],b["memoria"])
            d.update(estudo=id,segundo=outro,explicacao=None)
            _explicar_calendario(d,a,b)
        else:
            if outro.get("formato")=="crivo.estudo/2":arquivo.checar(outro)
            d=memoria.comparar(a["memoria"],outro)
            d.update(estudo=id,explicacao=None)
        self.diario.registrar("COMPARACAO",id,resultado=sha(d),modo=d["modo"],coincide=d["coincide"])
        return d

    @medir("api.exportar")
    def exportar(self,id,destino=None):
        return arquivo.exportar(self.obter(id),destino)

    @medir("api.reproduzir")
    def reproduzir(self,estudo,*,base=None,lean=None,estrito=False):
        """O modo estrito devolve RECUSADO com motivos se não comprovar o dossiê inteiro."""
        try:
            return self._reproduzir(estudo,base,lean,estrito)
        except Exception as exc:
            if not estrito:
                raise
            return dict(estado="RECUSADO",integral=False,escopo="ESTRITO",aceite_herdado=False,
                        motivos=["DOCUMENTO_OU_EXECUCAO"],detalhe=str(exc),erro=type(exc).__name__)

    def _reproduzir(self,estudo,base,lean,estrito):
        """Reabre o conteúdo. Uma reexecução externa não importa autorizações."""
        local=isinstance(estudo,str) and len(estudo)==64 and all(c in "0123456789abcdef" for c in estudo)
        e=self.obter(estudo) if local else (arquivo.checar(estudo) if isinstance(estudo,dict) else arquivo.reabrir(estudo))
        with self._tentar("REPRODUZIR",e["id"]):
            p=copia(e["plano"])
            self.diario.registrar("ACESSO",p["id"],escopo=_exposicao(p),modo="REPRODUCAO")
            novo=self._executar(p,p["id"],base,self.lean if lean is None else lean,gravacao=e.get("comparacao_python"))
            r0,r1=arquivo.recibo(e)["id"],arquivo.recibo(novo)["id"]
            checks={"MEMORIA":novo["economia"]==e["economia"], "RESUMO":sha(novo["resumo"])==sha(e["resumo"]),
                    "ID":novo["id"]==e["id"],"RECIBO":r0==r1}
            for nome,obj in [("ORIGINAL",e),("REPETICAO",novo)]:
                for k in ("lean","garantias","adversario"):
                    checks[nome+"_"+k.upper()]=obj[k]["estado"]=="PASSOU"
                checks[nome+"_REFERENCIA"]=obj["controles"]["referencia"]["estado"]=="PASSOU"
                checks[nome+"_LIVRO"]=obj["auditoria"]["livro"]==obj["auditoria"]["reexecucao"]=="PASSOU"
                checks[nome+"_COBERTURA"]=not obj["garantias"].get("indefinidas")
                checks[nome+"_CONCLUSAO"]=obj["conclusao"]!="DIVERGENTE"
            motivos=[k for k,v in checks.items() if not v]
            if not estrito:
                exigir(checks["MEMORIA"] and checks["RESUMO"],"Reexecução econômica divergente")
            out=dict(economia=novo["economia"],estado="RECUSADO" if motivos and estrito else "COINCIDE",
                     estudo=e["id"],id_novo=novo["id"],integral=not motivos, motivos=motivos,
                     escopo="ESTRITO" if estrito else "MEMORIA_E_RESUMO",recibos_identicos=r0==r1,
                     recibo=r0,recibo_novo=r1,mesmo_id=checks["ID"],lean=novo["lean"]["estado"],
                     garantias=novo["garantias"]["estado"],referencia=novo["controles"]["referencia"]["estado"],
                     original=e["apresentacao"],repeticao=novo["apresentacao"],aceite_herdado=False)
            if local and not motivos:
                self.diario.registrar("REPRODUZIDO",e["id"],recibo=r1,integral=True)
            else:
                self.diario.registrar("REPETICAO_ECONOMICA",e["id"],resumo=out)
            return out

    def atualizar_legado(self,origem,*,confirmado=None,base=None,lean=None):
        """Sem confirmação, devolve só a nova proposta vinculada ao estudo antigo."""
        anterior=arquivo.ler_legado(origem)["estudo"]
        exigir(anterior["plano"]["mandato"]["tipo"]=="DSL","Recrie o mandato externo separadamente.")
        dados=base if base is not None else restaurar(anterior["plano"])
        p=self.preparar(anterior["proposta"],base=dados)
        if confirmado is None:
            return dict(anterior=anterior["id"],plano=p,aceite_herdado=False)
        e=self.executar(p,confirmado=confirmado,base=dados,lean=lean)
        dif=memoria.comparar(anterior["memoria"],e["memoria"])
        self.diario.registrar("ATUALIZACAO",e["id"],estudo_anterior=anterior["id"],diferencas=sha(dif))
        return dict(anterior=anterior["id"],estudo=e,diferencas=dif,aceite_herdado=False)

    def revisar_origem(self,id,responsavel,motivo):
        return self._revisar(id,responsavel,motivo,False)

    def aceitar_historico(self,id,responsavel,motivo):
        return self._revisar(id,responsavel,motivo,True)

    def _revisar(self,id,nome,motivo,aceite):
        with self._tentar("REVISAO",id):
            self.diario.verificar()
            e=self.obter(id)
            _elegivel(e)
            pessoa=_pessoa(nome,motivo)
            r=arquivo.recibo(e)["id"]
            def condicao(eventos):
                eventos=[x for x in eventos if x["ref"]==id]
                exigir(any(x["tipo"]=="REPRODUZIDO" and x.get("integral") is True and x.get("recibo")==r for x in eventos),
                       "Reexecute o estudo local com todos os verificadores.")
                exigir(not any(x["tipo"]=="ACEITE_HISTORICO" for x in eventos),"Já há um aceite local.")
                exigir(not any(x["tipo"]=="COMPARACAO" and not x["coincide"] and
                               x["modo"] in ("RECONCILIACAO","SOMENTE_SALDOS","LEGADO") for x in eventos),"Reconciliação divergente.")
                if aceite:
                    revisores=[dict(id=x["responsavel_id"],nome=x["responsavel"]) for x in eventos
                               if x["tipo"]=="ORIGEM_CONFERIDA" and x.get("recibo")==r and x.get("responsavel_id")]
                    execucoes=[x for x in eventos if x["tipo"]=="ESTUDO" and x.get("recibo")==r]
                    envolvidos=revisores+[x[k] for x in execucoes for k in ("autor","executor")]
                    exigir(execucoes and revisores and all(pessoa["id"]!=v["id"] and pessoa["nome"]!=v["nome"]
                            for v in envolvidos),"Origem pendente ou responsáveis não distintos.")
            return self.diario.registrar("ACEITE_HISTORICO" if aceite else "ORIGEM_CONFERIDA",id,
                condicao=condicao,responsavel=pessoa["nome"],responsavel_id=pessoa["id"],motivo=motivo,recibo=r,natureza="LOCAL_DECLARATORIA",
                envio_ordens=False,promocao=False)

    def congelar(self, familia, p, corte, criterio="excesso líquido composto contra a referência", *, base=None):
        """Calcula apenas até o corte. A primeira abertura reservada vem na sessão seguinte."""
        from . import prefixo
        exigir(type(familia) is str and familia.strip() and type(criterio) is str and criterio.strip(),
               "Identifique família e critério")
        contratos.validar(p, "crivo.plano/2")
        self.diario.obter(p["id"], "PLANO")
        ini, fim = p["politicas"]["periodo"]
        exigir(date.fromisoformat(corte).isoformat() == corte and ini <= corte < fim,
               "Corte fora do período")
        if base is None:
            base = restaurar(p)
        contratos.checar_plano(p, base, p["id"])
        m = base.dados
        dias = m.calendar if base.mercado == "acoes" else m.dias
        exigir(corte in dias[:-2], "Corte requer sessão e ao menos dois retornos posteriores")
        primeira = dias[dias.index(corte) + 1]
        with self._tentar("CONGELAR", p["id"]):
            desenvolvimento = _exposicao(p)
            desenvolvimento["intervalo"] = [dias[0], corte]
            self.diario.registrar("ACESSO", p["id"], escopo=desenvolvimento, modo="PREFIXO")
            fixo = prefixo.congelar(p, base, corte)
            contratos.checar_plano(p, base, p["id"])
            reg = selar(dict(formato="crivo.reserva/2", familia=familia.strip(), plano=p["id"],
                             corte=corte, criterio=criterio, prefixo=fixo, escopo=_exposicao(p, primeira)))
            self.diario.registrar("RESERVA", reg["id"], reg)
            return reg

    def avaliar(self, reserva, *, confirmado, base=None, lean=None):
        """Confere a trajetória anterior no estudo completo. O diário registra a abertura antes do cálculo."""
        from . import prefixo
        from .contestacao import estatisticas
        if not isinstance(reserva, str):
            contratos.validar(reserva, "crivo.reserva/2")
            reserva = reserva["id"]
        x = self.diario.obter(reserva, "RESERVA")
        contratos.validar(x, "crivo.reserva/2")
        exigir(x["plano"] == confirmado, "Plano da reserva divergente")
        p = self.diario.obter(confirmado, "PLANO")
        acessos = []

        def controlar(eventos):
            exigir(not any(e["tipo"] == "RESERVA_ABERTA" and e["ref"] == x["id"] for e in eventos),
                   "Reserva já aberta")
            acessos.extend(_anteriores(eventos, x["escopo"]))

        self.diario.registrar("RESERVA_ABERTA", x["id"], condicao=controlar, escopo=x["escopo"])
        with self._tentar("AVALIAR", x["id"]):
            if base is None:
                base = restaurar(p)
            e = self.executar(p, confirmado=confirmado, base=base, lean=lean)
            digest = prefixo.conferir(x["prefixo"], e, x["corte"], base=base)
            exigir(e["conclusao"] != "DIVERGENTE" and e["controles"]["referencia"]["estado"] == "PASSOU",
                   "Estudo ou referência divergente. Avaliação bloqueada.")
            rows = [r for r in e["memoria"]["saldos"] if r["dia"] >= x["corte"]]
            exigir(len(rows) >= 3 and rows[0]["dia"] == x["corte"],
                   "Corte requer sessão e ao menos dois retornos posteriores")
            return dict(estudo=e["id"], reserva=x["id"], pares=len(rows)-1, estado_inicial=rows[0],
                        prefixo_conferido=True, prefixo_sha256=digest,
                        acesso_anterior=bool(acessos), primeiro_acesso=min(acessos) if acessos else None,
                        uso="RETROSPECTIVO" if acessos else "SEM_ACESSO_ANTERIOR_OBSERVADO_NO_DIARIO",
                        inedito_comprovado=False, estatisticas=estatisticas(rows),
                        pares_sha256=sha([[r["dia"], r["nav_cent"], r["referencia_cent"]] for r in rows]))

def _explicar_calendario(d,a,b):
    perfis=[e["origem"]["perfil"] for e in (a,b)]
    if sorted(perfis)!=["ltn","ltn_filtrada"] or a["ir"]!=b["ir"]:return
    controles=[e["controles"]["calendarios"] for e in (a,b)]
    if any(x.get("estado")!="PASSOU" for x in controles) or controles[0]["grades"]!=controles[1]["grades"]:return
    if any(e["conclusao"]=="DIVERGENTE" or e["plano"]["mandato"]["tipo"]!="DSL" for e in (a,b)):return
    i=perfis.index("ltn_filtrada")
    filtrada=(a,b)[i]
    rem=filtrada["origem"]["removidas"]
    if controles[i]["removidas"]!=rem or not rem:return
    for e,c in zip((a,b),controles):
        g=c["grades"]["ambos" if c["removidas"] else "completo"]
        exigir(e["resumo"]["final_cent"]==g["fim_cent"] and e["resumo"]["referencia_cent"]==g["cdi_cent"],
               "Decomposição não pertence ao estudo")
    d["vinculo"]=selar(dict(metodo="CENARIOS_DE_AGENDA_E_SINAL/1",direcao=[a["id"],b["id"]],
        evidencias=[c["evidencia"] for c in controles],camadas=list(d["camadas"]),grades=controles[0]["grades"]))
    c,f=(a,b) if i else (b,a)
    dif=next(((x["dia"],y["dia"]) for x,y in zip(c["memoria"]["decisoes"],f["memoria"]["decisoes"]) if x["dia"]!=y["dia"]),None)
    fmt=lambda t:date.fromisoformat(t).strftime("%d/%m/%Y")
    deslocamento=f" A decisão de {fmt(dif[0])} passou para {fmt(dif[1])}." if dif else ""
    d["explicacao"]=(f"Na variante filtrada, {len(rem)} datas saíram da agenda e da série do sinal. "
        f"A primeira foi {fmt(rem[0])}. O CDI diário foi mantido.{deslocamento} "
        "A recontagem Python separou o efeito da agenda do efeito das observações. "
        "O impacto exibido segue a ordem dos dois estudos selecionados.")
