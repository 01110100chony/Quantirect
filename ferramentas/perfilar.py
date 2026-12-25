"""Mede o caminho do SDK até a leitura do ZIP. Cada amostra usa novo processo e diário."""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns

CASOS = {"ciclo": (0, 19172109), "momentum": (4, 10815914)}


def amostra(caso, lean, controle):
    import crivoq as c
    indice, final = CASOS[caso]
    with tempfile.TemporaryDirectory() as d:
        app = c.Auditor(d, lean=lean)
        frase = c.exemplos()[indice]["texto"]
        with (nullcontext() if controle else c.perfilar()) as relogio:
            inicio = perf_counter_ns()
            p = app.preparar(frase)
            e = app.executar(p, confirmado=p["id"])
            estudo = perf_counter_ns()
            recibo = c.recibo(e)
            dados = app.exportar(e["id"])
            lido = c.reabrir(dados)
            fim = perf_counter_ns()
        if (e != lido or e["resumo"]["final_cent"] != final or e["conclusao"] == "DIVERGENTE"
                or e["controles"]["referencia"]["estado"] != "PASSOU"
                or e["lean"]["estado"] != ("PASSOU" if lean else "NAO_EXECUTADO")
                or (lean and e["garantias"]["estado"] != "PASSOU")):
            raise ValueError("Controle de execução ou integridade divergente")
        return dict(versao=c.__version__, motor=p["motor"], caso=caso, lean=lean, perfil=not controle,
                    estudo_ns=estudo-inicio, total_ns=fim-inicio, tamanho_zip=len(dados),
                    identificadores=dict(plano=p["id"], estudo=e["id"], recibo=recibo["id"],
                                          economia=e["economia"], zip=sha256(dados).hexdigest()),
                    medicao=relogio.relatorio() if relogio else None)


def principal():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("saida", type=Path)
    ap.add_argument("--repeticoes", type=int, default=3)
    ap.add_argument("--lean", action="store_true")
    ap.add_argument("--controle", action="store_true", help="Somente medida externa, inclusive na versão anterior")
    ap.add_argument("--filho", choices=CASOS, help=argparse.SUPPRESS)
    opt = ap.parse_args()
    if opt.filho:
        print(json.dumps(amostra(opt.filho, opt.lean, opt.controle)))
        return
    if opt.saida.exists() or opt.repeticoes < 1:
        ap.error("Informe saída nova e pelo menos uma repetição")
    saida = dict(python=platform.python_version(), sistema=platform.platform(), amostras=[], resumo={})
    with opt.saida.open("x", encoding="utf8", newline="\n") as f:
        for i in range(opt.repeticoes):
            for nome in list(CASOS)[::1 if i % 2 == 0 else -1]:
                for controle in ([True] if opt.controle else [True, False][::1 if i % 2 == 0 else -1]):
                    cmd = [sys.executable, "-B", "-X", "utf8"]
                    if sys.flags.isolated:
                        cmd.append("-I")
                    cmd.extend([str(Path(__file__).resolve()), "-", "--filho", nome])
                    if opt.lean:
                        cmd.append("--lean")
                    if controle:
                        cmd.append("--controle")
                    x = json.loads(subprocess.check_output(cmd))
                    grupo = [a for a in saida["amostras"] if a["caso"] == nome]
                    if grupo and x["identificadores"] != grupo[0]["identificadores"]:
                        raise ValueError("Mudança de identidade ou ZIP entre medições")
                    saida["amostras"].append(x)
                    print(nome, "controle" if controle else "perfil", round(x["total_ns"]/1e6, 2), "ms", flush=True)
        for nome in CASOS:
            for modo in (False, True):
                grupo = [x for x in saida["amostras"] if x["caso"] == nome and x["perfil"] == modo]
                if not grupo:
                    continue
                resumo = dict(n=len(grupo))
                for campo in ("estudo_ns", "total_ns"):
                    xs = [x[campo] for x in grupo]
                    resumo[campo] = dict(mediana=median(xs), minimo=min(xs), maximo=max(xs))
                if modo:
                    nomes = set.intersection(*(set(x["medicao"]["etapas"]) for x in grupo))
                    proprio = {k: median(x["medicao"]["etapas"][k]["proprio_ns"] for x in grupo) for k in nomes}
                    resumo["mediana_propria_ns"] = dict(sorted(proprio.items(), key=lambda par: (-par[1], par[0])))
                saida["resumo"][nome + ("_perfil" if modo else "_controle")] = resumo
        json.dump(saida, f, indent=2, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    principal()
