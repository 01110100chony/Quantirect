"""Procedência por artefato, com verificação dos dados normalizados antes do uso."""

from dataclasses import dataclass, replace
from itertools import chain, pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

from crivo import mercado as mercado_crivo
from crivo.dados import carregar
from quantb3.lab import Dataset, _digest
from quantb3 import sources
from quantb3.cvm import convert

from . import CR, QB, PACOTE
from .util import abrir, exigir, arquivo, sha

DADOS = PACOTE / "dados"
FIXOS = abrir(PACOTE / "fixos.json")
RAIZES = {"Crivo": CR / "data", "QuantB3": QB / "examples", "CrivoLab": DADOS}


def fixo(chave):
    nome, arq = chave.split("/", 1)
    p = RAIZES[nome] / arq
    exigir(arquivo(p) == FIXOS["brutos"][chave], "Alteração no insumo de referência " + chave)
    return p


def inventario():
    rows = abrir(fixo("CrivoLab/recibos.json"))
    mapa = {x["nome"]: x for x in abrir(fixo("CrivoLab/migracao.json"))}
    for r in rows:
        a = r["nativo"]
        p = (CR if a["motor"] == "Crivo" else QB) / a["recibo"]["nome"]
        if a["motor"] == "Crivo":
            linha = mapa[a["recibo"]["nome"]]
            exigir(
                linha["origem"] == a["recibo"]["sha256"] and arquivo(p) == linha["nova"],
                "Referência de migração divergente",
            )
            exigir(abrir(p)["trilha"] == linha["trilha"], "Trilha modificada")
        else:
            exigir(arquivo(p) == a["recibo"]["sha256"], "Recibo anterior modificado")
        exigir(r["id"] == sha({k: v for k, v in r.items() if k != "id"}), "Inventário modificado")
    exigir(len({r["id"] for r in rows}) == 15, "Inventário incompleto")
    return rows


def _itens(paths):
    arquivos = []
    for path in map(Path, paths):
        nomes = sorted(path.glob("*.csv")) if path.is_dir() else [path]
        exigir(bool(nomes), "Pasta sem arquivos CSV")
        arquivos.extend(dict(nome=p.name, sha256=arquivo(p)) for p in nomes)
    return arquivos


def _selo(m):
    if isinstance(m, Dataset):
        return dict(
            barras=_digest(m.bars),
            fundamentos=_digest(m.fundamentals),
            eventos=_digest(m.actions),
            calendario=_digest(m.calendar),
        )
    return dict(
        volume=sha([[d, v, n] for (d, v), n in sorted((m.volume or {}).items())]),
        perfil=m.nome,
        inicio=m.inicio_estudo,
        referencia=m.benchmark,
        livros=sha(m.livros),
        calendario=sha(m.dias),
        taxas=sha(m.taxas),
        vencimentos=sha(m.longos),
        juros=sha(m.juros),
        divulgacoes=sha([m.conhecido(i) for i in range(len(m.dias))]),
    )


@dataclass(frozen=True)
class Base:
    mercado: str
    dados: object
    origem: dict
    identidade: str

    def conferir(self):
        exigir(
            self.identidade == sha(self.origem) and self.origem["mercado"] == self.mercado,
            "Origem modificada",
        )
        o = self.origem
        exigir(o["normalizados"] == _selo(self.dados), "Dados alterados após a leitura")
        exigir(o["linhagem"] == _linhagem(o["brutos"]), "Ancestralidade divergente")
        exigir(o["cobertura"] == _cobertura(self.dados), "Cobertura alterada")
        if o["classe"] == "HISTORICO_DOCUMENTADO":
            exigir(_HISTORICOS.get(o["perfil"]) == (sha(o["normalizados"]), sha(o["brutos"])),
                   "Conjunto histórico não homologado no catálogo local")
        if o["perfil"] in _HISTORICOS:
            exigir(o["classe"] == "HISTORICO_DOCUMENTADO", "Classe diferente do catálogo")


def _base(mercado, m, perfil, classe, fonte, nota, paths, **mais):
    # Identifique a política independentemente do caminho da instalação e dos preços.
    modulos = [PACOTE / "fontes.py"]
    if mercado == "acoes":
        modulos.extend(QB / "quantb3" / n for n in ("cvm.py", "lab.py", "data.py", "sources.py"))
        mais.setdefault("disponibilidade", "Fechamento, corte contábil inclusivo às 20h UTC−03")
    else:
        modulos.extend(CR / "crivo" / n for n in ("mercado.py", "dados.py"))
        mais.setdefault(
            "disponibilidade", "Conforme conhecido_em, com revisão até o fim da sessão seguinte"
        )
    politica = dict(
        versao="crivo.ingestao/1",
        perfil=perfil,
        arquivos=_itens(modulos),
        disponibilidade=mais["disponibilidade"],
        removidas=mais.get("removidas", []),
    )
    brutos = _itens(paths)
    o = dict(
        politica=politica,
        politica_sha256=sha(politica),
        mercado=mercado,
        perfil=perfil,
        classe=classe,
        fonte=fonte,
        nota=nota,
        brutos=brutos,
        linhagem=_linhagem(brutos),
        cobertura=_cobertura(m),
        normalizados=_selo(m),
        **mais,
    )
    return Base(mercado, m, o, sha(o))


def padrao(mercado, *, filtrar=False, simbolos=()):
    exigir(mercado in ("ltn", "tesouro", "acoes"), "Mercado não reconhecido")
    exigir(not filtrar or mercado == "ltn", "O filtro exige LTN")
    exigir(not simbolos or mercado == "acoes", "Filtro de papéis exige ações")
    if mercado == "acoes":
        return acoes(fixo("QuantB3/prices.csv"), fixo("QuantB3/fundamentals.csv"), simbolos=simbolos)
    sec = mercado == "ltn"
    nome = "secundario" if sec else "br-2025"
    arqs = [fixo(k) for k in FIXOS["brutos"] if k.startswith("Crivo/" + nome + "/")]
    m = mercado_crivo.secundario() if sec else carregar()
    meta = abrir(CR / "data" / nome / "manifesto.json")
    obs = (
        "LTN com pelo menos 180 dias de emissão. Dimensionamento retrospectivo ao PU médio. Caixa em CDI."
        if sec
        else "Preços de compra e venda do Tesouro Direto. Caixa em Selic."
    )
    rem = []
    if filtrar:
        for k in FIXOS["brutos"]:
            if k.startswith("Crivo/br-2025/"):
                fixo(k)
        td = set(carregar().dias)
        rem = [d for d in m.dias[:-1] if d >= "2019-01-01" and d not in td]
        idx = [i for i, d in enumerate(m.dias) if d not in rem]
        exigir(
            rem == abrir(fixo("CrivoLab/calendarios.json"))["removidas"],
            "Calendário diferente do controle",
        )

        def sub(v):
            return [v[i] for i in idx]

        m = replace(
            m,
            dias=sub(m.dias),
            longos=sub(m.longos),
            taxas=sub(m.taxas),
            livros=sub(m.livros),
            divulgado=[m.conhecido(i) for i in idx],
            juros=[[]] + [list(chain.from_iterable(m.juros[a + 1 : b + 1])) for a, b in pairwise(idx)],
            raiz=sha([m.raiz, rem]),
        )
        obs += " Sensibilidade retrospectiva. Agenda e observações sem 14 datas, com todo o CDI."
        arqs.extend(
            fixo(k)
            for k in FIXOS["brutos"]
            if k.startswith("Crivo/br-2025/") or k == "CrivoLab/calendarios.json"
        )
    return _base(
        mercado,
        m,
        "ltn_filtrada" if filtrar else mercado,
        "HISTORICO_DOCUMENTADO",
        "BCB · NegT e SGS 12" if sec else "Tesouro Direto e BCB",
        obs,
        arqs,
        manifesto=meta["fontes"],
        removidas=rem,
        disponibilidade="Proxy de divulgação até o fim da sessão seguinte",
    )


def juros_cliente(cotacoes, juros, *, inicio="2019-01-01"):
    antes = _itens([cotacoes, juros])
    m = mercado_crivo.importar(cotacoes, juros, inicio=inicio)
    exigir(antes == _itens([cotacoes, juros]), "Insumos alterados durante a leitura")
    return _base(
        "ltn",
        m,
        "cliente",
        "LOCAL_DESCONHECIDO",
        "Arquivo privado de juros",
        "PU em reconstrução retrospectiva. A procedência requer revisão.",
        [cotacoes, juros],
    )


def acoes(precos, fundamentos=None, *, eventos=None, calendario=None, simbolos=(), cvm=(), mapa=None):
    """Arquivos locais CSV ou COTAHIST. Disponibilizar CVM local ou fundamentos já transformados."""
    precos = [precos] if isinstance(precos, (str, Path)) else list(precos)
    cvm = [cvm] if isinstance(cvm, (str, Path)) else list(cvm)
    exigir(
        bool(precos) and not (fundamentos and cvm),
        "Declare uma origem de fundamentos e ao menos uma de preços",
    )
    ps = precos + [x for x in (fundamentos, eventos, calendario, mapa) if x] + cvm
    inicial = _itens(ps)
    exigir(not isinstance(simbolos, str), "Informe a lista de códigos, sem concatená-los")
    simbolos = tuple(sorted(set(simbolos)))
    kwargs = dict(events=eventos, calendar=calendario, symbols=simbolos)
    m = (
        sources.load_with_cvm(precos, cvm, mapa, **kwargs)
        if cvm
        else Dataset.load(precos, fundamentos, **kwargs)
    )
    exigir(inicial == _itens(ps), "Insumos alterados durante a leitura")
    presentes = {b["symbol"] for b in m.bars}
    exigir(set(simbolos) <= presentes, "Símbolo solicitado sem cobertura na base")
    partes = {a["natureza"] for a in _linhagem(inicial)} - {"CONFIGURACAO"}
    if m.meta["synthetic"] or m.meta["bars_sha256"] == FIXOS["exemplo"]["bars_sha256"]:
        partes.add("SINTETICO")
    if partes == {"SINTETICO"}:
        classe = "SINTETICO"
    elif "SINTETICO" in partes:
        classe = "MISTO"
    else:
        # Um recorte fornecido pelo chamador não recebe homologação por semelhança.
        classe = "LOCAL_DESCONHECIDO"
    m.meta["synthetic"] = classe in ("SINTETICO", "MISTO")
    return _base(
        "acoes",
        m,
        "acoes" if classe == "SINTETICO" else "cliente",
        classe,
        "Exemplo do QuantB3" if classe == "SINTETICO" else "Arquivos locais de ações",
        "Papéis e preços fictícios para testes."
        if classe == "SINTETICO"
        else "Conferir universo, vigências, documentos, calendário e eventos.",
        ps,
        disponibilidade="Fechamento, corte contábil inclusivo às 20h UTC−03",
        transformacao=dict(simbolos=list(simbolos), cvm=m.meta.get("cvm", {}),
                           metodo="filtro por símbolo após classificação dos arquivos de origem"),
    )


def piloto(barras, pasta_cvm):
    """Exige exatamente os arquivos de referência. Uma atualização vira outro estudo."""
    hs = abrir(fixo("CrivoLab/origens.json"))["fontes"]["QuantB3"]["entradas"]
    ps = [Path(barras)] + [Path(pasta_cvm) / k for k in hs if k.endswith(".zip")]
    exigir(
        sorted(arquivo(p) for p in ps) == sorted(hs.values()),
        "Insumos diferentes do recibo de maio de 2024",
    )
    extras = [fixo("QuantB3/cvm/piloto.csv"), fixo("QuantB3/maio2024.csv")]
    antes = _itens(ps + extras)
    m = sources.pilot(barras, pasta_cvm)
    exigir(antes == _itens(ps + extras), "Insumos do piloto alterados durante a leitura")
    antigo = next(r for r in inventario() if r["nativo"]["recibo"]["nome"].endswith("piloto-real.json"))
    exigir(
        all(m.meta[x["nome"]] == x["sha256"] for x in antigo["dados"]["normalizados"]),
        "Base do piloto divergente",
    )
    return _base(
        "acoes",
        m,
        "piloto",
        "HISTORICO_DOCUMENTADO",
        "B3 e CVM · maio de 2024",
        "Quatro ativos, 21 pregões, preços brutos e sem proventos.",
        ps + extras,
    )


def documento():
    """Cruza 20 linhas de ITR reais e seis observações inteiramente fictícias."""
    ps = [fixo(k) for k in FIXOS["brutos"] if k.startswith("CrivoLab/cvm/")]
    exigir(set((DADOS / "cvm").iterdir()) == set(ps), "Recorte CVM inesperado")
    mapa = fixo("CrivoLab/emissor.csv")
    precos = fixo("CrivoLab/cotacoes_teste.csv")
    with TemporaryDirectory() as t:
        out = Path(t) / "base"
        info = convert([DADOS / "cvm"], mapa, out, mode="quarter")
        m = Dataset.load(precos, out / "fundamentals.csv")
    m.meta["synthetic"] = True
    m.meta["cvm"] = {"warnings": info["warnings"]}
    return _base(
        "acoes",
        m,
        "documento",
        "MISTO",
        "CVM · ITR 2025 + preços fictícios",
        "TEST3 é um apelido. Lucro trimestral da companhia 020087. Preço, código e dividendo são simulados.",
        ps + [mapa, precos],
        documentos=info["lineage"],
        avisos=info["warnings"],
        disponibilidade="Corte às 20h UTC−03. Versão conhecida na data",
    )

# Fotografia dos livros normalizados permitidos para conferência histórica.
# Estes hashes são independentes do diretório, versão do código e afirmativas
# do chamador. Uma atualização de dados exige revisão da referência.
_HISTORICOS = {
    "ltn": ("47f6430fe9f1b7e7062099b38bea4b0c35158c6f4d60eeed2da21782938a8fa2",
            "3bcf7fc193771e584c3e5ea06c0531004e4cbefb91099fbd397d23d7b2ef54c0"),
    "ltn_filtrada": ("3e78743b15e891c002ad8e4a488372b48bd47090053f14702da8146413582e30",
                     "a220b0d8fb4fac37cd93bfc7126ff8f3f9a22bdaefab2ce3af876584deee35b0"),
    "tesouro": ("00e198b3d189ac23200b52ed99aa32104499e7dfd582dc67c147f39f33cf4504",
                "f52ed34932b42239772d42c3fa74aeb26e38f2dc756192f1e04cdf78e071658b"),
    "piloto": ("9ea1407acf622a1c8c4eb00a36a3c75307e8870762ee6307310bf71319736c7a",
               "778eaf307b16c26776c2825febe5427a16d0261555d2e46ea4e8688bc60fc189"),
}


def _linhagem(lista):
    """Natureza do arquivo de origem, antes de recortar símbolos ou datas."""
    chaves = {v: k for k, v in FIXOS["brutos"].items()}
    piloto = abrir(fixo("CrivoLab/origens.json"))["fontes"]["QuantB3"]["entradas"]
    chaves.update({v: "piloto/" + k for k, v in piloto.items()})
    out = []
    for item in lista:
        k = chaves.get(item["sha256"], "")
        classe = "LOCAL_DESCONHECIDO"
        if k.startswith(("Crivo/", "piloto/", "CrivoLab/cvm/")):
            classe = "HISTORICO_DOCUMENTADO"
        elif k in ("QuantB3/prices.csv", "QuantB3/fundamentals.csv", "QuantB3/COTAHIST_DEMO.TXT",
                   "CrivoLab/cotacoes_teste.csv") or k.startswith("QuantB3/cvm/simulado/"):
            classe = "SINTETICO"
        elif k in ("QuantB3/cvm/piloto.csv", "QuantB3/maio2024.csv",
                   "CrivoLab/calendarios.json", "CrivoLab/emissor.csv"):
            classe = "CONFIGURACAO"
        out.append(dict(**item, natureza=classe, chave=k or None))
    return out


def _cobertura(m):
    if isinstance(m, Dataset):
        por_dia = {d: [] for d in m.calendar}
        for x in m.bars:
            por_dia[x["date"]].append(x["symbol"])
        return dict(
            datas=[m.calendar[0], m.calendar[-1]], sessoes=len(m.calendar),
            barras=len(m.bars), documentos=len(m.fundamentals), eventos=len(m.actions),
            universo_por_sessao_sha256=sha({d:sorted(v) for d,v in por_dia.items()}),
            sessoes_sem_barras=sum(not v for v in por_dia.values()),
            calendario=m.meta["calendar"], universo="Papéis observados por sessão. Cadastro integral da bolsa não demonstrado.",
            eventos_externos="FORNECIDOS" if m.actions else "SEM_ARQUIVO_DE_EVENTOS",
            extracao_cvm=m.meta.get("cvm", {}),
            publicacao="Disponibilidade atribuída conforme arquivo e política. Recepção efetiva não certificada.",
            ingestao_em=None,
        )
    return dict(datas=[m.dias[0], m.dias[-1]], sessoes=len(m.dias),
                inicio_solicitado=m.inicio_estudo, vencimentos=len(set(m.longos)),
                universo="Títulos disponíveis em cada livro de preços.", ingestao_em=None)


def _historico_necessario(x):
    if not isinstance(x, dict):
        return 0
    op = x.get("op")
    if op in ("volatility", "momentum"):
        return x["n"]
    if op in ("liquidity", "sma"):
        return x["n"] - 1
    if op == "lag":
        return x["n"] + _historico_necessario(x["arg"])
    return max((_historico_necessario(f) for f in x.values() if isinstance(f, dict)), default=0)


def janela(base, ir):
    """Distingue observações anteriores, início da carteira e mínimo da inferência."""
    m = base.dados
    if base.mercado == "acoes":
        anterior = 0
        dias = m.calendar
        exigido = max(_historico_necessario(ir["where"]), _historico_necessario(ir["rank"]))
        exigir(len(dias) > exigido,
               f"Cobertura de ações insuficiente. A fórmula exige {exigido+1} sessões e há {len(dias)}.")
        # A carteira começa em caixa. Durante o aquecimento, o indicador pode ser ausente.
        janela_formula, atraso = exigido, 0
    else:
        anterior = sum(d < m.inicio_estudo for d in m.dias)
        dias = m.dias[anterior:]
        janela_formula = max(r["janela"] for r in ir["regras"])
        atraso = ir["atraso"]
        exigido = janela_formula + atraso
        exigir(anterior >= exigido,
               f"Aquecimento insuficiente. A fórmula exige {janela_formula} sessões mais "
               f"{atraso} de atraso ({exigido}). Há {anterior} antes da carteira.")
    return dict(inicio_carteira=dias[0], fim=dias[-1], sessoes_avaliadas=len(dias),
                janela_formula=janela_formula, atraso=atraso, aquecimento_exigido=exigido,
                sessoes_anteriores=anterior, aquecimento_na_carteira=max(0, exigido-anterior),
                retornos_pareados_maximos=len(dias)-1, minimo_composto=42, minimo_media_diaria=30)
