"""Dossiê determinístico. A importação confere a integridade sem conceder autoridade local."""
from .perfil import medir
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from io import BytesIO
from . import __version__
from .contratos import validar,selar
from .util import ler,exigir,sha,bytes_json
from .memoria import csv_saldos

@medir("arquivo.conferir")
def checar(e):
    try:
        return _checar(e)
    except (KeyError,TypeError,AttributeError,IndexError) as exc:
        raise ValueError(f"Estrutura do dossiê incompleta ou inválida. Campo {exc}") from exc

def _checar(e):
    validar(e,"crivo.estudo/2")
    p,m=e["plano"],e["memoria"]
    validar(p,"crivo.plano/2")
    validar(p["dados"],"crivo.dados/1")
    from .conversa import confirmar
    confirmar(p["proposta"])
    exigir(m["formato"]=="crivo.memoria/2" and e["versao"]==p["versao"]==__version__,"Versão incompatível")
    exigir(sha(m)==e["economia"],"Memória econômica alterada")
    exigir(m["origem"]==p["dados"]["identidade"]==sha(e["origem"])==sha(p["dados"]["origem"]),
           "Origem divergente")
    exigir(sha(p["ir"])==sha(e["ir"])==m["regra"]==p["proposta"]["ir_sha256"] and
           p["proposta"]==e["proposta"] and e["codigo"]==p["proposta"]["codigo"] and
           sha(e["codigo"].encode())==m["texto"],"Regra divergente")
    exigir(e["entrada_python"]==p["mandato"].get("fita") and m["sinal_externo"]==
           (sha(e["entrada_python"]) if e["entrada_python"] else None),"Fita divergente")
    exigir(e["auditoria"]["aceite_humano"] is None and not any(e["auditoria"][k] for k in
           ["promocao","envio_ordens","monitoramento"]),"Dossiê não concede aprovação")
    from .estudo import _resumo, _sinal, classificar
    from .memoria import CAMADAS,conferir_referencia
    exigir(all(type(m[k]) is list for k in CAMADAS),"Camada ausente na memória")
    exigir(m["classe"]==e["origem"]["classe"] and
           e["origem"]["mercado"]==p["mercado"]==m["mercado"] and
           p["politicas"]["referencia"]==m["referencia"] and
           p["politicas"]["periodo"]==[m["saldos"][0]["dia"],m["saldos"][-1]["dia"]],
           "Política ou classe incompatível com a simulação")
    for chave in ("lean","garantias","adversario","estatistica"):
        camada=e[chave]
        exigir(isinstance(camada,dict) and camada.get("estado") in (
            "PASSOU","FALHOU","NAO_EXECUTADO","INCONCLUSIVO","DESCRITIVO"),"Camada inválida "+chave)
        if chave!="estatistica":
            exigir(type(camada.get("detalhe")) is str and camada["detalhe"],"Sem evidência de "+chave)
    from . import atestado, sdk, equiponderada
    from .situacao import apresentar
    atestado.checar(e)
    exigir(e["apresentacao"]==apresentar(e),"Apresentação incompatível com as verificações")
    if e["comparacao_python"] is not None:
        sdk.checar_comparacao(e["comparacao_python"],m)
    g=e["garantias"]
    if g["estado"]!="FALHOU":
        exigir(g["vinculo"]["estado"]=="PASSOU" and g["vinculo"]["memoria_sha256"]==e["economia"],
               "Sem vínculo com a memória do verificador")
    if g["estado"]=="PASSOU":
        exigir(e["lean"]["estado"]==g["ordens"]["lean"]["estado"]==g["metricas"]["estado"]=="PASSOU",
               "Verificações incompletas")
    if e["lean"]["estado"]=="PASSOU":
        if m["mercado"]=="acoes":
            t=e["lean"]["passos"]
            exigir(t["modelo"]["status"]=="checked" and t["sinais"]["status"]==t["liquidacao"]["status"]=="matched"
                   and t["livro"]["estado"]=="PASSOU" and t["livro"]["sessoes"]==len(m["saldos"])
                   and t["liquidacao"]["trades"]==len(m["negocios"]),
                   "Instâncias de ações ausentes")
        else:
            exigir(e["lean"]["sessoes"]==len(m["saldos"]) and
                   e["lean"]["saldo_cent"]==m["saldos"][-1]["nav_cent"],"Replay final inconsistente")
    ad=e["adversario"]
    if ad["estado"]=="PASSOU":
        exigir(ad["metricas"] and all(x["estado"]=="PASSOU" for x in ad["metricas"])
               and ad["mutacoes"] and not any(x["estado"]=="ESCAPOU" for x in ad["mutacoes"])
               and ad["causalidade"]["estado"]!="DIVERGENTE" and ad["envio_ordens"] is False,
               "Parecer adversarial sem evidências suficientes")
    exigir(e["conclusao"]==classificar(e["auditoria"],ad,e["lean"],g,e["comparacao_python"],
           m["classe"] in ("SINTETICO","MISTO"),e["alertas"],e["estatistica"],m["mercado"]=="acoes"),
           "Conclusão incompatível com as verificações")
    ref=e["controles"]["referencia"]
    if m["mercado"]=="acoes":
        equiponderada.checar(m,e["resumo"],ref)
        if ref["estado"]=="PASSOU":
            equiponderada.checar_estatisticas(ref,e["controles"]["estatisticas"])
        else:
            exigir(e["conclusao"]=="DIVERGENTE" and ad["estado"]=="FALHOU" and
                   e["estatistica"]["estado"]==e["controles"]["estatisticas"]["estado"]=="INCONCLUSIVO",
                   "Referência divergente sem bloqueio")
    else:
        exigir(ref==conferir_referencia(m),"Referência de juros inconsistente")
    exigir(
           e["controles"]["estatisticas"]["n"]<=len(m["saldos"])-1 and
           e["controles"]["calendarios"]["estado"] in ("FORA_DO_ESCOPO","PASSOU"),"Controle inconsistente")
    exigir(bool(e["critica"]) and e["sinal"]==_sinal(m),"Críticas ausentes ou sinal divergente")
    exigir(e["resumo"]["deslizamento_cent"]==sum(x.get("deslizamento_cent",0) for x in m["negocios"])
           and e["resumo"]["spread_cent"]==sum(x.get("spread_cent",0) for x in m["negocios"]),"Custos divergentes")
    exigir(all(e["resumo"][k]==v for k,v in _resumo(m).items()),"Resumo divergente da memória")
    return e

@medir("arquivo.recibo")
def recibo(e):
    """Referência acíclica. O estudo econômico não depende do identificador do recibo."""
    checar(e)
    return selar(dict(formato="crivo.recibo/2",estudo=e["id"],memoria=e["economia"],
                dados=e["plano"]["dados"]["id"],plano=e["plano"]["id"],versao=__version__,
                verificacoes={k:sha(e[k]) for k in ("lean","vinculo","garantias","adversario","controles","auditoria","critica","apresentacao","comparacao_python")}))
    
def partes(e):
    return _partes(e,recibo(e),dict(lean=e["lean"],garantias=e["garantias"],vinculo=e["vinculo"],
                    referencia=e["controles"]["referencia"],apresentacao=e["apresentacao"]))

@medir("arquivo.serializar")
def _partes(e,r,verificacao):
    mem=e["memoria"]
    out={nome+".json":bytes_json(obj)+b"\n" for nome,obj in (
         ("estudo",e),("recibo",r),("memoria",mem),("plano",e["plano"]),("dados",e["plano"]["dados"]),
         ("adversario",e["adversario"]),("verificacao",verificacao))}
    out["saldos.csv"]=csv_saldos(mem).encode()
    out["estrategia."+("qb" if mem["mercado"]=="acoes" else "crivo")]=e["codigo"].encode()
    for k in ["decisoes","negocios","eventos","tentativas"]:
        out[k+".jsonl"]=b"".join(bytes_json(o)+b"\n" for o in mem[k])
    out["SHA256SUMS"]="".join(sha(v)+"  "+k+"\n" for k,v in sorted(out.items())).encode()
    return out

@medir("arquivo.zip")
def exportar(estudo,destino=None):
    buf=BytesIO()
    with ZipFile(buf,"w") as z:
        for nome,b in sorted(partes(estudo).items()):
            f=ZipInfo(nome,(1980,1,1,0,0,0))
            f.create_system=3  # mesmo cabeçalho para dossiês de Windows e Linux
            f.external_attr=0o600<<16
            z.writestr(f,b,compress_type=ZIP_DEFLATED)
    if destino is None:return buf.getvalue()
    with Path(destino).open("xb") as out:out.write(buf.getvalue())
    return Path(destino)

@medir("arquivo.reabrir")
def reabrir(arquivo):
    return _abrir(arquivo,False)


def ler_legado(arquivo):
    """Inspeção de Y 0.3.1, sem alterar o objeto nem criar registros de execução."""
    e=_abrir(arquivo,True)
    return dict(versao=e["versao"],estudo=e,estado="SOMENTE_LEITURA",aceite_herdado=False,
                escopo="Identidades e artefatos originais. Sem vínculo formal por etapa ou reprodução estrita.")


def _abrir(arquivo,legado):
    if isinstance(arquivo,bytes):arquivo=BytesIO(arquivo)
    with ZipFile(arquivo) as z:
        nomes=z.namelist()
        exigir(len(set(nomes))==len(nomes) and "estudo.json" in nomes and
               sum(f.file_size for f in z.infolist())<=256*1024*1024,"Dossiê inválido, repetido ou grande demais")
        e=ler(z.read("estudo.json"))
        if legado:
            validar(e,"crivo.estudo/1")
            p=validar(e["plano"],"crivo.plano/1")
            dados=validar(p["dados"],"crivo.dados/1")
            exigir(e["versao"]==p["versao"]=="0.3.1" and e["economia"]==sha(e["memoria"]),
                   "Versão ou memória legada incompatível")
            r=selar(dict(formato="crivo.recibo/1",estudo=e["id"],memoria=e["economia"],
                    dados=dados["id"],plano=p["id"],versao=e["versao"],
                    verificacoes={k:sha(e[k]) for k in ("lean","garantias","adversario","controles","auditoria","critica")}))
            ex=_partes(e,r,dict(lean=e["lean"],garantias=e["garantias"]))
        else:
            ex=partes(checar(e))
        exigir(set(nomes)==set(ex),"Inventário do dossiê divergente")
        for k,v in ex.items():
            exigir(z.read(k)==v,"Artefato divergente "+k)
    return e
