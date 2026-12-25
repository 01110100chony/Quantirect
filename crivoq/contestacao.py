"""A conclusão econômica é contestável mesmo quando a contabilidade está correta."""
from .perfil import medir
from itertools import pairwise
from collections import defaultdict
from . import CR, recontagem, memoria
from .util import sha, exigir
from crivo.linguagem import compilar
from quantb3.research import _interval

def estatisticas(rows):
    from .estudo import _intervalo
    difs = [b["nav_cent"]/a["nav_cent"] - b["referencia_cent"]/a["referencia_cent"]
            for a,b in pairwise(rows) if a["nav_cent"] and a["referencia_cent"] and b["referencia_cent"] is not None]
    n=len(difs)
    exp=dict(formato="crivo.estatistica/1",n=n,periodo=[rows[0]["dia"],rows[-1]["dia"]],
             aritmetica=dict(unidade="pb por sessão",metodo="média do retorno simples líquido menos referência",
                             semente=2024,bloco=5,replicas=1000,minimo=30),
             composta=dict(unidade="razão relativa anualizada menos um",horizonte=252,
                           metodo="diferença de log-retornos, blocos circulares",minimo=42))
    if n!=len(rows)-1 or not n:
        return dict(**exp,estado="INCONCLUSIVO")
    exp["aritmetica"].update(media_diaria_pb=sum(difs)*10000/n,ic95=_interval(difs))
    exp["composta"].update(_intervalo(rows))
    exp["composta"]["acumulado_relativo"]=(rows[-1]["nav_cent"]*rows[0]["referencia_cent"]/
        (rows[0]["nav_cent"]*rows[-1]["referencia_cent"])-1) if rows[-1]["referencia_cent"] else None
    return dict(**exp,estado="DESCRITIVO" if n>=42 else "INCONCLUSIVO")

@medir("juros.recontagem")
def recontar(base,r):
    if base.origem["perfil"] not in ("ltn","ltn_filtrada") or r.get("sinal_externo"):
        return {"estado":"FORA_DO_ESCOPO"}
    nome=next((n for n in recontagem.REGRAS
        if sha(compilar((CR/"examples"/(n+".crivo")).read_text(encoding="utf-8")).ir())==sha(r["programa"].ir())),None)
    if not nome:
        return {"estado":"FORA_DO_ESCOPO"}
    fonte=recontagem.carregar(CR)
    rem=base.origem["removidas"]
    exigir(not rem or rem==fonte[-1],"Recorte não confere com a fonte da recontagem")
    x=recontagem.simular(fonte,nome,rem,rem)
    recontagem.confrontar(x,r)
    grades={}
    for chave,agenda,sinal in [("completo",0,0),("agenda",1,0),("observacoes",0,1),("ambos",1,1)]:
        y=recontagem.simular(fonte,nome,fonte[-1] if agenda else (),fonte[-1] if sinal else ())
        grades[chave]={k:y[k] for k in ("fim_cent","excesso_pp","cdi_cent","negocios")}
    return dict(estado="PASSOU",regra=nome,fonte="recontagem.py",removidas=rem,
                grades=grades,evidencia=sha(x),escopo="Decisões, negócios e cada fechamento ativo")
    
@medir("controles.critica")
def contestar(base,r,mem,risco,prova):
    a=base.mercado=="acoes"
    from .estudo import _resumo
    from . import equiponderada
    ref=equiponderada.conferir(base,r,mem,_resumo(mem)) if a else memoria.conferir_referencia(mem)
    recontagem_ltn=recontar(base,r)
    testes=[]
    def add(tema,estado,detalhe,evidencia):
        testes.append(dict(tema=tema,estado=estado,detalhe=detalhe,evidencia=evidencia))
    add("Referência • "+mem["referencia"],ref["estado"],ref.get("detalhe","Curva de juros conferida por data."),sha(ref))
    causal=risco.get("causalidade")
    if causal:
        texto=causal["detalhe"]
        if causal.get("corte"):
            texto+=f'. Corte em {causal["corte"]}, {causal.get("alterados",0)} registros alterados.'
            if causal["estado"]=="PASSOU":
                texto+=" O histórico anterior permaneceu igual neste teste."
        add("Antecipação de informação",causal["estado"],texto,sha(causal))
    for c in risco["cenarios"]:
        d=c["detalhe"]
        if c["estado"]=="SIMULADO":
            d+=f" Variação final de R$ {c['impacto_cent']/100:+.2f}.".replace(".",",",1)
        add(c["nome"],c["estado"],d,sha(c))
    if recontagem_ltn["estado"]=="PASSOU":
        grades=recontagem_ltn["grades"]
        ok=grades["completo"]["excesso_pp"]*grades["ambos"]["excesso_pp"]>0
        add("Calendário","MESMO_SINAL" if ok else "FRAGIL",
            f"Excesso contra CDI de {grades['completo']['excesso_pp']:+.2f} p.p. na agenda completa "
            f"para {grades['ambos']['excesso_pp']:+.2f} p.p. com 14 datas removidas na agenda e no sinal. "
            "Recontagem independente em Python.".replace("..","."),sha(grades))
    if a:
        barras={(b["date"],b["symbol"]):b["volume_cents"] for b in base.dados.bars}
        volume=[(t["dia"],t["instrumento"],barras.get((t["dia"],t["instrumento"])),abs(t["q"])*t["pu_cent"]) for t in mem["negocios"]]
        falhas=[x for x in volume if not x[2] or x[3]*100>x[2]]
        add("Liquidez","REVISAR" if falhas else "DESCRITIVO",
            f"{len(falhas)} de {len(volume)} operações acima de 1% do volume financeiro diário ou sem volume. "
            "Volume do dia não garante liquidez na abertura.",sha(volume))
        leituras=[(d["dia"],e["symbol"],v["available_at"],d["corte"]) for d in mem["decisoes"] for e in d["leituras"]
                    for v in e.get("inputs",{}).values() if v.get("available_at")]
        from datetime import datetime
        exigir(all(datetime.fromisoformat(x[2])<=datetime.fromisoformat(x[3]) for x in leituras),"Informação futura na leitura")
        add("Revisões contábeis","CONFERIDO" if leituras else "SEM_LEITURAS",
            f"{len(leituras)} leituras com disponibilidade registrada confrontadas com o corte. "
            "Datas declaradas pela fonte são premissas.",sha(leituras))
        add("Viés de sobrevivência","LACUNA","Universo da amostra. Falta cadastro completo com inclusões, saídas e classes por emissor.",base.identidade)
        if r["strategy"]["top"]>1:
            from quantb3.lab import simulate
            ir=dict(r["strategy"],top=r["strategy"]["top"]-1)
            ds=base.dados
            try:
                var=simulate(ir,ds.bars,ds.fundamentals,ds.calendar,ds.actions)
                fim=var["equity"][-1]["equity_cents"]
                add("Número de ativos","SIMULADO",f"Com até {ir['top']} papéis o saldo seria de R$ {fim/100:.2f}.".replace(".",",",1),
                    sha([ir,fim]))
            except (ValueError,ArithmeticError) as e:
                add("Número de ativos","INCONCLUSIVO",str(e),sha(ir))
    else:
        futuro=[x for x in mem["decisoes"] if x["disponivel"]>x["dia"]]
        exigir(not futuro,"Cotação indisponível na data da decisão")
        add("Corte das decisões","CONFERIDO",f"{len(mem['decisoes'])} datas confrontadas com a disponibilidade adotada. "
            "O preço de execução é uma aproximação retrospectiva.",sha(mem["decisoes"]))
        if base.mercado=="ltn":
            volume=base.dados.volume or {}
            acima=[(o["dia"],o["instrumento"]) for o in mem["negocios"]
                   if not volume.get((o["dia"],o["instrumento"])) or
                   abs(o["q"])>volume[(o["dia"],o["instrumento"])]]
            add("Liquidez","REVISAR" if acima else "DESCRITIVO",
                f"{len(acima)} operações acima de 1% do volume ou sem cobertura. Sem teste de fila de execução.",sha(acima))
    if base.origem["perfil"] in ("ltn","ltn_filtrada","tesouro") and not r.get("sinal_externo"):
        # A série longa normalizada entra no plano, inclusive para a classificação de regimes.
        from dataclasses import replace
        from crivo.adversario import investigar
        try:
            audit=investigar(r["programa"],replace(base.dados,meta=None),r)
        except (ValueError,ArithmeticError,IndexError,KeyError) as exc:
            audit={"estado":"INCONCLUSIVO","motivo":str(exc)[:260]}
            add("Sensibilidade da regra","INCONCLUSIVO",audit["motivo"],sha(audit))
        else:
            audit.update(estado="RETROSPECTIVO",corte="2023-01-01",referencia=mem["referencia"])
            cal=audit["calendario"]
            quant=len(cal["fases"])
            add("Dia de rebalanceamento","FRAGIL" if cal["positivas"]<quant else "DESCRITIVO",
                f'{cal["positivas"]} de {quant} fases superaram {mem["referencia"]} entre 2023 e 2025. '
                "Carteira herdada do período anterior. Seleção retrospectiva.",sha(cal))
            n=len(audit["parametros"])
            dsr=audit["dsr"]
            cscv=audit["cscv"]
            aviso=f'{n} variações incluindo a original. '
            aviso+=f'Sharpe deflacionado {dsr["dsr"]:.3f}. ' if dsr else "Sharpe deflacionado inconclusivo. "
            aviso+=(f'PBO de {100*cscv["pbo"]:.1f}% em {cscv["particoes"]} partições válidas. '
                    if cscv else "PBO inconclusiva. ")
            aviso+="Estimativas condicionais a essa grade."
            add("Seleção de parâmetros","DESCRITIVO" if dsr and cscv else "INCONCLUSIVO",
                aviso,sha([audit["parametros"],dsr,cscv]))
            wf=audit["walk_forward"]
            add("Janelas anuais","RETROSPECTIVO",
                f'{len(wf)} janelas com seleção pelo histórico anterior e reinício em caixa. '
                "Os anos de teste já são conhecidos.",sha(wf))
            risco["alertas"].extend(audit["alertas"])
        risco["robustez"]=audit
    add("Seleção e sobreajuste","LACUNA","O resultado usa a amostra escolhida. Não corrige o número de hipóteses testadas fora do diário. "
        "Exija um corte registrado antes da avaliação e análise de janelas sucessivas.",sha(mem["metricas"]))
    return dict(referencia=ref,calendarios=recontagem_ltn,estatisticas=estatisticas(mem["saldos"]) if ref["estado"]=="PASSOU" else
                dict(estado="INCONCLUSIVO",n=0,motivo=ref["detalhe"])),testes
