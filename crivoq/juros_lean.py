"""12 campos de juros, conferidos em Lean a partir de razões e inteiros exatos."""
from decimal import Decimal
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from .verificador_lean import _model, _row, _wire, _run, _sha
from .util import exigir


def _movimentos(m,p,tr):
    dias=tr["dias"]
    yield _row(10_000_000,p.custo,p.limite,len(dias),len(tr["ordens"]),len(tr["decisoes"]),int(m.benchmark=="CDI"))
    por_data=dict(zip(m.dias,m.livros,strict=True))
    for d in dias:
        yield _row(d["nav"],d["selic"],d["posicao"])
    for o in tr["ordens"]:
        _,a,b=por_data[o["dia"]][o["vencimento"]]
        yield _row(int(o["q"]>0),abs(o["q"]),a,b)


def _alegacoes(m,resumo):
    ref="cdi" if m.benchmark=="CDI" else "selic"
    campos=["final_cent",ref+"_cent","retorno","retorno_"+ref,"diferenca_pp","drawdown","sharpe_excesso",
            "ordens","tarifa_cent","spread_cent","dias_deriva","decisoes"]
    casas=[0,0,9,9,7,9,6,0,0,0,0,0]
    exigir(set(campos)==set(resumo),"Campos do resumo de juros ausentes ou inesperados")
    for k,dec in zip(campos,casas,strict=True):
        x=resumo[k]
        if k=="sharpe_excesso" and x is None:
            yield k+",NA"
        elif not dec:
            exigir(type(x) is int,"Inteiro exato necessário em "+k)
            yield f"{k},{x}"
        else:
            exigir(type(x) in (int,float) and isfinite(x),"Número inválido em "+k)
            v=Decimal(str(x)).scaleb(dec)
            exigir(v==v.to_integral_value(),"Escala incorreta em "+k)
            yield f"{k},{int(v)}"


from crivoq.atestado import etapa
from .perfil import medir


@medir("lean.metricas")
@etapa('metricas')
def verificar(m,plano,tr,resumo):
    fonte=_wire(_movimentos(m,plano,tr))
    informe=_wire(_alegacoes(m,resumo))
    cmd,base,env,provas=_model("Juros")
    with TemporaryDirectory() as tmp:
        a,b=Path(tmp)/"movimentos.csv",Path(tmp)/"resumo.csv"
        a.write_bytes(fonte)
        b.write_bytes(informe)
        out=_run([*cmd,str(a),str(b)],base,env,modelo='Juros')
    campos={}
    for linha in out.splitlines():
        tag,k,escala=linha.split(",")
        exigir(tag=="J" and k in resumo and k not in campos,"Saída Lean inválida")
        campos[k]=dict(estado="PASSOU" if int(escala) else "INCONCLUSIVO",escala=int(escala),
                       alegacao=resumo[k],controle={"0":"sem estimativa","1":"inteiro exato"}.get(
                           escala,"erro de até meia unidade na última casa publicada"))
    exigir(set(campos)==set(resumo),"Saída incompleta de Juros.lean")
    return dict(estado="PASSOU",tipo="REPLAY_FINITO",campos=campos,sessoes=len(tr["dias"]),
                entrada_sha256=_sha(fonte),testemunho_sha256=_sha(informe),saida_sha256=_sha(out.encode()),
                premissas=["livro de juros verificado", "quantidades, preços, datas e número de decisões do replay"],
                **provas)
