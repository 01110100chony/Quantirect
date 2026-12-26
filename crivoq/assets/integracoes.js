// Gestão local. O cliente autorizado nunca recebe os controles deste diálogo.
async function integrationView() {
  if(offline) return;
  modal("Integrações",'<div id="localAccess" aria-live="polite">Conferindo acessos…</div>');
  const root=$("localAccess"), dialog=$("dialog");
  const current=()=>root.isConnected&&dialog.open;
  const call=(path,params={})=>api("integracoes/"+path,params);
  const stamp=t=>new Date(t*1000).toLocaleString("pt-BR",{dateStyle:"short",timeStyle:"short"});
  const button=(key,title,cls="outline")=>`<button type="button" class="${cls}" data-int="${key}">${title}</button>`;
  let info, busy=false;
  const study=id=>historyRows.find(s=>s.id===id);
  const title=id=>h(study(id)?.titulo||"Estudo")+" · "+short(id);
  const org=id=>h(info.autorizacoes.find(a=>a.id===id)?.organizacao||"Sem autorização");
  dialog.addEventListener("close",()=>root.replaceChildren(),{once:true});

  async function refresh(note="") {
    const [result]=await Promise.all([call("painel"),history()]);
    if(!current()) return;
    info=result;
    const active=info.autorizacoes.filter(a=>a.estado==="ATIVA");
    const pending=info.pedidos.filter(p=>p.estado==="PENDENTE"&&active.some(a=>a.id===p.acesso));
    root.innerHTML=`<div class="between"><b>Python e MCP local</b>
      ${button("reload","Atualizar","quiet")}</div>
      <p class="small">Compartilhe apenas os estudos selecionados. Cada reprodução precisa da sua aprovação neste painel.</p>
      ${note?'<p role="status" class="sourceNote">'+h(note)+'</p>':""}
      ${pending.length?`<h3>Para sua revisão · ${pending.length}</h3>`:""}
      ${pending.map(p=>`<div class="accessRow">
        <b>${org(p.acesso)} · reprodução estrita</b>
        <div>${title(p.estudo)}</div>
        <p class="small">${h(source(study(p.estudo)||{}))} · ${stamp(p.criada)} · pedido ${short(p.id)}</p>
        ${details("Conferir identificadores",{estudo:p.estudo,pedido:p.id,acesso:p.acesso})}
        <div class="actions">${button("yes-"+p.id,"Aprovar e reproduzir","solid")}${button("no-"+p.id,"Recusar")}</div></div>`).join("")}
      <div class="between"><h3>Acessos ativos · ${active.length}</h3>${button("new",icon("plus")+" Novo acesso","solid")}</div>
      ${active.map(a=>`<section class="accessRow"><div class="between"><b>${h(a.organizacao)}</b>${button("revoke-"+a.id,"Revogar","quiet")}</div>
        <div class="small">Até ${stamp(a.expira)} · ${a.chamadas}/${info.chamadas} chamadas · ${a.pedidos}/${info.limite_pedidos} pedidos</div>
        <details><summary>${a.estudos.length? a.estudos.length+" estudo(s) autorizado(s)":"Somente propostas"}</summary>
        ${a.estudos.map(id=>'<p class="small">'+title(id)+'</p>').join("")}<small>Acesso ${short(a.id)}</small></details></section>`).join("")}
      ${!active.length?'<p class="small">Nenhuma ferramenta externa tem acesso por este canal.</p>':""}
      ${info.pedidos.length?`<details><summary>Histórico de pedidos</summary>${info.pedidos.map(p=>
          `<div class="accessRow">${org(p.acesso)} · ${title(p.estudo)}
            <p class="small">${stamp(p.criada)} · ${h(p.estado==="PENDENTE"&& !pending.includes(p)?"EXPIRADA":p.estado)} · ${short(p.id)}</p>
            ${p.resultado?details("Resultado da reprodução",p.resultado):""}</div>`).join("")}</details>`:""}
      <details><summary>Registro de acesso · últimos 50 eventos</summary>
        ${info.acessos.map(e=>`<div class="accessRow"><b>${org(e.acesso)} · ${h(e.operacao)}</b>
          <p class="small">${stamp(e.instante)} · ${h(e.estado)} · ${e.duracao_ms} ms · ${cent(e.custo_externo_cent)}</p>
          ${details("Conferir registro",e)}</div>`).join("")||'<p class="small">Nenhum evento registrado.</p>'}</details>
      <details><summary>Como conectar</summary>
        <p>Crie um acesso. Para MCP, instale o extra <code>quantirect[mcp]</code> e defina a variável de ambiente <code>QUANTIRECT_CHAVE</code> no cliente. Use a pasta deste diário.</p>
        <pre>python -m quantirect --pasta "PASTA_DO_DIARIO" mcp</pre>
        <p class="small">O servidor usa entrada e saída padrão. Só o cliente que você configurar recebe as respostas. Confira como ele trata os dados antes de compartilhar.</p></details>`;
    dialog.scrollTop=0;
  }

  function form() {
    root.innerHTML=`<form id="accessForm">
      <label>Organização<input id="accessOrg" maxlength="70" required autocomplete="off" placeholder="Nome da equipe ou organização"></label>
      <div class="between"><b>Estudos para compartilhar</b><span class="small" id="shareCount">0 de 20</span></div>
      <p class="small">Deixe a seleção vazia para permitir apenas propostas locais.</p>
      <div class="scopeList">${historyRows.map(s=>`<label><input name="estudo" type="checkbox" value="${h(s.id)}">
        <span>${h(s.titulo)}<small>${h(source(s))} · ${cent(s.final_cent)} · ${short(s.id)}</small></span></label>`).join("")||
        '<p class="small">Este diário ainda não tem estudos.</p>'}</div>
      <p>Válido por ${info.segundos/3600} hora · ${info.chamadas} chamadas · ${info.limite_pedidos} pedidos de reprodução</p>
      <p class="small">Quem tiver a chave poderá ler os resultados selecionados, fazer perguntas e comparar estudos. A integração não executa novos planos nem usa o Azure.</p>
      <div class="actions"><button class="solid" id="grantAccess" type="submit">Autorizar acesso</button>${button("reload","Cancelar","quiet")}</div></form>`;
    const f=$("accessForm");
    const selected=()=>new FormData(f).getAll("estudo");
    f.onchange=()=>{
      const size=selected().length;
      $("shareCount").textContent=size+" de 20";
      $("grantAccess").disabled=size>20;
    };
    f.onsubmit=e=>{
      e.preventDefault();
      perform(async()=>{
        const dados={organizacao:$("accessOrg").value.trim(),estudos:selected()};
        const a=await call("autorizar",dados);
        if(!current()) return;
        root.innerHTML=`<h3>Acesso autorizado · ${h(dados.organizacao)}</h3>
          <p>Guarde a chave agora. Ela só aparece uma vez e expira em ${stamp(a.expira)}.</p>
          <label>QUANTIRECT_CHAVE<input id="integrationKey" type="password" readonly autocomplete="off"></label>
          <div class="actions">${button("copy","Copiar chave","solid")}${button("show","Mostrar")}${button("reload","Concluir","quiet")}</div>
          <p class="small">Use a chave no cliente autorizado. Evite colá-la na conversa, em arquivos versionados ou na linha de comando.</p>`;
        $("integrationKey").value=a.chave;
      });
    };
    $("accessOrg").focus();
  }
  async function perform(work) {
    if(busy) return;
    busy=true;
    $("modalError").textContent="";
    try {await work();}
    catch(e) {if(current()) reportError(e);}
    finally {busy=false;}
  }
  root.onclick=e=>{
    const target=e.target.closest("[data-int]");
    if(!target) return;
    const [op,id]=target.dataset.int.split("-");
    perform(async()=>{
      if(op==="new") return form();
      if(op==="reload") return refresh();
      if(op==="copy") {
        await navigator.clipboard.writeText($("integrationKey").value);
        target.textContent="Chave copiada";
        return;
      }
      if(op==="show") {
        const input=$("integrationKey");
        input.type=input.type==="password"?"text":"password";
        target.textContent=input.type==="password"?"Mostrar":"Ocultar";
        return;
      }
      if(op==="revoke") {
        await call("revogar",{acesso:id});
        return refresh("Acesso revogado. Os pedidos pendentes foram cancelados.");
      }
      if(op==="yes"||op==="no") {
        const p=info.pedidos.find(p=>p.id===id);
        target.textContent=op==="yes"?"Reproduzindo com Lean…":"Recusando…";
        try {
          const r=await call("decidir",{pedido:id,estudo:p.estudo,aprovar:op==="yes"});
          return refresh(r.estado==="NEGADA"?"Pedido recusado.":r.estado==="CONCLUIDA"?
            "Reprodução estrita concluída. Consulte o histórico de pedidos.":"A reprodução não passou na conferência estrita. Consulte o histórico de pedidos.");
        } catch(e) {if(current()) await refresh(); throw e;}
      }
    });
  };
  await refresh();
}
