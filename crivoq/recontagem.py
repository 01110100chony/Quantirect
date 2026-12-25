"""Recontagem em inteiros, independente dos motores, para as três regras de LTN 0.2.0."""

import csv
import gzip
import json
from bisect import bisect_left
from collections import defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path

CAPITAL = 10_000_000
REGRAS = {
    "ciclo": (21, 2, 60, 70, 2),
    "premio": (21, 2, 40, 50, 4),
    "contraria": (10, 3, 35, 45, 3),
}


def exigir(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(dados):
    return sha256(
        json.dumps(
            dados, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False
        ).encode()
    ).hexdigest()


def carregar(cr):
    def csvs(p):
        with p.open(encoding="utf-8-sig", newline="") as arq:
            return list(csv.DictReader(arq))

    base = Path(cr) / "data"
    juros = {x["dia"]: int(x["cdi_1e8"]) for x in csvs(base / "secundario/juros.csv")}
    td = {x["dia"] for x in csvs(base / "br-2025/prefixados.csv")}
    livros = defaultdict(dict)
    with gzip.open(base / "secundario/titulos.csv.gz", "rt", encoding="utf-8") as arq:
        for x in csv.DictReader(arq):
            if x["tipo"] != "LTN":
                continue
            d, v = x["dia"], x["vencimento"]
            if (date.fromisoformat(d) - date.fromisoformat(x["emissao"])).days < 180:
                continue
            exigir(v > d and v not in livros[d], "Identidade de LTN ambígua")
            livros[d][v] = (int(x["taxa_pb"]), int(x["pu_cent"]))
    dias = sorted(juros)
    exigir(set(juros) == set(livros) and td <= set(juros), "Cobertura")
    retiradas = [d for d in dias[:-1] if d >= "2019-01-01" and d not in td]
    return dias, juros, livros, retiradas


def teto(a, b):
    return -(-a // b)


def simular(fonte, nome, omitir_agenda=(), omitir_sinal=()):
    dias, taxas, book, _ = fonte
    passo, atraso, peso, limite, tarifa = REGRAS[nome]
    amostra = [d for d in dias if d >= "2019-01-01"]
    agenda = {d for d in amostra if d not in omitir_agenda}
    agenda = set(sorted(agenda)[::passo]) | {amostra[-1]}
    observadas = [d for d in dias if d not in omitir_sinal]
    longos = [max(book[d]) for d in observadas]
    y = [book[d][v][0] for d, v in zip(observadas, longos)]
    p = ref = CAPITAL
    q, v = 0, None
    estados, decisoes, ordens = {}, {}, defaultdict(list)

    def mover(destino, total):
        nonlocal p, q, v
        delta = total - q
        if delta:
            pu = book[d][destino][1]
            bruto = teto(delta * pu, 100) if delta > 0 else (-delta * pu) // 100
            custo = teto(bruto * tarifa, 10_000)
            fluxo = (-bruto if delta > 0 else bruto) - custo
            p += fluxo
            ordens[d].append(
                dict(
                    dia=d,
                    vencimento=destino,
                    q=delta,
                    pu=pu,
                    fluxo=fluxo,
                    tarifa=custo,
                    spread=0,
                    caixa=p,
                )
            )
        q, v = total, destino if total else None

    for i, d in enumerate(amostra):
        if i:
            j = taxas[amostra[i - 1]]
            p, ref = (x + (x * j + 50_000_000) // 100_000_000 for x in (p, ref))
        if d in agenda:
            # Uma decisão em data ausente da grade de sinais usa a k-ésima
            # observação estritamente anterior. Nunca projetamos dados futuros.
            t = bisect_left(observadas, d) - atraso
            taxa, titulo = y[t], longos[t]
            habilitar = {
                "ciclo": taxa * 42 < sum(y[t - 41 : t + 1]) and y[t - 21] - taxa >= 10,
                "premio": taxa >= 1200,
                "contraria": taxa - y[t - 42] >= 65 or taxa * 126 > sum(y[t - 125 : t + 1]),
            }[nome]
            alvo = peso * 100 if habilitar and d != amostra[-1] else 0
            if v and (not alvo or v != titulo):
                mover(v, 0)
            if alvo:
                pu = book[d][titulo][1]
                total = (p + q * pu // 100) * peso // pu
                mover(titulo, total)
            decisoes[d] = dict(
                dia=d,
                fonte=observadas[t],
                taxa=taxa,
                alvo=alvo,
                titulo=titulo,
                final=d == amostra[-1],
            )
        pos = q * book[d][v][1] // 100 if v else 0
        nav = p + pos
        acima = 100 * pos > limite * nav
        exigir(p >= 0 and not (d in agenda and acima), "Rever a hipótese de lote admissível")
        estados[d] = dict(
            dia=d, nav=nav, selic=ref, caixa=p, posicao=pos, titulo=v, q=q, acima=acima
        )
        if d in agenda:
            decisoes[d].update(nav=nav, posicao=pos)
    return dict(
        estados=estados,
        decisoes=decisoes,
        ordens=dict(ordens),
        fim_cent=nav,
        cdi_cent=ref,
        excesso_cent=nav - ref,
        excesso_pp=round((nav - ref) / 100000, 5),
        negocios=sum(map(len, ordens.values())),
    )


def confrontar(r, nativo):
    """Selic é a chave interna do Crivo, na série secundária guarda o CDI."""
    for s in nativo["dias"]:
        exigir(s == r["estados"][s["dia"]], f"Saldo divergente {s['dia']}")
    exigir([o for itens in r["ordens"].values() for o in itens] == nativo["ordens"], "Ordens")
    ds = [{k: v for k, v in d.items() if k != "i"} for d in nativo["decisoes"]]
    exigir(ds == list(r["decisoes"].values()), "Decisões (exceto índice local de sessão)")

