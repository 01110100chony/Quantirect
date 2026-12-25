"""Conferência fechada de cada transição e dos saldos publicados."""
from pathlib import Path

from .compromisso_lean import _avaliar, _instante, _nat
from .util import exigir

MODELO = Path(__file__).parent / "formal" / "Execucao.lean"
TEOREMAS = {"valor_troca", "compra_vinculada", "conservacao_passo", "conservacao_prefixo",
            "cancelamento_vinculado", "reenvio_residual", "custo_monotono", "lote_diario_maximo"}


def _bool(v):
    exigir(type(v) is bool, "Indicador inválido")
    return "true" if v else "false"


def _nats(*vs):
    return ", ".join(map(_nat, vs))


def _livro(s, pedidos, grupos):
    xs = []
    for p, x in zip(s["papeis"], pedidos, strict=True):
        exigir((p["instrumento"], p["emissor"]) == (x["instrumento"], x["emissor"]), "Papel divergente")
        campos = _nats(grupos.index(p["emissor"]), p["lote"], p["restante"], p["verba_cent"],
                       p["pos"], p["marca_cent"], p["tentativa"])
        xs.append(f"⟨{campos}, {_bool(p['ativa'])}⟩")
    saldos = _nats(s["caixa_cent"], s["gasto_cent"], s["tarifas_cent"], s["ganhos_cent"], s["perdas_cent"])
    marco = _nats(s["seq"], _instante(s["ocorrido_em"]))
    return f"⟨[{', '.join(xs)}], {saldos}, [{_nats(*s['negocios'])}], {marco}⟩"


def _evento(e, indices):
    campos = _nats(indices[e["instrumento"]], e["seq"], _instante(e["ocorrido_em"]))
    if e["tipo"] == "NEGOCIO":
        acao = ".compra " + " ".join(_nat(e[k]) for k in ("tentativa", "negocio", "q", "pu_cent"))
    elif e["tipo"] == "MARCA":
        acao = ".marcar " + _nat(e["pu_cent"])
    else:
        acao = {"CANCELAR": ".cancelar ", "REENVIAR": ".reenviar "}[e["tipo"]] + _nat(e["tentativa"])
    return f"⟨{campos}, {acao}⟩"


def _diario(fonte, nomes, pedidos, limites, eventos, diario):
    n = len(pedidos)
    exigir(len(eventos) == 2*n, "O diário exige negócio e marca por papel")
    caixa = _nat(limites["caixa_cent"])
    tarifa = _nat(limites["tarifa_pb"])
    for i, (pedido, v) in enumerate(zip(pedidos, diario, strict=True), 1):
        compra, marca = eventos[i-1], eventos[n+i-1]
        exigir(compra["tipo"] == "NEGOCIO" and marca["tipo"] == "MARCA" and
               pedido["instrumento"] == compra["instrumento"] == marca["instrumento"] == v["instrumento"],
               "Ordem da sessão divergente")
        q, lote = _nat(pedido["q"]), _nat(pedido["lote"])
        alvo, desl = _nat(v["alvo_pb"]), _nat(v["deslizamento_pb"])
        pu = _nat(pedido["pu_cent"])
        nome = f"plano_diario_{i}"
        nomes.append(nome)
        fonte.append(
            f"theorem {nome} : precoCompra {_nat(v['anterior_cent'])} {desl} = {pu} ∧ "
            f"cabeNoAlvo {q} {lote} {pu} {tarifa} ({caixa} * {alvo} / 10000) ∧ "
            f"precoCompra {_nat(v['abertura_cent'])} {desl} = {_nat(compra['pu_cent'])} ∧ "
            f"{_nat(compra['q'])} = {q} ∧ {_nat(marca['pu_cent'])} = {_nat(v['fechamento_cent'])} ∧ "
            f"l{i}.caixa = {_nat(v['caixa_cent'])} ∧ "
            f"l{i}.taxas = l{i-1}.taxas + {_nat(v['tarifa_cent'])} := by decide"
        )


def conferir(pedidos, indices, limites, inicial, eventos, resultado, reserva, diario=None):
    teto, tarifa = _nat(limites["teto_pb"]), _nat(limites["tarifa_pb"])
    grupos = reserva["grupos"]
    fonte = [MODELO.read_text(encoding="utf8"), "namespace Execucao",
             "set_option maxRecDepth 8192", "set_option maxHeartbeats 8000000"]
    nomes = []
    for i, s in enumerate([inicial, *resultado["prefixos"]]):
        livro = f"l{i}"
        fonte.append(f"def {livro} : Livro := {_livro(s, pedidos, grupos)}")
        if not i:
            papeis = []
            for x, r in zip(pedidos, resultado["reserva"]["reservas"], strict=True):
                grupo = grupos.index(x["emissor"])
                q, pu = _nat(r["q"]), _nat(x["pu_cent"])
                verba = f"{q} * {pu} + ({q} * {pu} * {tarifa} + 5000) / 10000"
                papeis.append(f"⟨{grupo}, {_nat(x['lote'])}, {q}, {verba}, 0, {pu}, 1, decide ({q} > 0)⟩")
            caixa = _nat(limites["caixa_cent"])
            corte = _nat(_instante(resultado["plano"]["corte_em"]))
            origem = f"⟨[{', '.join(papeis)}], {caixa}, 0, 0, 0, 0, [], 0, {corte}⟩"
            nomes.append("vinculo_inicial")
            fonte.append(f"theorem vinculo_inicial : l0 = {origem} := by decide")
        else:
            evento = _evento(eventos[i-1], indices)
            nome = f"evento_{i}"
            nomes.append(nome)
            fonte.append(f"theorem {nome} : passo {teto} {tarifa} l{i-1} {evento} = some {livro} := by decide")
        exigir(sorted(s["exposicao_cent"]) == grupos and set(s["acima_do_teto"]) <= set(grupos),
               "Grupos divergentes")
        testes = [f"bloqueado {livro} ≤ {livro}.caixa",
                  f"nav {livro} = {_nat(s['nav_cent'])}",
                  f"bloqueado {livro} = {_nat(s['reservado_cent'])}",
                  f"{livro}.caixa - bloqueado {livro} = {_nat(s['livre_cent'])}"]
        for j, grupo in enumerate(grupos):
            testes.append(f"exposicao {livro} {j} = {_nat(s['exposicao_cent'][grupo])}")
            acima = _bool(grupo in s["acima_do_teto"])
            testes.append(f"decide (exposicao {livro} {j} * 10000 > nav {livro} * {teto}) = {acima}")
        nomes.append(f"saldos_{i}")
        fonte.append(f"theorem saldos_{i} : {' ∧ '.join(testes)} := by decide")
    if diario is not None:
        _diario(fonte, nomes, pedidos, limites, eventos, diario)
    fonte.extend("#print axioms " + n for n in nomes)
    fonte.append("end Execucao")
    return _avaliar("\n".join(fonte) + "\n", nomes, namespace="Execucao", teoremas=TEOREMAS,
                    ciclo=resultado["id"], prefixos=len(eventos), reserva=reserva)
