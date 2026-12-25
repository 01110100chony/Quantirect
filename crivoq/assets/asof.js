// O laboratório tem confirmação, vínculo e download independentes do estudo pai.
let lab;
function openLab(s) {
  const e=s.study;
  lab={study:e};
  if(e.memoria.mercado==="acoes") {
    modal("AsOf Lab · Inspeção temporal",`<p>Qual documento estava disponível no corte?</p>
      <label>Data ou horário ISO com fuso<input id="asof-corte" value="${h(s.day||e.plano.politicas.periodo[0])}"></label>
      <label>Instrumento<select id="asof-simbolo">${e.plano.dados.universo.map(v=>`<option>${h(v)}</option>`).join("")}</select></label>
      ${btn("asof-inspecionar","Inspecionar corte","solid")}<div id="asof-leitura" aria-live="polite"></div>`);
  } else {
    modal("AsOf Lab · Cenários LTN",`<p>Compare calendários hipotéticos com o estudo aberto. A grade cobre as três regras de referência na base integral.</p>
      ${btn("asof-planejar","Revisar plano de cenários","solid")}`);
  }
}
async function labRequest(action,value,button) {
  const current=lab, e=current.study;
  if(current.busy || e!==session.study) return;
  const payload={id:e.id};
  if(action==="executar") {
    if(!value || value!==current.plan?.id) throw Error("Revise o plano de cenários.");
    payload.confirmado=value;
    current.plan=null;
  }
  if(action==="inspecionar") {
    payload.quando=$("asof-corte").value;
    payload.simbolo=$("asof-simbolo").value;
    $("asof-leitura").replaceChildren();
  }
  current.busy=true;
  current.report=null;
  button.disabled=true;
  const old=button.textContent;
  button.textContent=action==="executar"?"Conferindo calendários…":"Consultando…";
  $("modalError").textContent="";
  try {
    const report=await api("asof/"+action,payload,true);
    if(current!==lab || !$("dialog").open || session.study!==e) return;
    const x=report.obj;
    if(x.estudo!==e.id || (action==="executar" && x.plano.id!==value)) throw Error("Resposta AsOf sem vínculo com a confirmação.");
    if(action==="planejar") {
      current.plan=x;
      modal("AsOf Lab · Confirmar grade",check("Estudo pai",x.estudo)+
        check("Regra e critério",x.regra+" · "+x.criterio+" · "+x.politicas.custo_pb+" pb de custo")+
        check("Grade",x.mascaras.length+" calendários · "+x.hipotese)+
        details("Datas, máscaras e políticas",{datas:x.datas,mascaras:x.mascaras,politicas:x.politicas})+
        details("ID completo do plano",x.id)+btn("asof-executar","Confirmar e calcular "+x.mascaras.length+" cenários","solid",x.id));
    } else if(action==="inspecionar") {
      const d=x.documento,t=x.decisao;
      current.report=report;
      $("asof-leitura").innerHTML=check("Corte e classe",x.corte+" · "+source(x))+
        (d?check("Documento disponível",d.fonte)+check("Período e disponibilidade",d.periodo+" · "+d.disponivel_em)+
          (d.conta?check("Conta "+d.conta,d.demonstracao+" · recebido em "+d.recebido_em+" · "+d.convencao):"")+
          check("Lucro no período",d.lucro_brl==null?"Ausente":"R$ "+n(d.lucro_brl,0))+
          (d.acumulado_ano_brl!=null?check("Lucro acumulado no ano","R$ "+n(d.acumulado_ano_brl,0)):""):
          check("Inspeção inconclusiva",x.motivo))+
        (t?check("Decisão no corte","Alvo "+(t.alvo_anterior_pb??"—")+" → "+t.alvo_pb+" pb · quantidade planejada "+t.quantidade_planejada)+
          check("Execução vinculada",t.execucoes.map(z=>dt(z.dia)+" · "+z.q).join(", ")||"Sem negócio vinculado"):
          check("Decisão","Sem decisão registrada no corte"))+
        x.avisos_do_recorte.map(a=>check("Aviso do recorte",a)).join("")+details("Inspeção completa",x)+
        btn("asof-baixar","Baixar inspeção JSON","outline");
    } else {
      current.report=report;
      const y=x.cenarios.find(v=>v.mascara===x.testemunha);
      modal("AsOf Lab · Cenários LTN",check("Cobertura",x.cobertura.avaliados+" de "+x.cobertura.total+" calendários")+
        check("Fonte e política",e.origem.fonte+" · "+x.plano.politicas.corte)+
        check("Inversões do critério",x.inversoes+" · "+(x.custo_minimo==null?"Mínimo não estabelecido":"mínimo de "+x.custo_minimo+" datas omitidas"))+
        (y?check("Primeiro efeito · máscara "+y.mascara,"Entrada "+dt(y.primeira_entrada?.dia)+" · decisão "+dt(y.primeira_decisao?.dia)+
          " · ordem "+dt(y.primeira_ordem?.dia)+" · saldo "+dt(y.primeiro_saldo_comparavel?.dia)):"")+
        check("Conferência","Livro e recontagem em Python · Lean não executado")+
        x.divergencias.map(d=>check("Divergência · máscara "+d.mascara,d.motivo)).join("")+
        table(["Máscara","Omissões","Excesso CDI","Primeira compra"],x.cenarios.map(v=>row([h(v.mascara),h(v.custo),cent(v.excesso_cent),dt(v.primeira_compra)])))+
        btn("asof-baixar","Baixar relatório JSON","outline"));
    }
  } catch(error) {
    if(current===lab) {
      if(action==="executar") openLab(session);
      notify(error.message);
    }
  } finally {
    current.busy=false;
    button.disabled=false;
    button.textContent=old;
  }
}
