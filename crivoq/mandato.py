"""Contratos de simulação. Compromissos só existem com evidência do corte.

Os negócios de uma reconstituição histórica continuam identificados como tais.
Este módulo não tem conexão com sistemas de execução.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timezone


def exigir(condicao, motivo):
    if not condicao:
        raise ValueError(motivo)


def _nat(n, campo, minimo=0, maximo=None):
    exigir(
        type(n) is int and n >= minimo and (maximo is None or n <= maximo),
        f"{campo} fora da faixa ou sem escala inteira",
    )
    return n


def _tempo(texto):
    exigir(
        isinstance(texto, str)
        and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)", texto),
        "Instante exige fuso explícito e no máximo seis casas decimais",
    )
    return datetime.fromisoformat(texto).astimezone(timezone.utc)


def _hash(obj):
    b = json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf8")
    return hashlib.sha256(b).hexdigest()


def identificar(obj):
    """Produz ID de conteúdo. Não autentica a autoria do registro."""
    dados = {k: v for k, v in obj.items() if k != "id"}
    return {**dados, "id": _hash(dados)}


def versao_no_corte(registros, corte):
    """Último PU de uma mesma observação, com o carimbo de publicação inclusivo."""
    limite = _tempo(corte)
    aptos = []
    for r in registros:
        t = _tempo(r["conhecido_em"])
        if t > limite:
            continue
        exigir(_tempo(r["observado_em"]) <= t, "PU ainda não observado")
        _nat(r["pu_cent"], "PU", 1)
        _nat(r["versao"], "Versão", 1)
        exigir(r.get("metrica") == "PU" and r.get("instrumento"), "Identifique o PU e o instrumento")
        aptos.append((t, r["versao"], r))
    exigir(aptos, "Nenhum PU disponível no corte")
    exigir(
        len({(r["instrumento"], _tempo(r["observado_em"])) for _, _, r in aptos}) == 1,
        "Mistura de observações ou instrumentos",
    )
    anteriores = set()
    ultima = 0
    for _, v, r in sorted(aptos, key=lambda i: i[:2]):
        exigir(v > ultima, "Versão ambígua ou regressiva")
        exigir(ultima or v == 1, "Retificação órfã")
        if "id" in r:
            exigir(r["id"] == identificar(r)["id"], "Identidade do PU alterada")
        if r.get("retifica") is not None:
            exigir(r["retifica"] in anteriores, "Retificação órfã")
        anteriores.add(identificar(r)["id"])
        ultima = v
        escolhida = r
    return dict(escolhida)


def quantidade_por_valor(orcamento_cent, pu_cent, *, unidade_q=100, lote=1):
    """Compra bruta sem taxas. O orçamento inclui custos na validação dos negócios."""
    _nat(orcamento_cent, "Orçamento")
    _nat(pu_cent, "PU", 1)
    _nat(lote, "Lote", 1)
    exigir(_nat(unidade_q, "Escala") in (1, 100), "Escala de quantidade desconhecida")
    return orcamento_cent * unidade_q // (pu_cent * lote) * lote


def _revisar_compromisso(c):
    exigir(
        c["id"] == identificar(c)["id"] and c.get("envio_ordens") is False,
        "Compromisso alterado ou operacional",
    )
    exigir(
        c["contrato"] in {"compromisso/0.1", "compromisso/0.3"},
        "Versão de compromisso desconhecida",
    )
    if c["contrato"] == "compromisso/0.3":
        campos = (
            "tipo",
            "unidade_q",
            "lote",
            "teto_pb",
            "escopo",
            "tratamento",
            "q",
            "orcamento_cent",
            "peso_pb",
        )
        exigir(c["mandato_sha256"] == _hash({k: c[k] for k in campos}), "Mandato alterado")
    exigir(c["lado"] == "COMPRA", "A trilha de compromisso deste módulo aceita compras")
    exigir(
        all(isinstance(c.get(k), str) and c[k].strip() for k in ("instrumento", "emissor")),
        "Instrumento ou emissor ausente",
    )
    exigir(
        all(
            isinstance(c.get(k), str) and re.fullmatch("[0-9a-f]{64}", c[k])
            for k in ("dados_disponiveis_sha256", "mandato_sha256", "estudo")
        ),
        "Falta uma identidade de origem ou estudo",
    )
    exigir(_nat(c["unidade_q"], "Escala") in (1, 100), "Escala desconhecida")
    _nat(c["teto_pb"], "Teto", 1, 10000)
    _nat(c["lote"], "Lote", 1)
    tipos = {"QUANTIDADE": "q", "ORCAMENTO": "orcamento_cent", "PESO": "peso_pb"}
    exigir(
        c["tipo"] in tipos and [k for k in tipos.values() if c[k] is not None] == [tipos[c["tipo"]]],
        "Instrução ambígua",
    )
    _nat(c[tipos[c["tipo"]]], "Valor do compromisso", 1)
    exigir(c["escopo"] in ("INSTRUMENTO", "EMISSOR"), "Escopo de concentração desconhecido")
    exigir(
        c["tratamento"] in {"BLOQUEAR", "REGISTRAR", "REDUZIR_ANTES_DO_ENVIO"},
        "Política desconhecida",
    )
    if c["tipo"] == "QUANTIDADE":
        exigir(c["q"] % c["lote"] == 0, "Quantidade fora do lote")
        exigir(c["tratamento"] != "REDUZIR_ANTES_DO_ENVIO", "Quantidade irrevogável")
    if c["tipo"] == "PESO":
        exigir(c["peso_pb"] <= c["teto_pb"], "Peso acima do teto")
    tempos = [_tempo(c[k]) for k in ("observado_em", "conhecido_em", "corte_em", "comprometido_em")]
    exigir(tempos == sorted(tempos), "Informação futura ou compromisso anterior ao corte")


def comprometer(
    versoes,
    *,
    corte_em,
    comprometido_em,
    emissor,
    q=None,
    orcamento_cent=None,
    peso_pb=None,
    lote=1,
    unidade_q=100,
    teto_pb=10000,
    escopo="INSTRUMENTO",
    tratamento="REGISTRAR",
    estudo=None,
):
    """Congela uma intenção simulada de compra. O preço de referência precisa ser observável."""
    atual = versao_no_corte(versoes, corte_em)
    campos = {"q": q, "orcamento_cent": orcamento_cent, "peso_pb": peso_pb}
    tipos = [
        tipo for tipo, v in zip(("QUANTIDADE", "ORCAMENTO", "PESO"), campos.values()) if v is not None
    ]
    exigir(len(tipos) == 1, "Defina somente quantidade, orçamento ou peso")
    mandato = {
        "tipo": tipos[0],
        "unidade_q": unidade_q,
        "lote": lote,
        "teto_pb": teto_pb,
        "escopo": escopo,
        "tratamento": tratamento,
        **campos,
    }
    contrato = identificar(
        {
            "contrato": "compromisso/0.3",
            "estudo": estudo or _hash({"corte": corte_em, "mandato": mandato}),
            "lado": "COMPRA",
            "instrumento": atual["instrumento"],
            "emissor": emissor,
            "observado_em": atual["observado_em"],
            "conhecido_em": atual["conhecido_em"],
            "corte_em": corte_em,
            "comprometido_em": comprometido_em,
            "envio_ordens": False,
            "dados_disponiveis_sha256": _hash([atual]),
            "mandato_sha256": _hash(mandato),
            **mandato,
        }
    )
    _revisar_compromisso(contrato)
    return contrato


def verificar_disponibilidade(compromisso, versoes):
    """Confronta o compromisso com todas as versões conhecidas no corte."""
    _revisar_compromisso(compromisso)
    selecionada = versao_no_corte(versoes, compromisso["corte_em"])
    exigir(
        all(compromisso[k] == selecionada[k] for k in ("instrumento", "observado_em", "conhecido_em"))
        and compromisso["dados_disponiveis_sha256"] == _hash([selecionada]),
        "Preço ou versão divergente no corte",
    )
    return selecionada


def conferir_trilha(eventos, compromissos):
    """Compras de um único papel, sem proventos, em moeda inteira mínima.

    Compatível com o recorte de abertura do contrato 0.1. Os eventos devem ser
    completos e conter saldos após cada etapa. O peso usa o NAV da primeira
    tentativa e vira orçamento cumulativo. Retificações preservam o registro
    original e não alteram saldos.
    """
    exigir(bool(eventos and compromissos), "Trilha vazia")
    mapa = {}
    for c in compromissos:
        _revisar_compromisso(c)
        exigir(c["id"] not in mapa, "Compromisso duplicado")
        mapa[c["id"]] = c
    exigir(
        len({(c["estudo"], c["instrumento"], c["emissor"], c["unidade_q"]) for c in mapa.values()}) == 1,
        "A validação isolada exige um papel, emissor, escala e estudo",
    )
    indices, acumulado, alertas = {}, {}, []
    anterior = ant_chave = ultima_ocorrencia = None
    negocios_vistos = set()
    for e in eventos:
        t = e["tipo"]
        exigir(e.get("contrato") in {"evento/0.1", "evento/0.3"}, "Versão de evento desconhecida")
        exigir(
            e["id"] == identificar(e)["id"] and e["id"] not in indices,
            "Evento alterado ou repetido",
        )
        chave = (date.fromisoformat(e["sessao"]), _nat(e["seq"], "Sequência", 1))
        quando = _tempo(e["ocorrido_em"])
        exigir(quando <= _tempo(e["registrado_em"]), "Registro antes da ocorrência")
        exigir(
            datetime.fromisoformat(e["ocorrido_em"]).date() == chave[0],
            "Data incompatível com a sessão",
        )
        if anterior:
            exigir(
                chave > ant_chave and _tempo(anterior["registrado_em"]) <= _tempo(e["registrado_em"]),
                "Sequência ambígua ou retroativa",
            )
            if t != "RETIFICACAO":
                exigir(quando >= ultima_ocorrencia, "Ocorrência retroativa")
        cid = e["compromisso_id"]
        exigir(cid in mapa, "Compromisso inexistente")
        c = mapa[cid]
        exigir(
            c["contrato"].split("/")[-1] == e["contrato"].split("/")[-1],
            "Contrato e evento em versões diferentes",
        )
        exigir(
            all(c[k] == e[k] for k in ("estudo", "instrumento", "emissor", "unidade_q")),
            "Vínculo incompatível",
        )
        exigir(quando >= _tempo(c["comprometido_em"]), "Evento anterior ao compromisso")
        exigir((t == "RETIFICACAO") == bool(e.get("retifica")), "Retificação sem vínculo")
        for k in ("caixa_cent", "posicao_cent", "receber_cent", "nav_cent"):
            _nat(e[k], k)
        exigir(
            e["caixa_cent"] + e["posicao_cent"] + e["receber_cent"] == e["nav_cent"],
            "Patrimônio divergente",
        )
        if t != "NEGOCIO":
            exigir(
                all(e[k] is None for k in ("quantidade", "pu_cent", "tarifa_cent", "fluxo_cent")),
                "Fluxo fora do negócio",
            )
            if anterior:
                exigir(
                    all(e[k] == anterior[k] for k in ("caixa_cent", "posicao_cent", "receber_cent")),
                    "Saldo alterado sem negócio",
                )
        if t == "COMPROMISSO":
            exigir(
                cid not in acumulado and quando == _tempo(c["comprometido_em"]),
                "Compromisso duplicado ou fora do horário",
            )
            exigir(
                e["fonte_sha256"] == c["dados_disponiveis_sha256"],
                "Fonte do compromisso divergente",
            )
            acumulado[cid] = {
                "tentativa": None,
                "q": 0,
                "gasto_cent": 0,
                "limite_cent": c["orcamento_cent"],
            }
        else:
            exigir(cid in acumulado, "Compromisso anterior ausente")
            a = acumulado[cid]
            if t == "TENTATIVA":
                if c["tipo"] == "PESO" and a["limite_cent"] is None:
                    a["limite_cent"] = max(0, e["nav_cent"] * c["peso_pb"] // 10000 - e["posicao_cent"])
                a["tentativa"] = e["id"]
            elif t == "NEGOCIO":
                exigir(
                    a["tentativa"] and e.get("tentativa_id", a["tentativa"]) == a["tentativa"],
                    "Negócio sem tentativa correspondente",
                )
                if e["contrato"] == "evento/0.3":
                    negocio = e.get("negocio_id")
                    exigir(
                        isinstance(negocio, str) and negocio.strip() and negocio not in negocios_vistos,
                        "Negócio sem identificador ou duplicado",
                    )
                    exigir(
                        e.get("tentativa_id") == a["tentativa"],
                        "Negócio sem referência à tentativa",
                    )
                    negocios_vistos.add(negocio)
                q = _nat(e["quantidade"], "Quantidade", 1)
                exigir(q % c["lote"] == 0, "Lote inválido")
                pu = _nat(e["pu_cent"], "PU", 1)
                taxa = _nat(e["tarifa_cent"], "Tarifa")
                bruto = -(-q * pu // c["unidade_q"])
                _nat(-e["fluxo_cent"], "Desembolso", 1)
                exigir(e["fluxo_cent"] == -(bruto + taxa), "Fluxo do negócio divergente")
                exigir(
                    anterior["caixa_cent"] + e["fluxo_cent"] == e["caixa_cent"],
                    "Caixa após negócio",
                )
                exigir(
                    anterior["posicao_cent"] + bruto == e["posicao_cent"]
                    and e["receber_cent"] == anterior["receber_cent"],
                    "Posição após negócio",
                )
                a["q"] += q
                a["gasto_cent"] += bruto + taxa
                exigir(c["q"] is None or a["q"] <= c["q"], "Quantidade cumulativa acima da contratada")
                exigir(
                    a["limite_cent"] is None or a["gasto_cent"] <= a["limite_cent"],
                    "Orçamento cumulativo excedido",
                )
                if e["posicao_cent"] * 10000 > e["nav_cent"] * c["teto_pb"]:
                    alertas.append(
                        {
                            "evento": e["id"],
                            "sessao": e["sessao"],
                            "tratamento": c["tratamento"],
                            "motivo": "Exposição após o negócio superou o teto",
                        }
                    )
            elif t == "RETIFICACAO":
                exigir(
                    e["retifica"] in indices and indices[e["retifica"]]["compromisso_id"] == cid,
                    "Retificação órfã",
                )
            else:
                raise ValueError("Evento fora do perfil de compras")
        indices[e["id"]] = e
        ant_chave, anterior = chave, e
        if t != "RETIFICACAO":
            ultima_ocorrencia = quando
    exigir(set(mapa) == set(acumulado), "Compromisso omitido")
    return {
        "eventos": len(indices),
        "execucoes": acumulado,
        "alertas": alertas,
        "envio_ordens": False,
    }


def dimensionar_compras(
    pedidos,
    *,
    nav_cent,
    caixa_cent,
    teto_pb,
    posicoes=None,
    escopo="EMISSOR",
    tarifa_pb=0,
    sessao=None,
):
    """Reserva recursos para compras simultâneas antes do compromisso irrevogável.

    A ordem da lista define a prioridade. Recalcula todas as concentrações
    contra o NAV líquido de cada nova tarifa. Posições prévias são fornecidas
    como registros com instrumento, emissor e valor_cent. Sem cotação futura.
    """
    _nat(nav_cent, "Patrimônio", 1)
    _nat(caixa_cent, "Caixa", 0, nav_cent)
    _nat(teto_pb, "Teto", 1, 10000)
    _nat(tarifa_pb, "Tarifa", 0, 10000)
    exigir(escopo in ("EMISSOR", "INSTRUMENTO"), "Escopo desconhecido")
    dia = date.fromisoformat(sessao) if sessao is not None else None
    vistos, exposicao = {}, {}

    def grupo(x):
        ativo, emissor = x.get("instrumento"), x.get("emissor")
        exigir(
            isinstance(ativo, str)
            and ativo.strip()
            and (
                (emissor is None and escopo == "INSTRUMENTO")
                or (isinstance(emissor, str) and emissor.strip())
            ),
            "Instrumento ou emissor ausente",
        )
        exigir(vistos.setdefault(ativo, emissor) == emissor, "Emissor ambíguo para o papel")
        if dia or "de" in x or "ate" in x:
            exigir(
                dia is not None
                and "de" in x
                and date.fromisoformat(x["de"]) <= dia
                and (not x.get("ate") or dia <= date.fromisoformat(x["ate"])),
                "Emissor fora da vigência",
            )
        return emissor if escopo == "EMISSOR" else ativo

    for x in posicoes or ():
        chave = grupo(x)
        exposicao[chave] = exposicao.get(chave, 0) + _nat(x["valor_cent"], "Posição")
    exigir(sum(exposicao.values()) + caixa_cent <= nav_cent, "Caixa e posições excedem o patrimônio")
    exigir(
        max(exposicao.values(), default=0) * 10000 <= teto_pb * nav_cent,
        "Carteira já desenquadrada",
    )
    saida = []
    for i, x in enumerate(pedidos, 1):
        chave = grupo(x)
        pu, lote = _nat(x["pu_cent"], "PU", 1), _nat(x.get("lote", 100), "Lote", 1)
        desejada = _nat(x["q"], "Quantidade", 1)

        def simular(n):
            bruto = n * pu * lote
            taxa = (bruto * tarifa_pb + 5000) // 10000
            maior = max(max(exposicao.values(), default=0), exposicao.get(chave, 0) + bruto)
            cabe = bruto + taxa <= caixa_cent and maior * 10000 <= (nav_cent - taxa) * teto_pb
            return cabe, bruto, taxa

        baixo, alto = 0, desejada // lote
        while baixo < alto:
            meio = (baixo + alto + 1) // 2
            if simular(meio)[0]:
                baixo = meio
            else:
                alto = meio - 1
        _, bruto, taxa = simular(baixo)
        nav_cent -= taxa
        caixa_cent -= bruto + taxa
        exposicao[chave] = exposicao.get(chave, 0) + bruto
        saida.append(
            {
                "seq": i,
                "instrumento": x["instrumento"],
                "emissor": x.get("emissor"),
                "solicitada": desejada,
                "q": baixo * lote,
                "tarifa_cent": taxa,
                "caixa_cent": caixa_cent,
                "nav_cent": nav_cent,
            }
        )
    return {
        "reservas": saida,
        "escopo": escopo,
        "exposicao_cent": exposicao,
        "nav_cent": nav_cent,
        "caixa_cent": caixa_cent,
        "envio_ordens": False,
    }


def caixa_rotacao(ordens, caixa_inicial_cent):
    """Mede o primeiro déficit sem redimensionar as ordens da fonte."""
    saldos = [_nat(caixa_inicial_cent, "Caixa inicial")]
    for o in ordens:
        exigir(type(o["fluxo"]) is int, "Fluxo fora da escala")
        saldos.append(saldos[-1] + o["fluxo"])
    primeira = next((i for i, valor in enumerate(saldos) if valor < 0), None)
    return {
        "saldos_cent": saldos,
        "primeira_falha": primeira,
        "deficit_cent": max(0, -min(saldos)),
        "estado": "FALHOU" if primeira else "PASSOU",
    }
