"""Confronta uma sessão de compras do dossiê com o ciclo de ordens."""
from argparse import ArgumentParser
import json
from pathlib import Path
import crivoq as c


def principal():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("dossie", type=Path)
    ap.add_argument("dia", help="Data de execução AAAA-MM-DD")
    ap.add_argument("--lean", action="store_true", help="Exigir as provas das instâncias")
    ap.add_argument("--piloto", type=Path, help="Pasta dos três arquivos autorizados do piloto")
    ap.add_argument("--saida", type=Path, help="JSON novo com o resultado e o perfil")
    opt = ap.parse_args()
    estudo = c.reabrir(opt.dossie)
    base = None
    if opt.piloto:
        base = c.fontes.piloto(opt.piloto/"COTAHIST_M052024.ZIP", opt.piloto)
    with c.perfilar() as perfil:
        r = c.conferir_sessao(estudo, opt.dia, base=base, lean=opt.lean)
    print(r["dia"], r["estado"], "• formal", r["formal"]["estado"])
    if "ciclo" in r:
        print("Evento | papel | ação | caixa | bloqueado | patrimônio (centavos)")
        for e, s in zip(r["ciclo"]["eventos"], r["ciclo"]["prefixos"], strict=True):
            print(e["seq"], e["instrumento"], e["tipo"], s["caixa_cent"],
                  s["reservado_cent"], s["nav_cent"], sep=" | ")
    if "motivo" in r:
        print(r["motivo"], r.get("instrumento", ""))
        if "excesso_cent" in r:
            print("Custo acima da verba individual em centavos", r["excesso_cent"])
    if "detalhe" in r["formal"]:
        print(r["formal"]["detalhe"])
    if opt.saida:
        with opt.saida.open("x", encoding="utf8", newline="\n") as f:
            json.dump(dict(resultado=r, perfil=perfil.relatorio()), f, ensure_ascii=False, indent=2)
    return 0 if r["estado"] == "COINCIDE" else 2 if r["estado"] == "FORA_DO_MODELO" else 1


if __name__ == "__main__":
    raise SystemExit(principal())
