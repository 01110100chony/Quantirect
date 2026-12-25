"""Compras hipotéticas. Só os preços de referência e marca podem vir do piloto."""
import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path

import crivoq as c
from crivoq import ciclo_ordens as co


def exemplo(pasta=None):
    ativos = [("ALFA3", "A"), ("BETA3", "B")]
    inicial, final = [1000, 1000], [1100, 700]
    primeiro, ultimo = "2025-08-05", "2025-08-06"
    origem = {"classe": "SINTETICA"}
    if pasta is not None:
        base = c.fontes.piloto(pasta / "COTAHIST_M052024.ZIP", pasta)
        ativos = [("ABEV3", "023264"), ("PETR4", "009512")]
        precos = {(b["date"], b["symbol"]): b["close_cents"] for b in base.dados.bars}
        dias = sorted({data for data, _ in precos if all((data, nome) in precos for nome, _ in ativos)})
        primeiro, ultimo = dias[0], dias[-1]
        inicial, final = ([precos[d, nome] for nome, _ in ativos] for d in (primeiro, ultimo))
        origem = dict(classe="MARCAS_DO_PILOTO", base=base.identidade)
    t = datetime.fromisoformat(f"{primeiro}T18:00:00-03:00")
    def hora(minutos):
        return (t + timedelta(minutes=minutos)).isoformat()
    pedidos = []
    for (nome, emissor), pu, q in zip(ativos, inicial, (400, 800), strict=True):
        v = dict(instrumento=nome, metrica="PU", observado_em=hora(-2),
                 conhecido_em=hora(-1), versao=1, pu_cent=pu)
        revisao = dict(v, conhecido_em=hora(1), versao=2, pu_cent=pu + 101)
        pedidos.append(dict(instrumento=nome, emissor=emissor, q=q, lote=100, versoes=[v, revisao]))
    caixa = max(400 * inicial[0], 500 * inicial[1]) * 2
    plano = dict(corte_em=hora(0), caixa_cent=caixa, teto_pb=6000, tarifa_pb=10, pedidos=pedidos)
    a, b = (n for n, _ in ativos)
    eventos = [
        dict(tipo="NEGOCIO", instrumento=a, tentativa=1, negocio=101, q=100, pu_cent=inicial[0]-10),
        dict(tipo="CANCELAR", instrumento=a, tentativa=1),
        dict(tipo="NEGOCIO", instrumento=b, tentativa=1, negocio=102, q=200, pu_cent=inicial[1]),
        dict(tipo="REENVIAR", instrumento=a, tentativa=2),
        dict(tipo="NEGOCIO", instrumento=a, tentativa=2, negocio=103, q=300, pu_cent=inicial[0]),
        dict(tipo="MARCA", instrumento=a, pu_cent=final[0]),
        dict(tipo="MARCA", instrumento=b, pu_cent=final[1]),
    ]
    for i, e in enumerate(eventos, 1):
        instante = hora(i+1) if i < 6 else f"{ultimo}T18:0{i-6}:00-03:00"
        e.update(seq=i, ocorrido_em=instante)
    return plano, eventos, origem


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lean", action="store_true")
    p.add_argument("--piloto", type=Path)
    p.add_argument("--saida", type=Path)
    args = p.parse_args()
    plano, eventos, origem = exemplo(args.piloto)
    with c.perfilar() as perfil:
        r = co.simular(plano, eventos)
        v = co.verificar(plano, eventos, r) if args.lean else {"estado": "NAO_EXECUTADO"}
    print(origem["classe"], "• tentativas, horários e revisões sintéticos •", r["id"])
    print("evento   caixa   reservado   livre   patrimônio   tarifas (centavos)")
    for s in [r["inicial"], *r["prefixos"]]:
        print(*(s[k] for k in ("seq", "caixa_cent", "reservado_cent", "livre_cent", "nav_cent", "tarifas_cent")))
    print("Lean", v["estado"], v.get("detalhe", ""))
    if args.saida:
        with args.saida.open("x", encoding="utf8") as f:
            json.dump(dict(origem=origem, plano=plano, eventos=eventos, resultado=r,
                           parecer=v, perfil=perfil.relatorio()), f, ensure_ascii=False, indent=2)
    if args.lean and v["estado"] != "PASSOU":
        raise SystemExit(1)
