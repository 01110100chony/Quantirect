"""Campanha reproduzível AsOf. Gera três relatórios, inspeções e projeções."""
import argparse
from pathlib import Path

from quantirect import Auditor, asoflab, exemplos, perfilar, reabrir
from crivoq.util import bytes_json

RAIZ = Path(__file__).resolve().parents[1]


def salvar(pasta, nome, obj):
    (pasta / (nome + ".json")).write_bytes(bytes_json(obj) + b"\n")


def main(destino):
    destino.mkdir(parents=True)
    app = Auditor(destino / "diario", lean=False, autor="campanha-asof", executor="campanha-asof")
    dossies = RAIZ / "exemplos/dossies"
    e = reabrir(dossies / "itr.zip")
    proj = dict(classe=e["origem"]["classe"], avisos=e["origem"]["avisos"], decisoes=[])
    for d in e["memoria"]["decisoes"]:
        i = asoflab.inspecionar(e, d["corte"], "TEST3")
        assert i["estado"] == "CONFERIDO"
        leitura = i["decisao"]["leitura"]["inputs"]["profit"]
        proj["decisoes"].append(dict(corte=i["corte"], fonte=leitura["source"],
            disponivel_em=leitura["available_at"], lucro_brl=leitura["reading"]["exact"],
            alvos_pb={"TEST3": i["decisao"]["alvo_pb"]} if i["decisao"]["alvo_pb"] else {},
            planejado={"TEST3": i["decisao"]["quantidade_planejada"]} if i["decisao"]["quantidade_planejada"] else {}))
        salvar(destino, "itr-" + d["dia"], i)
    salvar(destino, "itr-projecao", proj)
    pai_contraria = app.preparar(next(x["texto"] for x in exemplos() if x["titulo"] == "Contrária"))
    contraria = app.executar(pai_contraria, confirmado=pai_contraria["id"])
    app.exportar(contraria["id"], destino / "contraria.zip")
    relatorios = []
    for nome, estudo in (("ciclo", dossies/"ciclo.zip"), ("premio", dossies/"premio.zip"), ("contraria", contraria)):
        p = asoflab.planejar(app, estudo)
        with perfilar() as medicao:
            r = asoflab.executar(app, estudo, p["id"], confirmado=p["id"])
        salvar(destino, nome + "-relatorio", r)
        salvar(destino, nome + "-perfil", medicao.relatorio())
        assert r["estado"] == "CONFERIDO"
        relatorios.append(r)
        print(nome, r["cobertura"]["avaliados"], "inversões", r["inversoes"], "mínimo", r["custo_minimo"], flush=True)
    salvar(destino, "ltn-projecao", asoflab.projetar(relatorios))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("destino", type=Path)
    main(ap.parse_args().destino)
