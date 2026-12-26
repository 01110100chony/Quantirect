// O caderno guarda pontos de retomada explícitos, sem o HTML da conversa.
async function notebook() {
  if(offline||session.pending) return;
  const s=session, catalogo=s.catalogo||[], consultas=s.consultas||[];
  const canSave=!s.piloto&&(s.p||catalogo.length||s.draft.trim());
  modal("Conversas salvas",`
    <p>Salve apenas o que quiser retomar neste computador. Cada cópia fica na pasta do diário até você excluí-la.</p>
    `+(canSave?`<form id="notebookSave" autocomplete="off">
      <label>Nome da conversa<input id="noteTitle" required maxlength="80"></label>
      <p class="small">Inclui o rascunho, a sequência de propostas e as perguntas sobre bases e o estudo atual.
      Comparações, arquivos e autorizações ficam de fora. Evite dados confidenciais.</p>
      <button type="submit" class="solid">Salvar uma cópia</button></form>`:
      (s.piloto?'<p class="small">Esta base é restrita. Reabra a simulação em Estudos.</p>':
      '<p class="small">Escreva uma hipótese ou abra um estudo para salvar sua primeira versão.</p>'))+
    '<h3>Neste diário</h3><p class="small">Retomar reconstrói as respostas em português local. Elas podem diferir da leitura assistida. Simular exige nova revisão.</p>'+
    '<div id="notebookItems" role="status">Consultando o caderno…</div>');
  const items=$("notebookItems");
  if(canSave) {
    const campo=$("noteTitle");
    campo.value=(s.noteTitle||s.p?.titulo||catalogo[0]||"Nova hipótese").slice(0,80);
    campo.select();
    $("notebookSave").onsubmit=event=>{
      event.preventDefault();
      const titulo=campo.value.trim();
      noteAction(async()=>{
        await api("caderno/salvar",{titulo,proposta:s.p?.id||null,estudo:s.study?.id||null,
          memoria:s.study?.economia||null,rascunho:s.draft,catalogo,consultas});
        s.noteTitle=titulo;
        $("dialog").close();
        notify("Conversa salva neste diário.");
      });
    };
  }
  const {conversas}=await api("caderno/listar",{});
  if(items!==$("notebookItems")) return;
  items.innerHTML=conversas.map((c,i)=>`<div class="notebookEntry">
    <div><b>`+h(c.titulo)+`</b><small>`+h(new Date(c.utc).toLocaleString("pt-BR"))+
    (c.estudo?" · Estudo "+short(c.estudo):" · Rascunho")+`</small></div>
    <div class="actions">`+btn("retomar",c.estudo?"Retomar com estudo":"Retomar","outline",i)+
    btn("excluir-conversa","Excluir","quiet",i)+`</div></div>`).join("")||
    '<p class="small">Nenhuma conversa salva.</p>';
  items.onclick=event=>{
    const b=event.target.closest("button");
    if(!b) return;
    const c=conversas[+b.dataset.v];
    if(b.dataset.a==="retomar") return noteAction(()=>resumeNote(c));
    modal("Excluir conversa?",'<p>Esta ação remove a cópia <b>'+h(c.titulo)+
      '</b> do caderno. As propostas e os estudos do diário serão preservados.</p>'+
      '<div class="actions"><button type="button" class="outline neg" id="deleteNote">Excluir cópia</button>'+
      btn("caderno","Cancelar","quiet")+'</div>');
    $("deleteNote").onclick=()=>noteAction(async()=>{
      await api("caderno/excluir",{id:c.id});
      await notebook();
    });
  };
}

async function noteAction(work) {
  const dialog=$("dialog");
  if(dialog.dataset.saving) return;
  dialog.dataset.saving="1";
  $("modalError").textContent="";
  try { await work(); }
  catch(error) { reportError(error); }
  finally { delete dialog.dataset.saving; }
}

async function resumeNote(c) {
  // A abertura reconstrói o assunto no servidor. A revisão anterior deve terminar antes disso.
  if(session.plan) {
    interrupt(session);
    draw();
  }
  forgetEpisode(session);
  await revocation;
  const note=await api("caderno/abrir",{id:c.id,estudo:c.estudo});
  if((note.estudo?.id||null)!==c.estudo) throw Error("A conversa não corresponde ao estudo escolhido.");
  const s=fresh();
  s.noteTitle=note.titulo;
  s.messages.push(message("<b>"+h(note.titulo)+"</b><p>Conversa retomada localmente. As respostas foram reconstruídas sem IA.</p>"));
  function restore({texto,resultado:q}) {
    if(s.study&&(q.estudo!==s.study.id||q.memoria!==s.study.economia))
      throw Error("A consulta não corresponde ao estudo aberto.");
    s.messages.push(message(h(texto),true),message(answer(s,q)+references(q,s)));
    return texto;
  }
  s.catalogo=note.catalogo.map(restore);
  for(const p of note.propostas) {
    s.messages.push(message(h(p.pedido),true),message("<p>"+h(p.resposta)+"</p>"));
    s.p=p;
  }
  if(note.estudo) {
    s.guia=null;
    attach(s,note.estudo);
    s.tab="talk";
    s.consultas=note.consultas.map(restore);
    if(note.consultas.length) episode(s,note.consultas.at(-1).resultado);
  } else {
    Object.assign(s.flags,note.recorte);
    s.reopen=s.p?.estado==="PRONTA"&&!note.rascunho;
  }
  s.draft=note.rascunho;
  s.cursor=[s.draft.length,s.draft.length];
  remote=false;
  renderMode();
  $("dialog").close();
  switchTo(s);
  $("form").scrollIntoView({block:"nearest"});
  $("text").focus({preventScroll:true});
}
