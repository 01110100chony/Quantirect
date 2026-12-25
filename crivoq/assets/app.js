const offline=cfg.offline, db=cfg.registros||{};
const slots=new Map(Object.entries(db.canonicos||{}).map(([k,v])=>[k,JSON.parse(v)]));
const tabs={talk:"Conversa", result:"Resultado", book:"Operações", risks:"Adversário", proof:"Evidências"};
const views={result:resultView,book:operations,risks,proof,compare:comparison};
const labels={ltn:"LTN",tesouro:"Tesouro Direto",acoes:"Ações"};
const catalog={ciclo:"Ciclo · LTN",filtrada:"Ciclo · agenda alternativa",premio:"Prêmio · LTN",
  momentum:"Momentum · Ações",itr:"ITR e recebíveis",piloto:"B3 e CVM · maio de 2024",
  dois35:"2 papéis · teto de 35%",dois40:"2 papéis · teto de 40%",oito35:"8 papéis · teto de 35%",oito40:"8 papéis · teto de 40%"};
const mobile=matchMedia("(max-width: 850px)");
let available=null, sequence=0, historyRows=[], historyRequest=0, navigation=0;
const sessions=new Map();
function fresh() {
  return {id:++sequence,tab:"talk",back:"result",key:"",draft:"",cursor:[0,0],messages:[],scroll:{},
    plan:null,lastPlan:null,p:null,study:null,months:0,day:"",expanded:{},lean:available===true,
    flags:{filtrar:false,dois:false},pending:"",request:0,report:null,other:null,variant:false};
}
let session=fresh();
function titleOf(e) {
  const p=e.proposta;
  const t=p.titulo;
  if(e.origem.perfil==="ltn_filtrada") return t+" · agenda alternativa";
  if(e.origem.perfil==="documento") return "ITR · CVM";
  if(e.origem.classe==="SINTETICO" && p.pai)
    return t+" · "+e.plano.politicas.universo.length+" papéis · "+pb(e.plano.politicas.limite_pb);
  return t+" · "+(labels[p.mercado]||p.mercado);
}
function title(s) {
  if(s.key) return catalog[s.key]||titleOf(s.study);
  if(s.study) return titleOf(s.study);
  if(s.plan) return titleOf({proposta:s.p,plano:s.plan,origem:s.plan.dados.origem});
  return s.p?.titulo || (s.pending?"Nova hipótese":"Rascunho");
}
function message(content,user=false) {
  return `<article class="chat ${user?"user":"assistant"}">${user?"":`<strong class="signature">${icon("wave",21)}Quantirect</strong>`}${content}</article>`;
}
function savedAction(s) {
  return offline&&db.consultas?.[s.key]?btn("offlineAnswer",icon("chat")+" Ler consulta salva","link"):"";
}
function studyMessage(s) {
  const e=s.study,r=e.resumo;
  return message(`<p>A carteira fechou em <b>${cent(r.final_cent)}</b> após ${n(r.sessoes,0)} sessões. ${refOK(e)?h(r.referencia)+" terminou em "+cent(r.referencia_cent)+".":""}</p>
    ${situacao(e)}<div class="actions">${link("Ver resultado","result")}${calendarAction(s)}${savedAction(s)}</div>`);
}
function closing(a) {
  return a.encerramento==="LIQUIDAR"?"Liquidação na última sessão.":a.encerramento==="MARCAR_E_MANTER_PENDENCIAS"?
    "Última marca disponível, com posições, direitos e tentativas pendentes preservados.":a.encerramento;
}
function rule(plan) {
  const p=plan.proposta,a=plan.politicas,j=a.janela;
  return `<h3>Regra compilada · ${p.mercado==="acoes"?"QuantB3":"Crivo"}</h3><pre>${h(p.codigo)}</pre>
    <ul>${p.premissas.map(v=>`<li>${h(v)}</li>`).join("")}</ul>
    ${check("Corte",a.corte)}${check("Encerramento",closing(a))}
    ${check("Histórico",j.janela_formula+" observações · "+a.aquecimento+" sessões anteriores · "+j.aquecimento_na_carteira+" sessões na carteira")}
    ${check("Origem",plan.dados.origem.nota)}${check("Plano",plan.id)}
    ${details("Plano integral, fontes e identificadores",plan)}`;
}
function review(s) {
  const plan=s.plan, p=s.p, a=plan.politicas,o=plan.dados.origem,eq=p.mercado==="acoes";
  const assets=eq?a.universo.join(", "):a.universo.length+" vencimentos";
  const policy=eq?"Abertura seguinte":"Preço unitário da sessão";
  const agenda={daily:"Diária",monthly:"Mensal",weekly:"Semanal"}[a.agenda]||"A cada "+a.agenda+" pregões";
  let adjust="";
  if(p.perfil==="acoes") adjust=btn("universo",s.flags.dois?"Usar os oito papéis":"Restringir a SIMA3 e SIMB3","link");
  if(p.mercado==="ltn"&&!s.base) adjust=btn("agenda",s.flags.filtrar?"Restaurar calendário completo":"Testar sem 14 datas","link");
  const cells=[
    ["Base",source(o)+" · "+o.fonte+" · "+assets],
    ["Período",a.periodo.map(dt).join(" a ")+" · "+n(a.janela.sessoes_avaliadas,0)+" sessões"],
    ["Capital e referência",cent(a.capital_cent)+" · "+a.referencia],
    ["Limite",pb(a.limite_pb)+(eq?" por código · saldo em caixa":" · caixa remunerado pelo "+a.caixa)],
    ["Revisão",agenda+" · sinal com "+a.janela.atraso+" sessões de atraso"],
    ["Execução",policy+" · "+a.custo_pb+" pb por lado"+(eq?" · deslizamento de "+a.deslizamento_pb+" pb":"")]
  ];
  const changes=(p.mudancas||[]).map(z=>[z.campo,z.antes+" → "+z.depois]);
  const old=s.lastPlan;
  if(old && old.id!==plan.id) {
    if(old.dados.id!==plan.dados.id) changes.push(["Recorte",s.flags.filtrar?"14 datas removidas da agenda e do sinal":assets+" · "+o.fonte]);
    if(!changes.length && old.proposta.codigo!==p.codigo) changes.push(["Regra","DSL revisada · "+short(old.id)+" → "+short(plan.id)]);
  }
  const list=items=>items.map(([k,v])=>`<dt>${h(k)}</dt><dd>${h(v)}</dd>`).join("");
  return `<section class="plan">
    <div class="between"><h2>Plano da simulação</h2>${btn("rule",icon("code")+" Ver regra","quiet")}</div>
    ${changes.length?`<dl class="terms pos">${list(changes)}</dl>`:""}
    <dl class="terms">${list(cells)}</dl>
    <div class="between">${adjust}${btn("planInfo","Premissas · "+short(plan.id),"quiet")}</div>
    <div class="confirmbar">
      <label><input id="lean" type="checkbox" ${s.lean?"checked":""}><span>${leanText(s,true)}</span></label>
      ${btn("edit","Editar","quiet")}${btn("run","Confirmar e simular "+icon("arrow"),"solid",plan.id)}
    </div>
  </section>`;
}
function leanText(s,full=false) {
  if(available===null) return "Lean · estado pendente";
  if(!available) return full?"Lean indisponível · conferência pendente":"Lean indisponível";
  return s.lean?"Lean 4":"Sem Lean";
}
function renderTalk(s) {
  const empty=!s.messages.length;
  if(!empty && !$("welcome").hidden && !reduced.matches && !paused) {
    const canvas=$("landscape").querySelector("canvas");
    if(canvas?.animate && canvas.clientWidth) {
      const rect=canvas.getBoundingClientRect();
      disposeScene();
      canvas.className="depart";
      Object.assign(canvas.style,{left:rect.left+"px",top:rect.top+"px",width:rect.width+"px",height:rect.height+"px"});
      document.body.append(canvas);
      const fade=canvas.animate([{opacity:.8},{opacity:0}],{duration:165,easing:"ease-out"});
      fade.onfinish=fade.oncancel=()=>canvas.remove();
    }
  }
  $("welcome").hidden=!empty;
  $("talk").innerHTML=s.messages.join("");
  let extra="";
  if(s.pending) extra=`<div class="pending" role="status"><span id="pending">${icon("wave",24)}</span>${h(s.pending)}</div>`;
  else if(s.plan) extra=review(s);
  else if(s.p&&!s.study&&!s.editing) {
    if(s.p.pendente_teto) extra=`<div class="actions">${[35,40].map(v=>btn("teto",v+"% e saldo em caixa","outline",v)).join("")}</div><p class="small">Você também pode enviar outro limite e a política de caixa.</p>`;
    else if(s.p.estado!=="PRONTA") extra=btn("ideas","Ver exemplos suportados","outline");
  }
  if(s.base) extra+=btn("parent","Voltar ao estudo original","link");
  if(s.error) extra+=`<p role="alert" class="neg">${h(s.error)}</p>`;
  $("review").innerHTML=extra;
  $("form").hidden=offline;
  $("text").placeholder=s.study?(s.variant?"Descreva a mudança na regra…":"Pergunte sobre este estudo…"):empty?"Descreva a hipótese que você quer testar…":"Escreva sua resposta ou ajuste a regra…";
  if($("text").value!==s.draft) $("text").value=s.draft;
  $("text").setSelectionRange(...s.cursor);
  $("tools").innerHTML=s.study?(s.variant?btn("variant","Voltar às perguntas","quiet"):
    btn("session",icon("calendar")+" Consultar sessão","quiet")+btn("variant",icon("pen")+" Criar variante","quiet")):
    btn("params",icon("sliders")+" Parâmetros","quiet")+btn("lean",icon("shield")+h(leanText(s)),"quiet");
  $("fast").innerHTML=offline?"":empty?`<div class="suggestions">${[0,4,10].map((i,k)=>
    btn("prompt",icon(["chart","wave","file"][k])+`<span>${h(cfg.exemplos[i].texto)}</span>`+icon("edit",15),"suggest",i)).join("")}
      ${btn("ideas","Todos os exemplos "+icon("arrow",15),"quiet","", "Todos os exemplos")}</div>`:"";
  resizeField();
}
function rail() {
  const items=[...sessions.values()].reverse().filter(s=>s.study||s.draft||s.messages.length);
  const ids=new Set(items.map(s=>s.study?.id));
  const entry=(action,value,text,current=false)=>btn(action,icon("chat",16)+`<span>${h(text)}</span>`,current?"current":"",value,text);
  const list=items.map(s=>entry("resume",s.id,!s.messages.length?s.draft.slice(0,55):title(s),session===s));
  for(const x of historyRows) if(!ids.has(x.id)) {
    const duplicate=historyRows.some(y=>y.id!==x.id&&y.titulo===x.titulo);
    list.push(entry("open",x.key||x.id,x.titulo+(duplicate?" · "+x.id.slice(0,7):"")));
  }
  $("recent").innerHTML=list.length?"<small>Recentes</small>"+list.slice(0,6).join(""):"";
}
async function history() {
  if(offline) {
    const keys=["ciclo","filtrada","premio","momentum","itr","piloto","dois35","dois40","oito35","oito40"];
    historyRows=[...slots].map(([key,e])=>({key,id:e.id,titulo:catalog[key]||titleOf(e),classe:e.origem.classe,final_cent:e.resumo.final_cent,fonte:e.origem.fonte}))
      .sort((a,b)=>keys.indexOf(a.key)-keys.indexOf(b.key));
  } else {
    const id=++historyRequest;
    const result=await api("historico");
    if(id===historyRequest) historyRows=result.estudos;
  }
  rail();
}
function showList(kind) {
  const other=kind==="other";
  const search=$("query");
  const fold=x=>x.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
  const needle=fold(search.value.trim());
  const matches=historyRows.filter(x=>(!other||x.id!==session.study?.id)&&
    fold([x.titulo,source(x),x.classe,x.fonte,x.id].join(" ")).includes(needle));
  const draft=[...sessions.values()].filter(s=>!s.study&&(s.messages.length||s.draft)&&fold(title(s)+" "+s.draft).includes(needle));
  const drafts=other||kind==="base"?"":draft.map(s=>btn("resume",`<b>${h(title(s))}</b><small>Em edição · ${h(s.draft.slice(0,64))}</small>`,"listItem",s.id)).join("");
  $("matches").innerHTML=drafts+matches.map(x=>btn(other?"other":kind==="base"?"base":"open",
    `<b>${h(x.titulo)}</b><small>${h(source(x))} · ${cent(x.final_cent)} · ${short(x.id)}</small>`,"listItem",x.key||x.id)).join("")||
    `<p>${needle?"Nenhum resultado para essa busca.":other?"Nenhum outro estudo registrado.":"Nenhum estudo registrado. Confirme uma hipótese para iniciar o acervo."}</p>`;
}
async function library(kind) {
  modal(kind==="other"?"Comparar com outro estudo":kind==="base"?"Escolha o estudo de base":kind==="search"?"Buscar":"Estudos",
    '<input type="search" id="query" aria-label="Buscar estudos" placeholder="Título, origem ou ID"><div id="matches"></div>');
  const query=$("query");
  query.oninput=()=>showList(kind);
  query.focus();
  showList(kind);
  await history();
  if($("query")===query) showList(kind);
}
function draw(s=session) {
  if(s!==session) return;
  chartObserver?.disconnect();
  $("send").disabled=!!s.pending;
  $("text").readOnly=!!s.pending;
  const e=s.study, compare=s.tab==="compare", talk=s.tab==="talk", started=s.messages.length>0;
  $("area").textContent=compare?"Comparar":"Pesquisa";
  $("workspace").classList.toggle("empty",!started);
  $("conversation").hidden=!talk;
  $("body").hidden=talk;
  $("motion").hidden=started&&!s.pending;
  $("head").innerHTML=started?`<div class="between title"><h1>${compare?(verifiedPair(s)?"Comparar agendas":"Comparar estudos"):h(title(s))}</h1>
    <div class="actions">${compare?btn("back",icon("back")+" Voltar ao estudo","quiet"):
      e?btn("rule",icon("code")+'<span>Regra</span>',"tool","","Ver regra")+
        btn("export",icon("save")+'<span>Exportar</span>',"tool outline","",offline?"Exportar JSON":"Exportar ZIP"):""}</div></div>
    ${e&&!compare?`<div class="metadata"><span>${h(source(e.origem))} · ${h(e.origem.fonte)} · ${n(e.resumo.sessoes,0)} sessões</span>
      <details><summary>${h(e.apresentacao.geral)}</summary>${situacao(e)}</details></div>`:""}`:"";
  $("tabs").innerHTML=started&&!compare?Object.entries(tabs).filter(([key])=>e||key==="talk").map(([key,name])=>
    `<button data-a="tab" data-v="${key}" ${s.tab===key?'aria-current="page"':""}>${name}</button>`).join("")+
    (e?btn("compare","Comparar","tabExtra")+(!offline&&["ltn","acoes"].includes(e.memoria.mercado)?btn("asof","AsOf Lab"):""):""):"";
  $("tabs").querySelector("[aria-current]")?.scrollIntoView({block:"nearest",inline:"nearest"});
  if(talk) {
    $("body").replaceChildren();
    renderTalk(s);
  } else {
    $("talk").replaceChildren();
    $("review").replaceChildren();
    $("body").innerHTML=views[s.tab](s);
    for(const detail of $("body").querySelectorAll("details")){
      if(s.expanded[s.tab]?.includes(detail.firstElementChild.textContent)) detail.open=true;
    }
    if(s.pending) $("body").insertAdjacentHTML("afterbegin",`<div class="pending" role="status"><span id="pending">${icon("wave")}</span>${h(s.pending)}</div>`);
    if(s.error) $("body").insertAdjacentHTML("afterbegin",`<p class="neg" role="alert">${h(s.error)}</p>`);
    if($("plot")) drawChart(s,compare);
    for(const b of $("body").querySelectorAll(".ranges button")) b.setAttribute("aria-pressed",b.classList.contains("active"));
  }
  rail();
  scene();
}
function remember(s) {
  s.scroll[s.tab]=window.scrollY;
  s.expanded[s.tab]=Array.from($("body").querySelectorAll("details[open]>summary"),el=>el.textContent);
  if(s.tab==="talk") s.cursor=[$("text").selectionStart,$("text").selectionEnd];
}
function visit(tab,reset=false) {
  const s=session;
  remember(s);
  if(tab==="compare"&&s.tab!==tab) s.back=s.tab;
  s.tab=tab;
  draw();
  window.scrollTo(0,reset?0:s.scroll[tab]||0);
  $("tabs").querySelector("[aria-current]")?.focus({preventScroll:true});
}
function resizeField() {
  const field=$("text");
  field.style.height="auto";
  field.style.height=field.scrollHeight+"px";
}
function fill(text) {
  if(session.pending||offline) return;
  session.draft=text;
  session.cursor=[text.length,text.length];
  if(session.tab!=="talk") visit("talk");
  const field=$("text");
  field.value=text;
  field.focus();
  field.setSelectionRange(text.length,text.length);
  resizeField();
  $("form").scrollIntoView({block:"nearest"});
}
function invalidate(s) {
  if(!s.plan) return;
  s.lastPlan=s.plan;
  s.plan=null;
  s.editing=true;
  $("review").innerHTML='<p class="small">Plano em edição. Envie a alteração para revisar antes de simular.</p>';
}
function switchTo(next) {
  navigation++;
  const prev=session;
  remember(prev);
  if(prev.pending) {
    prev.request++;
    prev.pending="";
    prev.error=prev.executing?"A execução pode ter terminado. Consulte Estudos antes de repetir.":"Solicitação interrompida nesta conversa. Revise e envie novamente.";
    prev.executing=false;
  }
  if(!prev.messages.length&&!prev.draft) sessions.delete(prev.id);
  session=next;
  sessions.delete(next.id);
  sessions.set(next.id,next);
  draw();
  window.scrollTo(0,next.scroll[next.tab]||0);
  if(next.tab==="talk" && next.draft) {
    $("text").focus({preventScroll:true});
    $("text").setSelectionRange(...next.cursor);
  }
}
function attach(s,e,key="") {
  s.study=e; s.p=e.proposta; s.key=key; s.tab="result"; s.plan=null;
  s.flags={filtrar:e.origem.perfil==="ltn_filtrada",dois:e.origem.classe==="SINTETICO"&&e.plano.politicas.universo.length===2};
  if(!s.messages.length) s.messages.push(message(h(e.proposta.pedido),true));
  s.messages.push(studyMessage(s));
}
async function openStudy(value,compare=false) {
  const ticket=++navigation;
  const e=offline?slots.get(value):await api("estudo?id="+encodeURIComponent(value));
  if(ticket!==navigation) return;
  if(!e||(!offline&&e.id!==value)) throw Error("O estudo recuperado diverge da seleção.");
  const s=[...sessions.values()].find(x=>x.study?.id===e.id)||fresh();
  if(!s.study) attach(s,e,offline?value:"");
  s.tab="result";
  s.scroll.result=0;
  switchTo(s);
  if(compare) showComparison();
}

// O contexto de interpretação (proposta), a autorização (plano) e o alvo de
// leitura (estudo + memória) têm ciclos de vida distintos.
async function request(s,label,work) {
  if(s.pending||s!==session) return;
  const ticket=++s.request;
  const current=()=>session===s&&s.request===ticket;
  s.error="";
  s.pending=label;
  draw();
  if(s.tab==="talk") $("review").scrollIntoView({block:"nearest"});
  try {
    await work(current);
  } catch(error) {
    if(current()) s.error=(error instanceof TypeError?"Falha de conexão com o painel local. Confira se o servidor está ativo.":error.message)+(s.executing?" A execução pode ter sido registrada. Consulte Estudos antes de tentar novamente.":"");
  } finally {
    if(current()){
      s.pending="";
      s.executing=false;
      draw();
      if(s.tab==="talk") {
        const target=s.plan?$("review"):$("form");
        target.scrollIntoView({block:"nearest"});
        if(s.error || !s.plan) $("text").focus({preventScroll:true});
      } else window.scrollTo(0,0);
    }
  }
}
function clearDraft(s) { s.draft="";s.cursor=[0,0]; }
function variant(s,calendar=false) {
  const child=fresh();
  child.base=s;
  child.p=s.p;
  child.lastPlan=s.study.plano;
  child.flags={...s.flags};
  child.lean=s.lean;
  child.calendar=calendar;
  child.messages.push(message("Variante de "+h(title(s))+" · "+short(s.study.id)));
  switchTo(child);
  return child;
}
async function propose(s,text,flags=s.flags,replan=false) {
  if(!text.trim()||offline||s.pending) return;
  const context=replan?s.p?.pai:s.p?.id;
  invalidate(s);
  s.editing=true;
  const adjustment=s.flags.dois!==flags.dois
    ? (flags.dois?"Restringir a SIMA3 e SIMB3":"Usar os oito papéis")
    : (flags.filtrar?"Retirar 14 datas da agenda e do sinal":"Restaurar a agenda completa");
  s.messages.push(message(h(replan?adjustment:text),true));
  const payload={texto:text.trim(),...flags};
  if(context) payload.contexto=context;
  await request(s,"Interpretando a hipótese…",async current=>{
    const {proposta:p,plano:plan}=await api("propor",payload);
    if(!current()) return;
    if((p.estado==="PRONTA")!==!!plan || (plan&&plan.proposta.id!==p.id))
      throw Error("A proposta e o plano não correspondem. Revise o pedido.");
    s.plan=plan;s.p=p;s.editing=false;
    s.flags={filtrar:flags.filtrar&&p.mercado==="ltn",dois:flags.dois&&p.perfil==="acoes"};
    if(p.estado!=="RECUSADA") clearDraft(s);
    else { s.draft=text; s.cursor=[text.length,text.length]; }
    s.messages.push(message((p.estado==="RECUSADA"?"<b>Pedido recusado</b>":"")+`<p>${h(p.resposta)}</p>`));
  });
}
function parseDay(text) {
  const m=text.match(/\b(\d\d)\/(\d\d)\/(\d{4})\b/);
  return m?m[3]+"-"+m[2]+"-"+m[1]:text.match(/\b\d{4}-\d\d-\d\d\b/)?.[0];
}
function sessionLinks(day) {
  return `<div class="actions">${btn("day","Ver operações de "+dt(day)+icon("arrow"),"link",day)}
    ${btn("trace","Ver evidência","link",day)}${link("Voltar à curva","result")}</div>`;
}
async function consult(s,text) {
  const e=s.study;
  s.messages.push(message(h(text),true));
  await request(s,"Consultando o estudo…",async current=>{
    const q=await api("consultar",{id:e.id,texto:text});
    if(!current()) return;
    if(q.estudo!==e.id||q.memoria!==e.economia) throw Error("A resposta não pertence ao estudo e à memória abertos.");
    const day=parseDay(text);
    const valid=day&&e.memoria.saldos.some(x=>x.dia===day);
    if(valid) {
      s.scroll.result=0;
      s.day=day;
      if(s.months) s.months=0;
    }
    s.messages.push(message(`<p>${h(q.resposta)}</p><small>Estudo ${short(e.id)}</small>${valid?sessionLinks(day):""}`));
    clearDraft(s);
  });
}
async function send() {
  const s=session, text=$("text").value.trim();
  if(!text||s.pending||offline) return;
  s.draft=$("text").value;
  remember(s);
  if(!s.study) return propose(s,text);
  if(s.variant || /^(teste|simule|troque|mude|use|altere|ajuste|selecione|estrategia|strategy|escolha|explore|rode)\b/i.test(text)) {
    s.variant=false;
    clearDraft(s);
    const child=variant(s);
    child.draft=text;
    return propose(child,text);
  }
  return consult(s,text);
}
async function run(s,id) {
  if(!s.plan || s.plan.id!==id || s.pending || s.draft || s.tab!=="talk") return;
  const lean=$("lean").checked;
  s.lean=lean;
  s.plan=null;
  s.executing=true;
  await request(s,"Calculando a carteira e conferindo o livro…",async current=>{
    const e=await api("executar",{confirmado:id,lean});
    history().catch(()=>{});
    if(!current()) return;
    if(e.plano?.id!==id) throw Error("O estudo recebido diverge do plano confirmado.");
    attach(s,e);
    s.executing=false;
  });
  if(s.study && session===s && s.calendar) {
    const base=s.base;
    switchTo(base);
    await compareWith(base,s.study.id,s.study);
  }
}
function selectDay(day,tab="book") {
  session.day=day;
  visit(tab,true);
}
function prepareQuestion(day) {
  const s=session;
  if(!s.study || s.pending || offline) return;
  s.day=day;s.variant=false;
  const text="Por que em "+dt(day)+"?";
  if(s.draft && s.draft!==text) {
    modal("Usar a pergunta da sessão?",`<p>Seu rascunho será substituído por “${h(text)}”.</p>${btn("replace","Substituir rascunho","solid",day)}`);
  } else fill(text);
}
function startCalendar(s) {
  if(offline) {
    s.other=slots.get("filtrada");
    s.report={...db.comparacao,leitura:db.leitura};
    if(!verifiedPair(s)) {s.other=s.report=null;throw Error("Par de calendários sem vínculo.");}
    visit("compare",true);
    return;
  }
  if(verifiedPair(s)) return visit("compare",true);
  const child=variant(s,true);
  return propose(child,s.p.pedido,{filtrar:true,dois:false},true);
}
function showComparison() {
  if(offline && session.key!=="ciclo") return openStudy("ciclo",true);
  if(!session.study) return library("base");
  if(offline) return startCalendar(session);
  visit("compare",true);
}
async function compareWith(s,id,other=null,file=null) {
  if(s.pending) return;
  s.report=s.other=null;
  s.expanded.compare=[];
  s.compareDay="";s.seenPair=false;
  s.tab="compare";
  const a=s.study;
  await request(s,"Comparando os registros…",async current=>{
    if(file&&file.size>3500000) throw Error("Use um CSV de até 3,5 MB.");
    const b=file?null:other||await api("estudo?id="+encodeURIComponent(id));
    if(!current()) return;
    const d=await api("comparar",file?{id:a.id,csv:await file.text()}:{id:a.id,outro:id});
    if(!current()) return;
    if(d.estudo!==a.id || (file ? d.modo!=="SOMENTE_SALDOS" : b.id!==id||d.segundo!==id))
      throw Error("A comparação diverge da seleção.");
    s.report=d;s.other=b;
  });
}
function examples() {
  modal("Exemplos",cfg.exemplos.map((e,i)=>btn("prompt",`<b>${h(i===11?"Volatilidade mínima":e.titulo)} · ${h(labels[e.mercado])}</b><small>${h(e.texto)}</small>`,"listItem",i)).join(""));
}
function help() {
  const text=offline?
    "Estudos pré-calculados com consultas salvas. O arquivo funciona sem rede. Para testar uma regra própria, abra o terminal na pasta do Quantirect com Python 3.11 ou mais recente.":
    "A interpretação local usa português controlado e a DSL de cada mercado. Não há modelo generativo conectado. Use Enter para enviar e Shift + Enter para quebrar a linha. Ctrl K busca um estudo.";
  modal(offline?"Demonstração offline":"Pesquisa local",`<p>${text}</p>${offline?'<pre>python -m quantirect painel</pre>'+btn("copy","Copiar comando","outline"):
    btn("ideas","Explorar exemplos","outline")}
    <h3>Conferência</h3><p>Lean verifica propriedades do modelo e da execução. A aprovação econômica é uma questão separada. Os estudos ficam no diário local. Rascunhos e mensagens adicionais duram até fechar ou recarregar a página.</p>
    ${details("Licenças das fontes",$("licencas").content.textContent)}`);
}
function toggleRail(force) {
  if(mobile.matches) {
    const open=force??!document.body.classList.contains("drawer");
    document.body.classList.toggle("drawer",open);
    $("main").inert=open;
    $("rail").inert=!open;
    $("shade").hidden=!open;
    $("toggle").setAttribute("aria-expanded",open);
    if(open) $("rail").querySelector("button").focus();else $("toggle").focus({preventScroll:true});
  } else {
    document.body.classList.toggle("collapsed");
    $("toggle").setAttribute("aria-expanded",!document.body.classList.contains("collapsed"));
  }
}
function layout() {
  document.body.classList.remove("drawer","collapsed");
  $("rail").inert=mobile.matches;
  $("main").inert=false;
  $("shade").hidden=true;
  $("toggle").setAttribute("aria-expanded",!mobile.matches);
}

async function act(button) {
  const {a,v}=button.dataset,s=session;
  if(a!=="rail"&&document.body.classList.contains("drawer")) toggleRail(false);
  const close=()=>{if($("dialog").open)$("dialog").close()};
  if(s.pending && !["rail","close","motion","help","history","search","open","resume","new","tab"].includes(a)) return;
  switch(a) {
    case "rail": return toggleRail();
    case "motion": return toggleMotion();
    case "new":
      close();
      if(offline) return help();
      switchTo(fresh()); $("text").focus({preventScroll:true}); return;
    case "help": return help();
    case "copy":
      try {await navigator.clipboard.writeText("python -m quantirect painel");button.textContent="Comando copiado";}
      catch {const range=document.createRange();range.selectNodeContents($("modal").querySelector("pre"));getSelection().removeAllRanges();getSelection().addRange(range);button.textContent="Use Ctrl C para copiar";}
      return;
    case "search": case "history": return library(a);
    case "open": case "base": close();return openStudy(v,a==="base");
    case "resume": close();return switchTo(sessions.get(+v));
    case "close": return close();
    case "ideas": return examples();
    case "prompt":
      close();
      if(s.messages.length||s.draft) switchTo(fresh());
      return fill(cfg.exemplos[+v].texto);
    case "params":
      if(s.plan) return modal("Parâmetros do plano",rule(s.plan));
      return modal("Parâmetros",`<p>Inclua os parâmetros no pedido ou cole uma regra completa. O plano mostra os valores interpretados antes da confirmação.</p>
        ${check("LTN","Alvo, limite, intervalo, atraso e custo em pontos-base.")}
        ${check("Ações","Universo, janela, frequência, teto por ação e destino do saldo.")}
        ${check("Correção","Depois da proposta, experimente “Troque o custo para 8 pb”.")}
        ${btn("ideas","Escolher exemplo","outline")}`);
    case "lean": return modal("Verificação formal",`<p>${available?"Lean e Lake detectados. A confirmação solicitará a conferência se a opção estiver marcada.":"Lean e Lake não foram detectados juntos. A verificação ficará pendente. O painel local permite explorar o estudo."}</p>
      <label><input type="checkbox" id="preferLean" ${s.lean?"checked":""}> Solicitar Lean na simulação</label>`);
    case "planInfo": case "rule": return modal("Regra e premissas",rule(s.plan||s.study.plano));
    case "teto": return propose(s,v+"% e saldo em caixa");
    case "edit":
      invalidate(s);
      return fill(s.p.codigo);
    case "universo": case "agenda": {
      const flags={...s.flags};
      const field=a==="agenda"?"filtrar":"dois";
      flags[field]=!flags[field];
      return propose(s,s.p.pedido,flags,true);
    }
    case "run": return run(s,v);
    case "parent": return switchTo(s.base);
    case "tab": if(s.study||v==="talk") return visit(v); return;
    case "back": return visit(s.back);
    case "span":
      s.months=+v;
      if(s.months) s.day="";
      draw();
      $("body").querySelector(".ranges .active")?.focus({preventScroll:true});
      return;
    case "calendar": return startCalendar(s);
    case "compare": return showComparison();
    case "selectother": return library("other");
    case "other": close();return compareWith(s,v);
    case "second": return openStudy(offline?"filtrada":s.other.id);
    case "csv": return csv(s.study);
    case "export": return exportStudy(s.study,s.key);
    case "variant": s.variant=!s.variant;draw();$("text").focus();return;
    case "session": {
      const m=s.study.memoria;
      const value=s.day||s.study.sinal?.dia||m.saldos.at(-1).dia;
      return modal("Consultar sessão",`<label>Data de fechamento<input type="date" id="pick" min="${h(m.saldos[0].dia)}" max="${h(m.saldos.at(-1).dia)}" value="${h(value)}"></label>${btn("useDay","Preparar pergunta","solid")}`);
    }
    case "useDay": {
      const value=$("pick").value;
      if(!s.study.memoria.saldos.some(d=>d.dia===value)) throw Error("Não há fechamento nessa data. Selecione uma sessão no livro de operações.");
      close();return prepareQuestion(value);
    }
    case "replace": close();s.variant=false;return fill("Por que em "+dt(v)+"?");
    case "question": return prepareQuestion(v);
    case "day": return selectDay(v);
    case "trace": return selectDay(v,"proof");
    case "offlineAnswer": {
      const answer=db.consultas[s.key],day=parseDay(answer);
      if(!s.saved) {
        s.messages.push(message(`<p>${h(answer)}</p><small>Consulta registrada · ${short(s.study.id)}</small>${day?sessionLinks(day):""}`));
        s.saved=true;
      }
      visit("talk");
      $("talk").lastElementChild.scrollIntoView({block:"nearest"});
      return;
    }
    case "asof": return openLab(s);
    case "asof-baixar":
      if(lab?.report&&lab.study===s.study)
        download(new Blob([lab.report.texto],{type:"application/json"}),"Quantirect-AsOf-"+lab.report.obj.id.slice(0,12)+".json");
      return;
    case "asof-planejar": case "asof-executar": case "asof-inspecionar":
      return labRequest(a.slice(5),v,button);
  }
}
for(const el of document.querySelectorAll("[data-icon]")) el.insertAdjacentHTML("afterbegin",icon(el.dataset.icon,el.id==="send"?22:17));
const reportError=error=>notify(error.message||"Não foi possível concluir a solicitação.");
document.addEventListener("click",event=>{
  const b=event.target.closest("[data-a]");
  if(b) act(b).catch(reportError);
});
document.addEventListener("change",event=>{
  const el=event.target;
  if(el.id==="date") {selectDay(el.value);$("date").focus();}
  if(el.id==="file"&&el.files[0]) compareWith(session,"",null,el.files[0]).catch(reportError);
  if(el.id==="lean"||el.id==="preferLean") {
    session.lean=el.checked;
    if(el.id==="preferLean") { $("dialog").close(); renderTalk(session); }
    else {
      el.nextElementSibling.textContent=leanText(session,true);
      $("tools").querySelector('[data-a="lean"]').innerHTML=icon("shield")+h(leanText(session));
    }
  }
});
$("dialog").addEventListener("close",()=>{lab=null;});
$("shade").onclick=()=>toggleRail(false);
mobile.addEventListener("change",layout);
document.addEventListener("keydown",event=>{
  if(event.isComposing) return;
  if(event.key==="Escape" && document.body.classList.contains("drawer")) toggleRail(false);
  if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==="k"&&!$("dialog").open){
    event.preventDefault();
    if(document.body.classList.contains("drawer")) toggleRail(false);
    library("search").catch(reportError);
  }
});
$("form").onsubmit=e=>{e.preventDefault();send().catch(reportError)};
$("text").onkeydown=e=>{
  if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();send().catch(reportError);}
};
$("text").oninput=()=>{
  invalidate(session);
  session.draft=$("text").value;
  resizeField();
};
$("mode").innerHTML=icon(offline?"library":"cube")+ (offline?"Demonstração offline":"Português local");
layout();
if(offline) {
  $("rail").querySelector(".create").innerHTML=icon("play")+" Iniciar localmente";
  $("form").removeAttribute("action");
  history().catch(reportError);
  openStudy(slots.has("ciclo")?"ciclo":slots.keys().next().value).catch(reportError);
} else {
  switchTo(session);
  history().catch(reportError);
  api("status").then(x=>{
    available=x.lean;
    for(const item of sessions.values()) if(!item.study) item.lean=available;
    if(session.tab==="talk"&&!session.pending) {
      const toggle=$("tools").querySelector('[data-a="lean"]');
      if(toggle) toggle.innerHTML=icon("shield")+h(leanText(session));
      if(session.plan) $("review").innerHTML=review(session);
    }
  }).catch(()=>notify("Status de Lean indisponível."));
}
