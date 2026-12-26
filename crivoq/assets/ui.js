// Primitivas da interface. Valores externos passam por h ou textContent.
const $ = id => document.getElementById(id);
const h = x => String(x ?? "").replace(/[&<>"']/g, ch => ({
  "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
})[ch]);
const paths = {
  plus:"M12 5v14M5 12h14",
  close:"M6 6l12 12M6 18 18 6",
  sidebar:"M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2M9 4v16",
  search:"M17.5 10.5a7 7 0 1 1-14 0 7 7 0 1 1 14 0M16 16l5 5",
  library:"M4 5v14M8 5v14M12 5v14M16 5l4 14",
  compare:"M3 8h17l-4-4M21 16H4l4 4",
  help:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 5 2.2C13 12 12 12 12 14m0 3h.01",
  chat:"M4 20V6q0-2 2-2h12q2 0 2 2v9q0 2-2 2H9z",
  up:"M12 20V4M5 11l7-7 7 7",
  arrow:"M4 12h16m-6-6 6 6-6 6",
  back:"M20 12H4l6-6M4 12l6 6",
  edit:"M18 18 6 6m0 10V6h10",
  sliders:"M3 7h4m4 0h10M3 17h10m4 0h4M7 7a2 2 0 1 1 4 0 2 2 0 1 1-4 0m6 10a2 2 0 1 1 4 0 2 2 0 1 1-4 0",
  shield:"M12 3q4 3 8 3 1 11-8 15Q3 17 4 6q4 0 8-3",
  check:"M5 12l4 4L19 6",
  chart:"M2 18l7-8 4 4 8-9M15 5h6v6",
  wave:"M2 13h4l3-9 5 16 3-9h5",
  file:"M5 3h9l5 5v13H5zM14 3v6h5M9 13h6m-6 4h5",
  cube:"M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10",
  pause:"M8 5v14M16 5v14", play:"M6 4v16l13-8z",
  save:"M12 3v12M7 10l5 5 5-5M4 15v5h16v-5",
  alert:"M12 7v6m0 4h.01M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
  code:"M7 7l-5 5 5 5m10-10 5 5-5 5M14 3l-4 18",
  clock:"M12 7v5l4 2M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0",
  calendar:"M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h2m4 0h2m-8 3h2",
  pen:"M4 20l4-1L21 6l-3-3L5 16zM14 7l3 3",
};
const icon = (name,size=17) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const btn = (action,html,cls="",value="",label="") =>
  `<button type="button" class="${cls}" data-a="${action}" data-v="${h(value)}"${label ? ` aria-label="${h(label)}" title="${h(label)}"` : ""}>${html}</button>`;
const link = (name,tab) => btn("tab",h(name)+icon("arrow"),"link",tab);
const n = (v,d=2) => v == null ? "—" : Number(v).toLocaleString("pt-BR", {minimumFractionDigits:d,maximumFractionDigits:d}).replace("-","−");
const cent = c => c == null ? "—" : (c<0?"−":"")+"R$ "+n(Math.abs(c)/100);
const sign = (v,d=2) => v==null?"—":(v>0?"+":"")+n(v,d);
const pct = v => v==null?"—":sign(v*100)+"%";
const pp = v => v==null?"—":sign(v)+" p.p.";
const pb = v => v==null?"—":n(v/100)+"%";
const dt = x => /^\d{4}-\d{2}-\d{2}/.test(x) ? x.slice(0,10).split("-").reverse().join("/") : "—";
const dates = s => h(s).replace(/\d{4}-\d\d-\d\d/g,dt);
const color = v => v==null||v===0?"":v<0?"neg":"pos";
const short = id => h(id?.slice(0,12));
const fontes = {SINTETICO:"Sintético", HISTORICO_DOCUMENTADO:"Histórico", MISTO:"Dados mistos", LOCAL_DESCONHECIDO:"Revisar origem"};
const source = x => fontes[x.classe] || x.classe || "Origem pendente";
const states = {
  PASSOU:"Conferido", DETECTADA:"Detectada", FALHOU:"Falhou", ESCAPOU:"Escapou", INCONCLUSIVO:"Inconclusivo",
  NAO_EXECUTADO:"Não executado", CONFERIDA:"Conferida", REVISAR:"Revisar", CORTE_DA_REGRA:"Corte da regra"
};
const status = v => `<b class="${["DETECTADA","PASSOU","CONFERIDA"].includes(v)?"pos":["FALHOU","ESCAPOU"].includes(v)?"neg":"warn"}">${h(states[v]||v)}</b>`;
const check = (key,value,last="") => `<div class="line"><b>${h(key)}</b><span>${h(value)}</span>${last}</div>`;
const details = (title,data) => `<details><summary>${h(title)}</summary><pre>${h(typeof data==="string" ? data : JSON.stringify(data,null,2))}</pre></details>`;
const row = (cells,selected=false) => `<tr${selected?' class="selected"':""}>${cells.map(c=>`<td>${c}</td>`).join("")}</tr>`;
function table(labels,rows) {
  if(!rows.length) return '<p class="small">Sem registros.</p>';
  return `<div class="scroll" tabindex="0" role="region" aria-label="${h(labels.join(", "))}"><table><thead><tr>${labels.map(l=>`<th scope="col">${h(l)}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}
function modal(title,html) {
  $("modalname").textContent=title;
  $("modal").innerHTML=html;
  $("modalError").textContent="";
  if(!$("dialog").open) $("dialog").showModal();
  $("dialog").scrollTop=0;
}
let toast;
function notify(message) {
  if($("dialog").open) { $("modalError").textContent=message; return; }
  $("msg").textContent=message;
  $("msg").hidden=false;
  clearTimeout(toast);
  toast=setTimeout(()=>{$("msg").hidden=true},6500);
}
function download(blob,name) {
  const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);
  a.download=name;
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
async function api(path,params,raw=false) {
  if(cfg.offline) throw Error("Esta função requer o aplicativo local.");
  const headers={"Content-Type":"application/json","X-Crivo":cfg.token};
  if(path==="comparar") headers["X-Quantirect-Leitura"]="1";
  const res=await fetch("/api/"+path,params?{method:"POST",headers,body:JSON.stringify(params)}:{headers});
  const texto=await res.text();
  const obj=JSON.parse(texto);
  if(!res.ok || obj.erro) throw Object.assign(Error(obj.erro || "A solicitação local falhou."),{campo:obj.campo});
  return raw ? {obj,texto} : obj;
}
async function exportStudy(study,key) {
  if(cfg.offline) {
    const bytes=cfg.registros.canonicos[key];
    if(!bytes || JSON.parse(bytes).id!==study.id) throw Error("Arquivo canônico indisponível.");
    download(new Blob([bytes],{type:"application/json"}),"estudo_"+study.id.slice(0,12)+".json");
  } else {
    const res=await fetch("/api/exportar?id="+encodeURIComponent(study.id),{headers:{"X-Crivo":cfg.token}});
    if(!res.ok) throw Error((await res.json()).erro || "Erro ao exportar o dossiê.");
    const zip=await res.blob();
    if(zip.type!=="application/zip" || !zip.size) throw Error("Dossiê ausente ou inválido.");
    download(zip,"Quantirect-"+study.id.slice(0,12)+".zip");
  }
}
function csv(study) {
  const cols=["dia","nav_cent","caixa_cent","posicao_cent","receber_cent"];
  const rows=study.memoria.saldos.map(x=>cols.map(k=>x[k]).join(","));
  download(new Blob([[cols.join(","),...rows,""].join("\n")],{type:"text/csv"}),"saldos_"+study.id.slice(0,8)+".csv");
}
