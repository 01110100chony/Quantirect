"""Converte DFP e ITR consolidados da CVM em versões datadas de fundamentos.

Usa o índice de recebimentos e as contas de cada versão. A data de referência
identifica o período fiscal e nunca funciona como data de disponibilidade.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from fractions import Fraction
from hashlib import file_digest
import io
import json
from pathlib import Path
import re
import unicodedata
from zipfile import BadZipFile, ZipFile

from .data import BRT, DataError, _date, _rows, _symbol, load_fundamentals

_FILE = re.compile(r"(dfp|itr)_cia_aberta(?:_(dre|bpp)_con)?_([0-9]{4})\.csv", re.I)
_COMMON = {"CNPJ_CIA", "DT_REFER", "VERSAO", "CD_CVM"}
_ACCOUNT = {"GRUPO_DFP", "MOEDA", "ESCALA_MOEDA", "ORDEM_EXERC", "DT_FIM_EXERC",
            "CD_CONTA", "DS_CONTA", "VL_CONTA", "ST_CONTA_FIXA"}
_COLUMNS = ("available_at", "period", "symbol", "profit_brl", "roe", "source")
# Alguns elencos usam os mesmos códigos para contas de outra natureza.
_NAMES = {
    "DRE": {"LUCRO/PREJUIZO CONSOLIDADO DO PERIODO",
            "LUCRO OU PREJUIZO LIQUIDO CONSOLIDADO DO PERIODO"},
    "BPP": {"PATRIMONIO LIQUIDO CONSOLIDADO"},
}


@dataclass(frozen=True, order=True)
class Key:
    code: str
    kind: str
    period: str
    version: int

    def __str__(self):
        return f"{self.code} {self.kind} {self.period} v{self.version}"


@dataclass(frozen=True)
class Filing:
    key: Key
    identifier: str
    received: str
    timestamp: datetime
    evidence: str

    def ref(self):
        return f"{self.key.kind} {self.key.period} v{self.key.version} doc {self.identifier}"

    def details(self):
        return {"document": self.ref(), "received": self.received or None,
                "available_at": self.timestamp.isoformat(), "evidence": self.evidence}


def _fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.upper())
                   if not unicodedata.combining(c))


def _integer(s, field, width):
    if not re.fullmatch(rf"[0-9]{{1,{width}}}", s) or not int(s):
        raise DataError(f"{field} inválido.")
    return int(s)


def _code(s):
    return f"{_integer(s, 'CD_CVM', 6):06d}"


def _mapping(path):
    links = defaultdict(list)
    by_symbol = {}
    for line, row in _rows(path, ("cd_cvm", "symbol", "valid_from", "valid_to")):
        sym, code = _symbol(row["symbol"]), _code(row["cd_cvm"])
        start, end = _date(row["valid_from"]), _date(row["valid_to"] or "9999-12-31")
        if start > end:
            raise DataError(f"{line}: intervalo de vigência invertido.")
        if sym in by_symbol:
            raise DataError(f"{line}: o símbolo {sym} já possui um vínculo. Separe reutilizações.")
        by_symbol[sym] = code
        links[code].append((sym, start, end))
    if not links:
        raise DataError("O mapa de emissores está vazio.")
    return links


def _overrides(path):
    if path is None:
        return {}
    result = {}
    for line, r in _rows(path, ("kind", "cd_cvm", "period", "version", "id_doc",
                                "available_at", "source")):
        key = Key(_code(r["cd_cvm"]), r["kind"], _date(r["period"]),
                  _integer(r["version"], "version", 5))
        stamp = r["available_at"]
        if (key in result or key.kind not in ("DFP", "ITR") or not r["source"]
                or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
                                    r"(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-][0-9]{2}:[0-9]{2})",
                                    stamp)):
            raise DataError(f"{line}: origem, chave ou carimbo de disponibilidade inválido.")
        result[key] = (str(_integer(r["id_doc"], "id_doc", 10)),
                       datetime.fromisoformat(stamp).astimezone(BRT), r["source"])
    return result


def _members(path):
    """Lê apenas o índice, DRE e BPP do ZIP, sem extrair nomes no sistema."""
    if path.suffix.lower() == ".csv":
        match = _FILE.fullmatch(path.name)
        if not match:
            raise DataError(f"{path.name}: mantenha o nome do CSV do índice, DRE_con ou BPP_con.")
        with path.open("rb") as raw:
            yield match, raw
        return
    with ZipFile(path) as archive:
        members = [(m, _FILE.fullmatch(Path(m.filename).name)) for m in archive.infolist()]
        selected = [(m, match) for m, match in members if match]
        if not selected or sum(m.file_size for m, _ in selected) > 1_000_000_000:
            raise DataError(f"{path}: ZIP não reconhecido ou maior que 1 GB descompactado.")
        for member, match in selected:
            if member.flag_bits & 1:
                raise DataError(f"{path}: ZIP protegido por senha.")
            with archive.open(member) as raw:
                yield match, raw


def _records(path, codes):
    """Evita construir um dicionário para cada conta de cada emissor do mercado."""
    for match, raw in _members(path):
        name = f"{path.name}/{match[0]}"
        kind, part, year = match[1].upper(), (match[2] or "index").upper(), match[3]
        needed = _COMMON | ({"ID_DOC", "CATEG_DOC"} if part == "INDEX" else _ACCOUNT)
        if part == "DRE":
            needed |= {"DT_INI_EXERC"}
        # ZIPs oficiais em Latin-1. Cópias em UTF-8 também são aceitas.
        prefix = raw.read(32768)
        raw.seek(0)
        try:
            prefix.rsplit(b"\n", 1)[0].decode("utf-8-sig")
            encoding = "latin-1" if prefix.isascii() else "utf-8-sig"
        except UnicodeDecodeError:
            encoding = "latin-1"
        with io.TextIOWrapper(raw, encoding=encoding, newline="") as stream:
            reader = csv.reader(stream, delimiter=";", strict=True)
            headers = next(reader, [])
            if not needed.issubset(headers) or len(set(headers)) != len(headers):
                raise DataError(f"{name}: cabeçalho inválido. Faltam {sorted(needed - set(headers))}.")
            i = headers.index("CD_CVM")
            for row in reader:
                if not row:
                    continue
                if len(row) != len(headers):
                    raise DataError(f"{name}:{reader.line_num}: quantidade incorreta de campos.")
                if row[i].strip().zfill(6) not in codes:
                    continue
                r = dict(zip(headers, (v.strip() for v in row)))
                key = Key(_code(r["CD_CVM"]), kind, _date(r["DT_REFER"]),
                          _integer(r["VERSAO"], "VERSAO", 5))
                if key.period[:4] != year:
                    raise DataError(f"{name}:{reader.line_num}: ano do arquivo difere de DT_REFER.")
                yield key, part, r


def _amount(row):
    scales = {"UNIDADE": 1, "UNIDADES": 1, "MIL": 1000}
    scale = _fold(row["ESCALA_MOEDA"])
    if row["MOEDA"] != "REAL" or scale not in scales:
        raise DataError("Moeda ou escala incompatível. Use REAL e UNIDADE ou MIL.")
    s = row["VL_CONTA"]
    if not re.fullmatch(r"-?[0-9]{1,19}(?:\.[0-9]{1,10})?", s):
        raise DataError("VL_CONTA inválido. Preserve o ponto decimal da CVM.")
    return Fraction(s) * scales[scale]


def _metric(key, part, r, mode):
    if r["CD_CONTA"] != {"DRE": "3.11", "BPP": "2.03"}[part]:
        return None
    if (r["ST_CONTA_FIXA"] != "S" or _fold(r["DS_CONTA"]) not in _NAMES[part]
            or not _fold(r["GRUPO_DFP"]).startswith("DF CONSOLIDADO - ")):
        raise DataError(f"{key}: conta {r['CD_CONTA']} fora do elenco consolidado suportado.")
    order = _fold(r["ORDEM_EXERC"])
    if order not in ("ULTIMO", "PENULTIMO"):
        raise DataError(f"{key}: ORDEM_EXERC desconhecida.")
    if part == "BPP":
        return "equity" if order == "ULTIMO" and r["DT_FIM_EXERC"] == key.period else None
    prior = order == "PENULTIMO"
    if prior and (key.kind == "DFP" or mode == "quarter"):
        return None
    y, md = int(key.period[:4]) - int(prior), key.period[5:]
    if ((key.kind == "DFP" and md != "12-31")
            or (key.kind == "ITR" and md not in ("03-31", "06-30", "09-30"))):
        raise DataError(f"{key}: somente exercícios alinhados ao ano civil.")
    start = int(md[:2]) - 2 if mode == "quarter" else 1
    if r["DT_INI_EXERC"] != f"{y:04d}-{start:02d}-01" or r["DT_FIM_EXERC"] != f"{y:04d}-{md}":
        return None
    return "previous" if prior else "current"


def _documents(paths, links, overrides, mode, lag_days, warnings):
    index, companies = {}, {}
    values = defaultdict(dict)
    for path in paths:
        for key, part, r in _records(path, links):
            if mode == "quarter" and key.kind == "DFP":
                raise DataError("O modo quarter aceita apenas ITR.")
            cnpj = re.sub(r"[./-]", "", r["CNPJ_CIA"]).upper()
            if (not re.fullmatch("[A-Z0-9]{12}[0-9]{2}", cnpj)
                    or companies.setdefault(key.code, cnpj) != cnpj):
                raise DataError(f"{key}: CNPJ inválido ou divergente no emissor.")
            if part == "INDEX":
                ident = str(_integer(r["ID_DOC"], "ID_DOC", 10))
                received = r.get("DT_RECEB", "")
                if received and _date(received) < key.period:
                    raise DataError(f"{key}: recebimento anterior ao período.")
                if key in overrides:
                    expected, stamp, evidence = overrides[key]
                    if ident != expected or stamp.date().isoformat() < (received or key.period):
                        raise DataError(f"{key}: ID_DOC ou horário anterior ao recebimento.")
                elif received:
                    stamp = datetime.fromisoformat(received).replace(tzinfo=BRT) + timedelta(days=lag_days)
                    evidence = f"DT_RECEB + {lag_days}d"
                else:
                    raise DataError(f"{key}: falta DT_RECEB. Forneça um instante documentado via --availability.")
                filing = Filing(key, ident, received, stamp, evidence)
                if r["CATEG_DOC"] != key.kind or index.setdefault(key, filing) != filing:
                    raise DataError(f"{key}: conflito no índice da CVM.")
            else:
                metric = _metric(key, part, r, mode)
                if metric:
                    amount = _amount(r)
                    if values[key].setdefault(metric, amount) != amount:
                        raise DataError(f"{key}: valores divergentes para {metric}.")
    if orphan := (values.keys() | overrides.keys()) - index.keys():
        raise DataError(f"{min(orphan)}: inclua o índice de recebimentos da mesma versão.")
    complete, last = {}, {}
    for key, doc in sorted(index.items()):
        family = key.code, key.kind, key.period
        if family in last and doc.timestamp < last[family]:
            raise DataError(f"{key}: versão maior com carimbo anterior. Confira a cronologia.")
        last[family] = doc.timestamp
        required = {"current", "equity"}
        if key.kind == "ITR" and mode == "ttm":
            required.add("previous")
        if missing := required - values[key].keys():
            # A CVM pode listar todos os recebimentos mas fornecer apenas
            # as contas da última versão. Jamais copiar v2 para a data de v1.
            if family in complete:
                raise DataError(f"{key}: retificação incompleta após versão utilizável.")
            labels = {"current": "lucro do período", "equity": "patrimônio líquido",
                      "previous": "comparativo do ITR"}
            warnings.append(f"{key} doc {doc.identifier} recebido {doc.received or 'sem data'}: "
                            f"versão omitida por falta de {', '.join(labels[m] for m in sorted(missing))}.")
            continue
        series = complete.setdefault(family, {})
        if doc.timestamp in series:
            warnings.append(f"{key}: versões no mesmo instante, mantida a versão maior.")
        series[doc.timestamp] = doc
    if incomplete := last.keys() - complete.keys():
        raise DataError(f"{min(incomplete)}: nenhuma versão completa. Confira DRE_con, BPP_con e elenco.")
    return complete, values, len(index)


def _versions(complete, mode):
    """Recalcula o TTM quando a DFP de apoio ou o ITR é retificado."""
    for (code, kind, period), series in sorted(complete.items()):
        if kind == "DFP" or mode == "quarter":
            for doc in series.values():
                yield doc.timestamp, doc, None
            continue
        annual = complete.get((code, "DFP", f"{int(period[:4]) - 1:04d}-12-31"))
        if not annual:
            raise DataError(f"{code} {period}: TTM exige a DFP do ano anterior. "
                            "Para somente ITR use --mode quarter.")
        doc = support = None
        for t in sorted(series.keys() | annual.keys()):
            doc, support = series.get(t, doc), annual.get(t, support)
            if doc and support:
                yield t, doc, support


def _render(x):
    """Doze decimais com arredondamento para o par e sem passar por float."""
    value = round(x * 10**12)
    units, digits = divmod(abs(value), 10**12)
    if units >= 10**18:
        raise DataError("Métrica excede a precisão admitida por fundamentals.csv.")
    return ("-" if value < 0 else "") + f"{units}.{digits:012d}".rstrip("0").rstrip(".")


def _digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def convert(paths, mapping, out, *, availability=None, lag_days=1, mode="ttm"):
    """Escreve fundamentals.csv e report.json em um diretório novo. Retorna o relatório."""
    if type(lag_days) is not int or not 1 <= lag_days <= 365 or mode not in ("ttm", "quarter"):
        raise DataError("Use lag_days inteiro de 1 a 365 e modo ttm ou quarter.")
    dest = Path(out)
    if dest.exists():
        raise DataError(f"Escolha uma pasta de saída nova. Já existe {dest}.")
    files = []
    for path in map(Path, [paths] if isinstance(paths, (str, Path)) else paths):
        if path.is_dir():
            files.extend(sorted(p for p in path.iterdir() if p.is_file() and (
                _FILE.fullmatch(p.name)
                or re.fullmatch(r"(?:dfp|itr)_cia_aberta_[0-9]{4}\.zip", p.name, re.I))))
        else:
            files.append(path)
    if not files:
        raise DataError("Nenhuma fonte CVM reconhecida.")
    links, overrides = _mapping(mapping), _overrides(availability)
    warnings, lineage, rows = [], [], []
    sources = files + [Path(mapping)] + ([Path(availability)] if availability else [])
    inputs = [{"file": p.name, "sha256": _digest(p)} for p in sources]
    try:
        complete, values, count = _documents(files, links, overrides, mode, lag_days, warnings)
    except (BadZipFile, csv.Error, UnicodeError) as exc:
        raise DataError(f"Falha ao ler CVM: {exc}") from exc
    for t, doc, annual in _versions(complete, mode):
        key, v = doc.key, values[doc.key]
        profit = v["current"]
        detail = {"cd_cvm": key.code, "available_at": t.isoformat(), "filing": doc.details(),
                  "current_brl": _render(profit), "equity_brl": _render(v["equity"])}
        source = f"CVM {key.code} {doc.ref()}"
        if annual:
            base = values[annual.key]["current"]
            profit += base - v["previous"]
            source += f" + {annual.ref()}"
            detail.update(support=annual.details(), previous_brl=_render(v["previous"]),
                          annual_brl=_render(base))
        source += f" | {mode}"
        if v["equity"] <= 0:
            warnings.append(f"{key}: patrimônio não positivo, roe ausente.")
        roe = _render(profit / v["equity"]) if v["equity"] > 0 else ""
        symbols = [sym for sym, start, end in links[key.code] if start <= t.date().isoformat() <= end]
        if not symbols:
            warnings.append(f"{key}: sem símbolo vigente em {t.date()}.")
            continue
        for sym in sorted(symbols):
            rows.append((t.isoformat(), key.period, sym, _render(profit), roe, source))
        lineage.append(dict(detail, symbols=sorted(symbols), profit_brl=_render(profit), roe=roe or None))
    if not rows:
        raise DataError("Sem fundamentos. Confira os códigos CVM, vigências e arquivos.")
    if absent := links.keys() - {r["cd_cvm"] for r in lineage}:
        warnings.append(f"Emissores sem registros no intervalo: {', '.join(sorted(absent))}.")
    report = {"mode": mode, "lag_days": lag_days, "inputs": inputs, "indexed_versions": count,
              "rows": len(rows), "warnings": warnings, "lineage": lineage}
    dest.mkdir(parents=True, exist_ok=False)
    csv_path, report_path = dest / "fundamentals.csv", dest / "report.json"
    try:
        with csv_path.open("x", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(_COLUMNS)
            writer.writerows(sorted(rows, key=lambda r: (datetime.fromisoformat(r[0]), r[1], r[2])))
        load_fundamentals(csv_path)
        report["fundamentals_sha256"] = _digest(csv_path)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8", newline="\n")
    except Exception:
        csv_path.unlink(missing_ok=True)
        report_path.unlink(missing_ok=True)
        dest.rmdir()
        raise
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", nargs="+", type=Path, help="ZIPs, CSVs ou pasta da CVM")
    p.add_argument("--mapping", required=True, type=Path, help="Vínculos entre empresas e papéis")
    p.add_argument("--out", required=True, type=Path, help="Pasta nova para CSV e relatório")
    p.add_argument("--mode", choices=("ttm", "quarter"), default="ttm",
                   help="Doze meses com DFP + ITR ou trimestre isolado só com ITR")
    p.add_argument("--availability", type=Path, help="Instantes e evidências por versão")
    p.add_argument("--lag-days", type=int, default=1,
                   help="Dias corridos após DT_RECEB se não houver instante documentado")
    args = p.parse_args(argv)
    try:
        report = convert(args.files, args.mapping, args.out, availability=args.availability,
                         lag_days=args.lag_days, mode=args.mode)
    except (ValueError, OSError, OverflowError) as exc:
        p.error(str(exc))
    print(f"{report['rows']} linhas em {args.out / 'fundamentals.csv'}.")
    print(f"{len(report['warnings'])} aviso(s). Confira {args.out / 'report.json'}.")


if __name__ == "__main__":
    main()
