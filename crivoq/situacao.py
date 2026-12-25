"""Uma única interpretação das camadas, em todas as saídas."""
def apresentar(e):
    prova,g=e["lean"],e["garantias"]
    ref=e["controles"]["referencia"]
    falha=e["conclusao"]=="DIVERGENTE"
    pendente=prova["estado"]=="NAO_EXECUTADO" or g["estado"]=="NAO_EXECUTADO"
    nativo={"PASSOU":"Lean conferiu o cálculo nativo",
            "NAO_EXECUTADO":"Lean pendente",
            "FALHOU":"Lean recusou o cálculo nativo"}[prova["estado"]]
    if prova.get("motivo")=="INSTANCIA":
        nativo="Atestado Lean incompatível com esta execução"
    publicacao="Memória publicada conferida com a trilha nativa"
    detalhe=[]
    if prova["estado"]!="PASSOU":
        detalhe.append(prova["detalhe"])
    if g["estado"]=="FALHOU":
        if "vinculo" not in g:
            publicacao="Divergência na memória publicada"
        detalhe.append(g["detalhe"])
    referencia="Referência "+e["memoria"]["referencia"]
    if ref["estado"]=="PASSOU":
        referencia+=f' conferida em {ref["fechamentos"]} fechamentos'
    else:
        referencia+=" divergente"
        detalhe.append(ref["detalhe"])
    if e["adversario"]["estado"]!="PASSOU":
        detalhe.append(e["adversario"]["detalhe"])
    if e["comparacao_python"] and e["comparacao_python"]["divergencias"]:
        detalhe.append("A comparação Python divergiu da estratégia.")
    for k in ["livro","reexecucao","prefixo"]:
        if e["auditoria"][k] in ("FALHOU","INCONCLUSIVO"):
            detalhe.append("Verificação pendente ou divergente em "+k)
    proximo=("Investigue a primeira divergência e repita a execução. Aceite bloqueado." if falha else
             "Repita com Lean 4.19.0 para completar a conferência. Aceite bloqueado." if pendente else
             "Exemplo com dados fictícios. Consulte uma data ou compare cenários." if e["conclusao"]=="EXEMPLO" else
             "Reproduza em modo estrito e verifique a elegibilidade antes da revisão local.")
    return dict(geral=e["conclusao"]+(" · verificação pendente" if pendente else ""),
                lean=nativo,publicacao=publicacao,referencia=referencia,
                detalhe=" ".join(dict.fromkeys(detalhe)) or g["detalhe"], proximo=proximo)
