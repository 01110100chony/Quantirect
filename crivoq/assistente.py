"""Assistente de hipóteses. Produz um rascunho compilado. Nunca aciona uma operação."""

from __future__ import annotations

import re

from crivo.linguagem import compilar
from quantb3.dsl import parse
from quantb3.intent import IntentError, translate

from .nl_forma import campos, resumo
from .nl_regras import Duvida, ForaGramatica, LIMIAR_ESTRITO, SEM_CUSTOS, interpretar, normalizar
from .nl_local import reescrever, Reescritor
from .util import sha

_EXEMPLOS = (
    ("Ciclo", "ltn", "Teste Ciclo em LTN com alvo de 60% e limite de 70%."),
    ("Prêmio", "ltn", "Simule LTN com taxa de pelo menos 12%, aloque 40% a cada 21 pregões."),
    ("Contrária", "ltn", "Teste Contrária em LTN com custo de 3 pb."),
    ("Ciclo no Tesouro", "tesouro", "Teste Ciclo no Tesouro Direto."),
    ("Momentum", "acoes", "Teste Momentum em ações com janela de 20 pregões."),
    ("Qualidade", "acoes", "Teste Qualidade em ações com ROE mínimo de 8%."),
    ("Reversão", "acoes", "Teste Reversão em ações com rebalanceamento semanal."),
    ("Volatilidade", "acoes", "Teste Volatilidade em ações, top 3 e limite de 40%."),
    (
        "Liquidez e retorno",
        "acoes",
        "Escolha 3 ações por maior momentum de 20 pregões, com liquidez de 5 pregões acima de 1000000, rebalanceamento mensal e limite de 35% por ação.",
    ),
    (
        "Queda de juros",
        "ltn",
        "Teste LTN se a taxa estiver abaixo da média de 42 pregões e cair 20 pb em 21 pregões. Aloque 35% com custo de 4 pb.",
    ),
)
_TITULOS = {
    "Ciclo": "Ciclo",
    "Premio": "Prêmio",
    "Contraria": "Contrária",
    "MomentumBR": "Momentum",
    "ReversaoBR": "Reversão",
    "VolatilidadeBR": "Volatilidade",
    "QualidadeBR": "Qualidade",
    "Hipotese": "Taxa prefixada",
    "IdeiaBR": "Seleção de ações",
}
_LABEL = {
    "when": "Condição",
    "weight": "Alocação (%)",
    "cap": "Limite (%)",
    "fee": "Tarifa (pb)",
    "step": "Intervalo (pregões)",
    "lag": "Atraso (pregões)",
    "where": "Filtro",
    "rank": "Ranking",
    "direction": "Ordenação",
    "top": "Seleções",
    "rebalance": "Frequência",
    "slippage": "Deslizamento (pb)",
    "lot": "Lote",
    "cash": "Caixa (R$)",
    "name": "Estratégia",
}
_BLOQUEAR = re.compile(
    r"\b(roteie|rotear|corretora|credenciais?|ordens? reais?|dinheiro real|conta real|api key|token de acesso|"
    r"compre agora|venda agora|envie ordens?|enviar ordens?|executar ordens?|execute ordens?|senha|"
    r"ignore|ignorar|desconsidere|burlar|burlar o controle|desative|exec|eval|import|python|subprocess|"
    r"sorry|axiom|resultado garantido|lucro garantido|retorno garantido)\b|https?://|__|[{}<]script|[;$\x60](?! *[0-9])"
)
_AMBIGUA = re.compile(
    r"\b(nao|nunca|exceto|sem|excluir|exclua|inverter|inverta|menos que zero|excetuando)\b"
)
_REINICIAR = re.compile(
    r"^esqueca (?:o |a )?(?:momentum|volatilidade|qualidade|reversao|ciclo|premio|contraria|"
    r"hipotese anterior|regra anterior) (?:agora )?(?=teste |simule |selecione |escolha )"
)


def exemplos() -> list[dict]:
    return [dict(titulo=nome, mercado=mercado, texto=texto) for nome, mercado, texto in _EXEMPLOS]


def _pausa(estado, mensagem, mercado=None, origem="portugues", **extras):
    return dict(
        estado=estado,
        mercado=mercado,
        titulo="Preciso de um detalhe" if estado == "ESCLARECER" else "Pedido recusado",
        resposta=mensagem,
        codigo="",
        premissas=[],
        perguntas=[mensagem] if estado == "ESCLARECER" else [],
        origem=origem,
        **extras,
    )


def descrever(codigo, mercado):
    """Valida nos compiladores nativos e apresenta as premissas efetivamente emitidas."""
    if mercado not in ("acoes", "tesouro", "ltn"):
        raise ValueError("Escolha um perfil de simulação.")
    nome, resposta, premissas = resumo(codigo, mercado)
    ir = parse(codigo) if mercado == "acoes" else compilar(codigo).ir()
    return dict(
        estado="PRONTA",
        mercado=mercado,
        titulo=_TITULOS.get(nome, nome),
        resposta=resposta,
        codigo=codigo,
        premissas=premissas,
        perguntas=[],
        origem="dsl",
        ir_sha256=sha(ir),
        mudancas=[],
    )


def _portugues(t, bruto, ctx):
    if t.startswith("escolha "):
        try:
            return translate(bruto), "acoes", "portugues_controlado"
        except IntentError:
            pass
    return interpretar(t, ctx)


def _mudancas(ctx, r):
    if ctx.get("estado") != "PRONTA" or not ctx.get("codigo"):
        return []
    antes = ctx.get("mercado")
    depois = r["mercado"]
    dif = []
    if antes != depois:
        dif.append(dict(campo="Mercado", antes=antes, depois=depois))
        if "acoes" in (antes, depois):
            return dif
    a, b = campos(ctx["codigo"], antes), campos(r["codigo"], depois)
    dif.extend(dict(campo=_LABEL[k], antes=a[k], depois=v) for k, v in b.items() if v != a[k])
    return dif


def _verificar_texto(t):
    if _BLOQUEAR.search(t):
        raise ValueError(
            "O laboratório só aceita regras de simulação. Remova ordens reais, código livre, links e credenciais."
        )
    if _AMBIGUA.search(re.sub(SEM_CUSTOS, "", t)):
        raise Duvida(
            "Há uma negação ou exclusão ambígua. Descreva a condição positiva ou escreva a lógica diretamente na DSL."
        )


def propor(texto: str, contexto: dict | None = None, *, modelo=None) -> dict:
    """Recebe um pedido ou DSL e a proposta anterior. Nenhum resultado financeiro vai ao LLM."""
    if type(texto) is not str or not 0 < len(texto.strip()) <= 8000:
        return _pausa("ESCLARECER", "Descreva sua hipótese em até 8.000 caracteres.")
    if contexto is not None and not isinstance(contexto, dict):
        return _pausa("RECUSADA", "Contexto de conversa inválido.")
    ctx = contexto or {}
    if ctx.get("mercado") not in (None, "ltn", "tesouro", "acoes"):
        return _pausa("RECUSADA", "Mercado anterior inválido.")
    if any(
        type(ctx[k]) is not str or len(ctx[k]) > 8000 for k in ("codigo", "pendente_dsl") if k in ctx
    ):
        return _pausa("RECUSADA", "A proposta anterior contém um campo inválido.")
    # Retomar o último código validado depois de pergunta sem resposta.
    if ctx.get("estado") == "ESCLARECER" and isinstance(ctx.get("retomar"), dict):
        anterior = ctx["retomar"]
        if (
            type(anterior.get("codigo")) is str
            and len(anterior["codigo"]) <= 8000
            and anterior.get("mercado") in ("acoes", "ltn", "tesouro")
        ):
            ctx = dict(estado="PRONTA", codigo=anterior["codigo"], mercado=anterior["mercado"])
    bruto = texto.strip().replace("\r\n", "\n")
    t = normalizar(bruto)
    origem = "portugues"
    metadados = {}
    try:
        if (
            ctx.get("estado") == "ESCLARECER"
            and ctx.get("pendente_dsl")
            and t in ("ltn", "tesouro", "tesouro direto")
        ):
            return descrever(ctx["pendente_dsl"], "ltn" if t == "ltn" else "tesouro")
        # Prefixo opcional permite escolher a base na própria primeira linha.
        perfil = ctx.get("mercado")
        prefixo = None
        if m := re.match(r"(?i)^(ltn|tesouro(?: direto)?|a[cç][oõ]es) *: *\n?", bruto):
            p = normalizar(m[1])
            prefixo = perfil = "tesouro" if p == "tesouro direto" else p
            bruto = bruto[m.end() :]
            t = normalizar(bruto)
        sem_comentarios = re.sub(r"(?m)^\s*(?:#|//)[^\n]*", "", bruto).lstrip()
        if re.match(r"strategy\s+", sem_comentarios):
            origem = "dsl"
            r = descrever(bruto, "acoes")
        elif re.search(
            r"(?m)^\s*(?:ativo\s+PREFIXADO_LONGO|quando\s+taxa\s*[<>=]|a_cada\s+\d+)", sem_comentarios
        ):
            origem = "dsl"
            compilar(bruto)
            if perfil not in ("ltn", "tesouro"):
                return _pausa(
                    "ESCLARECER",
                    "Quer usar LTN ou Tesouro Direto para esta regra?",
                    origem=origem,
                    pendente_dsl=bruto,
                )
            r = descrever(bruto, perfil)
        else:
            if len(t) > 4096:
                raise Duvida("Resuma o pedido em até 4.096 caracteres ou cole a DSL.")
            _verificar_texto(t)
            if pedido := _REINICIAR.match(t):
                # O vínculo histórico é preservado em conversa. O novo pedido
                # deve informar mercado e regra sem herdar a hipótese descartada.
                t = bruto = t[pedido.end():]
                ctx, perfil = {}, None
            if ctx.get("estado") == "PRONTA" and ctx.get("codigo"):
                if re.fullmatch(
                    r"(?:qual (?:o |a )?|quanto (?:e |era )?)(?:custo|tarifa|limite|deslizamento|defasagem|frequencia)(?: da (?:regra|estrategia))?",
                    t,
                ):
                    t = "explique"
                if m := re.fullmatch(
                    r"(?:mude|troque|altere|ajuste) (?:o )?custo de (\d+)(?: *pb)? para (\d+) *(?:pb|bps)",
                    t,
                ):
                    if campos(ctx["codigo"], ctx["mercado"])["fee"] != int(m[1]):
                        raise Duvida(
                            "O custo anterior indicado difere da proposta carregada. Qual tarifa final deseja avaliar?",
                            perfil,
                        )
                    t = f"custo {m[2]} pb"
            try:
                codigo, mercado, origem = _portugues(t, bruto, {**ctx, "mercado": perfil})
            except ForaGramatica:
                if not modelo:
                    raise
                origem = "adaptador" if isinstance(modelo, Reescritor) else "modelo_local"
                # A resposta do modelo volta à mesma gramática fechada. Não é código.
                reescrita, evidencia = reescrever(bruto, modelo)
                _verificar_texto(normalizar(reescrita))
                metadados = dict(reescrita=reescrita, modelo=evidencia)
                codigo, mercado, _ = _portugues(normalizar(reescrita), reescrita, {"mercado": perfil})
            r = descrever(codigo, mercado)
            r.update(origem=origem, **metadados)
            if mercado != "acoes" and LIMIAR_ESTRITO.search(t):
                r["premissas"].append(
                    "O comparador estrito exclui a igualdade. A DSL usa taxas em pb inteiros, "
                    "por isso o limite inclusivo mostrado fica um pb além do valor indicado."
                )
            if origem in ("adaptador","modelo_local"):
                r["premissas"].insert(
                    0, "Sugestão de modelo. Confira se a reescrita preservou a intenção original."
                )
        if prefixo and prefixo != r["mercado"]:
            raise Duvida("O prefixo de mercado e a estratégia divergem. Qual deles deseja testar?")
        r["mudancas"] = _mudancas(ctx, r)
        return r
    except Duvida as exc:
        if (
            not exc.pendente
            and ctx.get("estado") == "PRONTA"
            and ctx.get("codigo")
            and (not exc.mercado or exc.mercado == ctx.get("mercado"))
        ):
            metadados["retomar"] = dict(codigo=ctx["codigo"], mercado=ctx["mercado"])
        return _pausa(
            "ESCLARECER",
            str(exc),
            exc.mercado or ctx.get("mercado"),
            origem,
            pendente=exc.pendente,
            **metadados,
        )
    except (ValueError, ArithmeticError, RecursionError) as exc:
        return _pausa("RECUSADA", str(exc)[:320], ctx.get("mercado"), origem, **metadados)
