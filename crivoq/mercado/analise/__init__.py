"""Comparação descritiva. Nada neste módulo alimenta o motor ou corrige barras ausentes."""
from collections import defaultdict
from decimal import Decimal, localcontext

from ...util import exigir, sha


def radar(mercado, ate=None, janela=0, minimo_cent=500_000_000):
    """Uma passagem sobre o recorte local. Valores financeiros em centavos."""
    # Reaproveitar o mesmo corte, os códigos do FCA e a validação dos parâmetros da ficha.
    ficha = mercado.consultar(ate=ate, janela=janela, minimo_cent=minimo_cent)
    dias = [p["dia"] for p in ficha["pontos"]]
    calendario = set(dias)
    series = defaultdict(dict)
    for (codigo,dia), barra in mercado._barras.items():
        if dia in calendario:
            series[codigo][dia] = barra
    alvo = janela or len(dias)
    linhas = []
    for codigo, barras in sorted(series.items()):
        completa = len(barras)==alvo
        minimo = min(b["volume_cents"] for b in barras.values())
        inicio = barras.get(dias[0],{}).get("close_cents")
        fim = barras.get(dias[-1],{}).get("close_cents")
        variacao = float(Decimal(fim)/inicio-1) if completa and alvo>1 else None
        linhas.append(dict(codigo=codigo,emissor=ficha["opcoes"].get(codigo,""),
                           barras=len(barras),completa=completa,fechamento_cent=fim,variacao=variacao,
                           minimo_cent=minimo,cumpre=False if minimo<minimo_cent else True if completa else None))
    return dict(corte=ficha["corte"],inicio=dias[0],fim=dias[-1],janela=janela,alvo=alvo,sessoes=len(dias),
                calendario=ficha["calendario"],arquivo_id=ficha["arquivo_id"],piso_cent=minimo_cent,
                linhas=linhas)


def _individual(codigo, dias, precos):
    retornos = [b/a-1 for a,b in zip(precos,precos[1:])]
    media = sum(retornos)/len(retornos)
    desvios = [r-media for r in retornos] if min(retornos)!=max(retornos) else [Decimal(0)]*len(retornos)
    variancia = sum(d*d for d in desvios)/(len(retornos)-1) if len(retornos)>1 else None
    pico = inicio = fundo = 0
    queda = Decimal(0)
    for i,preco in enumerate(precos):
        if preco>precos[pico]:
            pico = i
        perda = preco/precos[pico]-1
        if perda<queda:
            inicio,fundo,queda = pico,i,perda
    acumulado = precos[-1]/precos[0]-1
    resumo = dict(codigo=codigo,variacao=float(acumulado),queda=float(queda),
                  pico=dias[inicio] if queda else None,fundo=dias[fundo] if queda else None,
                  volatilidade=float(variancia.sqrt()) if variancia is not None else None)
    return resumo,acumulado,desvios,variancia,retornos


def _comparar(codigos, datas, precos):
    """Preços positivos em reais, já validados pelos leitores de cada origem."""
    dias, outras = datas
    exigir(dias==outras, "Datas diferentes entre os ativos. Escolha uma janela com as mesmas cotações.")
    exigir(len(dias)>=2, "Selecione ao menos dois fechamentos para comparar.")
    with localcontext() as ctx:
        ctx.prec = 40
        a,b = precos
        exigir(all(p.is_finite() and p>0 for p in a+b), "Fechamento ausente ou inválido no período.")
        sa,va,da,aa,ra = _individual(codigos[0],dias,a)
        sb,vb,db,bb,rb = _individual(codigos[1],dias,b)
        n = len(ra)
        cov = sum(x*y for x,y in zip(da,db))/(n-1) if n>=2 else None
        corr = cov/(aa*bb).sqrt() if n>=3 and aa and bb else None
        pontos = [dict(dia=d,fechos=[float(a[i]),float(b[i])],
                       indices=[float(a[i]*100/a[0]),float(b[i]*100/b[0])],
                       retornos=[float(ra[i-1]),float(rb[i-1])] if i else [None,None])
                  for i,d in enumerate(dias)]
        return dict(metodo="quantirect.par/1",codigos=list(codigos),inicio=dias[0],fim=dias[-1],
                    pontos=pontos,ativos=[sa,sb],retornos=n,diferenca_pp=float((vb-va)*100),
                    covariancia=float(cov) if cov is not None else None,
                    correlacao=float(corr) if corr is not None else None)


def comparar_ativos(mercado, codigos, ate=None, janela=0):
    """Dois históricos locais completos sob um único corte e calendário."""
    exigir(type(codigos) in (tuple,list) and len(codigos)==2 and
           all(type(s) is str for s in codigos) and codigos[0]!=codigos[1], "Selecione dois códigos distintos.")
    fichas = [mercado.consultar(s,ate,janela) for s in codigos]
    for f in fichas:
        exigir(f["sessoes"]>=janela, "A janela excede o histórico disponível. Escolha um período menor.")
        exigir(not f["faltas"], f'{f["codigo"]} tem sessões sem fechamento. Ajuste o período ou troque o ativo.')
    par = _comparar(codigos,[[p["dia"] for p in f["pontos"]] for f in fichas],
                   [[Decimal(p["valor"])/100 for p in f["pontos"]] for f in fichas])
    f = fichas[0]
    return dict(**par,fonte="Histórico local · fechamento bruto",arquivo_id=f["arquivo_id"],
                calendario=f["calendario"],corte=f["corte"],janela=janela,
                sha256=sha(dict(arquivo=f["arquivo_id"],corte=f["corte"],analise=par)))
