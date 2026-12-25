// A escala horizontal usa tempo civil. Em comparações, a união das datas conserva
// lacunas em vez de projetar saldos para dias que a outra agenda não contém.
let chartObserver;
function chartMarkup(first,second,compare=false) {
  return `<div class="legend"><span>${h(first)}</span>${second?`<span>${h(second)}</span>`:""}</div>
    <div id="plot" tabindex="0" role="slider" aria-label="Sessão do gráfico" aria-describedby="chartHelp">
      <svg aria-hidden="true"></svg><div id="tip" hidden></div>
    </div>
    <div class="between plotFoot">
      <span id="chartHelp" class="small"><span class="keys">${compare?"Setas para percorrer as duas agendas":"Setas para explorar · Enter para abrir a sessão"}</span><span class="touch">Toque na curva para escolher uma data</span></span>
      <div id="selection"></div>
    </div>`;
}
function drawChart(s,compare) {
  const plot=$("plot");
  if(!plot) return;
  const study=s.study, base=study.memoria.saldos;
  const a=new Map(base.map(x=>[x.dia,x.nav_cent]));
  const b=new Map(compare ? s.other.memoria.saldos.map(x=>[x.dia,x.nav_cent]) :
    refOK(study) ? base.map(x=>[x.dia,x.referencia_cent]) : []);
  const days=Array.from(new Set([...a.keys(),...b.keys()])).sort();
  if(!compare && s.months) {
    const end=new Date(days.at(-1)+"T00:00:00Z");
    const d=end.getUTCDate();
    end.setUTCMonth(end.getUTCMonth()-s.months,1);
    end.setUTCDate(Math.min(d,new Date(Date.UTC(end.getUTCFullYear(),end.getUTCMonth()+1,0)).getUTCDate()));
    const start=end.toISOString().slice(0,10);
    days.splice(0,days.findIndex(day=>day>=start));
  }
  if(!days.length) return;
  const times=days.map(Date.parse), last=days.length-1;
  const values=days.flatMap(day=>[a.get(day),b.get(day)]).filter(Number.isFinite);
  if(!values.length) return;
  const min=Math.min(...values), max=Math.max(...values);
  const raw=Math.max(1,(max-min)/4), unit=10**Math.floor(Math.log10(raw));
  const step=unit*[1,2,2.5,5,10].find(v=>v*unit>=raw);
  const low=Math.min(min,Math.round(min/step)*step), high=Math.max(low+step,Math.ceil(max/step)*step);
  const money=v=>v==null?"Sem sessão":cent(v);
  const field=compare?"compareDay":"day";
  const label=compare?"Estudo B":study.resumo.referencia;
  const svg=plot.querySelector("svg"), tip=$("tip");
  let width,height,left,X,Y;
  let chosen=days.indexOf(s[field]), index=chosen>=0?chosen:last;
  let active=false;
  plot.setAttribute("aria-valuemin","1");
  plot.setAttribute("aria-valuemax",days.length);
  function inspect(i,show=true,commit=false) {
    active=show;
    index=Math.max(0,Math.min(last,i));
    const day=days[index], x=X(index);
    const summary=dt(day)+" · "+money(a.get(day))+(b.size?" · "+label+" "+money(b.get(day)):"");
    plot.setAttribute("aria-valuenow",index+1);
    plot.setAttribute("aria-valuetext",summary);
    if(commit) {
      chosen=index;
      s[field]=day;
      if(!compare) $("selection").innerHTML=btn("day",icon("calendar")+dt(day),"link",day)+
        (cfg.offline?"":btn("question","Perguntar "+icon("arrow"),"link",day));
      else $("selection").textContent=dt(day);
    }
    const markers=svg.querySelector(".markers");
    tip.hidden=!show;
    if(!show){markers.innerHTML="";return;}
    markers.innerHTML=`<path d="M${x} 8V${height-31}" stroke="var(--muted)" stroke-dasharray="3 3"/>`+
      [a,b].map((series,j)=>series.get(day)==null?"":`<circle cx="${x}" cy="${Y(series.get(day))}" r="4" fill="var(--series${j})" stroke="var(--bg)"/>`).join("");
    tip.innerHTML=`<b>${dt(day)}</b><div class="pos">${compare?"A":"Carteira"} · ${money(a.get(day))}</div>`+
      (b.size?`<div class="reference">${h(label)} · ${money(b.get(day))}</div>`:"");
    const tw=tip.offsetWidth;
    tip.style.left=Math.min(width-tw,Math.max(0,x+tw+14>width?x-tw-14:x+14))+"px";
    tip.style.top=(Y(a.get(day)??b.get(day))<height/2?height-tip.offsetHeight-34:6)+"px";
  }
  function paint() {
    width=plot.clientWidth; height=plot.clientHeight;
    if(!width) return;
    left=width<480?60:75;
    X=i=>left+(width-left-14)*(times[i]-times[0])/(times[last]-times[0]||1);
    Y=v=>12+(height-44)*(high-v)/(high-low);
    function curve(series,j) {
      let path="",started=false;
      for(let i=0;i<=last;i++){
        const v=series.get(days[i]);
        if(v==null){ started=false; continue; }
        path+=(started?"L":"M")+X(i).toFixed(2)+" "+Y(v).toFixed(2);
        started=true;
      }
      const end=series.get(days[last]);
      return `<g fill="var(--series${j})"><path fill="none" stroke="currentColor" style="color:var(--series${j})" stroke-width="${j?1.65:2}" ${j?'stroke-dasharray="5 4"':""} d="${path}"/>${end!=null?`<circle cx="${X(last)}" cy="${Y(end)}" r="3.2"/>`:""}</g>`;
    }
    let guides="",ticks="";
    for(let v=Math.ceil(low/step)*step;v<=high;v+=step) {
      const y=Y(v);
      const label=step>=100000&&v%100000===0 ? n(v/100000,0)+" mil" : n(v/100,step%100?2:0);
      guides+=`<text y="${y+4}">${label}</text><path d="M${left} ${y}H${width-14}" stroke="var(--grid)" stroke-dasharray="2 4"/>`;
    }
    const count=Math.min(last,Math.max(2,Math.min(6,Math.floor((width-left)/80))));
    let prev=-100;
    for(let k=0;k<=count;k++) {
      const i=Math.round(last*k/(count||1)),x=X(i);
      if(k!==count && (x-prev<60||X(last)-x<72)) continue;
      prev=x;
      const date=dt(days[i]);
      ticks+=`<text x="${x}" y="${height-7}" text-anchor="${k===count?"end":k?"middle":"start"}">${times[last]-times[0]<7.9e9?date.slice(0,5):date.slice(3,6)+date.slice(-2)}</text>`;
    }
    svg.innerHTML=guides+ticks+`<g class="curves">${curve(b,1)}${curve(a,0)}</g><g class="markers"></g>`;
    inspect(index,active,chosen>=0);
  }
  const reveal=compare?"seenPair":"seen";
  if(!s[reveal]) { plot.classList.add("reveal");s[reveal]=true; }
  plot.addEventListener("animationend",()=>plot.classList.remove("reveal"));
  function nearest(event) {
    const x=event.clientX-plot.getBoundingClientRect().left;
    let lo=0,hi=last;
    while(lo<hi) {
      const mid=(lo+hi)>>1;
      if(X(mid)<x) lo=mid+1; else hi=mid;
    }
    return lo && x-X(lo-1)<X(lo)-x ? lo-1 : lo;
  }
  plot.onpointermove=e=>{if(e.pointerType!=="touch")inspect(nearest(e))};
  plot.onpointerleave=()=>inspect(chosen<0?last:chosen,chosen>=0);
  plot.onclick=e=>inspect(nearest(e),true,true);
  plot.onfocus=()=>inspect(index);
  plot.onkeydown=e=>{
    const moves={ArrowLeft:index-1,ArrowRight:index+1,ArrowUp:index+1,ArrowDown:index-1,Home:0,End:last,PageUp:index+21,PageDown:index-21};
    if(Object.hasOwn(moves,e.key)){e.preventDefault();inspect(moves[e.key],true,true);}
    if(e.key==="Escape"){chosen=-1;inspect(last,false);$("selection").replaceChildren();s[field]="";}
    if(e.key==="Enter"&&!compare){e.preventDefault();selectDay(days[index]);}
  };
  paint();
  chartObserver=new ResizeObserver(()=>{if(plot.clientWidth!==width || plot.clientHeight!==height)paint()});
  chartObserver.observe(plot);
}
