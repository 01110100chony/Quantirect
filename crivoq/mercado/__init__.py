"""Mercado local de ações. Os recortes exigem os originais e confirmação do plano."""
import csv
from decimal import Decimal
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import RLock
from zipfile import BadZipFile

from quantb3.data import _date, _symbol, load_market
from quantb3.lab import Dataset
from .. import fontes, contratos
from ..util import arquivo, exigir, sha
from . import cvm, versoes

_FORMATO = "quantirect.mercado/1"
_PRECO = re.compile(r"cotahist_[amd]\d{4,8}\.zip|precos\.csv", re.I)
_CVM = re.compile(r"(fca|ipe)_cia_aberta_\d{4}\.zip", re.I)
_OPCIONAIS = {"calendario.csv","fundamentos.csv","eventos.json","referencia.csv","licenca.json"}


def _listar(pasta):
    exigir(pasta and pasta.is_dir(), "Informe a pasta local em --mercado PASTA.")
    files = {}
    for f in pasta.iterdir():
        nome = f.name.lower()
        if nome in _OPCIONAIS or _CVM.fullmatch(nome) or _PRECO.fullmatch(nome):
            exigir(nome not in files and f.is_file() and not f.is_symlink(), "Arquivo de mercado ambíguo.")
            files[nome] = f
    return dict(sorted(files.items()))


def _csv(pasta, nome, campos, registros):
    p = Path(pasta)/nome
    with p.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos.split())
        w.writeheader()
        w.writerows(registros)
    return p


class Mercado:
    """O servidor escolhe a pasta. Consultas só aceitam parâmetros de domínio."""

    def __init__(self, pasta):
        self.pasta = Path(pasta).absolute() if pasta else None
        self._lock = RLock()
        self._hashes = None

    def _conferir(self, hashes):
        exigir(hashes == fontes._itens(_listar(self.pasta).values()),
               "Os arquivos de mercado mudaram. Reabra a base e revise o plano.")

    def _carregar(self):
        with self._lock:
            if self._hashes is not None:
                self._conferir(self._hashes)
                return
            files = _listar(self.pasta)
            precos = [v for k,v in files.items() if _PRECO.fullmatch(k)]
            exigir(precos and not ("precos.csv" in files and len(precos)>1),
                   "Use arquivos COTAHIST ou um precos.csv na pasta de mercado.")
            hashes = fontes._itens(files.values())
            try:
                if "precos.csv" in files:
                    with files["precos.csv"].open(encoding="utf-8-sig") as f:
                        exigir(set(next(csv.reader(f), [])) == {"date","symbol","open","close","volume_brl"},
                               "Preços devem ser brutos. Use eventos.json para eventos versionados.")
                barras, dias, _ = load_market(precos, calendar=files.get("calendario.csv"))
                docs = [d for k,p in files.items() if k.startswith("fca_") for d in cvm.fca(p)]
                avisos = [a for k,p in files.items() if k.startswith("ipe_") for a in cvm.ipe(p)]
                eventos = versoes.eventos(files.get("eventos.json"))
                indice = versoes.indice(files.get("referencia.csv"), files.get("licenca.json"))
            except (KeyError, TypeError, BadZipFile, csv.Error, UnicodeError, OverflowError) as exc:
                raise ValueError("Formato inválido nos arquivos de mercado. Confira o contrato da base.") from exc
            self._conferir(hashes)
            self._docs, self._avisos = docs, avisos
            self._barras = {(b["symbol"],b["date"]): b for b in barras}
            self._dias, self._files = dias, files
            self._eventos, self._indice = eventos, indice
            self._hashes = hashes

    def _periodo(self, ate, janela):
        self._carregar()
        exigir(ate is None or type(ate) is str, "Informe uma data de corte.")
        ate = self._dias[-1] if ate is None else _date(ate)
        exigir(type(janela) is int and 0 <= janela <= 10000, "Janela em pregões inválida.")
        dias = [d for d in self._dias if d <= ate]
        exigir(dias, "Não há pregões até esta data.")
        return ate, ate+"T20:00:00.000000-03:00", dias[-janela:]

    def consultar(self, codigo=None, ate=None, janela=0, minimo_cent=500_000_000):
        ate, corte, dias = self._periodo(ate, janela)
        exigir(type(minimo_cent) is int and 0 <= minimo_cent <= 10**15, "Piso inválido em centavos.")
        observados = {s for s,d in self._barras if d <= ate}
        opcoes = {s:"" for s in observados}
        for d in sorted(self._docs, key=lambda d: d["disponivel"]):
            if d["disponivel"] <= ate and d["referencia"] <= ate:
                for v in d["vinculos"]:
                    if v["inicio"] <= ate:
                        opcoes[v["codigo"]] = d["cvm"] + " · " + d["emissor"]
        if codigo is None:
            codigo = "PETR4" if "PETR4" in observados else min(observados, default="")
        exigir(type(codigo) is str and codigo in opcoes, "Código sem cotação ou cadastro conhecido até o corte.")
        pontos = []
        for dia in dias:
            b = self._barras.get((codigo,dia))
            pontos.append(dict(dia=dia, valor=b["close_cents"] if b else None,
                                volume_cent=b["volume_cents"] if b else None))
        cotados = [p for p in pontos if p["valor"] is not None]
        faltas = [p["dia"] for p in pontos if p["valor"] is None]
        abaixo = [p["dia"] for p in cotados if p["volume_cent"] < minimo_cent]
        completa = not faltas and len(dias) >= janela
        liquidez = dict(piso_cent=minimo_cent, abaixo=abaixo,
                        minimo_cent=min((p["volume_cent"] for p in cotados), default=None),
                        cumpre=False if abaixo else True if completa else None)
        grupos = list(versoes.conhecidos(self._eventos, corte, {codigo}))
        return dict(formato=_FORMATO, codigo=codigo, opcoes=opcoes, corte=corte, arquivo_id=sha(self._hashes),
                    inicio=dias[0], fim=dias[-1], janela=janela, sessoes=len(dias), barras=len(cotados),
                    universo_observado=len(observados), calendario="fornecido" if "calendario.csv" in self._files else "observado",
                    faltas=faltas, pontos=pontos, fechamento_cent=pontos[-1]["valor"],
                    variacao=float(Decimal(pontos[-1]["valor"])/Decimal(pontos[0]["valor"])-1)
                    if completa and len(dias)>1 else None, liquidez=liquidez,
                    cadastro=cvm.cadastro(self._docs,self._avisos,codigo,ate),
                    eventos=[dict(g[-1], revisoes=contratos.copia(g)) for g in grupos],
                    tem_eventos="eventos.json" in self._files, arquivos=contratos.copia(self._hashes),
                    referencia=versoes.comparar(self._indice,dias,corte,len(dias)>=janela))

    def base(self, codigos, ate=None, janela=0):
        ate, corte, dias = self._periodo(ate, janela)
        exigir(type(codigos) in (list,tuple) and 1 <= len(codigos) <= 32
               and all(type(c) is str and _symbol(c) for c in codigos)
               and len(set(codigos)) == len(codigos), "Selecione de 1 a 32 códigos distintos.")
        exigir(len(dias) >= max(2, janela), "Janela sem cobertura suficiente para simular.")
        codigos = sorted(codigos)
        eventos = versoes.aplicar(self._eventos,corte,codigos,dias)
        for codigo in codigos:
            cadastro = cvm.cadastro(self._docs,self._avisos,codigo,ate)
            exigir(cadastro["estado"] != "AMBIGUO", "Identidade ambígua no cadastro de " + codigo)
            if cadastro["estado"] == "ENCERRADO":
                fim = max(v["fim"] for v in cadastro["historico"][-1]["vinculos"])
                if fim < dias[-1]:
                    exigir(any(e["symbol"] == codigo and ("new_symbol" in e or "delist_price" in e)
                               and e["date"] > fim for e in eventos),
                           "Negociação encerrada. Informe uma saída ou sucessão explícita para " + codigo)
        def linhas():
            for s in codigos:
                vistos = 0
                for d in dias:
                    b = self._barras.get((s,d))
                    if b:
                        vistos += 1
                        yield dict(date=d, symbol=s, open=Decimal(b["open_cents"])/100,
                                   close=Decimal(b["close_cents"])/100, volume_brl=Decimal(b["volume_cents"])/100)
                exigir(vistos, "Sem barras de " + s + " na janela. Revise a seleção.")
        # Reusar as regras nativas de troca de código, deslistagem, frações e direitos.
        with TemporaryDirectory() as tmp:
            precos = _csv(tmp, "recorte.csv", "date symbol open close volume_brl", linhas())
            ev = _csv(tmp, "eventos.csv", "date symbol dividend split_num split_den pay_date new_symbol delist_price",
                      eventos)
            m = Dataset.load(precos, self._files.get("fundamentos.csv"), events=ev, calendar=dias)
        self._conferir(self._hashes)
        recorte = dict(codigos=codigos, ate=ate, janela=janela)
        politica = dict(formato=_FORMATO, recorte=recorte, corte=corte, eventos=eventos,
                        leitores=fontes._itens(sorted(Path(__file__).parent.glob("*.py"))))
        nota = ("Seleção manual. Preços brutos. " +
                (f"{len(eventos)} eventos aplicados. Cobertura a conferir." if "eventos.json" in self._files
                 else "Sem arquivo de eventos ou proventos.") +
                " Cadastro e avisos são informativos. Verifique lacunas e viés de sobrevivência.")
        base = fontes._base("acoes",m,"mercado","LOCAL_DESCONHECIDO","Mercado brasileiro · recorte local",
                            nota,self._files.values(), mercado_br=politica)
        exigir(base.origem["brutos"] == self._hashes, "A base mudou ao preparar a revisão.")
        return base
