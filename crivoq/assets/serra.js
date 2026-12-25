// Campo de alturas e projeção ortográfica adaptados do estudo de movimento do kit.
// A malha é independente das séries financeiras. Cada curva oclui a encosta atrás dela.
const reduced=matchMedia("(prefers-reduced-motion: reduce)");
let paused=false;
try { paused=localStorage.getItem("quantirect:pausa")==="1"; } catch {}
let disposeScene=()=>{};
const {sin,cos,PI}=Math;
function terrain(x,z) {
  const peak=(a,b,w,d,k)=>k*Math.exp(-(((x-a)/w)**2+((z-b)/d)**2));
  const u=x+.047*sin(z*5+x*2)+.019*sin(24*z-3*x);
  const v=z+.075*sin(12*x)+.034*cos(24*x-z*2);
  const h=peak(.13,-.18,.48,.56,.6)+peak(.225,-.12,.087,.41,.59)+peak(-.18,-.28,.11,.32,.39)
    +peak(.02,-.1,.05,.22,.32)+peak(.49,-.3,.13,.34,.39)+peak(-.52,.12,.16,.43,.39)+peak(-.13,.45,.3,.18,.21);
  let detail=0;
  for(let p=2;p<=32;p*=2)
    detail+=(sin(9*u*p+cos(v*p*5)+2*v*p)*cos(4*v*p+u*2*p)+.6*cos(17*u*p-2*v*p))/p**1.32;
  return (h*(1+.27*detail)+.053*(1+detail))*(1-x*x)**.95*(1-z*z);
}
const meshes=new Map();
function mountain(c,small) {
  const m=small?78:114, n=small?192:296;
  if(!meshes.has(m)) {
    const rows=[];
    for(let j=0;j<=m;j++){
      const z=2*j/m-1, heights=new Float32Array(n+1);
      for(let i=0;i<=n;i++) heights[i]=terrain(2*i/n-1,z)*98;
      rows.push({z:z*126, heights, alpha:sin(PI*j/m)**.78});
    }
    meshes.set(m,rows);
  }
  const rows=meshes.get(m);
  const horizon=new Float32Array(720);
  c.lineWidth=small?1.25:1;
  c.lineJoin="round";
  return (t,x,y)=>{
    const a=-.075+.072*sin(.38*t)+x*.16, b=.295+.015*cos(.5*t)-y*.04;
    const ca=cos(a),sa=sin(a),sb=sin(b),cb=cos(b);
    c.clearRect(0,0,720,210);
    const ink=c.createLinearGradient(12,0,708,0);
    ink.addColorStop(0,"#52906300");
    ink.addColorStop(.22,"#85ca8cc9");
    ink.addColorStop(.54+.085*sin(.44*t),"#ddf8ac");
    ink.addColorStop(.75,"#95dba8ca");
    ink.addColorStop(1,"#52906300");
    c.strokeStyle=ink;
    // Horizonte por coluna. Projetar da frente para trás evita preencher mais de
    // cem polígonos opacos e rasterizar curvas que nunca seriam vistas.
    horizon.fill(210);
    const step=n/(696*ca), slope=sa*sb/ca;
    for(let j=m;j>=0;j--) {
      const {z,heights,alpha}=rows[j];
      const left=360-348*ca-z*sa, top=147+(-348*sa+z*ca)*sb;
      const limit=Math.min(720,left+696*ca);
      let pen=false;
      c.beginPath();
      for(let u=Math.max(0,Math.ceil(left));u<limit;u++) {
        const f=(u-left)*step, i=Math.floor(f);
        const y=top+(u-left)*slope-(heights[i]+(f-i)*(heights[i+1]-heights[i]))*cb;
        if(y>=horizon[u]) {pen=false;continue;}
        if(pen) c.lineTo(u,y);
        else c.moveTo(u,y);
        horizon[u]=y;
        pen=true;
      }
      c.globalAlpha=alpha*(.865+.065*cos(z*.03-1.2*t));
      c.stroke();
    }
  };
}
function orbit(c) {
  c.lineWidth=3;
  return t=>{
    c.clearRect(0,0,320,210);
    const angle=t*.86;
    for(let j=0;j<50;j++){
      const u=j*PI/25, twist=u*1.5+angle;
      c.beginPath();
      for(let i=0;i<=26;i++){
        const v=i*PI/13, a=37*cos(v), b=16*sin(v);
        const radius=88+a*cos(twist)-b*sin(twist);
        const x=radius*cos(u),y=.49*radius*sin(u)+a*sin(twist)+b*cos(twist)+10*sin(3*u+angle);
        c.lineTo(160+x+.34*y,105+.89*y-.32*x);
      }
      c.strokeStyle=`rgba(179,238,155,${.49+.29*sin(u)})`;
      c.stroke();
    }
  };
}
function scene() {
  disposeScene();
  const stop=paused||reduced.matches;
  $("motion").innerHTML=icon(stop?"play":"pause");
  $("motion").title= reduced.matches ? "Movimento reduzido pelo sistema" : stop?"Ativar movimento":"Pausar movimento";
  $("motion").setAttribute("aria-label",$("motion").title);
  $("motion").disabled=reduced.matches;
  const host=$("pending")||$("landscape");
  if(stop || !host.getClientRects().length) return;
  const mini=host.id==="pending";
  const canvas=document.createElement("canvas");
  canvas.setAttribute("aria-hidden","true");
  let raf,observer,typing,visible=false,removed=false,prev=-100,t=0,x=0,y=0,tx=0,ty=0,draw;
  function aim(e) {
    if(e.pointerType!=="touch") {tx=2*e.clientX/innerWidth-1; ty=2*e.clientY/innerHeight-1;}
  }
  function tick(now) {
    if(removed || !visible || document.hidden) return;
    if(now-prev>=32) {
      t+=Math.min(50,now-prev)/1000;
      prev=now;
      x+=(tx-x)*.092; y+=(ty-y)*.092;
      try { draw(t,x,y); } catch { cleanup(); return; }
    }
    raf=requestAnimationFrame(tick);
  }
  function edit() {
    clearTimeout(typing);
    cancelAnimationFrame(raf);
    typing=setTimeout(()=>{typing=null;resume()},400);
  }
  function resume() {
    cancelAnimationFrame(raf);
    if(visible && !removed && !typing && !document.hidden) raf=requestAnimationFrame(tick);
  }
  function cleanup() {
    removed=true;
    observer?.disconnect();
    clearTimeout(typing);
    $("text").removeEventListener("input",edit);
    cancelAnimationFrame(raf);
    window.removeEventListener("pointermove",aim);
    document.removeEventListener("visibilitychange",resume);
    canvas.remove();
    host.classList.remove("live");
  }
  disposeScene=cleanup;
  try {
    const c=canvas.getContext("2d");
    if(!c) return;
    const small=host.clientWidth<460,scale=mini?1:small?1.25:2;
    canvas.width=(mini?320:720)*scale;
    canvas.height=210*scale;
    c.scale(scale,scale);
    draw=mini?orbit(c):mountain(c,small);
    draw(0,0,0);
    host.append(canvas);
    host.classList.add("live");
    observer=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;resume()});
    observer.observe(canvas);
    document.addEventListener("visibilitychange",resume);
    if(!mini) {
      window.addEventListener("pointermove",aim,{passive:true});
      $("text").addEventListener("input",edit);
    }
  } catch { cleanup(); }
}
function toggleMotion() {
  paused=!paused;
  try { localStorage.setItem("quantirect:pausa",paused?"1":"0"); } catch {}
  document.documentElement.classList.toggle("paused",paused);
  scene();
}
document.documentElement.classList.toggle("paused",paused);
reduced.addEventListener("change",scene);
