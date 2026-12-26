// Séries descritivas. As sessões ausentes interrompem a linha.
function quoteValue(value,unit,decimals) {
  if(value==null) return "Sem observação";
  if(unit==="cent") return cent(value);
  return unit==="R$"?"R$ "+n(value,decimals):n(value,decimals)+" "+unit;
}
function marketChart(points,unit,decimals=2) {
  const valid=points.filter(p=>p.valor!=null);
  if(!valid.length) return '<p class="warn">Sem cotações neste intervalo.</p>';
  const first=points[0].dia,last=points.at(-1).dia;
  const values=valid.map(p=>p.valor),low=Math.min(...values),high=Math.max(...values);
  const y=v=>high===low?90:165-150*(v-low)/(high-low);
  const xx=i=>points.length===1?300:600*i/(points.length-1);
  let open=false,path="";
  const items=points.map((p,i)=>{
    if(p.valor==null) {open=false;return [p.dia,null,null];}
    const altura=Number(y(p.valor).toFixed(2));
    path+=(open?"L":"M")+xx(i).toFixed(2)+","+altura+(open?"":"h0.1");
    open=true;
    return [p.dia,p.valor,altura];
  });
  const latest=valid.at(-1),index=points.indexOf(latest);
  const fmt=v=>quoteValue(v,unit,decimals);
  return `<div class="marketChart" data-points="${h(JSON.stringify(items))}" data-unit="${h(unit)}" data-precision="${decimals}">
    <div class="between quoteLine"><b>${h(fmt(latest.valor))}</b><span>${dt(latest.dia)}</span></div>
    <div class="marketPlot" tabindex="0" role="slider" aria-label="Observação da série" aria-valuemin="1"
      aria-valuemax="${points.length}" aria-valuenow="${index+1}" aria-valuetext="${dt(latest.dia)} · ${h(fmt(latest.valor))}">
      <svg viewBox="0 0 600 180" preserveAspectRatio="none" aria-hidden="true">
        <path stroke="var(--grid)" stroke-width="1" d="M0 15H600 M0 90H600 M0 165H600"/>
        <path stroke="var(--series0)" d="${path}" fill="none" stroke-width="2.3" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
      </svg><i style="left:${xx(index)/6}%"><b style="top:${y(latest.valor)/1.8}%"></b></i>
    </div>
    <div class="between marketDates"><span>${dt(first)}</span><span>${dt(last)}</span></div>
    <small>${valid.length} observações · mín. ${h(fmt(low))} · máx. ${h(fmt(high))}</small></div>`;
}
function inspectSeries(event) {
  const plot=event.target.closest?.(".marketPlot");
  if(!plot) return;
  const root=plot.parentElement, items=JSON.parse(root.dataset.points);
  let i=+plot.getAttribute("aria-valuenow")-1;
  if(event.type==="keydown") {
    const keys={ArrowLeft:i-1,ArrowRight:i+1,Home:0,End:items.length-1};
    if(!(event.key in keys)) return;
    event.preventDefault();
    i=keys[event.key];
  } else {
    const rect=plot.getBoundingClientRect();
    i=Math.round((event.clientX-rect.left)/rect.width*(items.length-1));
  }
  i=Math.max(0,Math.min(i,items.length-1));
  if(root.classList.contains("pairChart")) return inspectPair(root,plot,items,i);
  const [date,value,y]=items[i],label=quoteValue(value,root.dataset.unit,+root.dataset.precision);
  root.querySelector(".quoteLine b").textContent=label;
  root.querySelector(".quoteLine span").textContent=dt(date);
  plot.setAttribute("aria-valuenow",i+1);
  plot.setAttribute("aria-valuetext",dt(date)+" · "+label);
  const line=plot.querySelector("i");
  line.style.left=(items.length===1?50:100*i/(items.length-1))+"%";
  line.firstChild.hidden=y==null;
  if(y!=null) line.firstChild.style.top=y/1.8+"%";
}
for(const name of ["pointermove","pointerdown","keydown"]) document.addEventListener(name,inspectSeries);

function publicPreview(p) {
  if(p.consultas) return `<div class="marketConsent">
    <b>${h(p.nome)} · ${h(p.periodo)}</b>
    <p class="small">Duas consultas a ${h(p.host)}, uma por código. O Quantirect calcula a comparação localmente. A fonte recebe os códigos e o período.</p>
    ${details("Conferir as duas consultas",p.consultas.map(c=>"https://"+c.host+c.caminho).join("\n"))}</div>`;
  return `<div class="marketConsent">
    <b>${h(p.nome)} · ${h(p.periodo)}</b>
    <p class="small">${h(p.host)} receberá somente o código e o período da série. A consulta não envia sua conversa, carteira ou credenciais.</p>
    <details><summary>Conferir consulta</summary><pre>${h("https://"+p.host+p.caminho)}</pre></details></div>`;
}
function publicReport(d) {
  if(d.metodo==="quantirect.par/1") return pairReport(d);
  return `<section class="publicReport"><strong class="sourceNote">${h(d.nome)} · ${h(d.fonte)}</strong>
    ${marketChart(d.pontos,d.unidade,d.casas)}
    <p class="small">${h(d.uso)}</p>
    <details><summary>Origem e horário da consulta</summary>
    ${check("Extração",new Date(d.obtido_em).toLocaleString("pt-BR"))}
    ${check("Fonte","https://"+d.host+d.caminho)}${check("SHA-256",d.sha256)}</details></section>`;
}
function seriesPermission(p) {
  return '<section class="permission"><h2 id="scopeTitle" tabindex="-1">Revisar consulta pública</h2>'+
    publicPreview(p)+'<div class="actions">'+btn("fetchSeries","Consultar "+h(p.host),"solid")+
    btn("cancel","Cancelar","outline")+'</div></section>';
}
function localReport(d) {
  const c=d.cadastro, l=d.liquidez;
  const states={VIGENTE:"Negociação declarada no FCA",SEM_DETALHE:"Detalhe ausente na última versão disponível",
    ENCERRADO:"Negociação encerrada segundo o FCA",SEM_VINCULO:"Sem vínculo conhecido no FCA",AMBIGUO:"Vínculo ambíguo"};
  const info=c.cvm?h(c.emissor)+" · CVM "+h(c.cvm):h(d.codigo);
  const notices=c.avisos.map(a=>`<div class="marketDoc"><b>${h(a.categoria)} · v${a.versao}</b>
    <small>Disponível em ${dt(a.disponivel)} · entregue em ${dt(a.entrega)}</small>
    ${a.assunto?"<p>"+h(a.assunto)+"</p>":""}${a.url?'<a class="link" target="_blank" rel="noreferrer noopener" href="'+h(a.url)+'">Documento CVM ↗</a>':""}</div>`).join("");
  const historico=c.historico.map(x=>`<div class="marketDoc">
    <b>FCA ${h(x.documento)} · v${x.versao}</b> · disponível em ${dt(x.disponivel)}
    <small>Recebido em ${dt(x.entrega)} · referência ${dt(x.referencia)}</small>
    ${x.vinculos.map(v=>h(v.especie)+" · "+dt(v.inicio)+" a "+(v.fim?dt(v.fim):"fim não informado")).join("<br>")||"Sem detalhe deste papel na versão."}</div>`).join("");
  return `<h3>${h(d.codigo)} · fechamento bruto</h3>
    <div class="sourceNote">${info}</div>
    ${marketChart(d.pontos,"cent")}
    <div class="marketStats">
      <span>Variação de preço<b>${pct(d.variacao)}</b></span>
      <span>Cotações<b>${d.barras} de ${d.janela||d.sessoes}</b></span>
      <span>Menor volume diário<b>${cent(l.minimo_cent)}</b></span>
    </div>
    <p class="${l.cumpre?"small":"small warn"}">Piso de ${cent(l.piso_cent)} por sessão · ${
      l.cumpre===null?"cobertura incompleta":l.cumpre?"atingido em todas as sessões observadas":l.abaixo.length+" sessões abaixo do piso"}.</p>
    <p class="small">${d.universo_observado} códigos observados até o corte. Calendário ${h(d.calendario)}. Preços brutos, sem ajuste de proventos.</p>
    ${d.sessoes<d.janela?'<p class="warn small">A janela solicitada excede o histórico disponível.</p>':""}
    ${d.faltas.length?details("Sessões sem cotação",d.faltas.map(dt)):""}
    ${l.abaixo.length?details("Dias abaixo do piso",l.abaixo.map(dt)):""}
    <details><summary>Volume financeiro por sessão</summary>${marketChart(d.pontos.map(p=>({dia:p.dia,valor:p.volume_cent})),"cent")}</details>
    <h3>Emissor e eventos</h3>
    <p class="small ${c.estado==="VIGENTE"?"":"warn"}">${h(states[c.estado])} · corte de ${dt(d.corte)} às 20h (UTC−03)</p>
    ${historico?'<details><summary>Cadastro histórico · '+h(c.cnpj)+'</summary>'+historico+'</details>':""}
    <details><summary>Divulgações do emissor · ${c.avisos.length}</summary>
      <small>Divulgações sem horário ficam disponíveis no dia seguinte. Avisos não geram lançamentos financeiros.</small>
      ${notices||'<p>Sem documentos vinculados neste recorte.</p>'}</details>
    ${d.tem_eventos?details("Eventos financeiros e revisões · "+d.eventos.length,d.eventos):
      '<p class="small warn">Sem arquivo de eventos. Não é possível calcular o retorno total deste ativo.</p>'}
    ${d.referencia?check("Série externa · "+d.referencia.nome,pct(d.referencia.variacao)+" · licença declarada, sem homologação"):""}
    <details><summary>Base e limites</summary>
      <p class="small">As simulações usam a referência equiponderada. O histórico completo de composição do Ibovespa não está disponível.</p>
      ${details("Hashes dos arquivos",d.arquivos)}</details>`;
}
async function prepareMarket(codigos,d,current) {
  const rec=await api("mercado/recorte",{codigos,ate:d.corte.slice(0,10),janela:d.janela});
  if(!current()) return;
  $("dialog").close();
  const child=fresh();
  child.piloto=rec.id;
  child.mercado=true;
  child.messages.push(message('<strong class="sourceNote">Mercado brasileiro · somente local</strong>'+
    '<p>'+h(rec.universo.join(", "))+' · '+rec.cobertura.map(dt).join(" a ")+
    ' · '+rec.sessoes+' pregões</p><p class="small">'+h(rec.origem.nota)+'</p>'));
  switchTo(child);
  fill(rec.sessoes>4?"Escolha "+Math.min(2,rec.universo.length)+" "+(rec.universo.length===1?"ação":"ações")+
    " por menor volatilidade de 3 pregões, rebalanceamento diário, limite de 45% e saldo em caixa.":"");
}
async function marketView() {
  modal("Mercado brasileiro",'<div id="marketView" role="region" aria-label="Séries de mercado"></div>');
  const root=$("marketView");
  const catalog=await api("mercado/catalogo",{});
  if(!root.isConnected) return;
  root.innerHTML=`<div class="actions marketTabs"><button type="button" id="publicTab" class="outline" aria-pressed="true">Consulta pública</button>
    <button type="button" id="localTab" class="outline" aria-pressed="false">Histórico local</button>
    <button type="button" id="radarTab" class="outline" aria-pressed="false">Radar local</button></div>
    <div id="marketControls"></div><div id="marketData" aria-live="polite"></div>`;
  const controls=$("marketControls"),data=$("marketData");
  let ticket=0,preset=null;
  const current=id=>id===ticket&&root.isConnected&&$("dialog").open;
  const fail=(id,e)=>{if(current(id)) data.innerHTML='<p class="neg" role="alert">'+h(e.message)+'</p>';};
  function tab(local) {
    ticket++;
    $("publicTab").setAttribute("aria-pressed",local===false);
    $("localTab").setAttribute("aria-pressed",local===true);
    $("radarTab").setAttribute("aria-pressed",local==="radar");
    data.replaceChildren();
    controls.replaceChildren();
  }
  $("radarTab").onclick=()=>{
    tab("radar");
    if(!catalog.local) {
      controls.innerHTML='<p>O radar usa os arquivos locais de preços. Abra o painel com a pasta autorizada ou compare duas ações em Consulta pública.</p><pre>python -m quantirect painel --mercado "PASTA"</pre>';
      return;
    }
    radarView(controls,data,()=>++ticket,current,fail,(codigo,d)=>{
      preset={codigo,d};
      $("localTab").click();
    });
  };
  $("publicTab").onclick=()=>{
    tab(false);
    controls.innerHTML=`<div class="quoteControls"><label>Ativo ou indicador<select id="quoteCode">${Object.entries(catalog.publicas).map(
      ([k,v])=>'<option value="'+h(k)+'">'+h(v)+'</option>').join("")}</select></label>
      <label id="compareQuoteLabel">Comparar com<select id="compareQuote"></select></label></div>`;
    const select=$("quoteCode"),second=$("compareQuote");
    select.onchange=()=>{
      const pair=catalog.acoes.includes(select.value);
      $("compareQuoteLabel").hidden=!pair;
      second.innerHTML='<option value="">Só este ativo</option>'+(pair?catalog.acoes.filter(s=>s!==select.value).map(s=>'<option>'+h(s)+'</option>').join(""):"");
      return second.onchange();
    };
    second.onchange=async()=>{
      const id=++ticket;
      data.replaceChildren();
      try {
        const q=await api("mercado/previa",{codigo:select.value+(second.value?"+"+second.value:"")});
        if(!current(id)) return;
        const p=q.previa.serie;
        data.innerHTML=publicPreview(p)+'<button id="loadSeries" class="solid">'+icon("search")+" Consultar "+h(p.host)+'</button>'+
          '<p class="small">Na conversa, experimente “Compare PETR4 e VALE3” ou “Gráfico da Selic”.</p>';
        $("loadSeries").onclick=async()=>{
          data.innerHTML='<p role="status">Consultando '+h(p.host)+'…</p>';
          try {
            const r=await api("mercado/serie",{consentimento:q.consentimento});
            if(current(id)) data.innerHTML=publicReport(r.serie);
          } catch(e) {
            fail(id,e);
            if(current(id)) {
              const again=document.createElement("button");
              again.className="outline";
              again.textContent="Revisar nova consulta";
              again.onclick=second.onchange;
              data.append(again);
            }
          }
        };
      } catch(e) { fail(id,e); }
    };
    select.value=catalog.acoes[0];
    select.onchange();
  };
  $("localTab").onclick=()=>{
    tab(true);
    if(!catalog.local) {
      controls.innerHTML='<p>Abra o painel indicando a pasta de preços e documentos autorizados.</p><pre>python -m quantirect painel --mercado "PASTA"</pre>';
      return;
    }
    controls.innerHTML=`<form id="localMarket">
      <div class="marketFields"><label>Ativo<input id="marketCode" list="marketCodes" autocomplete="off" maxlength="12" placeholder="Código"></label>
        <datalist id="marketCodes"></datalist>
        <label>Corte<input id="marketDay" type="date"></label>
        <label>Pregões<select id="marketWindow">${[0,5,21,63,126,252].map(n=>'<option value="'+n+'">'+(n||"Todos")+'</option>').join("")}</select></label>
      </div>
      <button type="submit" class="outline">${icon("search")} Consultar histórico</button>
    </form>`;
    const form=$("localMarket");
    if(preset) {
      $("marketCode").value=preset.codigo;
      $("marketDay").value=preset.d.corte.slice(0,10);
      $("marketWindow").value=preset.d.janela;
      preset=null;
    }
    form.oninput=()=>{ticket++;data.replaceChildren();};
    form.onsubmit=async e=>{
      e.preventDefault();
      const id=++ticket;
      const params={codigo:$("marketCode").value.trim().toUpperCase()||null,ate:$("marketDay").value||null,
        janela:+$("marketWindow").value};
      data.innerHTML='<p role="status">Conferindo arquivos locais…</p>';
      try {
        const d=await api("mercado/local",params);
        if(!current(id)) return;
        $("marketCode").value=d.codigo;
        $("marketDay").value=d.corte.slice(0,10);
        $("marketCodes").innerHTML=Object.keys(d.opcoes).sort().map(k=>'<option value="'+h(k)+'" label="'+h(d.opcoes[k])+'"></option>').join("");
        data.innerHTML=localReport(d)+`<section class="marketStudy"><h3>Simular neste período</h3>
          <p class="small">Escolha os códigos separados por vírgulas. O piso acima é uma conferência descritiva. A regra será revisada na conversa local.</p>
          <label>Universo da carteira<input id="marketBasket" maxlength="400" value="${h(d.codigo)}"></label>
          <button type="button" class="solid" id="useMarket">Preparar hipótese ${icon("arrow")}</button>
          <p role="alert" class="neg" id="basketError"></p></section>`;
        $("useMarket").onclick=async ev=>{
          const b=ev.currentTarget;
          b.disabled=true;
          const codigos=$("marketBasket").value.toUpperCase().trim().split(/[,;\s]+/).filter(Boolean);
          try {
            await prepareMarket(codigos,d,()=>current(id));
          } catch(e) {
            if(current(id)) {b.disabled=false;$("basketError").textContent=e.message;}
          }
        };
      } catch(e) { fail(id,e); }
    };
    form.requestSubmit();
  };
  $("publicTab").click();
}
