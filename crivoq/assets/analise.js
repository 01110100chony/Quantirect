// Exibição das camadas publicadas. O motor determina o parecer e a cobertura.
const refOK=e=>e.controles.referencia.estado==="PASSOU";
const calendarOK=e=>e.controles.calendarios?.estado==="PASSOU" && refOK(e);
function situacao(e) {
  const a=e.apresentacao;
  return `<div class="situacao" data-estudo="${h(e.id)}" data-conclusao="${h(e.conclusao)}" data-lean="${h(e.lean.estado)}">
    <strong>${h(a.geral)}</strong> · estudo ${short(e.id)}
    <p>${[a.lean,a.publicacao,a.referencia].map(h).join(" · ")}</p>
    <p>${h(a.detalhe)}</p>${h(a.proximo)}</div>`;
}
function calendarAction(s) {
  if(cfg.offline && (s.key!=="ciclo" || !cfg.registros.comparacao)) return "";
  if(s.study.origem.perfil!=="ltn") return "";
  const text=cfg.offline?"Comparar calendários":s.report?.explicacao?"Ver comparação de agendas":"Testar outra agenda";
  return btn("calendar",text+icon("arrow"),"link");
}
function sensitivity(e) {
  if(!calendarOK(e) || e.origem.perfil!=="ltn") return "";
  const g=e.controles.calendarios.grades;
  if(!g?.completo || !g.ambos) return "";
  return `Com outra agenda e novas datas de observação, o excesso sobre o ${h(e.resumo.referencia)} passa de <b>${pp(g.completo.excesso_pp)}</b> para <b>${pp(g.ambos.excesso_pp)}</b>`;
}
function metricStrip(entries) {
  return `<dl class="metrics">${entries.map(([title,value,cls=""])=>`<div><dt>${h(title)}</dt><dd class="${cls}">${h(value)}</dd></div>`).join("")}</dl>`;
}
function documentHistory(e) {
  if(e.origem.perfil!=="documento") return "";
  const seen=new Set(), rows=[];
  for(const d of e.memoria.decisoes) for(const l of d.leituras||[]) {
    const x=l.inputs?.profit;
    if(x?.reading?.value==null || seen.has(x.source)) continue;
    seen.add(x.source);
    rows.push(row([btn("day",dt(d.dia),"link",d.dia),h(x.source?.split(" | ")[0]),"R$ "+n(x.reading.value),l.filter?"Passou":"Fora",pb(d.alvos_pb[l.symbol])]));
  }
  return `<h2>Primeira leitura de cada documento</h2>${table(["Decisão","Documento","Lucro trimestral","Filtro","Alvo"],rows)}
    <p class="small">Preços e provento simulados.</p>`;
}
function capLinks(key) {
  const m=/^(dois|oito)(35|40)$/.exec(key);
  if(!m) return "";
  const alt=m[2]==="35"?"40":"35", other=m[1]==="dois"?"oito":"dois";
  return `<h2>Limite por ação</h2><p>Diferença entre os tetos de 35% e 40% no mesmo universo sintético · ${cent(cfg.registros.tetos?.[m[1]])}</p>
    <div class="actions">${btn("open","Trocar para "+alt+"%","outline",m[1]+alt)}${btn("open","Usar "+other+" papéis","outline",other+m[2])}</div>`;
}
function resultView(s) {
  const e=s.study, r=e.resumo, signal=e.sinal, ok=refOK(e);
  const explanation=e.conclusao==="DIVERGENTE" ? h(e.apresentacao.detalhe) :
    !ok?h(e.apresentacao.referencia):sensitivity(e)||h(e.alertas[0]||e.apresentacao.proximo);
  const periods=[[3,"3M"],[6,"6M"],[12,"1A"],[36,"3A"],[0,"Tudo"]].filter(([m])=>m*21<r.sessoes);
  const zoom=periods.length>1?`<div class="ranges" role="group" aria-label="Intervalo visível da curva">${periods.map(([m,v])=>
    btn("span",v,s.months===m?"active":"",m,v+" · "+(m?m+" meses":"Período completo"))).join("")}</div>`:"";
  return `<div class="between total">
    <div><small>Patrimônio em ${dt(r.ultimo)}</small><div class="worth">${cent(r.final_cent)}</div></div>${zoom}
    </div>
    ${chartMarkup(titleOf(e),ok?r.referencia:"")}
    ${s.months?'<small>A janela altera apenas a curva. As métricas cobrem todo o estudo.</small>':""}
    ${metricStrip([["Retorno total",pct(r.retorno),color(r.retorno)],["Excesso vs. "+r.referencia,ok?pp(r.excesso_pp):"Pendente",ok?color(r.excesso_pp):""],
      ["Queda máxima",pct(r.drawdown),color(r.drawdown)],["Tarifas · "+r.negocios+" negócios",cent(r.tarifas_cent)]])}
    <section class="verdict">${icon("alert",20)}<div>
      <strong>Parecer · ${h(e.apresentacao.geral)}</strong>
      <p>${explanation}</p>
      <div class="actions">${calendarAction(s)}${link("Investigar testes","risks")}${link("Conferir evidências","proof")}</div>
    </div></section>
    ${savedAction(s)}${capLinks(s.key)}${documentHistory(e)}
    ${signal?`<div class="between"><h2>Último sinal histórico</h2>${btn("day",dt(signal.dia)+icon("arrow"),"link",signal.dia)}</div>
      <p>${dates(signal.texto)} · ${dates(signal.nota)}</p>`:""}
    <h2>Condições da simulação</h2>
    ${check("Período",dt(r.primeiro)+" a "+dt(r.ultimo)+" · "+n(r.sessoes,0)+" sessões")}
    ${check("Capital inicial",cent(r.capital_cent))}
    ${check(r.referencia,ok?cent(r.referencia_cent)+" · "+pct(r.retorno_ref):e.apresentacao.referencia)}
    ${check("Deslizamento e spread",cent(r.deslizamento_cent)+" · "+cent(r.spread_cent))}
    ${check("Encerramento",closing(e.plano.politicas))}
    ${check("Origem",source(e.origem)+" · "+e.origem.nota)}
    ${check("Limite estatístico",e.estatistica.motivo)}
    ${details("Métricas do livro",e.memoria.metricas)}
    <p class="small">Simulação histórica. As decisões da amostra não enviam ordens nem preveem retornos.</p>`;
}
function dayPicker(m,day) {
  const i=m.saldos.findIndex(x=>x.dia===day);
  return `<div class="picker">${btn("day",icon("back"),"square",m.saldos[Math.max(i-1,0)].dia,"Sessão anterior")}
    <select aria-label="Sessão" id="date">${m.saldos.map(d=>`<option value="${h(d.dia)}" ${d.dia===day?"selected":""}>${dt(d.dia)}</option>`).join("")}</select>
    ${btn("day",icon("arrow"),"square",m.saldos[Math.min(i+1,m.saldos.length-1)].dia,"Próxima sessão")}</div>`;
}
function operations(s) {
  const e=s.study,m=e.memoria,eq=m.mercado==="acoes";
  const day=s.day||e.sinal?.dia||m.saldos.at(-1).dia;
  s.day=day;
  const x=m.saldos.find(z=>z.dia===day);
  if(!x) return `<p>Sem fechamento em ${dt(day)}.</p>${btn("day","Abrir última sessão","outline",m.saldos.at(-1).dia)}`;
  const trades=m.negocios.filter(t=>t.dia===day);
  const dec=m.decisoes.findLast(z=>z.dia<=day);
  const instrument=t=>eq?h(t.instrumento):dt(t.instrumento);
  const qty=t=>sign(t.q/m.unidade_q,eq?0:2);
  const linked=trades.map(t=>m.decisoes.find(d=>d.registro_id===t.decisao_id)).filter(Boolean);
  const dayLink=d=>btn("day",dt(d),"link",d);
  const daily=trades.map(t=>check((t.q>0?"Compra · ":"Venda · ")+(eq?t.instrumento:dt(t.instrumento)),
    qty(t)+" a "+cent(t.pu_cent)+" · fluxo "+cent(t.fluxo_cent)+" · caixa "+cent(t.caixa_cent))).join("");
  const decisions=Array.from(new Set([...linked,dec].filter(Boolean))).map(d=>`<h3>${linked.includes(d)?"Decisão vinculada":"Última decisão até a sessão"} · ${dt(d.dia)}</h3>${eq ?
    table(["Ativo","Alvo","Variação planejada","Leitura · sessão"],(d.leituras||[]).map(l=>row([h(l.symbol),pb(d.alvos_pb[l.symbol]),n(d.planejado?.[l.symbol],0),
      Object.entries(l.inputs||{}).map(([k,v])=>h(k)+" = "+n(v.reading?.value,4)+" · "+dt(v.session)).join("<br>")]))) :
    `<p>${d.liquidacao?"Liquidação final. ":""}Alvo de ${pb(d.alvo_pb)} · vencimento em ${dt(d.instrumento)}. Taxa de ${pb(d.taxa_pb)} observada em ${dt(d.fonte)}, disponível em ${dt(d.disponivel)} segundo a convenção da base.</p>`}
    ${details("Critérios, leituras e identificadores",d)}`).join("");
  return `<div class="between"><h2>Sessão de ${dt(day)}</h2>${btn("csv",icon("save")+" Saldos CSV","outline")}</div>
    <div class="actions">${dayPicker(m,day)}
      ${m.negocios.length?btn("day","Último negócio","",m.negocios.at(-1).dia):""}
      ${cfg.offline?savedAction(s):btn("question",icon("chat")+" Perguntar sobre o dia","link",day)}
      ${btn("trace","Rastrear sessão","link",day)}</div>
    ${metricStrip([["Patrimônio",cent(x.nav_cent)],["Caixa",cent(x.caixa_cent)],["Posição",cent(x.posicao_cent)],["A receber",cent(x.receber_cent)]])}
    ${daily||"<p>Sem negociação nesta sessão.</p>"}
    ${m.eventos.filter(z=>z.dia===day).map(z=>check(z.symbol,z.kind==="PAYMENT"?"Pagamento de "+cent(z.paid_cents):"Direito de "+cent(z.dividend_cents))).join("")}
    ${decisions||"<p>Sem decisão anterior.</p>"}
    ${m.eventos.length?"<h2>Eventos e recebíveis</h2>"+table(["Sessão","Ativo","Direito","Crédito","Pagamento"],m.eventos.map(z=>row([dayLink(z.dia),h(z.symbol),cent(z.dividend_cents),cent(z.paid_cents),dt(z.pay_date)],z.dia===day))):""}
    <h2>Livro de negócios</h2>
    ${table(["Execução",eq?"Ação":"Vencimento",eq?"Ações":"Títulos","Preço unitário","Tarifa","Fluxo","Caixa após"],m.negocios.map(t=>
      row([dayLink(t.dia),instrument(t),qty(t),cent(t.pu_cent),cent(t.tarifa_cent),cent(t.fluxo_cent),cent(t.caixa_cent)],t.dia===day)))}
    ${details("Decisões completas",m.decisoes)}${eq?details("Tentativas e pendências",m.tentativas):""}`;
}
function trace(e,day) {
  const m=e.memoria;
  const entries=Object.fromEntries(["entradas","decisoes","tentativas","negocios","eventos","saldos"].map(k=>[k,m[k].filter(z=>z.dia===day)]));
  const ids=new Set([...entries.negocios,...entries.tentativas].map(z=>z.decisao_id));
  const bound=m.decisoes.filter(z=>ids.has(z.registro_id));
  return `<section id="trace"><div class="between"><h2>Trilha de ${dt(day)}</h2>${btn("day","Voltar ao livro","link",day)}</div>
    ${check("Fechamento",cent(entries.saldos[0]?.nav_cent))}${check("Memória",e.economia)}
    ${details("Decisões vinculadas aos movimentos",bound)}${details("Registros do dia",entries)}</section>`;
}
function risks(s) {
  const e=s.study,a=e.adversario,x=a.exposicao,st=e.estatistica;
  const phases=a.robustez?.calendario?.fases;
  function format(v,unit) {
    if(v==null) return "—";
    if(unit==="centavos") return cent(v);
    if(unit==="fracao") return pct(v);
    if(unit==="pp") return pp(v);
    return n(v,unit==="contagem"?0:5);
  }
  const stats=e.controles.estatisticas;
  const mean=stats?.aritmetica, comp=stats?.composta;
  return `<div class="between"><h2>Testes de robustez</h2>${status(a.estado)}</div>
    <p>${h(a.detalhe)}</p>
    ${e.alertas.length?`<ul>${e.alertas.map(v=>`<li>${dates(v)}</li>`).join("")}</ul>`:""}
    ${calendarAction(s)}
    <h3>Impacto no patrimônio final</h3>
    ${a.cenarios.map(z=>check(z.nome,z.detalhe,z.estado==="SIMULADO"?`<b class="${color(z.impacto_cent)}">${cent(z.impacto_cent)}</b>`:status(z.estado))).join("")}
    ${phases?`<h3>Fases de rebalanceamento</h3>${table(["Fase","Excesso acumulado","Teste anualizado","Ordens"],phases.map(z=>row([h(z.fase),pp(z.acumulado_pp),pct(z.teste_aa),n(z.ordens,0)])))}`:""}
    ${a.robustez?details("Fases, parâmetros e janelas anuais",a.robustez):""}
    <h2>Contraprovas e limites</h2>
    ${(e.critica||[]).map(z=>check(z.tema,z.detalhe,status(z.estado))).join("")}
    ${details("Identificadores das evidências",e.critica)}
    ${check("Concentração máxima",x.pico_pb==null?"Não medida":pb(x.pico_pb)+" · limite de "+pb(x.teto_pb)+" · "+x.dias_acima+" fechamentos acima do teto. "+(e.memoria.mercado==="acoes"?"Limite aplicado ao alvo por ação.":"Teto verificado no rebalanceamento."))}
    ${check(st.estado==="DESCRITIVO"&&st.p025!=null&&st.p975!=null?"Razão anualizada · intervalo de 95% de "+pct(st.p025)+" a "+pct(st.p975):"Estatística inconclusiva",st.motivo)}
    ${details("Diagnóstico estatístico",st)}
    <h2>Métodos de retorno</h2>
    ${!refOK(e)?h(e.apresentacao.referencia)+". Indicadores relativos suspensos.":stats?`<p>${n(stats.n,0)} retornos pareados. Uso descritivo, condicionado à janela pesquisada.</p>
      ${check("Média por sessão","Diferença média dos retornos simples · mínimo de "+mean.minimo+" pares para o intervalo.",mean.media_diaria_pb==null?"Indisponível":sign(mean.media_diaria_pb)+" pb")}
      ${check("Composto acumulado","Razão entre fatores de crescimento menos um.",pct(comp.acumulado_relativo))}
      ${check("Composto anualizado",comp.horizonte+" pregões · mínimo de "+comp.minimo+" pares para o intervalo.",pct(comp.relativo_anual))}
      ${details("Métodos, sementes e blocos",stats)}`:"Sem estatísticas disponíveis."}
    <h2>Testes de adulteração</h2>${a.mutacoes.map(z=>check(z.nome,z.detalhe,status(z.estado))).join("")}
    ${details("Evidências das perturbações",a.mutacoes)}
    <h2>Métricas recalculadas</h2>
    ${table(["Campo","Unidade","Publicado","Recalculado","Estado"],a.metricas.map(z=>row([h(z.nome),h(z.unidade),format(z.valor,z.unidade),format(z.esperado,z.unidade),status(z.estado)])))}
    ${details("Fórmulas e tolerâncias",a.metricas)}`;
}
function proof(s) {
  const e=s.study,o=e.origem,a=e.auditoria,l=e.lean;
  const signals=l.estado==="PASSOU"&&l.passos?.sinais;
  return `${s.day?trace(e,s.day):""}<h2>Alcance da verificação</h2>${situacao(e)}
    ${check("Hipótese compilada",e.proposta.resposta)}
    ${check("Livro em Python","Reconciliação de caixa, posição e patrimônio.",status(a.livro))}
    ${check("Reexecução","Repetição determinística da simulação.",status(a.reexecucao))}
    ${signals?check("Divulgações e sinais",signals.version_checks+" consultas de versão · "+signals.reading_checks+" leituras · "+signals.rebalance_count+" decisões.",status(l.estado)):""}
    ${check("Lean 4.19.0",l.detalhe,status(l.estado))}
    ${check("Publicação",e.apresentacao.publicacao)}
    ${check("Referência",e.apresentacao.referencia,status(e.controles.referencia.estado))}
    ${check("Garantias",e.garantias?.detalhe||"Conferência pendente.",status(e.garantias?.estado||"NAO_EXECUTADO"))}
    ${check("Métricas",e.adversario.detalhe,status(e.adversario.estado))}
    <p>As provas cobrem propriedades do modelo. A interpretação do pedido, a exatidão das fontes e o retorno futuro ficam fora da prova.</p>
    ${details("Código da estratégia",e.codigo)}${details("Evidências do Lean",l)}
    ${details("Vínculo da instância e da memória",e.vinculo)}${details("Matriz de garantias",e.garantias)}
    ${details("Controles do estudo",e.controles)}${details("Plano confirmado",e.plano)}
    <h2>Procedência · ${h(source(o))}</h2><p>${h(o.fonte)} · ${h(o.nota)}</p>
    ${check("Disponibilidade",o.disponibilidade||"Conforme o corte do estudo.")}
    ${check("Estudo",e.id)}${check("Base",e.memoria.origem)}
    ${details("Entradas e impressões digitais",o)}${details("Proposta, premissas e ajustes",e.proposta)}
    <h2>Revisão humana</h2>
    <p>A conciliação requer origem histórica elegível e reprodução local estrita. Registre pelo SDK um revisor distinto do autor, do executor e do responsável pela origem. O dossiê não transfere aceite nem autoriza operações.</p>`;
}

function verifiedPair(s) {
  const {study:a,other:b,report:d}=s, v=d?.vinculo;
  return !!(b && calendarOK(a) && calendarOK(b) && d?.modo==="CENARIOS" && d.explicacao &&
    v?.grades && v.metodo==="CENARIOS_DE_AGENDA_E_SINAL/1" && d.estudo===a.id && d.segundo===b.id &&
    v.direcao?.[0]===a.id && v.direcao?.[1]===b.id &&
    v.evidencias?.[0]===a.controles.calendarios.evidencia && v.evidencias?.[1]===b.controles.calendarios.evidencia);
}
function comparison(s) {
  const {study:a,other:b,report:d}=s;
  const csvOnly=d?.modo==="SOMENTE_SALDOS";
  const pair=verifiedPair(s);
  const tools=cfg.offline ? (s.key==="ciclo"?"":btn("open","Abrir Ciclo","outline","ciclo")) :
    `<div class="actions">${btn("selectother","Escolher outro estudo","outline")}
      <label class="outline file">Importar saldos CSV<input id="file" type="file" accept=".csv"></label>
      ${btn("csv","Baixar saldos","")}</div>
      <p class="small">CSV UTF-8 com dia em AAAA-MM-DD e nav_cent em centavos. Limite de 3,5 MB.</p>`;
  const controls=`<section class="compareTools"><p>Estudo A · ${h(titleOf(a))} · ${h(source(a.origem))} · ${short(a.id)}</p>
    ${s.pending?"":tools}${!pair&&!s.pending?calendarAction(s):""}</section>`;
  if(!d) return controls;
  let html="";
  if(csvOnly) html="<h2>Somente saldos</h2><p>O CSV permite confrontar os campos informados. A causa de uma divergência exige o livro de operações.</p>";
  if(b&&!csvOnly) {
    const line=(e,name)=>{
      const r=e.resumo;
      return row([h(name),n(r.sessoes,0),cent(r.final_cent),pct(r.retorno),h(r.referencia),refOK(e)?`<b class="${color(r.excesso_pp)}">${pp(r.excesso_pp)}</b>`:"Pendente"]);
    };
    const names=pair?[a,b].map(e=>e.origem.perfil==="ltn"?"Completa":"Alternativa"):[titleOf(a),titleOf(b)];
    html+=`${pair?`<p class="lead">${h(d.explicacao.split(". ")[0])}. O excesso sobre o CDI passou de <b>${pp(a.resumo.excesso_pp)}</b> para <b>${pp(b.resumo.excesso_pp)}</b></p>`:""}
      ${chartMarkup("A · "+names[0],"B · "+names[1],true)}
      ${table(["Agenda ou estudo","Sessões","Patrimônio final","Retorno","Referência","Excesso"],[line(a,"A · "+names[0]),line(b,"B · "+names[1])])}
      <div class="between"><p>Estudo B · ${h(source(b.origem))} · ${short(b.id)}</p>${btn("second","Abrir segundo estudo "+icon("arrow"),"link")}</div>`;
  }
  if(d.final) html+=check(csvOnly?"Impacto final · CSV menos A":"Impacto final · B menos A",dt(d.final.dia)+" · "+cent(d.final.antes_cent)+" → "+cent(d.final.depois_cent),`<b class="${color(d.final.impacto_cent)}">${cent(d.final.impacto_cent)}</b>`);
  if(d.primeiro_nav) {
    const x=d.primeiro_nav;
    html+=check("Primeira divergência de patrimônio",dt(x.dia)+" · "+cent(x.antes_cent)+" → "+cent(x.depois_cent),cent(x.impacto_cent));
    if(a.memoria.saldos.some(z=>z.dia===x.dia)) html+=btn("day","Investigar em A "+icon("arrow"),"link",x.dia);
  }
  if(pair) {
    const groups={completo:"Nenhuma",agenda:"Só a agenda de decisão",observacoes:"Só as observações do sinal",ambos:"Ambas as grades"};
    const reading=d.leitura||{};
    html+=`<h2>Qual mudança explica a diferença?</h2><p>${h(d.explicacao)}</p>
      <p class="small">Recontagem independente em Python. Os impactos abaixo sempre usam a agenda completa como base.</p>
      ${table(["Remoção de datas","Patrimônio","Impacto","Excesso vs. CDI","Variação do excesso","Negócios"],Object.entries(groups).map(([k,label])=>{
        const g=d.vinculo.grades[k];
        return row([label,cent(g.fim_cent),cent(reading[k]?.impacto_cent),pp(g.excesso_pp),pp(reading[k]?.variacao_pp),n(g.negocios,0)]);
      }))}${link("Ver outros testes","risks")}`;
  }
  html+=`<h2>${d.equivalencia_integral?"Equivalência integral":d.comuns_iguais||d.coincide?"Os campos comparáveis coincidem":"Diferenças identificadas"}</h2>
    <p>${h(d.nota)}</p>${check(d.parcial?"Cobertura parcial":"Comparação de campos",n(d.comuns,0)+" saldos comuns · "+n(d.economicas,0)+" diferenças econômicas · "+n(d.estruturais,0)+" estruturais")}
    ${d.lacunas?.length?table(["Camada","Data","Sequência","Campo ausente","Lado"],d.lacunas.slice(0,10).map(x=>row([h(x.camada),dt(x.dia),h(x.seq??"—"),h(x.campo),h(x.lado)]))):h(d.fora_escopo?.join(", "))}
    ${table(["Camada","Primeira data","Campo","Sequência","Econômicas","Estruturais","Primeiro campo econômico"],Object.entries(d.camadas).map(([k,v])=>row([
      h(k),dt(v.primeira?.dia),h(v.primeira?.campo||"—"),h(v.primeira?.seq??"—"),n(v.economicas,0),n(v.estruturais,0),h(v.primeira_economica?.campo||"—")
    ])))}${details("Valores antes e depois",d)}`;
  return html+(!cfg.offline?btn("pair",icon("chat")+" Perguntar sobre esta comparação","outline"):"")+controls;
}
