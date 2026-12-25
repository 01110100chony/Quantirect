"""Verificador independente do livro de ações para o formato QuantB3 0.2.

O Lean processa uma fita de mercado e pesos-alvo, gera os estados, depois lê a
memória a conciliar. Nenhum saldo da memória entra na transição para outro dia.
"""

from collections import defaultdict
from datetime import date
from functools import lru_cache
from .perfil import etapa as medir_fase
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

MODELO = Path(__file__).with_name("formal") / "Livro.lean"
TEOREMAS = (
    "direito_futuro_preservado",
    "pagar_nao_duplica",
    "conceder_nao_duplica",
    "pago_sai_por_chave",
    "desdobramento_exato",
    "separar",
    "pagamento_preserva_patrimonio",
    "direito_pago_sai",
    "pagamento_idempotente",
    "compra_valida",
    "venda_valida",
    "execucao_limitada",
    "concessao_por_valor",
)
_STATUS = {
    "REJECTED_DELISTED": 1,
    "REJECTED_NO_OPEN": 2,
    "REJECTED_LOT": 3,
    "REJECTED_CASH": 4,
    "FILLED": 5,
    "PARTIAL_CASH": 6,
    "PENDING_END": 7,
}
_LADO = {"SELL": 0, "BUY": 1}


def _exigir(ok, texto):
    if not ok:
        raise ValueError(texto)


def _dia(d):
    _exigir(type(d) is str and date.fromisoformat(d).isoformat() == d, f"Data inválida {d}")
    return int(d.replace("-", ""))


def _linha(*celulas):
    _exigir(
        all(type(x) is int and x >= 0 for x in celulas),
        f"Apenas inteiros não negativos no livro {celulas[:5]}",
    )
    return ",".join(map(str, celulas))


def _bytes(linhas):
    return ("\n".join(linhas) + "\n").encode("ascii")


def _agrupar(itens, dias, nome, *, pendentes=False, ordenar=False):
    """Nunca ordenar eventos, negócios ou ordens. A sequência é evidência."""
    grupos = defaultdict(list)
    anterior = ""
    for item in itens:
        d = item["date"]
        _exigir(d in dias or (pendentes and d is None), f"{d} {nome} fora da agenda")
        if not ordenar:
            _exigir((d or "~") >= anterior, f"{d} {nome} fora de ordem")
        grupos[d].append(item)
        anterior = d or "~"
    return grupos


def _periodo(d, frequencia):
    data = date.fromisoformat(d)
    if frequencia == "monthly":
        return data.year, data.month
    if frequencia == "weekly":
        return data.isocalendar()[:2]
    _exigir(frequencia == "daily", "Frequência inválida")
    return data


def fitas(dados, resultado):
    """Retorna (mercado, memória, códigos, sessões) para reprodução sem o Python."""
    dias = (
        list(dados.calendar) if dados.calendar is not None else sorted({b["date"] for b in dados.bars})
    )
    agenda = set(dias)
    _exigir(dias and dias == sorted(agenda), "Calendário vazio, repetido ou desordenado")
    saldos = resultado["equity"]
    for i, d in enumerate(dias):
        _exigir(i < len(saldos) and saldos[i]["date"] == d, f"{d} sessão ausente ou deslocada")
    _exigir(len(dias) == len(saldos), "Sessão excedente após o último fechamento")
    cotacoes = _agrupar(dados.bars, agenda, "barra", ordenar=True)
    acoes = _agrupar(dados.actions, agenda, "evento de mercado", ordenar=True)
    planos = _agrupar(resultado["decisions"], agenda, "decisão")
    eventos = _agrupar(resultado["events"], agenda, "evento")
    ordens = _agrupar(resultado["orders"], agenda, "ordem", pendentes=True)
    negocios = _agrupar(resultado["trades"], agenda, "negócio")

    # A identidade usa o conjunto de entrada e a ordem léxica do ativo estável.
    nomes = {
        x[k]
        for grupo in (dados.bars, dados.actions)
        for x in grupo
        for k in ("symbol", "ticker", "new_symbol")
        if k in x
    }
    _exigir(all(type(x) is str and x for x in nomes), "Código de ativo inválido")
    ids = {nome: i for i, nome in enumerate(sorted(nomes), 1)}

    s = resultado["strategy"]
    _exigir(s["execution"] == "next_open", "Perfil exige abertura seguinte")
    mercado = [
        _linha(
            s["cash_cents"],
            s["fee_bps"],
            s["slippage_bps"],
            s["lot"],
            len(dias),
            s["top"],
            s["cap_bps"],
        )
    ]
    memoria = []

    def registrar_ordem(t, o):
        req = o["requested_qty"]
        _exigir(req is None or (type(req) is int and req >= 0), "Quantidade pedida inválida")
        memoria.append(
            _linha(
                t,
                5,
                _dia(o["signal_date"]),
                ids[o["symbol"]],
                ids[o["ticker"]],
                _LADO[o["side"]],
                o["planned_qty"],
                _STATUS[o["status"]],
                0 if req is None else req + 1,
                o["filled_qty"],
            )
        )

    anterior = None
    for d, x in zip(dias, saldos, strict=True):
        t = _dia(d)
        mercado.append(_linha(0, t))
        for a in acoes[d]:
            _exigir(a["kind"] in ("RENAME", "DELIST"), f"{d} evento de mercado desconhecido")
            novo = a["kind"] == "RENAME"
            mercado.append(
                _linha(
                    1,
                    ids[a["symbol"]],
                    ids[a["ticker"]],
                    ids[a["new_symbol"]] if novo else 0,
                    0 if novo else a["delist_cents"],
                )
            )
        for b in sorted(cotacoes[d], key=lambda x: x["symbol"]):
            k = b["symbol"]
            n, den = b.get("dividend_ratio", (b["dividend_cents"], 1))
            mercado.append(
                _linha(
                    2,
                    ids[k],
                    ids[b.get("ticker", k)],
                    b["open_cents"],
                    b["close_cents"],
                    b["split_num"],
                    b["split_den"],
                    n,
                    den,
                    _dia(b.get("pay_date", d)),
                )
            )
        mercado.append(_linha(3))
        periodo = _periodo(d, s["rebalance"])
        decisao = periodo != anterior
        anterior = periodo
        _exigir(len(planos[d]) == int(decisao), f"{d} agenda de decisões incompatível")
        if decisao:
            alvos = planos[d][0]["targets"]
            mercado.append(_linha(4, *(v for k in sorted(alvos) for v in (ids[k], alvos[k]))))

        for a in eventos[d]:
            k = ids[a["symbol"]]
            if a["kind"] == "PAYMENT":
                linha = _linha(
                    t,
                    1,
                    k,
                    _dia(a["ex_date"]),
                    _dia(a["pay_date"]),
                    a["amount_cents"],
                    a["paid_cents"],
                    a["dividend_cents"],
                )
            elif a["kind"] in ("RENAME", "DELIST"):
                novo = a["kind"] == "RENAME"
                linha = _linha(
                    t,
                    3 if novo else 2,
                    k,
                    ids[a["ticker"]],
                    ids[a["new_symbol"]] if novo else a["delist_cents"],
                    a["old_qty"],
                    a["new_qty"],
                    a["proceeds_cents"],
                    a["dividend_cents"],
                )
            else:
                _exigir(a["kind"] == "ADJUSTMENT", f"{d} evento de resultado desconhecido")
                linha = _linha(
                    t,
                    4,
                    k,
                    a["old_qty"],
                    a["new_qty"],
                    a["dividend_cents"],
                    a["paid_cents"],
                    0 if a["pay_date"] is None else _dia(a["pay_date"]),
                )
            memoria.append(linha)
        i = 0
        for o in ordens[d]:
            _exigir(o["status"] != "PENDING_END", f"{d} ordem pendente com data de execução")
            registrar_ordem(t, o)
            if o["filled_qty"]:
                _exigir(i < len(negocios[d]), f"{d} negócio faltante")
                v = negocios[d][i]
                i += 1
                memoria.append(
                    _linha(
                        t,
                        6,
                        _dia(v["signal_date"]),
                        ids[v["symbol"]],
                        ids[v["ticker"]],
                        _LADO[v["side"]],
                        v["qty"],
                        v["open_cents"],
                        v["price_cents"],
                        v["notional_cents"],
                        v["fee_cents"],
                        v["slippage_cents"],
                        v["cash_after_cents"],
                        v["position_after"],
                    )
                )
        _exigir(i == len(negocios[d]), f"{d} negócio excedente sem ordem")
        memoria.append(
            _linha(
                t,
                7,
                x["day_inflow_cents"],
                x["cash_before_orders_cents"],
                x["cash_cents"],
                x["securities_cents"],
                x["receivables_cents"],
                x["equity_cents"],
            )
        )
        antigas = x["stale_symbols"]
        _exigir(
            sorted(set(antigas)) == antigas and set(antigas) <= x["positions"].keys(),
            f"{d} posição sem cotação incompatível",
        )
        for k, q in sorted(x["positions"].items()):
            memoria.append(_linha(t, 8, ids[k], q, int(k in antigas)))
        if decisao:
            for k in planos[d][0]["blocked_symbols"]:
                memoria.append(_linha(t, 11, ids[k]))
            plano = planos[d][0]["planned_qty"]
            for k, q in sorted(plano.items(), key=lambda par: (par[1] > 0, par[0])):
                _exigir(type(q) is int and q != 0, f"{d} plano inválido")
                memoria.append(_linha(t, 12, ids[k], int(q > 0), abs(q)))
    fim = _dia(dias[-1])
    for o in ordens[None]:
        _exigir(o["status"] == "PENDING_END", f"{dias[-1]} ordem sem data inválida")
        registrar_ordem(fim, o)
    for k, q in sorted(resultado["positions"].items()):
        memoria.append(_linha(fim, 9, ids[k], q))
    for r in resultado["pending_payments"]:
        memoria.append(
            _linha(
                fim,
                10,
                ids[r["symbol"]],
                _dia(r["ex_date"]),
                _dia(r["pay_date"]),
                r["amount_cents"],
            )
        )
    return _bytes(mercado), _bytes(memoria), ids, len(dias)


def _dependencias(log):
    exp = r"'Livro\.([^']+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)"
    encontrados = re.findall(exp, log)
    _exigir(
        len(encontrados) == len(TEOREMAS) and {k for k, _ in encontrados} == set(TEOREMAS),
        "Auditoria dos teoremas incompleta",
    )
    axiomas = {k: sorted(x.strip() for x in v.split(",") if x.strip()) for k, v in encontrados}
    for k, v in axiomas.items():
        _exigir(set(v) <= {"propext", "Quot.sound", "Classical.choice"}, f"Dependência indevida em {k}")
    return axiomas


def _run(args, pasta=None):
    return subprocess.run(
        args,
        cwd=pasta or MODELO.parent,
        env={**os.environ, "LEAN_PATH": str(pasta or MODELO.parent)},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf8",
        errors="replace",
        timeout=120,
        check=False,
    )


@lru_cache(maxsize=1)
def _compilar(executavel, versao, codigo):
    """Guarde somente o módulo compilado na memória do processo, nunca o resultado."""
    del versao  # Versão completa faz parte da chave do cache.
    with TemporaryDirectory(prefix="crivo-prova-") as pasta:
        p = Path(pasta)
        (p / "lean-toolchain").write_text("leanprover/lean4:v4.19.0\n", encoding="ascii")
        (p / "Livro.lean").write_bytes(codigo)
        with medir_fase("lean.livro.compilar"):
            r = _run([executavel, "-DwarningAsError=true", "-o", "Livro.olean", "Livro.lean"], p)
        _exigir(r.returncode == 0, "Falha ao compilar Livro.lean. " + r.stdout[-850:])
        _dependencias(r.stdout)
        return (p / "Livro.olean").read_bytes(), r.stdout


from crivoq.atestado import etapa


@etapa('livro')
def verificar(dados, resultado):
    """Confere fechamentos em Lean 4.19.0 e devolve uma evidência serializável."""
    saida = dict(
        estado="NAO_EXECUTADO",
        sessoes=0,
        detalhe="",
        teoremas=[],
        modelo="Livro.lean",
        escopo="Pesos-alvo informados, planos, execução, eventos, direitos, posições e patrimônio diário.",
    )
    lean = shutil.which("lean")
    if not lean:
        return {**saida, "detalhe": "Lean 4.19.0 ausente."}
    try:
        lean = os.path.abspath(lean)
        with medir_fase("lean.livro.versao"):
            versao = _run([lean, "--version"])
        if versao.returncode or "version 4.19.0," not in versao.stdout:
            return {**saida, "detalhe": "Livro exige Lean 4.19.0."}
        saida["versao_lean"] = "4.19.0"
        mercado, memoria, codigos, dias = fitas(dados, resultado)
        codigo = MODELO.read_bytes()
        saida.update(
            mercado_sha256=sha256(mercado).hexdigest(),
            memoria_sha256=sha256(memoria).hexdigest(),
            modelo_sha256=sha256(codigo).hexdigest(),
            codigos=codigos,
            sessoes_esperadas=dias,
        )
        modulo, log = _compilar(lean, versao.stdout, codigo)
        with TemporaryDirectory(prefix="crivo-livro-") as pasta:
            base, prova = Path(pasta) / "mercado.csv", Path(pasta) / "memoria.csv"
            base.write_bytes(mercado)
            prova.write_bytes(memoria)
            p = Path(pasta)
            (p / "lean-toolchain").write_text("leanprover/lean4:v4.19.0\n", encoding="ascii")
            (p / "Livro.olean").write_bytes(modulo)
            (p / "Run.lean").write_text("import Livro\n", encoding="ascii")
            with medir_fase("lean.livro.executar"):
                r = _run([lean, "-DwarningAsError=true", "--run", "Run.lean", base.name, prova.name], p)
        if r.returncode:
            # O Lean imprime dependências na saída padrão e a falha no canal de erro.
            erros = [s for s in r.stdout.splitlines() if not s.startswith("'Livro.") and s.strip()]
            msg = " ".join(erros).removeprefix("uncaught exception: ")[:900] or "Execução de Lean falhou"
            msg = re.sub(r"\b(\d{4})(\d{2})(\d{2})\b", r"\1-\2-\3", msg, count=1)
            return {**saida, "estado": "FALHOU", "detalhe": msg}
        axiomas = _dependencias(log)
        linhas = len(memoria.splitlines())
        _exigir(f"OK {dias} {linhas}" in r.stdout.splitlines(), "Conferência incompleta")
        saida.update(
            estado="PASSOU",
            sessoes=dias,
            registros=linhas,
            teoremas=list(axiomas),
            axiomas=axiomas,
            saida_sha256=sha256((log + r.stdout).encode()).hexdigest(),
            detalhe=f"{dias} fechamentos e {linhas} registros conferidos em Lean.",
        )
        return saida
    except (TypeError, KeyError, ValueError, IndexError, AttributeError) as erro:
        return {**saida, "estado": "FALHOU", "detalhe": f"Entrada do livro inválida. {erro}"}
    except (OSError, subprocess.TimeoutExpired) as erro:
        return {**saida, "detalhe": f"Verificador indisponível. {erro}"}
