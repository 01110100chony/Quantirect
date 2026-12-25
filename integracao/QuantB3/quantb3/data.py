"""Entrada diária em centavos e fundamentos com carimbo de disponibilidade."""

from __future__ import annotations

from collections import Counter
import csv
import re
from datetime import date, datetime, timezone, timedelta
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile, is_zipfile, BadZipFile


class DataError(ValueError):
    """Arquivo fora do contrato de entrada."""


BRT = timezone(timedelta(hours=-3))
_FIELDS = ("date", "symbol", "open", "close", "volume_brl")
_EVENTS = ("dividend", "split_num", "split_den")
_EXTRA_EVENTS = ("pay_date", "new_symbol", "delist_price")
_FUND = ("available_at", "period", "symbol", "profit_brl", "roe", "source")
_SYMBOL = re.compile(r"[A-Z0-9]{3,12}")
_DECIMAL = re.compile(r"-?[0-9]{1,18}(\.[0-9]{1,12})?")


def _date(s: str) -> str:
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", s) or date.fromisoformat(s).isoformat() != s:
        raise DataError("Use data AAAA-MM-DD.")
    return s


def _symbol(s: str) -> str:
    if not _SYMBOL.fullmatch(s):
        raise DataError(f"Código de ativo inválido {s!r}.")
    return s


def _number(s: str) -> Fraction:
    if not _DECIMAL.fullmatch(s):
        raise DataError(f"Número inválido {s!r}. Use ponto decimal sem separador de milhar.")
    return Fraction(s)


def _money(s: str, *, positive=False) -> int:
    cents = _number(s) * 100
    if cents.denominator != 1 or cents < int(positive):
        raise DataError(f"Valor monetário inválido {s!r}. Confira o sinal e as casas decimais.")
    return int(cents)


def _rows(path, required, optional=()):
    try:
        yield from _read_csv(path, required, optional)
    except csv.Error as exc:
        raise DataError(f"{path}: CSV malformado ({exc}).") from exc


def _read_csv(path, required, optional=()):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, strict=True)
        keys = reader.fieldnames or []
        if (not set(required) <= set(keys) or set(keys) - set(required) - set(optional)
                or len(keys) != len(set(keys))):
            raise DataError(f"{path}: cabeçalho esperado {','.join(required)}"
                            + (f", opcionais {','.join(optional)}" if optional else ""))
        for row in reader:
            line = f"{path}:{reader.line_num}"
            if None in row or None in row.values():
                raise DataError(f"{line}: quantidade incorreta de campos.")
            yield line, {k: v.strip() for k, v in row.items()}


def _event(row):
    def factor(k):
        s = row.get(k) or "1"
        if not re.fullmatch("[0-9]{1,6}", s) or int(s) < 1:
            raise DataError(f"{k} deve ser inteiro positivo de até seis dígitos.")
        return int(s)
    amount = 100 * _number(row.get("dividend") or "0")
    if amount < 0:
        raise DataError("Provento por ação negativo.")
    result = dict(dividend_cents=int(amount) if amount.denominator == 1 else None,
                  split_num=factor("split_num"), split_den=factor("split_den"))
    if amount.denominator != 1:
        # Uma fração de centavo só é arredondada no crédito da posição inteira.
        result["dividend_ratio"] = [amount.numerator, amount.denominator]
    if row.get("pay_date"):
        if not amount or _date(row["pay_date"]) < row["date"]:
            raise DataError("pay_date exige provento positivo e data igual ou posterior à data ex.")
        result["pay_date"] = row["pay_date"]
    return result


def _csv_bars(path, symbols, observed, counts):
    for line, row in _rows(path, _FIELDS, _EVENTS + ("pay_date",)):
        try:
            day = _date(row["date"])
            observed.add(day)
            counts["csv_rows"] += 1
            if symbols and row["symbol"] not in symbols:
                continue
            yield dict(date=day, symbol=_symbol(row["symbol"]),
                       open_cents=_money(row["open"], positive=True),
                       close_cents=_money(row["close"], positive=True),
                       volume_cents=_money(row["volume_brl"]), **_event(row))
        except ValueError as exc:
            raise DataError(f"{line}: {exc}") from exc


def _fixed(fh, label, symbols, observed, counts, bdi, skipped):
    """B3, layout COTAHIST 245 bytes. Índices Python começam em zero."""
    selected = {s.encode("ascii") for s in symbols}
    dates = {}
    header = None
    trailer = False
    count = 0
    for no, raw in enumerate(fh, start=1):
        r = raw.rstrip(b"\r\n")
        if not r:
            continue
        count += 1
        tag = r[:2]
        if len(r) != 245 or tag not in (b"00", b"01", b"99"):
            raise DataError(f"{label}:{no}: registro COTAHIST inválido, esperado 245 bytes.")
        if trailer or (tag == b"00" and count != 1):
            raise DataError(f"{label}:{no}: posição inválida do cabeçalho ou rodapé.")
        if tag == b"00":
            header = r[2:31]
            continue
        if tag == b"99":
            trailer = True
            if header != r[2:31]:
                raise DataError(f"{label}:{no}: rodapé não confere com o cabeçalho.")
            total = r[31:42]
            # Aceita também pares 00/99 vazios, usados por recortes de teste.
            if header.strip() or total.strip():
                if not total.isdigit() or int(total) != count:
                    raise DataError(f"{label}:{no}: contador COTAHIST divergente ({count} linhas).")
            continue
        if r[24:27] != b"010":
            continue
        try:
            raw_day = r[2:10]
            if raw_day not in dates:
                if not raw_day.isdigit():
                    raise DataError("Data do pregão inválida.")
                dates[raw_day] = date.fromisoformat(raw_day.decode("ascii")).isoformat()
            code, sym = r[10:12], r[12:24].strip()
            bdi[code] += 1
            if code != b"02":
                if selected and sym in selected:
                    skipped[code] += 1
                continue
            if selected and sym not in selected:
                continue
            sym = _symbol(sym.decode("ascii"))
            if r[52:56].strip() not in (b"R$", b"BRL"):
                raise DataError("Moeda diferente de R$ ou BRL.")
            if not r[210:217].isdigit() or int(r[210:217]) != 1:
                raise DataError("FATCOT diferente de 1 exige normalização externa.")
            if not all(v.isdigit() for v in [r[56:69], r[108:121], r[170:188]]):
                raise DataError("Preços ou volume não numéricos.")
            opening, close = int(r[56:69]), int(r[108:121])
            if min(opening, close) <= 0:
                raise DataError("Abertura e fechamento devem ser positivos.")
            yield dict(date=dates[raw_day], symbol=sym, open_cents=opening,
                       close_cents=close, volume_cents=int(r[170:188]), **_event({}))
        except ValueError as exc:
            raise DataError(f"{label}:{no}: {exc}") from exc
    if header is not None and not trailer:
        raise DataError(f"{label}: arquivo COTAHIST truncado, falta o rodapé 99.")
    if not count or (header is not None and count <= 2):
        raise DataError(f"{label}: arquivo COTAHIST sem registros.")
    counts["cotahist_records"] += count
    counts["cotahist_files"] += 1
    if header is None or not header.strip():
        counts["unchecked_footers"] += 1
    observed.update(dates.values())


def _from_path(path, symbols, observed, counts, bdi, skipped):
    if Path(path).suffix.lower() == ".csv":
        yield from _csv_bars(path, symbols, observed, counts)
    elif is_zipfile(path):
        with ZipFile(path) as archive:
            members = [m for m in archive.infolist()
                       if m.filename.lower().endswith(".txt") and not m.is_dir()]
            if not members or sum(m.file_size for m in members) > 1_000_000_000:
                raise DataError("ZIP deve conter arquivos TXT de até 1 GB no total.")
            for m in members:
                if m.flag_bits & 1:
                    raise DataError("ZIP protegido por senha.")
                with archive.open(m) as f:
                    yield from _fixed(f, m.filename, symbols, observed, counts, bdi, skipped)
    else:
        with Path(path).open("rb") as fh:
            yield from _fixed(fh, path, symbols, observed, counts, bdi, skipped)


def load_calendar(path) -> list[str]:
    """Convenção explícita: cada linha define um pregão, mesmo sem preços."""
    if isinstance(path, (str, Path)):
        source = (row["date"] for _, row in _rows(path, ("date",)))
    else:
        source = path
    try:
        days = [_date(d) for d in source]
    except (TypeError, ValueError) as exc:
        raise DataError(f"Calendário inválido: {exc}") from exc
    if not days or days != sorted(set(days)):
        raise DataError("Calendário deve conter pregões únicos em ordem crescente.")
    return days


def _changes(events):
    """Cada código pertence a no máximo uma cadeia linear de sucessão."""
    actions, updates = [], []
    root, starts, ends = {}, {}, {}
    if not events:
        return root, starts, ends, actions, updates
    rows = _rows(events, ("date", "symbol") + _EVENTS, _EXTRA_EVENTS)
    for line, row in sorted(rows, key=lambda item: item[1]["date"]):
        try:
            day, sym = _date(row["date"]), _symbol(row["symbol"])
            event = _event(row)
            new, price = row.get("new_symbol"), row.get("delist_price")
            if not new and not price:
                updates.append((line, day, sym, event))
                continue
            if ((new and price) or event["dividend_cents"] != 0
                    or event["split_num"] != event["split_den"]):
                raise DataError("Troca de código ou deslistagem exige linha própria.")
            if sym in ends or day <= starts.get(sym, ""):
                raise DataError(f"Saída repetida ou troca simultânea para {sym}.")
            first = root.setdefault(sym, sym)
            ends[sym] = day
            action = dict(date=day, ticker=sym, symbol=first)
            if new:
                _symbol(new)
                if new in root:
                    raise DataError(f"Reutilização de código ou ciclo envolvendo {new}.")
                root[new], starts[new] = first, day
                action.update(kind="RENAME", new_symbol=new)
            else:
                action.update(kind="DELIST", delist_cents=_money(price))
            actions.append(action)
        except ValueError as exc:
            raise DataError(f"{line}: {exc}") from exc
    return root, starts, ends, actions, updates


def map_fundamentals(facts: list[dict], actions) -> list[dict]:
    """O mesmo emissor preserva o histórico contábil durante uma troca simples."""
    aliases = {a["new_symbol"]: a for a in actions if a["kind"] == "RENAME"}
    if not aliases:
        return facts
    result, seen = [], set()
    for row in facts:
        change = aliases.get(row["symbol"])
        sym = change["symbol"] if change else row["symbol"]
        key = sym, row["period"], row["ts"]
        if key in seen:
            raise DataError(f"Duas versões contábeis para {sym} após unir os códigos.")
        if change and row["ts"].date().isoformat() < change["date"]:
            raise DataError(f"Fundamento anterior à vigência de {row['symbol']}. "
                            "Informe o código vigente à época ou o identificador inicial.")
        seen.add(key)
        result.append({**row, "symbol": sym})
    return sorted(result, key=lambda f: (f["ts"], f["period"], f["symbol"]))


def load_market(paths, symbols=(), events=None, calendar=None, *, stats=None):
    """Devolve barras, calendário completo e mudanças de código ou deslistagens."""
    if isinstance(paths, (str, Path)):
        paths = [paths]
    root, starts, ends, actions, updates = _changes(events)
    selected = {_symbol(s) for s in symbols}
    wanted = {root.get(s, s) for s in selected}
    selected.update(s for s, first in root.items() if first in wanted)
    if wanted:
        actions = [a for a in actions if a["symbol"] in wanted]
    by_key, observed = {}, set()
    counts, bdi, skipped = Counter(), Counter(), Counter()
    for path in paths:
        try:
            for bar in _from_path(path, selected, observed, counts, bdi, skipped):
                day, ticker = bar["date"], bar["symbol"]
                if day < starts.get(ticker, "") or (ticker in ends and day >= ends[ticker]):
                    raise DataError(f"{path}: {ticker} fora da vigência em {day}.")
                sym = root.get(ticker, ticker)
                if ticker != sym:
                    bar.update(ticker=ticker, symbol=sym)
                key = (day, sym)
                if key in by_key:
                    raise DataError(f"Barra repetida {key}. Remova sobreposições entre arquivos.")
                by_key[key] = bar
        except (csv.Error, BadZipFile) as exc:
            raise DataError(f"{path}: {exc}") from exc
    if not by_key:
        raise DataError("Nenhuma cotação elegível. Confira o universo e o layout.")
    active = {k[1] for k in by_key}
    missing = wanted - active
    if missing:
        raise DataError(f"Ativos não encontrados: {', '.join(sorted(missing))}")
    days = load_calendar(calendar) if calendar is not None else sorted(observed)
    sessions = set(days)
    quoted = {d for d, _ in by_key}
    if quoted - sessions:
        raise DataError(f"Cotação fora do calendário: {min(quoted - sessions)}.")
    for a in actions:
        if a["symbol"] not in active or a["date"] not in sessions:
            raise DataError(f"{a['date']} {a['symbol']}: evento sem ativo ou fora do calendário.")
    seen = set()
    for line, day, ticker, event in updates:
        if selected and ticker not in selected:
            continue
        key = (day, root.get(ticker, ticker))
        bar = by_key.get(key)
        if not bar or bar.get("ticker", bar["symbol"]) != ticker:
            raise DataError(f"{line}: evento sem cotação para {ticker} em {day}.")
        if key in seen or bar["dividend_cents"] != 0 or bar["split_num"] != bar["split_den"]:
            raise DataError(f"{line}: evento duplicado {key}.")
        bar.update(event)
        seen.add(key)
    if stats is not None:
        stats.update(dict(counts), calendar_source="provided" if calendar is not None else "observed",
                     cash_market_bdi={k.decode("ascii"): n for k, n in sorted(bdi.items())},
                     selected_ignored_bdi={k.decode("ascii"): n for k, n in sorted(skipped.items())},
                     observed_sessions=len(observed), empty_sessions=len(sessions - quoted),
                     bars=len(by_key), actions=len(actions))
    return [by_key[k] for k in sorted(by_key)], days, actions


def load_bars(paths, symbols=(), events=None) -> list[dict]:
    """Entrada de compatibilidade. Use load_market para obter calendário e saídas."""
    bars, _, actions = load_market(paths, symbols, events)
    if actions:
        raise DataError("Use load_market para preservar trocas de código e deslistagens.")
    return bars


def load_fundamentals(path) -> list[dict]:
    """Snapshots contábeis consolidados. Um registro é uma versão completa."""
    if not path:
        return []
    seen = set()
    result = []
    for line, row in _rows(path, _FUND):
        try:
            period, sym = _date(row["period"]), _symbol(row["symbol"])
            # fromisoformat trunca nanossegundos. Nunca antecipar um registro
            # publicado pouco depois do limite de disponibilidade.
            if not re.fullmatch(
                    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}"
                    r"(?::[0-9]{2}(?:[.,][0-9]{1,6})?)?(?:Z|[+-][0-9]{2}:?[0-9]{2})",
                    row["available_at"]):
                raise DataError("available_at requer data e hora ISO com fuso e até 6 casas decimais.")
            ts = datetime.fromisoformat(row["available_at"])
            if ts.tzinfo is None:
                raise DataError("available_at precisa do fuso, por exemplo -03:00.")
            ts = ts.astimezone(BRT)
            if ts.date().isoformat() < period:
                raise DataError("Demonstração disponível antes do fim do exercício.")
            if not row["source"] or not (row["profit_brl"] or row["roe"]):
                raise DataError("Fonte e pelo menos uma métrica são obrigatórias.")
            key = sym, period, ts
            if key in seen:
                raise DataError("Duas versões no mesmo instante.")
            seen.add(key)
            result.append(dict(symbol=sym, period=period, ts=ts, source=row["source"],
                               profit=_number(row["profit_brl"]) if row["profit_brl"] else None,
                               roe=_number(row["roe"]) if row["roe"] else None))
        except ValueError as exc:
            raise DataError(f"{line}: {exc}") from exc
    return sorted(result, key=lambda f: (f["ts"], f["period"], f["symbol"]))
