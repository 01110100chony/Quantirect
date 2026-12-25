"use strict";
const $ = (id) => document.getElementById(id),
  h = (v) =>
    String(v ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
const paths = {
  bolt: "M12 2l2.8 7.2L22 12l-7.2 2.8L12 22l-2.8-7.2L2 12l7.2-2.8z",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  price: "M4 19V5M4 19h16M7 13l4-5 3 3 6-7",
  doc: "M5 3h10l4 4v14H5zM9 12h6m-6 4h6M14 3v5h5",
  help: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20M9 9a3 3 0 1 1 4 3q-1 .6-1 2m0 3h.01",
  save: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  clock: "M3 12a9 9 0 1 0 2-6l-2 2m0-5v5h5m4-1v5l4 2",
  send: "M12 20V4m-6 6 6-6 6 6",
  check: "M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM8 12l3 3 5-6",
  stack: "M3 8l9-5 9 5-9 5zM3 12l9 5 9-5M3 16l9 5 9-5",
  bars: "M4 20v-9m5 9V5m5 15v-6m5 6V8",
  comp: "M5 7h15l-4-4m4 14H4l4 4",
  book: "M2 4q6-2 10 2 4-4 10-2v15q-6-2-10 2-4-4-10-2zM12 6v15",
  risk: "M2 12h5l3-8 4 16 3-8h5",
  view: "M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v5H3zM14 15h7v5h-7z",
};
const icon = (k, n = 16) =>
  '<svg width="' +
  n +
  '" height="' +
  n +
  '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
  paths[k] +
  '"/></svg>';
const btn = (a, txt, cls = "outline", v = "") =>
  `<button type="button" class="${cls}" data-a="${a}" data-v="${h(v)}">${txt}</button>`;
const chip = (t, a = "ask", v = t) => btn(a, h(t), "chip", v);
const n = (x, d = 2) =>
  Number(x).toLocaleString("pt-BR", {
    minimumFractionDigits: d,
    maximumFractionDigits: d,
  });
const cent = (x, d = 2) =>
  x == null ? "—" : (x < 0 ? "−" : "") + "R$ " + n(Math.abs(x) / 100, d);
const sign = (x, d = 2) => (x == null ? "—" : (x > 0 ? "+" : "") + n(x, d));
const pct = (x) => (x == null ? "—" : sign(x * 100) + "%");
const brdates = (x) =>
  String(x).replace(/\b\d{4}-\d{2}-\d{2}\b/g, (v) => dt(v));
const pp = (x) => (x == null ? "—" : sign(x) + " p.p.");
const dt = (x) => (/^\d{4}-\d{2}-\d{2}/.test(x) ? x.slice(0, 10).split("-").reverse().join("/") : "—");
const color = (x) => (x == null ? "" : x < 0 ? "neg" : "pos");
const labels = {
  ltn: "LTN",
  tesouro: "Tesouro Direto",
  acoes: "Ações",
  documento: "CVM",
  ltn_filtrada: "LTN · 14 datas removidas",
  cliente: "Base local",
  piloto: "Piloto B3",
};
const fontes = {
  SINTETICO: "Sintético",
  HISTORICO_DOCUMENTADO: "Histórico",
  MISTO: "Dados mistos",
  LOCAL_DESCONHECIDO: "Revisar origem",
};
const estados = {
  PASSOU: "Conferido",
  DETECTADA: "Detectada",
  FALHOU: "Falhou",
  ESCAPOU: "Escapou",
  INCONCLUSIVO: "Inconclusivo",
  NAO_EXECUTADO: "Não executado",
  CONFERIDA: "Conferida",
  REVISAR: "Revisar",
  CORTE_DA_REGRA: "Corte da regra",
};
const badge = (txt, cl = "") =>
  `<span class="badge ${cl}"><i class="dot"></i>${h(txt)}</span>`;
const status = (x) =>
  badge(
    estados[x] || x,
    ["PASSOU", "DETECTADA", "CONFERIDA"].includes(x)
      ? ""
      : ["FALHOU", "ESCAPOU"].includes(x)
        ? "red"
        : "gray",
  );
const card = (t, s, action, val, ico = "price", active = false) =>
  `<button class="option ${active ? "active" : ""}" data-a="${action}" data-v="${h(val)}"><i class="iconbox">${icon(ico, 18)}</i><span><b>${h(t)}</b><small>${h(s)}</small></span>${icon("arrow", 14)}</button>`;
const details = (t, val) =>
  `<details><summary>${h(t)}</summary><pre>${h(typeof val === "string" ? val : JSON.stringify(val, null, 2))}</pre></details>`;
const check = (t, d, tag = "") =>
  `<div class="check"><div><b>${h(t)}</b><small>${h(d)}</small></div>${tag}</div>`;
const table = (cols, rows) =>
  `<div class="scroll"><table><thead><tr>${cols.map((t) => "<th>" + h(t) + "</th>").join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
const row = (arr, attr = "") =>
  "<tr " + attr + ">" + arr.map((c) => "<td>" + c + "</td>").join("") + "</tr>";
const box = (t) => '<section class="box">' + t + "</section>";
const link = (t, k) => btn("tab", h(t) + " " + icon("arrow", 15), "link", k);
function notify(msg) {
  clearTimeout(timer);
  $("msg").textContent = msg;
  $("msg").hidden = false;
  timer = setTimeout(() => ($("msg").hidden = true), 5000);
}
function modal(t, content) {
  $("modalname").textContent = t;
  $("modal").innerHTML = content;
  if (!$("dialog").open) $("dialog").showModal();
  $("dialog").scrollTop = 0;
}
function closeModal() {
  $("dialog").close();
}
function download(b, name) {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(b);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1200);
}
async function exportarZip(estudo){
  const resposta=await fetch("/api/exportar?id="+encodeURIComponent(estudo.id));
  if(!resposta.ok){
    const erro=await resposta.json();
    throw Error(erro.erro||"Não foi possível emitir o dossiê deste estudo.");
  }
  const arquivo=await resposta.blob();
  if(arquivo.type!=="application/zip"||!arquivo.size)throw Error("Dossiê ausente ou com formato inválido.");
  download(arquivo,"Quantirect-"+estudo.id.slice(0,12)+".zip");
}
function csv() {
  let cols = ["dia", "nav_cent", "caixa_cent", "posicao_cent", "receber_cent"];
  let t =
    [cols, ...r.memoria.saldos.map((x) => cols.map((k) => x[k]))]
      .map((a) => a.join(","))
      .join("\n") + "\n";
  download(
    new Blob([t], { type: "text/csv" }),
    "saldos_" + r.id.slice(0, 8) + ".csv",
  );
}
function say(t, user = false) {
  let el = document.createElement("div");
  el.className = "chat" + (user ? " user" : "");
  el.innerHTML = user
    ? h(t)
    : '<div class="label">' + icon("bolt", 15) + " Quantirect</div>" + t;
  $("talk").appendChild(el);
  el.scrollIntoView({ block: "nearest" });
  $("talk").scrollTop = $("talk").scrollHeight;
  return el;
}
function lock(v) {
  busy = v;
  $("send").disabled = v;
  $("text").disabled = v;
  document
    .querySelectorAll("button[data-a=run]")
    .forEach((b) => (b.disabled = v));
}
function mobileMain() {
  if (window.innerWidth <= 820) $("main").scrollIntoView({ block: "start" });
  $("main").scrollTop = 0;
}
const off=cfg.offline, db=cfg.registros||{}, slots=db.canonicos ? Object.fromEntries(Object.entries(db.canonicos).map(([k,s])=>[k,JSON.parse(s)])) : db;
const catalog={
  ciclo:"Ciclo · LTN",
  filtrada:"Ciclo · agenda alternativa",
  premio:"Prêmio · LTN",
  momentum:"Momentum · ações",
  itr:"ITR e recebíveis",
  piloto:"B3 e CVM · maio de 2024",
  dois35:"2 papéis · teto de 35%",
  dois40:"2 papéis · teto de 40%",
  oito35:"8 papéis · teto de 35%",
  oito40:"8 papéis · teto de 40%",
};
let r=null, p=null, plan=null, key="", tab=0, busy=false, span=0, day="", comparison=null,
    timer=null, leanAvailable=false, before=null, compareTo=null, dois=false, filtrar=false;

async function api(acao, params, preservarBytes = false) {
  if(off) throw Error("O aplicativo instalado permite executar este comando.");
  const req=params ? {method:"POST",headers:{"Content-Type":"application/json","X-Crivo":cfg.token},
      body:JSON.stringify(params)} : {};
  const res=await fetch("/api/"+acao,req);
  const texto=await res.text();
  const obj=JSON.parse(texto);
  if(!res.ok||obj.erro)throw Error(obj.erro||"Falha na solicitação local.");
  return preservarBytes ? {obj, texto} : obj;
}

function fast(){
  $("fast").innerHTML= !r ? chip("Catálogo","ideas")+chip("Como funciona?","help")
    : chip("Último sinal","ask","Qual foi o último sinal?")+
      (r.origem.perfil==="documento" ? chip("Por que mudou?","ask","Por que mudou o sinal?") :
        chip("Custos","ask","Quanto custou?"))+chip("Custo de 8 pb","ask","Troque o custo para 8 pb");
}
function cards(){
  return Object.keys(catalog).filter(k=>slots[k]?.id).map(k=>{
    const x=slots[k];
    return card(catalog[k],fontes[x.origem.classe]+" · "+x.resumo.sessoes+" sessões",
      "open",k,k==="itr"?"doc":"price",k===key);
  }).join("");
}
function intro(){
  $("talk").innerHTML="";
  if(off){
    $("compose").hidden=true;
    $("talk").innerHTML='<div class="chat"><h3>Estudos calculados</h3>'+
      '<p class="small">Demonstração offline. Selecione um caso para investigar a regra, o livro e os testes. Novas simulações exigem o aplicativo local.</p>'+cards()+'</div>';
    return;
  }
  say("<h3>Qual é a sua hipótese?</h3><p>Escreva uma regra em português ou cole a DSL. Vou explicitar as premissas para sua confirmação.</p>");
  $("talk").insertAdjacentHTML("beforeend",'<div class="chat"><b class="small">Experimente um exemplo</b>'+
    [0,11,10,4].map((i,j)=>card(["Ciclo em LTN","Volatilidade mínima","Leitura de balanço","Momentum"][j],
      ["Efeito do calendário · CDI","Decida o teto de cada ação","ITR real · provento simulado","20 pregões · ações sintéticas"][j],
      "prompt",i,["bars","risk","doc","price"][j])).join("")+'</div>');
  fast();
}
function reset(){
  closeModal();
  p=plan=r=before=compareTo=comparison=null;
  key=day="";tab=span=0;dois=filtrar=false;
  $("text").value="";
  $("tabs").innerHTML=$("head").innerHTML="";
  $("body").innerHTML='<div class="start"><div class="eyebrow">Quantirect · Laboratório local</div>'+
    '<h1>Da hipótese ao resultado auditável.</h1>'+
    '<p>Teste uma estratégia, investigue as decisões de cada sessão e confronte a memória de cálculo com a sua.</p>'+
    '<div class="startgrid">'+
    [[0,"01","Teste a regra","Ciclo no secundário","Simule uma carteira de LTNs e cheque se o resultado depende das datas escolhidas."],
     [11,"02","Confira os limites","Quanto cabe por ação?","Defina o teto e veja como o caixa remanescente muda a exposição de uma carteira pequena."],
     [10,"03","Investigue um evento","Da CVM ao recebimento","Acompanhe a mudança de lucro informada à CVM e o provento simulado após a venda."]].map(
      ([i,n,kind,title,body])=>btn("prompt",'<span class="eyebrow">'+n+' · '+kind+'</span><b>'+title+'</b><span>'+body+'</span><strong>Abrir hipótese '+icon("arrow")+'</strong>',"starter",i)
    ).join("")+'</div>'+
    '<div class="between startnote">'+icon("check",22)+'<span>Os dados ficam neste computador. Toda execução requer uma confirmação de plano. A verificação formal depende de Lean 4.19.0.</span></div></div>';
  $("main").scrollTop=0;
  intro();
}

function review(){
  const a=plan.politicas, d=plan.dados, o=d.origem, eq=p.mercado==="acoes";
  $("head").innerHTML='<div class="eyebrow">Revisar antes de executar '+badge(fontes[o.classe]||o.classe,"gray")+'</div><h1>'+h(p.titulo)+'</h1>';
  let period=a.periodo.map(dt).join(" a ");
  let content='<div class="box review"><h2>Como interpretei o pedido</h2><p>'+h(p.resposta)+'</p>'+
    (p.mudancas||[]).map(x=>check(x.campo,x.antes+" → "+x.depois)).join("")+
    '<ul>'+p.premissas.map(x=>"<li>"+h(x)+"</li>").join("")+'</ul>'+
    details("Regra compilada · "+(eq?"QuantB3":"Crivo"),p.codigo)+'</div>';
  let change="";
  if(eq&&p.perfil!=="documento") change=btn("universo",dois?"Usar os oito papéis":"Restringir a SIMA3 e SIMB3","outline sm");
  if(p.mercado==="ltn") change=btn("agenda",filtrar?"Restaurar calendário completo":"Simular calendário sem 14 datas","outline sm");
  const universo=eq?a.universo.join(", "):a.universo.length+" vencimentos no conjunto de dados";
  content+=box('<div class="between"><h2>O que será testado</h2>'+change+'</div>'+
    check("Dados",o.fonte+" · "+o.nota)+
    check("Janela da carteira",period+" · "+a.aquecimento+" sessões anteriores · referência "+a.referencia)+
    check("Encerramento",encerramento(a))+
    explainWarmup(a)+
    check(eq?"Universo":"Títulos",universo)+
    check("Capital e custos",cent(a.capital_cent)+" · "+a.custo_pb+" pb por negociação"+(eq?" · deslizamento de "+a.deslizamento_pb+" pb":""))+
    check("Limite e caixa",n(a.limite_pb/100)+"%"+(eq?" por código · saldo não alocado permanece em caixa":" · caixa remunerado pela referência"))+
    details("Ver plano, fontes e identificadores",plan));
  $("body").innerHTML='<section class="confirmbar"><div><strong>Confirmar o plano '+h(plan.id.slice(0,12))+'</strong><br>'+
    '<label><input type="checkbox" id="lean" checked> '+(leanAvailable?"Conferir também no Lean":"Solicitar Lean · indisponível, ficará pendente")+'</label></div>'+
    btn("run","Confirmar e simular "+icon("arrow"),"solid",plan.id)+'</section>'+content+
    '<p class="small">Para alterar o plano, envie uma mensagem ou cole a regra editada. As alterações aparecem em uma nova revisão.</p>';
  $("tabs").innerHTML="";
  mobileMain();
}
function pause(){
  const cap=!!p.pendente_teto;
  $("head").innerHTML='<div class="eyebrow">Revisão da hipótese</div><h1>'+h(cap?"Defina o limite por ação":p.titulo)+'</h1>';
  $("tabs").innerHTML="";
  $("body").innerHTML=box('<p>'+h(p.resposta)+'</p>'+
    (cap?'<div class="filters">'+[35,40].map(z=>btn("teto",z+"% e saldo em caixa","outline",z)).join("")+'</div>'+
     '<p class="small">Os percentuais são opções para o experimento. Envie outro percentual na conversa se preferir. Ainda não houve simulação.</p>'
     :'<p class="small">Nenhuma simulação iniciada. Reformule a hipótese ou escolha um exemplo.</p>'+btn("ideas","Abrir exemplos","outline")));
}

async function propose(texto,contexto,flags={}){
  const payload={texto,dois:!!flags.dois,filtrar:!!flags.filtrar};
  if(contexto)payload.contexto=contexto;
  // Cada alteração exige uma nova revisão. Até uma resposta de erro deve
  // impedir que o botão ainda confirme a interpretação anterior.
  plan=null;
  $("body").querySelector(".confirmbar")?.remove();
  const data=await api("propor",payload);
  p=data.proposta;plan=data.plano;
  dois=payload.dois&&p.perfil==="acoes";
  filtrar=payload.filtrar&&p.mercado==="ltn";
  r=null;comparison=null;compareTo=null;before=flags.antes||null;
  $("print").innerHTML="";
  if(!plan){say(h(p.resposta));pause();}
  else{
    say('<p>'+h(p.resposta)+'</p><p class="small">Confira as premissas do plano '+h(plan.id.slice(0,12))+'. Para ajustar, tente “troque o custo para 8 pb”.</p>');
    review();
  }
  fast();
}
async function ask(t){
  const text=(t||"").trim();
  if(!text||off)return;
  $("text").value="";
  say(text,true);
  const question=/^(por qu[eê]|porque|o que|o lean|qual|quanto|quando|risco|custos?|origem|como|onde|explique|mostre|houve|tem |de onde|a regra|quais|os dados|foi |me diga|passou|isso|resuma)\b/i;
  if(r&&question.test(text)&&!/\b(teste|troque|ajuste|altere|mude|simule|escolha|use|rode)\b/i.test(text)){
    const q=await api("consultar",{id:r.id,texto:text});
    if(q.estudo!==r.id||q.memoria!==r.economia)throw Error("A resposta não pertence ao estudo aberto.");
    say(h(q.resposta)+"<p class='small'>Fonte · estudo "+h(r.id.slice(0,12))+"</p>");
    return;
  }
  await propose(text,p?.id,{filtrar,dois});
}
async function replan(opts){
  const original=r?.proposta||p;
  await propose(original.pedido,original.pai,opts);
}
function open(study,refKey=""){
  r=study;key=refKey;p=study.proposta;plan=null;
  tab=span=0;day="";before=compareTo=comparison=null;
  filtrar=r.origem.perfil==="ltn_filtrada";
  dois=r.origem.classe==="SINTETICO"&&r.plano?.politicas?.universo?.length===2;
  if(off)intro();else{
    fast();
    const s=r.resumo;
    say('<b>'+h(r.proposta.titulo)+'</b> · '+h(fontes[r.origem.classe])+
      '<p>'+cent(s.final_cent)+' após '+s.sessoes+' sessões.'+
      (referenciaOk()?' '+h(s.referencia)+' terminou em '+cent(s.referencia_cent)+'.':'')+
      '</p>'+situacao()+
      chip("Investigar uma sessão","ask","Por que em "+dt(r.sinal?.dia||s.ultimo)+"?"));
  }
  render();if(!off||refKey!=="ciclo")mobileMain();else $("main").scrollTop=0;
}

async function run(id){
  if(!plan||plan.id!==id)throw Error("Reveja o plano atual.");
  const lean=$("lean").checked, previous=before;
  const msg=say('<span class="busy"></span>Calculando o livro, os cenários e as verificações solicitadas…');
  try{
    const result=await api("executar",{confirmado:id,lean});
    if(result.plano?.id!==id)throw Error("O estudo retornado difere do plano confirmado.");
    open(result);
    if(previous){
      const report=await api("comparar",{id:previous.id,outro:result.id});
      open(previous);comparison=report;compareTo=result;go(4);
      say("Comparação aberta. A diferença indica o segundo estudo menos o primeiro.");
    }
  }finally{msg.remove()}
}

function calendarControl(){
  if(off&&key==="ciclo"&&slots.filtrada&&db.comparacao)
    return btn("calendar","Comparar calendários "+icon("arrow"),"link");
  if(!off&&r.origem.perfil==="ltn")
    return btn("calendar","Preparar cenário sem 14 datas "+icon("arrow"),"link");
  return "";
}

function controlTeto(){
  const m=/^(dois|oito)(35|40)$/.exec(key);
  if(!off||!m)return "";
  const alt=m[1]+(m[2]==="35"?"40":"35"), universe=(m[1]==="dois"?"oito":"dois")+m[2];
  if(!slots[alt]||!slots[universe])return "";
  const v=slots[m[1]+"35"].resumo.final_cent-slots[m[1]+"40"].resumo.final_cent;
  return '<section class="box callout"><div class="between"><div><div class="eyebrow">Mesmo universo · 35% menos 40%</div>'+
    '<div class="metric">'+cent(v)+'</div></div><div class="filters">'+
    btn("open","Trocar para "+alt.slice(-2)+"%","outline",alt)+
    btn("open",m[1]==="dois"?"Usar oito papéis":"Usar dois papéis","outline",universe)+
    '</div></div><p class="small">Comparação de trajetórias sintéticas previamente calculadas.</p></section>';
}
function referenciaOk() {
  return r.controles.referencia.estado==="PASSOU";
}
function encerramento(politicas) {
  return politicas.encerramento==="LIQUIDAR" ? "Liquidação da carteira na última sessão." :
    politicas.encerramento==="MARCAR_E_MANTER_PENDENCIAS" ?
      "Última marca disponível, com posições, direitos e tentativas pendentes preservados." :
      politicas.encerramento;
}
function situacao() {
  // A conclusão e os estados das camadas vêm do domínio, também no HTML congelado.
  const s=r.apresentacao;
  return '<div class="situacao" data-estudo="'+h(r.id)+'" data-conclusao="'+h(r.conclusao)+
    '" data-lean="'+h(r.lean.estado)+'">'+
    '<b>'+h(s.geral)+'</b> · estudo '+h(r.id.slice(0,12))+
    '<div>'+[s.lean,s.publicacao,s.referencia].map(h).join(" · ")+'</div>'+
    '<div>'+h(s.detalhe)+'</div><strong>'+h(s.proximo)+'</strong></div>';
}
function kpis() {
  const s = r.resumo;
  const cells = [
    ["Retorno acumulado", pct(s.retorno), color(s.retorno)],
    ["Excesso vs. " + s.referencia, referenciaOk()?pp(s.excesso_pp):"Pendente", referenciaOk()?color(s.excesso_pp):""],
    ["Queda máxima", pct(s.drawdown), "neg"],
    ["Tarifas · "+s.negocios+" negócios", cent(s.tarifas_cent), ""],
  ];
  return (
    '<div class="box stats">' +
    cells
      .map(
        ([k, v, c]) =>
          '<div class="stat"><small>' +
          h(k) +
          '</small><b class="' +
          c +
          '">' +
          h(v) +
          "</b></div>",
      )
      .join("") +
    "</div>"
  );
}
function home() {
  const s = r.resumo,
    a = r.adversario,
    x = r.sinal;
  const hero = `<section class="hero"><div class="between"><div><div class="label">Patrimônio final</div><div class="worth">${cent(s.final_cent)}</div></div>
 ${
   s.sessoes > 60
     ? '<div class="range">' +
       [
         [63, "3M"],
         [126, "6M"],
         [252, "1A"],
         [0, "Tudo"],
       ]
         .filter((z) => z[0] < s.sessoes)
         .map(([k, v]) => btn("span", v, k === span ? "active" : "", k))
         .join("") +
       "</div>"
     : ""
 }</div>
 <span class="legend"><i></i>Estratégia <b>${pct(s.retorno)}</b></span><span class="legend"><i class="dashed"></i>${h(s.referencia)} <b>${referenciaOk()?pct(s.retorno_ref):"Divergente"}</b></span><div id="plot"></div></section>`;

  let insight = calendarControl()
     ? '<div class="eyebrow">'+icon("risk")+' Teste de calendário</div><div class="metric">O resultado resiste a outra agenda?</div><p>Retire 14 datas da agenda e da série do sinal, mantendo os juros diários.</p>'+calendarControl()
     : `<div class="row"><span class="eyebrow">${icon("risk")} Agente adversarial</span></div><div class="metric">${a.mutacoes.filter((x) => x.estado === "DETECTADA").length} alterações detectadas</div><p>${h(r.alertas[0] || a.detalhe)}</p>${link("Investigar cenários", 2)}`;
  const sig = x
    ? `<div class="row"><span class="eyebrow">${icon("bars")} Último sinal histórico</span><small>${dt(x.dia)}</small></div><div class="metric">${h(brdates(x.texto))}</div><p>${h(brdates(x.nota))}</p>${link("Conferir decisões e negócios", 1)}`
    : "Sem sinal disponível.";
  let historia = "";
  if (r.origem.perfil === "documento") {
    const leituras = new Map();
    for (const d of r.memoria.decisoes) {
      for (const linha of d.leituras || []) {
        const fato = linha.inputs?.profit;
        if (fato?.reading?.value == null || leituras.has(fato.source)) continue;
        const alvo = d.alvos_pb[linha.symbol] || 0;
        leituras.set(
          fato.source,
          '<div class="stat"><small>' +
            dt(d.dia) +
            " · " +
            h(fato.source.split(" | ")[0]) +
            "</small><b>" +
            cent(Math.round(fato.reading.value * 100)) +
            "</b><p>Lucro trimestral · " +
            (linha.filter ? "passou no filtro" : "fora do filtro") +
            " · alvo de " +
            pct(alvo / 10000) +
            "</p></div>",
        );
      }
    }
    if (leituras.size)
      historia = box(
        '<h3>O que o mercado já podia saber?</h3><div class="grid">' +
          [...leituras.values()].join("") +
          "</div><p>Primeira decisão com cada documento. Os preços e o provento foram simulados.</p>" +
          link("Seguir a posição e os recebíveis", 1),
      );
  }
  return (
    controlTeto() + hero +
    kpis() +
    (off&&db.consultas?.[key]?'<div class="snippet">'+icon("book",18)+'<span>Veja como o Quantirect responde com base em uma sessão.</span>'+btn("offlineAnswer","Ler resposta","bare sm")+'</div>':"")+

    historia +
    '<div class="grid"><section class="box callout">' +
    insight +
    "</section>" +
    box(sig) +
    "</div>" +
    box(
      '<div class="between"><h3>Leitura do estudo</h3>' +
        badge(
          r.apresentacao.geral,
          r.conclusao === "DIVERGENTE" ? "red" : "amber",
        ) +
        "</div><p>" +
        h(r.origem.nota) +
        "</p><p>" +
        h(encerramento(r.plano.politicas)) +
        "</p><p>" +
        h(r.estatistica.motivo) +
        "</p>" +
        (r.alertas.length
          ? "<ul>" +
            r.alertas.map((x) => "<li>" + h(x) + "</li>").join("") +
            "</ul>"
          : "") +
        link("Ir para evidências", 3),
    )
  );
}
function chart() {
  const plot = $("plot");
  if (!plot) return;
  let rows = r.memoria.saldos.slice(span ? -span : 0);
  if(!referenciaOk())rows=rows.map(x=>({...x,referencia_cent:null}));
  let W = Math.max(250, plot.clientWidth),
    H = plot.clientHeight,
    L = 55,
    R = W - 14,
    B = H - 26,
    T = 10;
  let v = rows
    .flatMap((x) => [x.nav_cent, x.referencia_cent])
    .filter((x) => x != null);
  let max = Math.max(...v),
    min = Math.min(...v),
    d = max - min || Math.max(1000, max * 0.01);
  max += 0.08 * d;
  min -= 0.08 * d;
  const X = (i) => L + ((R - L) * i) / (rows.length - 1 || 1),
    Y = (x) => B - ((B - T) * (x - min)) / (max - min);
  const line = (k) =>
    rows
      .map(
        (x, i) => (i ? "L" : "M") + X(i).toFixed(2) + " " + Y(x[k]).toFixed(2),
      )
      .join(" ");
  let grid = "";
  for (let i = 0; i < 5; i++) {
    const val = min + ((max - min) * i) / 4,
      y = Y(val);
    grid += `<path d="M${L} ${y} H${R}" stroke="#527970" stroke-opacity=".36" stroke-dasharray="3 4"/><text fill="#b2cdc6" x="${L - 10}" y="${y + 4}" text-anchor="end">${n(val / 100000, d < 500000 ? 1 : 0)}k</text>`;
  }
  const ticks = Math.min(rows.length, W > 660 ? 7 : 4);
  for (let i = 0; i < ticks; i++) {
    let j = Math.round((i * (rows.length - 1)) / (ticks - 1 || 1)),
      s = rows[j].dia;
    let label =
      rows.length > 90
        ? s.slice(5, 7) + "/" + s.slice(2, 4)
        : dt(s).slice(0, 5);
    grid += `<text fill="#b2cdc6" x="${X(j)}" y="${H - 3}" text-anchor="${i === ticks - 1 ? "end" : i === 0 ? "start" : "middle"}">${label}</text>`;
  }
  plot.innerHTML = `<svg role="img" aria-label="Patrimônio da estratégia e da referência em milhares de reais" viewBox="0 0 ${W} ${H}" style="font-size:11px"><defs><linearGradient id="wash" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#7ae7aa" stop-opacity=".27"/><stop offset="1" stop-color="#7ae7aa" stop-opacity="0"/></linearGradient></defs>${grid}<path fill="url(#wash)" d="${line("nav_cent")}L${R} ${B} H${L}Z"/>${rows.every((x) => x.referencia_cent != null) ? '<path d="' + line("referencia_cent") + '" stroke="#b3bdf4" stroke-width="1.7" stroke-dasharray="4 4" fill="none"/>' : ""}<path d="${line("nav_cent")}" stroke="#99efbb" stroke-width="2.2" fill="none" stroke-linejoin="round"/><circle cx="${R}" cy="${Y(rows.at(-1).nav_cent)}" fill="#abf9c4" r="4"/><g id="guide"></g></svg><div id="tip" hidden></div>`;
  const at = (e) =>
    Math.max(
      0,
      Math.min(
        rows.length - 1,
        Math.round(
          ((e.clientX - plot.getBoundingClientRect().left - L) / (R - L)) *
            (rows.length - 1),
        ),
      ),
    );
  plot.onpointermove = (e) => {
    let j = at(e),
      z = rows[j];
    $("guide").innerHTML =
      `<path stroke="#cedbd7" stroke-opacity=".65" d="M${X(j)} 2V${B}"/><circle r="4" fill="#adf4c2" cx="${X(j)}" cy="${Y(z.nav_cent)}"/>`;
    $("tip").innerHTML =
      "<b>" +
      dt(z.dia) +
      "</b><br>Estratégia  " +
      cent(z.nav_cent) +
      "<br>" +
      h(r.resumo.referencia) +
      "  " +
      cent(z.referencia_cent);
    $("tip").style.left =
      Math.max(0, X(j) > W - 225 ? X(j) - 210 : X(j) + 10) + "px";
    $("tip").hidden = false;
  };
  plot.onpointerleave = () => {
    $("tip").hidden = true;
    $("guide").innerHTML = "";
  };
  plot.onclick = (e) => {
    day = rows[at(e)].dia;
    go(1);
  };
}

function signals() {
  const m = r.memoria,
    eq = m.mercado === "acoes";
  day = day || r.sinal?.dia || m.saldos.at(-1).dia;
  const i = m.saldos.findIndex((x) => x.dia === day),
    x = m.saldos[i],
    dec = m.decisoes.findLast((z) => z.dia <= day);
  let html =
    '<div class="between"><h2>Reconstruir sessão</h2>' +
    btn("csv", icon("save") + " Saldos CSV", "outline sm") +
    '</div><div class="filters">' +
    btn("day", "←", "outline", m.saldos[Math.max(0, i - 1)]?.dia) +
    '<select id="date">' +
    m.saldos
      .map(
        (d) =>
          `<option value="${h(d.dia)}" ${d.dia === day ? "selected" : ""}>${dt(d.dia)}</option>`,
      )
      .join("") +
    "</select>" +
    btn(
      "day",
      "→",
      "outline",
      m.saldos[Math.min(m.saldos.length - 1, i + 1)]?.dia,
    ) +
    btn("day", "Último negócio", "bare sm", m.negocios.at(-1)?.dia || day) +
    "</div>";
  if (x) {
    html +=
      '<div class="grid">' +
      check("Patrimônio após o fechamento", cent(x.nav_cent)) +
      check(
        "Caixa · posição · direitos",
        [x.caixa_cent, x.posicao_cent, x.receber_cent]
          .map((y) => cent(y))
          .join(" · "),
      ) +
      "</div>";
    const trades = m.negocios.filter((t) => t.dia === day);
    html +=
      '<p class="small">' +
      (trades.length
        ? trades
            .map((t) =>
              h(
                (t.q > 0 ? "Compra" : "Venda") +
                  " de " +
                  n(Math.abs(t.q) / m.unidade_q, eq ? 0 : 2) +
                  " · " +
                  t.instrumento +
                  " · " +
                  cent(t.pu_cent) +
                  " por unidade",
              ),
            )
            .join("<br>")
        : "Sem negociação nesta sessão.") +
      "</p>";
    for (const e of m.eventos.filter((e) => e.dia === day))
      html += check(
        e.symbol + " · " + (e.kind === "PAYMENT" ? "Pagamento" : "Evento"),
        e.kind === "PAYMENT"
          ? cent(e.paid_cents)
          : "Direito de " + cent(e.dividend_cents),
      );
  }
  if (dec) {
    html += "<h3>Decisão de " + dt(dec.dia) + "</h3>";
    if (eq) {
      html += table(
        ["Ativo", "Alvo", "Variação planejada", "Leituras na data"],
        dec.leituras.map((z) =>
          row([
            h(z.symbol),
            n((dec.alvos_pb[z.symbol] || 0) / 100) + "%",
            n(dec.planejado[z.symbol] || 0, 0),
            h(
              Object.entries(z.inputs || {})
                .map(
                  ([k, v]) =>
                    k +
                    " = " +
                    (v.reading?.value == null ? "—" : n(v.reading.value, 4)),
                )
                .join(" · "),
            ),
          ]),
        ),
      );
      html += details("Abrir critérios, fontes e valores exatos", dec.leituras);
    } else
      html +=
        "<p>" +
        (dec.liquidacao ? "Liquidação de encerramento. " : "") +
        "Alvo de " +
        n(dec.alvo_pb / 100, 0) +
        "% · Vencimento em " +
        dt(dec.instrumento) +
        ". Taxa de " +
        n(dec.taxa_pb / 100) +
        "% em " +
        dt(dec.fonte) +
        ", disponível em " +
        dt(dec.disponivel) +
        " segundo a convenção da base.</p>";
  }
  let content = box(html);
  if (m.eventos.length)
    content += box(
      "<h2>Eventos e recebíveis</h2>" +
        table(
          ["Sessão", "Ativo", "Direito", "Crédito", "Pagamento"],
          m.eventos.map((e) =>
            row(
              [
                dt(e.dia),
                h(e.symbol),
                cent(e.dividend_cents),
                cent(e.paid_cents),
                dt(e.pay_date),
              ],
              'data-a="day" data-v="' + e.dia + '"',
            ),
          ),
        ),
    );
  return (
    content +
    box(
      '<h2>Negócios em ordem de execução</h2><p class="small">Selecione uma linha para investigar o dia. ' +
        (eq
          ? "As quantidades representam ações."
          : "As quantidades representam títulos.") +
        "</p>" +
        table(
          ["Dia", "Instrumento", "Quantidade", "Preço", "Tarifa", "Caixa após"],
          m.negocios.map((x) =>
            row(
              [
                dt(x.dia),
                eq ? h(x.instrumento) : dt(x.instrumento),
                sign(x.q / m.unidade_q, eq ? 0 : 2),
                cent(x.pu_cent),
                cent(x.tarifa_cent),
                cent(x.caixa_cent),
              ],
              'class="' +
                (x.dia === day ? "selected" : "") +
                '" data-a="day" data-v="' +
                x.dia +
                '"',
            ),
          ),
        ) +
        details("Decisões completas", m.decisoes) +
        (eq ? details("Tentativas e pendências", m.tentativas) : ""),
    )
  );
}
function risks() {
  let a = r.adversario,
    c = a.cenarios,
    s = r.estatistica,
    x = a.exposicao;
  return (
    box(
      '<div class="between"><h2>Agente adversarial</h2>' +
        status(a.estado) +
        "</div><p>" +
        h(a.detalhe) +
        '</p><p class="small">Cada cenário altera uma premissa da simulação. Uma alteração detectada mede o controle, sem atestar retorno futuro.</p>',
    ) +
    box(
      "<h3>Efeito sobre o patrimônio final</h3>" +
        c
          .map((z) =>
            check(
              z.nome,
              z.detalhe,
              z.estado === "SIMULADO"
                ? '<b class="' +
                    color(z.impacto_cent) +
                    '">' +
                    cent(z.impacto_cent) +
                    "</b>"
                : status(z.estado),
            ),
          )
          .join(""),
    ) +
    ((r.critica||[]).length?box("<h3>Contraprovas e limites</h3>"+r.critica.map(z=>check(z.tema,z.detalhe,status(z.estado))).join("")+(a.robustez?details("Fases, parâmetros e janelas anuais",a.robustez):"")):"")+
    box(
      "<h3>Exposição e incerteza</h3>" +
        check(
          "Concentração máxima",
          x.pico_pb == null
            ? "Não medida"
            : n(x.pico_pb / 100) +
                "% · limite de " +
                n(x.teto_pb / 100) +
                "% · " +
                x.dias_acima +
                " fechamentos acima do limite. " +
                (r.memoria.mercado === "acoes"
                  ? "O teto restringe o alvo por código."
                  : "O teto é testado após o rebalanceamento."),
        ) +
        check(
          s.estado === "DESCRITIVO" && s.p025!=null && s.p975!=null
            ? "Razão de desempenho anualizada · intervalo de 95% · " + pct(s.p025) + " a " + pct(s.p975)
            : "Estatística inconclusiva",
          s.motivo,
        ) +
        details("Dados do diagnóstico", s),
    ) +
    methods() +
    box(
      "<h3>Testes de adulteração</h3>" +
        a.mutacoes
          .map((x) => check(x.nome, x.detalhe, status(x.estado)))
          .join("") +
        details("Evidência das perturbações", a.mutacoes),
    ) +
    box(
      "<h3>Métricas recalculadas</h3>" +
        table(
          ["Campo", "Publicado", "Recalculado", "Estado"],
          a.metricas.map((x) => {
            const f = (y) =>
              y == null
                ? "—"
                : x.unidade === "centavos"
                  ? cent(y)
                  : x.unidade === "fracao"
                    ? pct(y)
                    : n(y, x.unidade === "contagem" ? 0 : 5);
            return row([
              h(x.nome),
              f(x.valor),
              f(x.esperado),
              status(x.estado),
            ]);
          }),
        ) +
        details("Fórmulas e tolerâncias", a.metricas),
    )
  );
}
function proof() {
  const a = r.auditoria,
    orig = r.origem,
    l = r.lean,
    u = r.proposta;
  let notes = l.estado==="PASSOU" && l.passos?.sinais;
  const extra = notes
    ? check(
        "Divulgações e sinais",
        notes.version_checks +
          " consultas de versão e " +
          notes.reading_checks +
          " leituras de sinal. " +
          notes.rebalance_count +
          " decisões.",
        status(l.estado),
      )
    : "";
  return (
    box(
      '<h2>Alcance da verificação</h2>' + situacao() +
        check("Hipótese compilada", u.resposta) +
        check(
          "Livro em Python",
          "Reconciliação independente de caixa, posição e patrimônio.",
          status(a.livro),
        ) +
        check(
          "Reexecução",
          "Repetição determinística da simulação.",
          status(a.reexecucao),
        ) +
        extra +
        check("Lean 4.19.0", l.detalhe, status(l.estado)) +
        check("Publicação",r.apresentacao.publicacao)+
        check("Referência",r.apresentacao.referencia,status(r.controles.referencia.estado))+
        check("Verificações complementares", r.garantias?.detalhe||"Conferência adicional pendente.",status(r.garantias?.estado||"NAO_EXECUTADO")) +
        check(
          "Auditoria de métricas",
          r.adversario.detalhe,
          status(r.adversario.estado),
        ) +
        '<p class="small">As provas tratam de propriedades do modelo. A comparação com Python cobre a execução registrada. A interpretação do texto, a exatidão da fonte e o retorno futuro continuam fora da prova.</p>' +
        details("Código da estratégia", r.codigo) +
        details("Evidências do Lean", l)+
        details("Vínculo da instância e da memória",r.vinculo)+
        details("Matriz de garantias",r.garantias||{})+
        details("Controles do estudo",r.controles||{})+
        details("Plano confirmado",r.plano||{}),
    ) +
    box(
      '<div class="between"><h2>Procedência dos dados</h2>' +
        badge(
          fontes[orig.classe],
          orig.classe === "HISTORICO_DOCUMENTADO" ? "" : "amber",
        ) +
        "</div><p><b>" +
        h(orig.fonte) +
        "</b> · " +
        h(orig.nota) +
        "</p>" +
        check(
          "Disponibilidade",
          orig.disponibilidade || "Conforme a origem e o corte do estudo.",
        ) +
        check("Identificador do estudo", r.id) +
        check("Identificador da base", r.memoria.origem) +
        details("Entradas e impressões digitais", orig) +
        details("Proposta, premissas e ajustes", u),
    ) +
    box(
      "<h3>Revisão humana</h3><p>A conciliação requer origem histórica elegível e reprodução local estrita. Use o SDK para registrar um revisor distinto do autor, do executor e do responsável pela origem. O dossiê preserva o estudo, sem transferir aceite ou autorizar operações.</p>"
    )
  );
}
function diff(d) {
  const fields = {
    entradas: "Entrada",
    decisoes: "Decisão",
    tentativas: "Tentativa",
    negocios: "Negócio",
    eventos: "Evento",
    saldos: "Linha de saldo",
    metricas: "Métrica",
  };
  let content =
    "<h2>" +
    (d.equivalencia_integral ? "Equivalência integral" :
      d.comuns_iguais || d.coincide ? "Os campos comparáveis coincidem" : "Diferenças identificadas") +
    '</h2><p class="small">' +
    h(d.nota) +
    "</p>";
  if(d.equivalencia_integral!=null){
    content+=check(d.parcial?"Cobertura parcial":"Comparação de campos",
      n(d.comuns,0)+" saldos comuns · "+n(d.economicas,0)+" diferenças econômicas · "+
      n(d.estruturais,0)+" diferenças estruturais.");
    if(d.lacunas?.length){
      content+=check("Campos fora do escopo",n(d.lacunas.length,0)+" ocorrências. A tabela mostra as primeiras dez.")+
        table(["Camada","Data","Sequência","Campo","Lado"],d.lacunas.slice(0,10).map(x=>row([
          h(fields[x.camada]||x.camada),dt(x.dia),h(x.seq??"—"),h(x.campo),h(x.lado)
        ])));
    }else if(d.fora_escopo?.length)content+=check("Campos fora do escopo",d.fora_escopo.join(", "));
  }
  if (d.primeiro_nav)
    content += check(
      "Primeiro patrimônio diferente em data comum",
      dt(d.primeiro_nav.dia) +
        " · " +
        cent(d.primeiro_nav.antes_cent) +
        " → " +
        cent(d.primeiro_nav.depois_cent),
      badge(cent(d.primeiro_nav.impacto_cent), "gray"),
    );
  if (d.final)
    content += check(
      "Impacto no encerramento",
      dt(d.final.dia) +
        " · " +
        cent(d.final.antes_cent) +
        " → " +
        cent(d.final.depois_cent),
      badge(
        cent(d.final.impacto_cent),
        d.final.impacto_cent < 0 ? "amber" : "gray",
      ),
    );
  else
    content += check(
      "Encerramento diferente",
      "Sem diferença financeira final comparável.",
    );
  content += table(
    ["Camada", "Primeira data", "Campo", "Sequência", "Econômicas", "Estruturais", "Primeiro campo econômico"],
    Object.entries(d.camadas).map(([k, v]) =>
      row([
        fields[k],
        dt(v.primeira?.dia),
        h(v.primeira?.campo || "—"),
        h(v.primeira?.seq??"—"),
        h(v.economicas??"—"),
        h(v.estruturais??"—"),
        h(v.primeira_economica?.campo||"—"),
      ]),
    ),
  );
  return box(content + details("Valores antes e depois", d));
}
function render() {
  const s = r.resumo,
    o = r.origem;
  $("head").innerHTML =
    '<div class="eyebrow">' +
    (off ? "Pré-calculado" : "Estudo local") +
    " · " +
    h(labels[o.perfil]) +
    " " +
    badge(
      fontes[o.classe],
      o.classe === "HISTORICO_DOCUMENTADO" ? "" : "amber",
    ) +
    '</div><div class="title"><div><h1>' +
    h((off&&catalog[key])||r.proposta.titulo) +
    ' <span style="font-weight:400;color:#7b8e88">/</span> ' +
    h(r.resumo.referencia) +
    "</h1><p>" +
    dt(s.primeiro) +
    " – " +
    dt(s.ultimo) +
    " · " +
    s.sessoes +
    " sessões · " +
    cent(s.capital_cent, 0) +
    ' iniciais</p></div><div class="actions">' +
    btn(
      "tab",
      icon("check") + " Verificações",
      "outline",
      3,
    ) +
    (!off ? btn("asof", "AsOf Lab", "outline") : "") +
    btn("export", icon("save") + (off?" Estudo JSON":" Exportar ZIP"), "outline") +
    "</div></div>"+situacao();
  $("tabs").innerHTML = [
    "Visão geral",
    "Sinais e livro",
    "Adversário",
    "Evidências",
    "Comparar",
  ]
    .map((t, i) =>
      btn(
        "tab",
        icon(["view", "bars", "risk", "check", "comp"][i], 15) + t,
        tab === i ? "active" : "",
        i,
      ),
    )
    .join("");
  $("body").innerHTML = [home, signals, risks, proof, compareView][tab]();
  if (!tab) chart();
}
function go(v) {
  tab = Number(v);
  render();
  mobileMain();
  $("tabs").children[tab]?.scrollIntoView({
    inline: "nearest",
    block: "nearest",
  });
}
function calendarEvidence(d) {
  const v=d.vinculo,g=v?.grades;
  if(!compareTo||!d.explicacao||!g||v.metodo!=="CENARIOS_DE_AGENDA_E_SINAL/1"||
     d.modo!=="CENARIOS"||d.estudo!==r.id||d.segundo!==compareTo.id||
     v.direcao?.[0]!==r.id||v.direcao?.[1]!==compareTo.id||
     v.evidencias?.[0]!==r.controles?.calendarios?.evidencia||
     v.evidencias?.[1]!==compareTo.controles?.calendarios?.evidencia)return "";
  const changes=[
    ["completo","Nenhuma"],
    ["agenda","Só a agenda de decisão"],
    ["observacoes","Só as observações do sinal"],
    ["ambos","Ambas as grades"],
  ];
  const grade=changes.map(([k,label])=>row([
    h(label),cent(g[k].fim_cent),cent(g[k].fim_cent-g.completo.fim_cent),pp(g[k].excesso_pp),h(g[k].negocios)
  ]));
  return '<section class="box callout"><h3>Qual mudança explica a diferença?</h3><p>'+h(d.explicacao)+'</p>'+
    '<p class="small">Na tabela, o impacto de cada alteração usa a agenda completa como base fixa. A comparação das duas memórias abaixo segue a ordem escolhida.</p>'+
    table(["Remoção de datas","Patrimônio","Impacto","Excesso vs. CDI","Negócios"],grade)+
    '<small>Recontagem independente em Python · '+h(r.id.slice(0,12))+" → "+h(compareTo.id.slice(0,12))+'</small></section>';
}

function methods() {
  if(!referenciaOk())return box("<h3>Métodos de retorno</h3><p>"+h(r.apresentacao.referencia)+
    ". O excesso e os indicadores relativos estão suspensos até a conferência da referência.</p>");
  const stats=r.controles?.estatisticas;
  if(!stats)return "";
  const mean=stats.aritmetica, accumulated=stats.composta, periods=stats.n;
  const interpretable=r.estatistica.estado==="DESCRITIVO";
  const text=interpretable?"Intervalos apenas descritivos. O resultado depende da janela e das hipóteses pesquisadas.":
    "Amostra insuficiente ou dados de demonstração. Estes cálculos descrevem o percurso, sem inferência econômica.";
  return box('<h3>Métodos de retorno</h3><p class="small">'+h(periods)+' retornos pareados. '+text+'</p>'+
    check('Média aritmética por sessão','Diferença média dos retornos simples em pontos-base. Mínimo para o intervalo de '+mean.minimo+' pares.',
          badge(mean.media_diaria_pb==null?"Indisponível":sign(mean.media_diaria_pb)+" pb","gray"))+
    check('Retorno relativo composto acumulado','Razão entre os fatores de crescimento da estratégia e da referência, menos um.',
          badge(accumulated.acumulado_relativo==null?"Indisponível":pct(accumulated.acumulado_relativo),"gray"))+
    check('Retorno relativo composto anualizado','Horizonte de '+accumulated.horizonte+' pregões. Mínimo para o intervalo de '+accumulated.minimo+' pares.',
          badge(accumulated.relativo_anual==null?"Insuficiente":pct(accumulated.relativo_anual),"gray"))+
    details('Métodos, sementes e blocos',stats));
}
function explainWarmup(a) {
  const j=a.janela;
  if(!j)return "";
  const detail=j.aquecimento_na_carteira?
    j.aquecimento_na_carteira+" sessões na própria carteira para formar o histórico.":
    j.sessoes_anteriores+" sessões disponíveis antes da carteira.";
  return check("Histórico da fórmula",j.janela_formula+" observações + "+j.atraso+" de atraso. "+detail);
}

function compareView(){
  let actions=calendarControl();
  if(!off){
    actions+='<div class="filters">'+btn("selectother","Comparar outro estudo","outline")+
      '<label class="file">Importar saldos CSV<input type="file" hidden accept=".csv" id="file"></label>'+
      btn("csv","Baixar saldos","bare")+'</div>'+
      '<p class="small">CSV UTF-8 com dia em AAAA-MM-DD e nav_cent em centavos. A comparação parcial não determina a causa da divergência.</p>';
  }else if(!actions){
    actions+='<p class="small">A comparação integral e a importação de CSV estão disponíveis no aplicativo local. Na demonstração, compare os calendários de Ciclo.</p>'+btn("open","Abrir Ciclo","outline","ciclo");
  }
  let body=box('<h2>Comparar com a memória de cálculo</h2><p>Base · '+h(r.proposta.titulo)+" · "+h(r.id.slice(0,12))+'</p>'+actions);
  if(!comparison)return body;
  const csv=comparison.modo==="SOMENTE_SALDOS";
  body+=box('<div class="between"><h3>'+h(csv?"Somente saldos":comparison.modo==="CENARIOS"?"Cenários históricos":"Conferência da memória")+'</h3>'+
    (!csv&&compareTo?btn("second","Abrir segundo estudo","outline sm"):"")+
    '</div><p class="small">'+(csv?"CSV · apenas as colunas informadas. A causa exige a memória de operações.":
      "Segundo estudo menos a base · "+h(compareTo?.id?.slice(0,12)))+'</p>');
  // Texto exclusivo da resposta vinculada ao par solicitado. CSV não recebe atribuição causal.
  if(!csv)body+=calendarEvidence(comparison);
  return body+diff(comparison);
}

async function history(compare=false){
  if(off)return modal("Estudos calculados",cards());
  const {estudos}=await api("historico");
  const studies=estudos.filter(x=>!compare||x.id!==r.id);
  modal(compare?"Comparar com outro estudo":"Histórico local",
    studies.map(x=>card(x.titulo,[fontes[x.classe],cent(x.final_cent),x.id.slice(0,9)].join(" · "),compare?"other":"open",x.id,"clock")).join("")||
    "<p>Nenhum outro estudo salvo. Confirme e execute uma hipótese para registrar sua trajetória.</p>");
}
let asofRelatorio = null;
function abrirAsof() {
  const acoes = r.memoria.mercado === "acoes";
  if (acoes) {
    const p = r.plano;
    modal("AsOf Lab · Inspeção temporal",
      '<p>Consulte os documentos disponíveis no corte e a decisão registrada no estudo.</p>' +
      '<label>Data ou horário ISO com fuso <input id="asof-corte" type="text" value="' +
      h(day || p.politicas.periodo[0]) + '"></label><br>' +
      '<label>Instrumento <select id="asof-simbolo">' +
      p.dados.universo.map(s => '<option>' + h(s) + '</option>').join("") + '</select></label>' +
      '<div class="actions">' + btn("asof-inspecionar", "Inspecionar corte", "solid") + '</div>' +
      '<div id="asof-leitura" aria-live="polite"></div>');
  } else {
    modal("AsOf Lab · Cenários LTN", '<p>Compare calendários hipotéticos no estudo aberto. ' +
      'A grade cobre as três regras de referência na base integral.</p>' +
      btn("asof-planejar", "Revisar plano de cenários", "solid"));
  }
}
async function carregarAsof(rota, params) {
  return api("asof/" + rota, params, true);
}
async function inspecionarAsof() {
  const dados = await carregarAsof("inspecionar", {
    id: r.id, quando: $("asof-corte").value, simbolo: $("asof-simbolo").value
  });
  asofRelatorio = dados;
  const x = dados.obj;
  const d = x.documento, decisao = x.decisao;
  const campos = d ? check("Documento disponível", d.fonte) +
    check("Período e disponibilidade", d.periodo + " · " + d.disponivel_em) +
    (d.conta ? check("Conta " + d.conta, d.demonstracao + " · recebido em " + d.recebido_em + " · " + d.convencao) : "") +
    check("Lucro no período", d.lucro_brl == null ? "Ausente" : "R$ " + n(Number(d.lucro_brl), 0)) +
    (d.acumulado_ano_brl ? check("Lucro acumulado no ano", "R$ " + n(Number(d.acumulado_ano_brl), 0)) : "") +
    (decisao ? check("Decisão registrada", "Alvo " + (decisao.alvo_anterior_pb ?? "—") + " → " +
      decisao.alvo_pb + " pb · quantidade planejada " + decisao.quantidade_planejada) +
      check("Execução vinculada", decisao.execucoes.map(e => dt(e.dia) + " · " + e.q).join(", ") || "Sem negócio vinculado") :
      check("Decisão", "Nenhuma decisão registrada nesse corte")) : check("Inspeção inconclusiva", x.motivo);
  $("asof-leitura").innerHTML = check("Corte e classe", x.corte + " · " + (fontes[x.classe] || x.classe)) +
    campos + x.avisos_do_recorte.map(a => check("Aviso do recorte", a)).join("") +
    btn("asof-baixar", "Baixar inspeção JSON", "outline");
}
async function planejarAsof() {
  const x = await api("asof/planejar", {id:r.id});
  modal("AsOf Lab · Confirmação",
    check("Estudo pai", x.estudo) +
    check("Regra e critério", x.regra + " · " + x.criterio + " · " + x.politicas.custo_pb + " pb de custo") +
    check("Grade", x.mascaras.length + " calendários · " + x.hipotese) +
    details("Datas, máscaras e políticas confirmadas", {datas:x.datas, mascaras:x.mascaras, politicas:x.politicas}) +
    details("ID completo do plano", x.id) +
    btn("asof-executar", "Confirmar e calcular " + x.mascaras.length + " cenários", "solid", x.id));
}
async function executarAsof(id) {
  const anterior = $("modal").innerHTML;
  modal("AsOf Lab · Cenários LTN", '<p role="status">Conferindo os calendários no motor e na recontagem independente…</p>');
  try {
    asofRelatorio = await carregarAsof("executar", {id:r.id, confirmado:id});
  } catch (e) {
    modal("AsOf Lab · Confirmação", anterior);
    throw e;
  }
  const x = asofRelatorio.obj;
  const y = x.cenarios.find(v => v.mascara === x.testemunha);
  modal("AsOf Lab · Cenários LTN",
    check("Cobertura", x.cobertura.avaliados + " de " + x.cobertura.total + " calendários") +
    check("Fonte e política", r.origem.fonte + " · " + x.plano.politicas.corte) +
    check("Inversões do critério", x.inversoes + " · " +
      (x.custo_minimo == null ? "Mínimo não estabelecido" : "mínimo de " + x.custo_minimo + " datas omitidas")) +
    (y ? check("Primeiro efeito · máscara " + y.mascara,
      "Entrada " + dt(y.primeira_entrada?.dia) + " · decisão " + dt(y.primeira_decisao?.dia) +
      " · ordem " + dt(y.primeira_ordem?.dia) + " · saldo " + dt(y.primeiro_saldo_comparavel?.dia)) : "") +
    check("Conferência", "Livro e recontagem em Python · Lean não executado") +
    x.divergencias.map(d => check("Divergência · máscara " + d.mascara, d.motivo)).join("") +
    table(["Máscara", "Omissões", "Excesso CDI", "Primeira compra"],
      x.cenarios.map(v => row([h(v.mascara),h(v.custo),cent(v.excesso_cent),dt(v.primeira_compra)]))) +
    btn("asof-baixar", "Baixar relatório JSON", "outline"));
}

async function perform(el){
  const a=el.dataset.a,v=el.dataset.v;
  switch(a){
    case "close": closeModal();break;
    case "new": if(off)modal("Para testar sua própria ideia",'<p>Extraia o ZIP e instale o pacote local. Use o comando <code>quantirect painel</code> para abrir a aplicação. Esta demonstração contém somente trajetórias já calculadas.</p>');
      else{reset();$("text").focus()}break;
    case "history": await history();break;
    case "help": modal("Como investigar uma hipótese",
      '<ol><li>Descreva a regra. Defina os pontos em aberto e confirme os parâmetros e fontes.</li><li>Leia o resultado contra a referência. Selecione uma data no gráfico para chegar à decisão e à ordem.</li>'+
      '<li>Consulte o adversário e confira nos recibos quais etapas foram verificadas.</li>'+
      '<li>Confronte um estudo ou CSV e exporte a memória.</li></ol><p>O modo instalado interpreta português controlado. A edição offline usa somente dados incorporados.</p>');break;
    case "ideas": modal("Escolha uma hipótese",cfg.exemplos.map((x,i)=>card(x.titulo,x.texto,"prompt",i,"doc")).join(""));break;
    case "prompt":
      closeModal();
      reset();
      await ask(cfg.exemplos[+v].texto);
      break;
    case "open": closeModal();
      if(off)open(slots[v],v);
      else{
        const estudo=await api("estudo?id="+encodeURIComponent(v));
        if(estudo.id!==v)throw Error("O estudo recuperado diverge da seleção.");
        open(estudo);
      }
      break;
    case "ask":
      const origem=el.closest(".chat")?.querySelector(".situacao")?.dataset.estudo;
      if(origem&&origem!==r?.id)throw Error("Reabra o estudo dessa mensagem antes de investigar a sessão.");
      await ask(v);break;
    case "teto": await ask(v+"% e saldo em caixa");break;
    case "universo": await replan({dois:!dois});break;
    case "agenda": await replan({filtrar:!filtrar});break;
    case "calendar":
      if(off){
        if(key!=="ciclo"||!slots.filtrada||!db.comparacao)throw Error("Par de estudos indisponível.");
        comparison=db.comparacao;compareTo=slots.filtrada;go(4);
      }else await replan({filtrar:true,antes:r});
      break;
    case "run":await run(v);break;
    case "tab":go(v);break;
    case "day":day=v;go(1);break;
    case "span":span=+v;render();break;
    case "csv":csv();break;
    case "asof": abrirAsof();break;
    case "asof-inspecionar": await inspecionarAsof();break;
    case "asof-planejar": await planejarAsof();break;
    case "asof-executar": await executarAsof(v);break;
    case "asof-baixar":
      if (asofRelatorio) download(new Blob([asofRelatorio.texto], {type:"application/json"}),
        "Quantirect-AsOf-" + asofRelatorio.obj.id.slice(0,12) + ".json");
      break;
    case "export":
      if(off)download(new Blob([db.canonicos?.[key]??JSON.stringify(r)],{type:"application/json"}),"estudo_"+r.id.slice(0,12)+".json");
      else await exportarZip(r);
      break;
    case "selectother":await history(true);break;
    case "other":
      closeModal();comparison=null;compareTo=null;go(4);
      const b=await api("estudo?id="+encodeURIComponent(v));
      const comp=await api("comparar",{id:r.id,outro:v});
      if(b.id!==v||comp.estudo!==r.id||comp.segundo!==v)throw Error("A comparação diverge do par de estudos selecionado.");
      compareTo=b;comparison=comp;go(4);break;
    case "second":
      if(compareTo)open(compareTo, off?"filtrada":"");
      break;
    case "offlineAnswer":
      if(db.consultas?.[key])modal("Consulta registrada",'<p>'+h(db.consultas[key])+'</p><small>Calculada previamente · '+h(r.id.slice(0,12))+'</small>');
      break;
  }
}

async function invoke(fn){
  if(busy)return;
  lock(true);
  try{await fn()}
  catch(e){
    const msg=e.message||"Não foi possível concluir a operação.";
    notify(msg);
    if(!off)say('<span class="neg">'+h(msg)+'</span>');
  }finally{lock(false)}
}
document.addEventListener("click",e=>{
  const el=e.target.closest("[data-a]");
  if(el)invoke(()=>perform(el));
});
document.addEventListener("change",e=>{
  const target=e.target;
  if(target.id==="date"){
    day=target.value;go(1);
  }
  if(target.id==="file"&&target.files[0])invoke(async()=>{
    const f=target.files[0]; comparison=null;compareTo=null;go(4);
    if(f.size>3500000)throw Error("Use um CSV de até 3,5 MB.");
    comparison=await api("comparar",{id:r.id,csv:await f.text()});go(4);
  });
});
$("form").onsubmit=e=>{e.preventDefault();invoke(()=>ask($("text").value))};
$("text").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();invoke(()=>ask(e.target.value))}};
$("mode").textContent=off?"Demonstração offline":"Pesquisa quantitativa · local";
$("hist").innerHTML=icon("clock")+(off?"Estudos":"Histórico");
$("asname").innerHTML=icon(off?"book":"bolt",18)+(off?"Biblioteca":"Assistente de pesquisa");
$("help").innerHTML=icon("help",17);
$("ideas").innerHTML=icon("stack",14)+" Exemplos";
$("send").innerHTML=icon("send",18);
$("foot").textContent="Português controlado · processamento local";
new ResizeObserver(()=>{if(!tab&&r)chart()}).observe($("main"));
if(off)open(slots.ciclo,"ciclo");
else{
  reset();
  api("status").then(x=>leanAvailable=!!x.lean).catch(()=>notify("Indicador de Lean indisponível."));
}
