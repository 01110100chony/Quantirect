"""Gera instâncias fechadas de Mandato.lean. Somente inteiros entram no código."""

from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from .livro import _run
from .perfil import etapa
from . import modulos_lean
from .mandato import verificar_disponibilidade, conferir_trilha, versao_no_corte, _tempo
from .util import exigir, sha

MODELO = Path(__file__).parent / "formal" / "Mandato.lean"
TEOREMAS = {"insercao_futura", "congelado", "vinculo", "conservacao", "limite_acumulado",
            "prefixo_valido", "reserva_coberta", "prefixo_reservas"}


def _nat(x):
    exigir(type(x) is int and x >= 0, "O modelo espera um inteiro natural")
    return str(x)


def _instante(s):
    delta = _tempo(s) - datetime(1, 1, 1, tzinfo=timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def _registro(*valores):
    return "⟨" + ", ".join(_nat(v) for v in valores) + "⟩"


def _versao(r):
    return _registro(_instante(r["conhecido_em"]), r["versao"], r["pu_cent"])


def _corte(c, versoes, valor):
    x = verificar_disponibilidade(c, versoes)
    tempo = _nat(_instante(c["corte_em"]))
    entradas = "[" + ", ".join(_versao(r) for r in versoes) + "]"
    expressao = f"selecionar {tempo} {entradas}"
    nomes = ["corte_instancia"]
    codigo = f"theorem corte_instancia : {expressao} = some {_versao(x)} := by decide\n"
    if valor is not None:
        exigir(c["tipo"] == "QUANTIDADE", "O dimensionamento exige um compromisso por quantidade")
        nomes.append("quantidade_instancia")
        regra = f"(fun v => {_nat(valor)} * {_nat(c['unidade_q'])} / (v.pu * {_nat(c['lote'])}) * {_nat(c['lote'])})"
        codigo += f"theorem quantidade_instancia : ({expressao}).map {regra} = some {_nat(c['q'])} := by decide\n"
    return codigo, nomes


def _trilha(c, eventos):
    r = conferir_trilha(eventos, [c])["execucoes"][c["id"]]
    tentativas = [e for e in eventos if e["tipo"] == "TENTATIVA"]
    exigir(len(tentativas) == 1, "O modelo parcial exige uma única tentativa por chamada")
    primeiro = tentativas[0]
    # O identificador 1 corresponde ao único plano, instrumento e tentativa já vinculados.
    limite = (".quantidade " + _nat(c["q"])) if c["q"] else (".orcamento " + _nat(r["limite_cent"]))
    plano = "⟨1, 1, " + _nat(c["unidade_q"]) + ", " + _nat(c["lote"]) + ", " + limite + "⟩"
    ini = _registro(primeiro["caixa_cent"], primeiro["posicao_cent"], 0, 0, 1)
    lista = []
    linhas = [f"def plano : Plano := {plano}", f"def inicial : Estado := {ini}"]
    nomes = []
    acumulado = 0
    for e in eventos:
        if e["tipo"] != "NEGOCIO":
            continue
        lista.append(_registro(1, 1, 1, e["quantidade"], e["pu_cent"], e["tarifa_cent"]))
        nome = "parcial_" + _nat(len(lista))
        nomes.append(nome)
        acumulado += e["quantidade"]
        esperado = _registro(
            e["caixa_cent"], e["posicao_cent"], acumulado, primeiro["caixa_cent"] - e["caixa_cent"], 1
        )
        linhas.append(
            f"theorem {nome} : loteInteiro plano inicial [{', '.join(lista)}] = some {esperado} := by decide"
        )
    exigir(lista, "Informe ao menos uma execução")
    return "\n".join(linhas) + "\n", nomes


def gerar(compromisso, *, versoes=None, valor_bruto_cent=None, eventos=None):
    """Devolve o arquivo fonte autocontido e os nomes a auditar."""
    exigir(versoes is not None or eventos is not None, "Escolha ao menos uma conferência")
    exigir(versoes is not None or valor_bruto_cent is None, "Valor bruto exige versões de PU")
    fonte = (
        MODELO.read_text(encoding="utf8")
        + "\nnamespace Mandato\nset_option maxRecDepth 4096\nset_option maxHeartbeats 4000000\n"
    )
    nomes = []
    if versoes is not None:
        parte, ids = _corte(compromisso, list(versoes), valor_bruto_cent)
        fonte += parte
        nomes += ids
    if eventos is not None:
        parte, ids = _trilha(compromisso, list(eventos))
        fonte += parte
        nomes += ids
    fonte += "".join(f"#print axioms {n}\n" for n in nomes) + "end Mandato\n"
    return fonte, nomes


def verificar(compromisso, **entradas):
    """Sem Lean a conferência fica pendente. Contratos inconsistentes levantam ValueError."""
    fonte, nomes = gerar(compromisso, **entradas)
    return _avaliar(fonte, nomes, compromisso=compromisso["id"])


def _avaliar(fonte, nomes, *, namespace="Mandato", teoremas=TEOREMAS, **origem):
    recibo = dict(fonte_sha256=sha(fonte.encode()), instancias=nomes, **origem)
    exe = shutil.which("lean")
    if not exe:
        return dict(**recibo, estado="NAO_EXECUTADO", detalhe="Lean ausente.")
    with TemporaryDirectory() as t:
        p = Path(t)
        (p / "lean-toolchain").write_text("leanprover/lean4:v4.19.0\n", encoding="ascii")
        with etapa("lean.instancia.versao"):
            versao = _run([exe, "--version"], p)
        if versao.returncode or "version 4.19.0," not in versao.stdout:
            return dict(**recibo, estado="NAO_EXECUTADO", detalhe="Lean 4.19.0 necessário.")
        r = modulos_lean.executar(_run, p, exe, versao.stdout, fonte, namespace)
    if r.returncode:
        return dict(**recibo, estado="FALHOU", detalhe=r.stdout[-1100:])
    dados = re.findall(
        "'" + re.escape(namespace) + r"\.([^']+)' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)", r.stdout
    )
    axiomas = {k: sorted(x.strip() for x in s.split(",") if x.strip()) for k, s in dados}
    exigir(len(dados) == len(axiomas) and set(axiomas) == teoremas | set(nomes), "Propriedades ausentes")
    exigir(
        all(set(xs) <= {"propext", "Quot.sound", "Classical.choice"} for xs in axiomas.values()),
        "Axioma inesperado",
    )
    return dict(**recibo, estado="PASSOU", axiomas=axiomas, lean=versao.stdout.strip())


def verificar_reservas(pedidos, resultado, *, nav_cent, caixa_cent, teto_pb, posicoes=None,
                        escopo="EMISSOR", tarifa_pb=0, sessao=None, corte_em=None, series=None):
    """Confronta cada prefixo da reserva simultânea contra Mandato.fila.

    Os grupos e a vigência do cadastro são validados pelo adaptador. Em Lean
    a mesma posição do vetor corresponde a todos os papéis do mesmo grupo.
    """
    from datetime import date

    pedidos, posicoes = list(pedidos), list(posicoes or [])
    exigir(escopo in ("EMISSOR", "INSTRUMENTO") and resultado["escopo"] == escopo, "Escopo da reserva")
    exigir(0 < teto_pb <= 10000 and 0 <= tarifa_pb <= 10000 and nav_cent > 0, "Limites da reserva")
    exigir(len(resultado["reservas"]) == len(pedidos) and 0 < len(pedidos) <= 32,
           "Conferência fechada para 1 a 32 pedidos por chamada")
    vistos = {}
    def grupo(x):
        nome, emissor = x["instrumento"], x.get("emissor")
        exigir(type(nome) is str and nome.strip(), "Instrumento inválido")
        exigir(vistos.setdefault(nome, emissor) == emissor, "Emissor divergente")
        if sessao or "de" in x or "ate" in x:
            exigir(sessao is not None and "de" in x, "Vigência do cadastro ausente")
            dia = date.fromisoformat(sessao)
            exigir(date.fromisoformat(x["de"]) <= dia and
                   (not x.get("ate") or dia <= date.fromisoformat(x["ate"])), "Cadastro fora da sessão")
        if escopo == "EMISSOR":
            exigir(type(emissor) is str and emissor.strip(), "Emissor ausente")
            return emissor
        return nome

    grupos = sorted({grupo(x) for x in pedidos + posicoes})
    valores = {k:0 for k in grupos}
    for x in posicoes:
        _nat(x["valor_cent"])
        valores[grupo(x)] += x["valor_cent"]

    def estado(cx, patrimonio, taxas):
        xs = ", ".join(_nat(valores[k]) for k in grupos)
        return f"⟨{_nat(cx)}, {_nat(patrimonio)}, [{xs}], {_nat(caixa_cent - cx)}, {_nat(taxas)}⟩"

    teto, tarifa = _nat(teto_pb), _nat(tarifa_pb)
    fonte = [MODELO.read_text(encoding="utf8"), "namespace Mandato",
             "set_option maxRecDepth 8192", "set_option maxHeartbeats 8000000",
             "def inicio : Carteira := " + estado(caixa_cent, nav_cent, 0),
             f"theorem inicial_valida : enquadrada {teto} inicio = true := by decide"]
    nomes = ["inicial_valida"]
    if series is not None or corte_em is not None:
        exigir(series is not None and len(series) == len(pedidos), "Séries de PU incompletas")
        corte = _nat(_instante(corte_em))
        for i, (pedido, xs) in enumerate(zip(pedidos, series, strict=True), 1):
            v = versao_no_corte(xs, corte_em)
            exigir(v["instrumento"] == pedido["instrumento"] and v["pu_cent"] == pedido["pu_cent"],
                   "Reserva sem vínculo com a versão do PU")
            entradas = ", ".join(_versao(x) for x in xs)
            nomes.append(f"corte_{i}")
            fonte.append(f"theorem corte_{i} : selecionar {corte} [{entradas}] = some {_versao(v)} := by decide")
    dados = []
    taxas = 0
    for i,(x,v) in enumerate(zip(pedidos, resultado["reservas"], strict=True),1):
        k = grupo(x)
        exigir(type(v["seq"]) is int and v["seq"] == i and x["instrumento"] == v["instrumento"]
               and v["emissor"] == x.get("emissor") and v["solicitada"] == x["q"],
               f"Sequência da reserva divergente em {i}")
        dados.append(_registro(grupos.index(k),x["pu_cent"],x.get("lote",100),x["q"],v["q"]))
        _nat(v["tarifa_cent"])
        taxas += v["tarifa_cent"]
        valores[k] += v["q"] * x["pu_cent"]
        esperado = estado(v["caixa_cent"],v["nav_cent"],taxas)
        nome = f"reserva_{i}"
        nomes.append(nome)
        fonte.append(f"theorem {nome} : fila {teto} {tarifa} inicio [{', '.join(dados)}] "
                     f"= some {esperado} := by decide")
    exigir(valores == resultado["exposicao_cent"] and v["nav_cent"] == resultado["nav_cent"]
           and v["caixa_cent"] == resultado["caixa_cent"], "Fechamento das reservas divergente")
    fonte.extend("#print axioms "+n for n in nomes)
    fonte.append("end Mandato")
    vinculo = sha([pedidos, resultado, nav_cent, caixa_cent, teto_pb, posicoes, escopo, tarifa_pb, sessao])
    return _avaliar("\n".join(fonte)+"\n", nomes, reservas_sha256=vinculo,
                    grupos=grupos, escopo=escopo, premissas=["vigência", "vínculo papel e emissor", "preços"])
