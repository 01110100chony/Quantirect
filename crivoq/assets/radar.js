// A estatística e as séries base 100 já vêm calculadas do servidor local.
function pairChart(d) {
  const values=d.pontos.flatMap(p=>p.indices);
  const lo=Math.min(...values),hi=Math.max(...values);
  const pad=Math.max((hi-lo)*.08,.1);
  const y=x=>166-152*(x-lo+pad)/(hi-lo+2*pad);
  const last=d.pontos.length-1;
  const pts=d.pontos.map(p=>({...p,y:p.indices.map(y)}));
  const end=pts[last];
  const marker=i=>`<b style="top:${end.y[i]/1.8}%"></b>`;
  const series=d.codigos.map((c,i)=>{
    const curve=pts.map((p,j)=>(j?"L":"M")+(600*j/last).toFixed(2)+","+p.y[i].toFixed(2)).join("");
    return `<path d="${curve}" stroke="var(--series${i})" fill="none" stroke-width="2.3" ${i?'stroke-dasharray="6 4"':""} vector-effect="non-scaling-stroke"/>`;
  }).join("");
  return `<div class="pairChart marketChart" data-points="${h(JSON.stringify(pts))}" data-codes="${h(JSON.stringify(d.codigos))}">
    <div class="between small"><span>Fechamentos em base 100</span><time>${dt(end.dia)}</time></div>
    <div class="pairLegend">${d.codigos.map((c,i)=>`<div><span>${h(c)}</span>
      <b>${n(end.indices[i])}</b><small>R$ ${n(end.fechos[i])}</small></div>`).join("")}</div>
    <div class="marketPlot pairPlot" tabindex="0" role="slider" aria-label="Fechamentos dos dois ativos em base 100"
      aria-valuemin="1" aria-valuemax="${pts.length}" aria-valuenow="${pts.length}"
      aria-valuetext="${h(pairLabel(d.codigos,end))}">
      <svg viewBox="0 0 600 180" preserveAspectRatio="none" aria-hidden="true">
        <path stroke="var(--grid)" stroke-width="1" d="M0 14H600 M0 166H600"/>
        <path stroke="var(--muted)" stroke-width="1" stroke-dasharray="2 5" d="M0 ${y(100)}H600"/>
        ${series}
      </svg><span style="top:${y(100)/1.8}%">100</span><i style="left:100%">${marker(0)}${marker(1)}</i>
    </div>
    <div class="between marketDates"><span>${dt(d.inicio)}</span><span>${d.pontos.length} datas</span><span>${dt(d.fim)}</span></div>
  </div>`;
}
function pairLabel(codes,p) {
  return dt(p.dia)+" · "+codes.map((c,j)=>c+" "+n(p.indices[j])).join(" · ");
}
function inspectPair(root,plot,items,i) {
  const p=items[i];
  root.querySelector("time").textContent=dt(p.dia);
  const line=plot.querySelector("i");
  line.style.left=100*i/(items.length-1)+"%";
  plot.setAttribute("aria-valuenow",i+1);
  plot.setAttribute("aria-valuetext",pairLabel(JSON.parse(root.dataset.codes),p));
  root.querySelectorAll(".pairLegend div").forEach((el,j)=>{
    el.querySelector("b").textContent=n(p.indices[j]);
    el.querySelector("small").textContent="R$ "+n(p.fechos[j]);
    line.children[j].style.top=p.y[j]/1.8+"%";
  });
}
function pairReport(d) {
  const [a,b]=d.codigos.map(h);
  const info=d.origens?d.origens.map(s=>check(s.codigo,new Date(s.obtido_em).toLocaleString("pt-BR"))+
    check("Consulta","https://"+s.host+s.caminho)+check("SHA-256",s.sha256)).join(""):
    check("Calendário",d.calendario)+check("Corte",dt(d.corte))+check("Base",d.arquivo_id);
  const risk=(e)=>e.pico?dt(e.pico)+" → "+dt(e.fundo):"Sem queda";
  const metric=(label,fn)=>`<div><span>${label}</span>${d.ativos.map((e,j)=>`<b>${fn(e,j)}</b>`).join("")}</div>`;
  return `<section class="publicReport pairReport">
    <div class="between"><strong class="sourceNote">${a} × ${b} · ${h(d.fonte)}</strong>
      <button type="button" class="outline" data-pair-csv>${icon("save")} Baixar CSV</button></div>
    ${pairChart(d)}
    <div class="marketStats">
      <span>Correlação de Pearson<b>${n(d.correlacao,3)}</b></span>
      <span>Covariância amostral<b>${n(d.covariancia,8)}</b></span>
      <span>${b} menos ${a}<b>${pp(d.diferenca_pp)}</b></span>
    </div>
    ${d.correlacao==null?'<p class="warn small">Correlação indisponível. São necessários três retornos ou mais e variação nos retornos de ambos os ativos.</p>':""}
    <div class="pairRisk">
      ${metric("No período",e=>h(e.codigo))}
      ${metric("Variação de preço",e=>pct(e.variacao))}
      ${metric("Volatilidade por intervalo",e=>e.volatilidade==null?"—":pct(e.volatilidade).replace(/^\+/,""))}
      ${metric("Queda máxima",e=>pct(e.queda))}
      ${metric("Pico e fundo",risk)}
    </div>
    <p class="small">${d.retornos} retornos simples nas mesmas datas. Preços de fechamento, sem garantia de ajuste por proventos ou eventos. Análise descritiva.</p>
    <details><summary>Como interpretar</summary>
      <p class="small">Os dois papéis partem de 100 para comparar a variação de preços. A linha pontilhada mostra ${b}.</p>
      <p class="small">A correlação compara os movimentos dos retornos. Perto de +1, tendem a andar juntos. Perto de −1, em sentidos opostos. Um valor próximo de zero indica pouca associação linear na amostra.</p>
      <p class="small">A covariância usa retornos em fração e depende da escala. A volatilidade usa o desvio padrão amostral. Não há anualização. A queda máxima vai de um pico ao fundo posterior.</p>
    </details><details><summary>Origem e conferência</summary>${info}${check("Método",d.metodo)}${check("SHA-256 da análise",d.sha256)}</details>
  </section>`;
}
document.addEventListener("click",event=>{
  const target=event.target.closest?.("[data-pair-csv]");
  if(!target) return;
  const chart=target.closest(".pairReport").querySelector(".pairChart");
  const [a,b]=JSON.parse(chart.dataset.codes);
  const lines=[["data",a+"_BRL",b+"_BRL",a+"_base100",b+"_base100",a+"_retorno",b+"_retorno"]];
  for(const p of JSON.parse(chart.dataset.points)) {
    lines.push([p.dia,...[...p.fechos,...p.indices,...p.retornos].map(v=>v==null?"":String(v).replace(".",","))]);
  }
  const text=lines.map(row=>row.join(";")).join("\r\n")+"\r\n";
  download(new Blob(["\ufeff",text],{type:"text/csv;charset=utf-8"}),"Quantirect_"+a+"_"+b+".csv");
});

function radarView(controls,data,begin,current,fail,openLocal) {
  controls.innerHTML=`<form id="radarForm">
    <div class="marketFields">
      <label>Corte<input id="radarDay" type="date"></label>
      <label>Pregões<select id="radarWindow">${[0,5,21,63,126,252].map(n=>'<option value="'+n+'">'+(n||"Todos")+'</option>').join("")}</select></label>
      <label>Piso por sessão (R$)<input id="radarFloor" type="number" min="0" max="10000000000000" step="1" value="5000000" required></label>
    </div>
    <button type="submit" class="outline">Aplicar período e piso</button>
  </form>`;
  const form=$("radarForm");
  form.oninput=()=>{begin();data.replaceChildren();};
  form.onsubmit=async e=>{
    e.preventDefault();
    const id=begin();
    data.innerHTML='<p role="status">Conferindo pregões e volume por código…</p>';
    try {
      const d=await api("mercado/radar",{ate:$("radarDay").value||null,janela:+$("radarWindow").value,
        minimo_cent:Number($("radarFloor").value)*100});
      if(!current(id)) return;
      $("radarDay").value=d.corte.slice(0,10);
      const count=d.linhas.filter(r=>r.completa).length;
      const hits=d.linhas.filter(r=>r.cumpre===true).length;
      data.innerHTML=`<div id="radarList">
        <div class="marketStats radarStats">
          <span>Códigos observados<b>${d.linhas.length}</b></span>
          <span>Cobertura completa<b>${count}</b></span>
          <span>Acima ou no piso<b>${hits}</b></span>
        </div>
        <p class="small">${dt(d.inicio)} a ${dt(d.fim)} · ${d.sessoes} pregões · calendário ${h(d.calendario)}. O piso de ${cent(d.piso_cent)} vale para cada sessão.</p>
        ${d.sessoes<d.alvo?'<p class="small warn">O histórico é menor que a janela solicitada. Selecione menos pregões para comparar.</p>':""}
        <div class="radarFilters"><label>Buscar<input id="radarFind" type="search" placeholder="Código ou emissor" autocomplete="off"></label>
          <label>Cobertura e volume<select id="radarFilter">
            <option value="all">Todos os códigos</option><option value="liquid">Atendem ao piso</option>
            <option value="complete">Janela completa</option><option value="below">Abaixo do piso</option>
            <option value="missing">Com lacunas</option></select></label>
          <label>Ordenar por<select id="radarOrder"><option value="volume">Maior volume mínimo</option>
            <option value="up">Maior variação</option><option value="down">Menor variação</option><option value="name">Código</option></select></label>
        </div>
        <div class="between radarSelection"><div><span id="radarFound" class="small"></span><div id="picked"></div></div>
          <button class="solid" id="compareAssets" type="button" disabled>${icon("compare")} Comparar</button></div>
        <div id="radarGrid" tabindex="0" role="region" aria-label="Códigos e cobertura"></div>
        <p class="small">Selecione dois códigos com dados completos. Clique no código para abrir o histórico. Preços brutos, sem ajuste de proventos.</p>
        <p role="alert" class="neg" id="pairError"></p>
      </div><div id="radarPair" hidden></div>`;
      const picks=new Set(), grid=$("radarGrid");
      const fold=x=>x.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toUpperCase();
      const sorted=(a,b,key,direction)=>a[key]==null||b[key]==null?
        Number(a[key]==null)-Number(b[key]==null):direction*(a[key]-b[key]);
      function selection() {
        $("picked").innerHTML=picks.size?[...picks].map(c=>`<button type="button" class="quiet" data-remove="${h(c)}" aria-label="Remover ${h(c)}">${h(c)} ×</button>`).join(""):"Escolha dois códigos";
        $("compareAssets").disabled=picks.size!==2;
        for(const box of grid.querySelectorAll("input")) {
          box.checked=picks.has(box.value);
          box.disabled=picks.size===2&&!box.checked;
        }
        $("pairError").textContent="";
      }
      function render() {
        const term=fold($("radarFind").value.trim()), filter=$("radarFilter").value, order=$("radarOrder").value;
        const list=d.linhas.filter(r=>fold(r.codigo+" "+r.emissor).includes(term)&&
          ({all:true,liquid:r.cumpre===true,below:r.cumpre===false,complete:r.completa,missing:!r.completa}[filter]));
        list.sort((a,b)=>(order==="name"?0:order==="volume"?(Number(b.completa)-Number(a.completa)||sorted(a,b,"minimo_cent",-1)):
          sorted(a,b,"variacao",order==="up"?-1:1))||a.codigo.localeCompare(b.codigo));
        $("radarFound").textContent=list.length+" de "+d.linhas.length+" códigos";
        grid.innerHTML=list.length?`<div class="radarRow radarHead"><span></span><span>Ativo</span><span>Fechamento</span>
          <span>Variação</span><span>Volume mínimo</span><span>Pregões</span></div>`+
          list.map(r=>`<div class="radarRow">
            ${r.completa&&d.sessoes>=2?`<input type="checkbox" aria-label="Comparar ${h(r.codigo)}" value="${h(r.codigo)}">`:'<span title="Cobertura insuficiente">—</span>'}
            <button class="link" type="button" data-open="${h(r.codigo)}" title="${h(r.emissor||r.codigo)}">${h(r.codigo)}</button>
            <span>${cent(r.fechamento_cent)}</span><span class="${color(r.variacao)}">${pct(r.variacao)}</span>
            <span class="${r.cumpre===false?"warn":""}">${cent(r.minimo_cent)}</span>
            <span class="${r.completa?"":"warn"}">${r.barras}/${d.alvo}</span></div>`).join(""):
          '<p class="small">Nenhum código neste filtro. Tente outro nome ou ajuste o piso.</p>';
        grid.scrollTop=0;
        selection();
      }
      $("radarFind").oninput=render;
      $("radarFilter").onchange=render;
      $("radarOrder").onchange=render;
      $("picked").onclick=ev=>{
        const code=ev.target.closest("[data-remove]")?.dataset.remove;
        if(code){picks.delete(code);selection();}
      };
      grid.onchange=ev=>{
        const box=ev.target;
        if(box.checked) picks.add(box.value); else picks.delete(box.value);
        selection();
      };
      grid.onclick=ev=>{
        const code=ev.target.closest("[data-open]")?.dataset.open;
        if(code) openLocal(code,d);
      };
      $("compareAssets").onclick=async()=>{
        const codes=[...picks], target=$("radarPair"),list=$("radarList");
        list.hidden=true;
        form.hidden=true;
        target.hidden=false;
        target.innerHTML='<p role="status">Comparando os fechamentos…</p>';
        const back=()=>{
          form.hidden=false;list.hidden=false;target.hidden=true;
          target.replaceChildren();
          $("compareAssets").focus();
        };
        try {
          const pair=await api("mercado/comparar",{codigos:codes,ate:d.corte.slice(0,10),janela:d.janela});
          if(!current(id)) return;
          target.innerHTML='<button type="button" id="backToRadar" class="link">← Voltar ao radar</button>'+
            pairReport(pair)+'<button type="button" id="pairStudy" class="solid">Preparar hipótese com o par</button>';
          $("backToRadar").onclick=back;
          $("pairStudy").onclick=async ev=>{
            const b=ev.currentTarget;
            b.disabled=true;
            try {await prepareMarket(codes,d,()=>current(id));}
            catch(e) {if(current(id)){b.disabled=false;reportError(e);}}
          };
          $("dialog").scrollTop=0;
          $("backToRadar").focus();
        } catch(e) {
          if(current(id)){back();$("pairError").textContent=e.message;}
        }
      };
      render();
    } catch(e) {fail(id,e);}
  };
  form.requestSubmit();
}
