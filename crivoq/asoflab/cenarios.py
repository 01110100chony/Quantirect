"""Cenários finitos sobre a base LTN integral. Os resultados são exploratórios."""
from collections import defaultdict
from dataclasses import replace
from itertools import chain, pairwise

from crivo.auditoria import avaliar_livro
from crivo.estatistica import resumo
from crivo.linguagem import compilar
from crivo.motor import executar as simular

from .. import CR, arquivo, contratos, fontes, memoria, recontagem
from ..aplicacao import _anteriores, _exposicao
from ..perfil import medir
from ..util import abrir, exigir, sha
from .identidade import identidade

_PLANO = "crivo.asof.plano/1"
_RELATORIO = "crivo.asof/1"


def _estudo(entrada):
    return arquivo.checar(entrada) if isinstance(entrada, dict) else arquivo.reabrir(entrada)


def _mascaras(n):
    cheio = (1 << n) - 1
    return sorted({((1 << i) - 1) ^ lado for i in range(n + 1) for lado in (0, cheio)},
                  key=lambda m: (m.bit_count(), m))


def _regra(pai):
    p = pai["plano"]
    exigir(p["mercado"] == "ltn" and pai["origem"]["perfil"] == "ltn"
           and pai["origem"]["classe"] == "HISTORICO_DOCUMENTADO"
           and p["mandato"] == {"tipo": "DSL"} and pai["conclusao"] != "DIVERGENTE",
           "Cenários exigem um estudo LTN integral documentado, com DSL e livro íntegro.")
    for nome in recontagem.REGRAS:
        codigo = (CR / "examples" / (nome + ".crivo")).read_text(encoding="utf8")
        if sha(p["ir"]) == sha(compilar(codigo).ir()):
            return nome
    raise ValueError("A conferência independente cobre somente Ciclo, Prêmio e Contrária com seus custos originais.")


def _proposta(pai):
    p = pai["plano"]
    datas = abrir(fontes.fixo("CrivoLab/calendarios.json"))["removidas"]
    exigir(len(datas) == 14 and datas == sorted(set(datas)), "Domínio de datas incompatível.")
    return contratos.selar(dict(
        formato=_PLANO, estudo=pai["id"], plano_pai=p["id"], economia=pai["economia"],
        recibo=arquivo.recibo(pai)["id"], origem=p["dados"]["id"],
        regra=_regra(pai), dominio="uma_troca", modo="ambos",
        datas=datas, mascaras=_mascaras(len(datas)), criterio="excesso_cent > 0",
        custo_unidade="datas_omitidas", politicas=p["politicas"],
        hipotese="Omitir prefixos ou sufixos da agenda e dos sinais. Manter CDI diário e liquidação.",
        analisador=identidade(),
    ))


def planejar(app, estudo):
    """Registra a hipótese, sem ler o livro de preços ou simular cenários."""
    p = _proposta(_estudo(estudo))
    app.diario.registrar("PLANO", p["id"], p, modulo="ASOF", estudo=p["estudo"], dados_id=p["origem"])
    return p


def _registrar_acesso(app, p, pai):
    escopo = _exposicao(pai["plano"])

    def controlar(eventos):
        abertas = {x["ref"] for x in eventos if x["tipo"] == "RESERVA_ABERTA"}
        for ev in eventos:
            if ev["tipo"] != "RESERVA" or ev["ref"] in abertas:
                continue
            reserva = app.diario.obter(ev["ref"], "RESERVA")
            contratos.validar(reserva, "crivo.reserva/2")
            exige = _anteriores([dict(tipo="ACESSO", escopo=reserva["escopo"], seq=ev["seq"])], escopo)
            exigir(not exige, "Há reserva ainda fechada em dados sobrepostos. Use o fluxo de abertura da reserva.")

    app.diario.registrar("ACESSO", p["id"], condicao=controlar, escopo=escopo,
                         modo="ASOF_RETROSPECTIVO", estudo=pai["id"])


def _recortar(base, omitir):
    if not omitir:
        return base
    remover = set(omitir)
    indices = [i for i, dia in enumerate(base.dias) if dia not in remover]
    exigir(len(base.dias) - len(indices) == len(remover)
           and indices[0] == 0 and indices[-1] == len(base.dias) - 1, "Omissão fora do intervalo admissível.")

    def sub(seq):
        return [seq[i] for i in indices]

    return replace(
        base, dias=sub(base.dias), longos=sub(base.longos), taxas=sub(base.taxas), livros=sub(base.livros),
        divulgado=[base.conhecido(i) for i in indices],
        juros=[base.juros[0]] + [list(chain.from_iterable(base.juros[a + 1:b + 1])) for a, b in pairwise(indices)],
        raiz=sha([base.raiz, omitir]),
    )


def _por_dia(linhas):
    grupos = defaultdict(list)
    for row in linhas:
        grupos[row["dia"]].append({k: v for k, v in row.items() if k != "i"})
    return grupos


def _primeira(a, b, *, comparavel=False):
    antes, depois = _por_dia(a), _por_dia(b)
    chaves = antes.keys() & depois.keys() if comparavel else antes.keys() | depois.keys()
    dia = next((d for d in sorted(chaves) if antes.get(d) != depois.get(d)), None)
    return dict(dia=dia, base=antes.get(dia), variante=depois.get(dia)) if dia else None


@medir("asof.simular_cenario")
def _simular(programa, base, fonte, regra, omitir):
    m = _recortar(base, omitir)
    r = simular(programa, m)
    verificar = avaliar_livro(programa, m, r)
    exigir(verificar["divergencias"] == 0, "Divergência contábil no cenário.")
    independente = recontagem.simular(fonte, regra, omitir, omitir)
    recontagem.confrontar(independente, r)
    return m, r


def _linha(p, mascara, omitir, m, r, referencia):
    saldo = r["dias"][-1]
    primeira = next(iter(r["ordens"]), None)
    base_primeira = next(iter(referencia["ordens"]), None)
    if omitir:
        mudanca_entrada = dict(dia=omitir[0], agenda="OMITIDA", sinal="OMITIDO", cdi="PRESERVADO")
    else:
        mudanca_entrada = None
    return dict(
        regra=p["regra"], mascara=mascara, custo=len(omitir), omitidas=omitir, estado="CONFERIDO",
        origem_cenario=m.raiz, trilha_sha256=sha(r), final_cent=saldo["nav"], cdi_cent=saldo["selic"],
        excesso_cent=saldo["nav"] - saldo["selic"], negocios=len(r["ordens"]),
        primeiro_negocio=primeira["dia"] if primeira else None,
        primeira_compra=next((o["dia"] for o in r["ordens"] if o["q"] > 0), None),
        primeiro_negocio_base=base_primeira["dia"] if base_primeira else None,
        primeira_entrada=mudanca_entrada,
        primeira_decisao=_primeira(referencia["decisoes"], r["decisoes"]),
        primeira_ordem=_primeira(referencia["ordens"], r["ordens"]),
        primeiro_saldo_comparavel=_primeira(referencia["dias"], r["dias"], comparavel=True),
    )


@medir("asof.executar")
def executar(app, estudo, plano, *, confirmado, limite=None, cancelar=None):
    """Confronta nativo e recontagem, com limite de cenários e cancelamento entre casos."""
    pai = _estudo(estudo)
    exigir(type(confirmado) is str and type(plano) is str and plano == confirmado,
           "Confirme o ID completo do plano AsOf antes de simular.")
    p = contratos.validar(app.diario.obter(plano, "PLANO"), _PLANO)
    exigir(p == _proposta(pai), "Estudo pai, plano ou identidade do analisador divergente.")
    exigir(limite is None or (type(limite) is int and 1 <= limite <= len(p["mascaras"])),
           "O limite deve estar entre 1 e o tamanho da grade.")
    exigir(cancelar is None or callable(cancelar), "Cancelamento exige uma função de consulta.")
    _registrar_acesso(app, p, pai)
    with app._tentar("ASOF_EXECUTAR", confirmado):
        base = fontes.padrao("ltn")
        contratos.checar_plano(pai["plano"], base, pai["plano"]["id"])
        fontes.fixo("Crivo/br-2025/prefixados.csv")
        fonte = recontagem.carregar(CR)
        exigir(fonte[-1] == p["datas"], "Datas do recorte divergem da recontagem.")
        programa = compilar(pai["codigo"])

        _, referencia = _simular(programa, base.dados, fonte, p["regra"], [])
        mem = memoria.construir(base, dict(**referencia, programa=programa, resumo=resumo(referencia)),
                                pai["codigo"], programa.ir())
        exigir(sha(mem) == pai["economia"], "A memória nativa do cenário base diverge do estudo pai.")
        resultados = []
        divergencias = []
        for mascara in p["mascaras"][:limite]:
            try:
                if cancelar is not None and cancelar():
                    break
                omitir = [d for i, d in enumerate(p["datas"]) if mascara >> i & 1]
                m, r = _simular(programa, base.dados, fonte, p["regra"], omitir) if mascara else (base.dados, referencia)
                resultados.append(_linha(p, mascara, omitir, m, r, referencia))
            except KeyboardInterrupt:
                break
            except ValueError as exc:
                divergencias.append(dict(mascara=mascara, motivo=str(exc)))
                break
        base_positiva = referencia["dias"][-1]["nav"] > referencia["dias"][-1]["selic"]
        inversoes = [r for r in resultados if (r["excesso_cent"] > 0) != base_positiva]
        testemunha = inversoes[0] if inversoes else None
        restantes = p["mascaras"][len(resultados):]
        minimo = testemunha["custo"] if testemunha and all(
            m.bit_count() >= testemunha["custo"] for m in restantes) else None
        base.conferir()
        exigir(identidade() == p["analisador"], "Código mudou durante a análise.")
        rel = contratos.selar(dict(
            formato=_RELATORIO, plano=p, estudo=pai["id"], economia=pai["economia"],
            estado="PARCIAL" if restantes else "CONFERIDO", cenarios=resultados, divergencias=divergencias,
            cobertura=dict(avaliados=len(resultados), total=len(p["mascaras"]), pendentes=restantes),
            inversoes=len(inversoes), testemunha=testemunha["mascara"] if testemunha else None,
            custo_minimo=minimo, base_positiva=base_positiva,
            verificacao=dict(livro="PYTHON", recontagem="INDEPENDENTE", lean="NAO_EXECUTADO",
                             uso="RETROSPECTIVO", aceite=None),
        ))
        app.diario.registrar("ASOF_RELATORIO", rel["id"], plano=p["id"], estudo=pai["id"],
                             cobertura=rel["cobertura"])
        return rel


def conferir(app, estudo, relatorio, *, confirmado):
    """Confere conteúdo, proveniência e cálculo novamente no mesmo escopo do relatório."""
    r = contratos.validar(relatorio, _RELATORIO)
    p = contratos.validar(r["plano"], _PLANO)
    linhas = r["cenarios"]
    n = len(linhas)
    exigir([x["mascara"] for x in linhas] == p["mascaras"][:n], "Cobertura ou máscara divergente.")
    tentados = n + bool(r["divergencias"])
    novo = executar(app, estudo, p["id"], confirmado=confirmado,
                    limite=tentados or None, cancelar=(lambda: True) if not tentados else None)
    exigir(novo == r, "O recálculo diverge do relatório.")
    return novo


def projetar(relatorios):
    """Campos econômicos do ensaio de regressão, independentes de IDs históricos."""
    relatorios = list(relatorios)
    exigir(bool(relatorios), "Informe ao menos um relatório.")
    planos = [contratos.validar(r, _RELATORIO)["plano"] for r in relatorios]
    chaves = ("dominio", "modo", "datas")
    cabecalho = {k: planos[0][k] for k in chaves}
    exigir(all({k: p[k] for k in chaves} == cabecalho for p in planos), "Os domínios divergem.")
    regras = [p["regra"] for p in planos]
    exigir(len(set(regras)) == len(regras), "Regra repetida na projeção.")
    campos = ("regra", "mascara", "excesso_cent", "negocios", "primeiro_negocio")
    return dict(cabecalho, cenarios=[{k: linha[k] for k in campos} for r in relatorios for linha in r["cenarios"]])
