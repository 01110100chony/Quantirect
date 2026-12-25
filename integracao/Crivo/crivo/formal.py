"""Emissão de obrigações e conferência do livro financeiro pelo Lean."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .dados import RAIZ, sha
from .linguagem import Erro


def emitir(p):
    nomes = {
        "abaixo": "below",
        "acima": "above",
        "queda": "drop",
        "alta": "rise",
        "piso": "floorRate",
        "teto": "ceilRate",
    }

    def nat(i):
        if type(i) is not int or not 0 <= i <= 10000:
            raise Erro("Literal natural inválido")
        return str(i)

    def atom(r):
        if r.tipo == "externo":
            if not p.fita or len(p.regras) != 1:
                raise Erro("Sinal externo ausente")
            return ".floorRate 1"
        ns = [r.pb] if r.tipo in ("piso", "teto") else [r.janela]
        if r.tipo in ("queda", "alta"):
            ns.append(r.pb)
        return "." + nomes[r.tipo] + " " + " ".join(map(nat, ns))

    policy = (
        "⟨[" + ", ".join(map(atom, p.regras)) + "], " + ("true" if p.qualquer else "false") + ", "
    )
    policy += ", ".join(map(nat, [p.peso, p.limite, p.passo, p.atraso, p.custo])) + "⟩"
    base = RAIZ / "proofs"
    return (
        (base / "Crivo.lean").read_text(encoding="utf8")
        + (base / "Financeiro.lean.in").read_text(encoding="utf8")
        + (base / "Replay.lean.in")
        .read_text(encoding="utf8")
        .replace("@POLICY@", policy)
        .replace("@TAPE@", "true" if p.fita else "false")
    )


def testemunho(m, r, fita=()):
    from bisect import bisect_left
    from collections import defaultdict

    from .motor import INICIO

    def dia(d):
        return int(d.replace("-", "")) if d is not None else 0

    def linha(xs):
        if any(type(i) is not int or i < 0 for i in xs):
            raise Erro("mismatch • campo natural inválido")
        return " ".join(map(str, xs))

    i0 = bisect_left(m.dias, m.inicio_estudo)
    if [d["dia"] for d in r["dias"]] != m.dias[i0:]:
        raise Erro("mismatch • calendário")
    ordens = defaultdict(list)
    for nome in ["ordens", "decisoes"]:
        ds = [x["dia"] for x in r[nome]]
        if ds != sorted(ds) or not set(ds) <= set(m.dias[i0:]):
            raise Erro("mismatch • ordem ou data")
    for o in r["ordens"]:
        ordens[o["dia"]].extend(
            [
                dia(o["dia"]),
                dia(o["vencimento"]),
                int(o["q"] > 0),
                abs(o["q"]),
                o["pu"],
                max(-o["fluxo"], 0),
                max(o["fluxo"], 0),
                o["tarifa"],
                o["spread"],
                o["caixa"],
            ]
        )
    eventos = {a["dia"]: a for a in r["decisoes"]}
    if len(eventos) != len(r["decisoes"]):
        raise Erro("mismatch • decisão duplicada")
    linhas = [linha([i0, len(m.dias)])]
    for i, d in enumerate(m.dias):
        xs = [
            dia(d),
            dia(m.conhecido(i)),
            int(fita[i]) if fita else 0,
            len(m.juros[i]),
            *m.juros[i],
        ]
        for v, quote in sorted(m.livros[i].items()):
            xs.extend([dia(v), *quote])
        linhas.append(linha(xs))
    for d in r["dias"]:
        a = eventos.get(d["dia"])
        xs = [
            dia(d["dia"]),
            d["nav"],
            d["selic"],
            d["caixa"],
            d["posicao"],
            dia(d["titulo"]),
            d["q"],
            int(d["acima"]),
            int(a is not None),
        ]
        if a:
            xs.extend(
                [
                    a["i"],
                    dia(a["fonte"]),
                    a["taxa"],
                    a["alvo"],
                    dia(a["titulo"]),
                    a["posicao"],
                    a["nav"],
                    int(a["final"]),
                ]
            )
        linhas.append(linha(xs + ordens[d["dia"]]))
    return "\n".join(linhas) + "\n"


from crivoq.atestado import etapa


@etapa('juros')
def verificar(p, m, r, destino=None):
    lean = shutil.which("lean")
    if not lean:
        raise Erro("Lean 4.19.0 ausente. Instale a toolchain ou rode sem --lean para exploração.")
    env = {**os.environ, "ELAN_TOOLCHAIN": "leanprover/lean4:v4.19.0"}
    versao = subprocess.check_output(
        [lean, "--version"], cwd=RAIZ, env=env, timeout=60, text=True
    ).strip()
    if "version 4.19.0," not in versao:
        raise Erro("Versão do Lean diferente de 4.19.0")
    if bool(p.fita) != (p.regras[0].tipo == "externo") or (
        p.fita and (len(p.fita) != len(m.dias) or any(type(v) is not bool for v in p.fita))
    ):
        raise Erro("Fita inconsistente")
    codigo, trace = emitir(p), testemunho(m, r, p.fita)
    if re.search(r"\b(sorry|admit|axiom|native_decide|unsafe|partial)\b", codigo):
        raise Erro("Construção proibida no verificador")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "Replay.lean"
        dados = Path(tmp) / "trace.txt"
        src.write_bytes(codigo.encode())
        dados.write_bytes(trace.encode())
        proc = subprocess.run(
            [lean, "--run", str(src), str(dados)],
            cwd=RAIZ,
            env=env,
            encoding="utf8",
            capture_output=True,
            timeout=90,
        )
        log = (proc.stdout + proc.stderr).strip()
    ok = "CRIVO_OK {} {} {} {}".format(
        len(r["decisoes"]), len(r["dias"]), len(r["ordens"]), r["dias"][-1]["nav"]
    )
    permitidos = {"propext", "Classical.choice", "Quot.sound"}
    achados = set()
    for grupo in re.findall(r"depends on axioms: \[([^\]]+)\]", log):
        achados.update(grupo.split(", "))
    if (
        proc.returncode
        or not log.endswith(ok)
        or not achados <= permitidos
        or "warning:" in log
        or "sorryAx" in log
        or log.count("depends on axioms:") + log.count("does not depend on any axioms") != 15
    ):
        raise Erro("Verificação Lean recusada. " + log[-1300:])
    if destino:
        destino = Path(destino)
        destino.mkdir(parents=True, exist_ok=True)
        for nome, valor in [
            ("Replay.lean", codigo),
            ("trace.txt", trace),
            ("lean.log", versao + "\n" + log + "\n"),
        ]:
            (destino / nome).write_bytes(valor.encode())
    return dict(
        estado="verificado",
        lean="4.19.0",
        teoremas=15,
        escopo="execucao_fita_externa" if p.fita else "sinal_dsl_e_execucao",
        sessoes=len(r["dias"]),
        ordens=len(r["ordens"]),
        saldo_cent=r["dias"][-1]["nav"],
        replay=len(r["decisoes"]),
        axiomas=sorted(achados),
        codigo=sha(codigo.encode()),
        testemunho=sha(trace.encode()),
    )
