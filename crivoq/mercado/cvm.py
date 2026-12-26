"""Cadastro e divulgações documentais. Somente arquivos locais, sem baixar anexos."""
import csv
from datetime import date, timedelta
from io import TextIOWrapper
import re
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

from quantb3.data import _date
from ..util import exigir


def _linhas(z, nome, campos):
    itens = [m for m in z.infolist() if m.filename.lower() == nome]
    exigir(len(itens) == 1 and itens[0].file_size <= 128*1024**2, "Membro CVM inválido em " + nome)
    with z.open(itens[0]) as raw, TextIOWrapper(raw, encoding="latin-1", newline="") as f:
        dados = csv.DictReader(f, delimiter=";")
        header = dados.fieldnames or []
        exigir(set(campos.split()) <= set(header) and len(set(header)) == len(header),
               "Confira as colunas de " + nome)
        for r in dados:
            exigir(None not in r and None not in r.values(), "Linha CVM incompleta em " + nome)
            yield r


def _quando(texto):
    # A entrega sem hora nunca é observável no próprio dia.
    return (date.fromisoformat(_date(texto)) + timedelta(days=1)).isoformat()


def _cnpj(texto):
    exigir(re.fullmatch(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", texto), "CNPJ do emissor inválido.")
    return texto


def _cvm(texto):
    exigir(re.fullmatch(r"[0-9]{1,6}", texto), "Código CVM inválido.")
    return texto.zfill(6)


def fca(arquivo):
    ano = arquivo.stem[-4:]
    docs = {}
    with ZipFile(arquivo) as z:
        for r in _linhas(z, f"fca_cia_aberta_{ano}.csv",
                         "ID_DOC CD_CVM CNPJ_CIA DT_RECEB DT_REFER VERSAO DENOM_CIA"):
            chave = r["ID_DOC"]
            exigir(chave.isdigit() and chave not in docs and int(r["VERSAO"]) > 0, "Documento FCA ambíguo.")
            docs[chave] = dict(documento=chave, cvm=_cvm(r["CD_CVM"]), cnpj=_cnpj(r["CNPJ_CIA"]),
                               emissor=r["DENOM_CIA"], versao=int(r["VERSAO"]), referencia=_date(r["DT_REFER"]),
                               entrega=r["DT_RECEB"], disponivel=_quando(r["DT_RECEB"]), vinculos=[])
        for r in _linhas(z, f"fca_cia_aberta_valor_mobiliario_{ano}.csv",
                         "ID_Documento CNPJ_Companhia Versao Data_Referencia Valor_Mobiliario Mercado "
                         "Sigla_Entidade_Administradora Codigo_Negociacao Data_Inicio_Negociacao Data_Fim_Negociacao"):
            if r["Valor_Mobiliario"] not in ("Ações Ordinárias", "Ações Preferenciais") or (
                    r["Mercado"] != "Bolsa" or r["Sigla_Entidade_Administradora"] != "B3"):
                continue
            codigo = r["Codigo_Negociacao"].strip().upper()
            if not re.fullmatch(r"[A-Z][A-Z0-9]{3}\d{1,2}", codigo) or not r["Data_Inicio_Negociacao"]:
                continue
            d = docs.get(r["ID_Documento"])
            exigir(d and d["cnpj"] == r["CNPJ_Companhia"] and d["versao"] == int(r["Versao"])
                   and d["referencia"] == r["Data_Referencia"], "Detalhe sem vínculo com o FCA.")
            inicio = _date(r["Data_Inicio_Negociacao"])
            fim = _date(r["Data_Fim_Negociacao"]) if r["Data_Fim_Negociacao"] else None
            exigir(not fim or inicio <= fim, "Vigência invertida no FCA.")
            d["vinculos"].append(dict(codigo=codigo, inicio=inicio, fim=fim,
                                      especie=r["Valor_Mobiliario"]))
    return list(docs.values())


def ipe(arquivo):
    with ZipFile(arquivo) as z:
        for r in _linhas(z, arquivo.stem.lower()+".csv",
                         "Categoria Codigo_CVM CNPJ_Companhia Data_Entrega Data_Referencia Versao Assunto Link_Download"):
            if r["Categoria"] not in ("Relatório Proventos", "Fato Relevante", "Aviso aos Acionistas"):
                continue
            # Construir o destino a partir dos identificadores. Nunca abrir URLs do CSV no servidor.
            query = parse_qs(urlsplit(r["Link_Download"]).query)
            chaves = ("numProtocolo", "numSequencia", "numVersao")
            url = None
            if all(len(query.get(k, [])) == 1 and re.fullmatch(r"[0-9]{1,16}", query[k][0]) for k in chaves):
                url = ("https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1"
                       + "".join("&" + k + "=" + query[k][0] for k in chaves))
            yield dict(cvm=_cvm(r["Codigo_CVM"]), cnpj=_cnpj(r["CNPJ_Companhia"]), categoria=r["Categoria"],
                       referencia=_date(r["Data_Referencia"]), entrega=r["Data_Entrega"],
                       disponivel=_quando(r["Data_Entrega"]), versao=int(r["Versao"]),
                       assunto=" ".join(r["Assunto"].split())[:300], url=url)


def cadastro(documentos, avisos, codigo, ate):
    """A existência de uma versão posterior sem linhas não autoriza repetir a anterior."""
    conhecidos = [d for d in documentos if d["disponivel"] <= ate and d["referencia"] <= ate]
    identificados = {(d["cvm"], d["cnpj"]) for d in conhecidos for v in d["vinculos"]
                     if v["codigo"] == codigo and v["inicio"] <= ate}
    if len(identificados) != 1:
        return dict(estado="AMBIGUO" if identificados else "SEM_VINCULO", historico=[], avisos=[])
    cvm, cnpj = identificados.pop()
    historico = []
    for d in sorted(conhecidos, key=lambda x: (x["referencia"], x["versao"], int(x["documento"]))):
        if (d["cvm"], d["cnpj"]) != (cvm, cnpj):
            continue
        vinculos = [v for v in d["vinculos"] if v["codigo"] == codigo and v["inicio"] <= ate]
        historico.append(dict(d, vinculos=vinculos))
    atual = historico[-1]
    ativos = [v for v in atual["vinculos"] if not v["fim"] or ate <= v["fim"]]
    if len(ativos) > 1:
        estado = "AMBIGUO"
    elif ativos:
        estado = "VIGENTE"
    elif atual["vinculos"]:
        estado = "ENCERRADO"
    else:
        estado = "SEM_DETALHE"
    # IPE registra documentos do emissor. Não presumir valor nem direito para uma classe específica.
    itens = [a for a in avisos if (a["cvm"], a["cnpj"]) == (cvm, cnpj) and a["disponivel"] <= ate]
    itens.sort(key=lambda a: (a["disponivel"], a["versao"]), reverse=True)
    return dict(estado=estado, emissor=atual["emissor"], cvm=cvm, cnpj=cnpj,
                historico=historico, avisos=itens)
