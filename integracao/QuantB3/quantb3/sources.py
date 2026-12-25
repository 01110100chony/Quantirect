"""Importação explícita. A B3 entra por arquivos locais. Apenas a CVM usa rede."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile

from .lab import Dataset, EXAMPLES

_MAX = 256 * 1024**2


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("A CVM respondeu com redirecionamento. Confira o portal e use arquivos locais.")


def descriptor(kind, year):
    if kind not in ("DFP", "ITR") or type(year) is not int or not 2011 <= year <= 2100:
        raise ValueError("Informe DFP ou ITR e um ano de referência a partir de 2011.")
    filename = f"{kind.lower()}_cia_aberta_{year}.zip"
    url = f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{kind}/DADOS/{filename}"
    return filename, url


def digest(path):
    with Path(path).open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def _download(kind, year, folder):
    name, url = descriptor(kind, year)
    target = folder / name
    request = Request(url, headers={"User-Agent": "QuantB3/0.2 (CVM public annual archives)"})
    amount = 0
    with build_opener(_NoRedirect).open(request, timeout=90) as response, target.open("xb") as f:
        if response.status != 200:
            raise ValueError(f"Resposta HTTP incompleta da CVM para {name}.")
        while block := response.read(1024**2):
            amount += len(block)
            if amount > _MAX:
                raise ValueError(f"Arquivo {name} excede o limite de 256 MiB.")
            f.write(block)
    try:
        with ZipFile(target) as z:
            files = {Path(n).name.lower() for n in z.namelist()}
            missing = {name[:-4] + ".csv",
                       *(name.replace(f"_{year}.zip", f"_{k}_con_{year}.csv") for k in ("bpp", "dre"))} - files
            if missing:
                raise ValueError(f"Arquivo CVM incompleto. Faltam {sorted(missing)}.")
    except BadZipFile as e:
        raise ValueError(f"Arquivo inválido da CVM. Confira a disponibilidade de {name}.") from e
    return {"file": name, "url": url, "bytes": amount, "sha256": digest(target),
            "fetched_utc": datetime.now(timezone.utc).isoformat()}


def fetch_cvm(dest, *, dfp=(), itr=()):
    """Só publica o conjunto quando todos os downloads e a checagem de nomes terminam."""
    choices = sorted({("DFP", y) for y in dfp} | {("ITR", y) for y in itr})
    if not choices:
        raise ValueError("Indique ao menos um ano em --dfp ou --itr.")
    for kind, year in choices:
        descriptor(kind, year)
    dest = Path(dest)
    if dest.exists():
        raise ValueError("Escolha uma pasta nova para preservar o conjunto anterior.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent, prefix=".cvm-") as temp:
        work = Path(temp) / "downloads"
        work.mkdir()
        records = [_download(kind, year, work) for kind, year in choices]
        (work / "downloads.json").write_bytes((json.dumps(records, indent=2) + "\n").encode())
        if dest.exists():
            raise ValueError("Um diretório com esse nome surgiu durante a transferência.")
        work.rename(dest)
    return records


def load_with_cvm(bars, files, mapping, *, symbols=(), events=None, calendar=None):
    from .cvm import convert
    if not bars or not mapping or not files:
        raise ValueError("Use --bars, --cvm e --mapping juntos para combinar B3 e CVM.")
    bars = [bars] if isinstance(bars, (str, Path)) else list(bars)
    files = [files] if isinstance(files, (str, Path)) else list(files)
    with TemporaryDirectory(prefix="qb-cvm-") as tmp:
        dst = Path(tmp) / "converted"
        info = convert(files, mapping, dst)
        data = Dataset.load(bars, dst / "fundamentals.csv", symbols, events, calendar)
    if not data.fundamentals:
        raise ValueError("Nenhum emissor da CVM corresponde ao universo de preços.")
    data.meta["cvm"] = {k: v for k, v in info.items() if k != "lineage"}
    data.meta["bars_files"] = [{"file": Path(p).name, "sha256": digest(p)} for p in bars]
    return data


def pilot(bars, cvm_dir):
    """Cenário curto para exercitar a passagem de DFP para ITR. Sem cotações embutidas."""
    if not bars:
        raise ValueError("Forneça o COTAHIST de maio de 2024 em --bars.")
    files = [Path(cvm_dir) / descriptor(kind, year)[0] for kind, year in (("DFP", 2023), ("ITR", 2024))]
    data = load_with_cvm(bars, files, EXAMPLES / "cvm" / "piloto.csv",
                         symbols=("ABEV3", "PETR4", "VALE3", "WEGE3"),
                         calendar=EXAMPLES / "maio2024.csv")
    if data.meta["bars"] != 84 or data.meta["sessions"] != 21:
        raise ValueError("O piloto exige cobertura completa dos quatro códigos em maio de 2024.")
    data.meta["preset"] = "maio2024"
    return data
