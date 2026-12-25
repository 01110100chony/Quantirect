"""Comandos do laboratório no ponto de entrada do Quantirect."""
import re
from pathlib import Path

from .. import Auditor
from ..util import abrir
from . import conferir, executar, inspecionar, planejar, projetar


def configurar(sub):
    parser = sub.add_parser("asof", help="Inspeção temporal e cenários de calendário LTN")
    acoes = parser.add_subparsers(dest="asof_acao", required=True)
    def estudo(nome):
        p = acoes.add_parser(nome)
        p.add_argument("estudo", help="Dossiê ZIP ou ID de um estudo no diário")
        return p

    p = estudo("inspecionar")
    p.add_argument("corte")
    p.add_argument("simbolo")
    estudo("planejar")
    p = estudo("executar")
    p.add_argument("--confirmado", required=True, help="ID completo obtido no comando planejar")
    p.add_argument("--limite", type=int)
    p = estudo("conferir")
    p.add_argument("relatorio", type=Path)
    p.add_argument("--confirmado", required=True, help="ID completo do plano registrado neste diário")
    acoes.add_parser("projetar").add_argument("relatorios", type=Path, nargs="+")


def chamar(args, imprimir):
    acao = args.asof_acao
    if acao == "projetar":
        return imprimir(projetar(abrir(p) for p in args.relatorios))
    ref = args.estudo
    eh_id = re.fullmatch(r"[0-9a-f]{64}", ref) is not None
    if acao == "inspecionar" and not eh_id:
        return imprimir(inspecionar(Path(ref), args.corte, args.simbolo))
    app = Auditor(args.pasta, lean=False)
    e = app.obter(ref) if eh_id else Path(ref)
    if acao == "inspecionar":
        return imprimir(inspecionar(e, args.corte, args.simbolo))
    if acao == "planejar":
        return imprimir(planejar(app, e))
    if acao == "conferir":
        return imprimir(conferir(app, e, abrir(args.relatorio), confirmado=args.confirmado))
    return imprimir(executar(app, e, args.confirmado, confirmado=args.confirmado, limite=args.limite))
