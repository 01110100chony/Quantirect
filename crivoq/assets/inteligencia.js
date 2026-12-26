// A seleção vale apenas nesta página. Cada envio exige sua própria prévia.
let intelligence=null, remote=false, revocation=Promise.resolve();
function provider() {
  return intelligence?.simulado?"Simulado":"Azure";
}
function renderMode() {
  const button=$("mode");
  if(!offline&&session.piloto) {
    $("azureShortcut").hidden=true;
    button.dataset.a=session.mercado?"market":"pilot";
    button.classList.remove("remote");
    button.innerHTML=icon("cube")+"Português local";
    button.title="Dados históricos B3 e CVM · uso local";
    return;
  }
  $("azureShortcut").hidden=offline||!intelligence?.editavel||remote;
  button.dataset.a=offline?"help":"mode";
  button.classList.toggle("remote",remote);
  button.innerHTML=icon(offline?"library":"cube")+(offline?"Demonstração offline":
    remote?h(provider())+"<span>· "+h(intelligence.implantacao)+"</span>":"Português local");
  button.title=offline?"Sobre a demonstração":"Escolher modo de pesquisa";
}
function budget() {
  const b=intelligence.limites;
  return check("Por investigação",b.chamadas+" chamadas · "+b.rodadas+" rodadas · "+
    n(b.tokens,0)+" tokens · "+b.segundos+" s")+
    check("Tarifa máxima",b.preco==null?"Custo desconhecido. Sem tabela de preços.":
      "US$ "+n(b.preco/1e6,6)+" por milhão de tokens"+(b.teto!=null?" · teto de US$ "+n(b.teto/1e6,6):""))+
    details("Todos os limites",b);
}
function savedAzure(x) {
  const profile=x?.cofre?.perfil;
  if(!profile) return;
  const container=$("savedAzure");
  const dados=check("Implantação",profile.implantacao)+check("Endpoint",profile.endpoint)+
    check("Autenticação",profile.auth==="chave"?"Chave de API":"Microsoft Entra ID")+
    '<div class="actions"><button type="button" class="outline" id="azureLoad">Usar perfil salvo</button>'+
    '<button type="button" class="quiet" id="azureForget">Esquecer perfil</button></div>';
  container.innerHTML=x.disponivel&&!$("azureForm")?
    '<details><summary>Perfil salvo no Windows · '+h(profile.implantacao)+'</summary>'+dados+'</details>':
    '<h3>Perfil salvo para este diário</h3>'+dados;
  $("azureLoad").onclick=()=>changeAzure({carregar:profile.revisao}).catch(reportError);
  $("azureForget").onclick=()=>{
    modal("Esquecer perfil do Azure",check("Implantação",profile.implantacao)+check("Endpoint",profile.endpoint)+
      '<p>O perfil será excluído do Gerenciador de Credenciais do Windows. Esta aba voltará ao modo local. Outras abas já configuradas mantêm sua conexão.</p>'+
      '<div class="actions"><button type="button" class="outline" id="azureDelete">Excluir perfil salvo</button>'+
      btn("mode","Cancelar","quiet")+'</div>');
    $("azureDelete").onclick=()=>changeAzure({esquecer:profile.revisao}).catch(reportError);
    $("modal").querySelector('[data-a="mode"]').focus();
  };
}
function preferences() {
  const x=intelligence;
  modal("Modo de pesquisa",
    '<h3>Português local'+(!remote?" · ativo":"")+'</h3>'+
    '<p>Regras e consultas determinísticas no seu computador. Funciona sem rede.</p>'+
    (remote?btn("local","Revogar e voltar ao modo local","outline"):"")+
    '<h3>'+h(x?.simulado?"Simulado · teste sem rede":"Microsoft Foundry no Azure")+(remote?" · ativo":"")+'</h3>'+
    (x?.simulado?"":'<p>'+h(x?.disponivel||!x?.editavel?x?.diagnostico||"Consultando o servidor local…":
        x.cofre?.perfil?"Confira o destino e use o perfil salvo ou configure outro recurso.":
        "Informe seu endpoint, a implantação e a forma de acesso para usar o Azure.")+'</p>')+
    '<div id="savedAzure"></div>'+
    (x?.editavel?'<div class="actions">'+btn("azure-config",icon("sliders")+
      (x.disponivel?" Editar configuração":" Configurar Azure"),x.disponivel?"outline":"solid")+
      (x.personalizado?btn("azure-clear","Remover desta aba","quiet"):"")+'</div>':"")+
    (x?.endpoint&&!x.simulado?check("Endpoint",x.endpoint)+check("Autenticação",x.auth==="chave"?"Chave de API":"Microsoft Entra ID"):"")+
    (x?.disponivel?check("Implantação",x.implantacao)+
      '<p>Confira a prévia a cada rodada. Pergunte sobre conceitos ou escreva “Pesquise sobre covariância”. A prévia mostra o contexto e os trechos incluídos. O cálculo e a confirmação permanecem locais.</p>'+
      (x.simulado?"":'<p class="warn">Cada chamada pode gerar cobrança. Confira o recurso, os créditos e as cotas na assinatura antes de autorizar.</p>')+
      '<div class="actions">'+(remote?btn("probe","Testar conexão com prévia","outline"):
      btn("azure",x.simulado?"Usar simulador":"Usar Azure","solid"))+'</div>'+budget():""));
  savedAzure(x);
}
function azureConfig() {
  const x=intelligence;
  if(!x?.editavel||offline) return;
  modal("Configurar Azure",`
    <div id="savedAzure"></div>
    <form id="azureForm" autocomplete="off">
      <p>Em Microsoft Foundry, abra a implantação e copie o endpoint do recurso e o nome da implantação.</p>
      <label>Endpoint do recurso
        <input id="azureEndpoint" required type="url" maxlength="160" spellcheck="false" autocapitalize="none"
          placeholder="https://meu-recurso.openai.azure.com/" aria-describedby="azureHelp">
      </label>
      <small id="azureHelp">Aceita a raiz ou o endereço de Responses ou Chat Completions. O painel usa Chat Completions v1.</small>
      <label>Nome da implantação
        <input id="azureDeployment" required maxlength="64" spellcheck="false" autocapitalize="none" placeholder="gpt-6-luna">
      </label>
      <label>Autenticação
        <select id="azureAuth"><option value="chave">Chave de API</option><option value="entra">Microsoft Entra ID</option></select>
      </label>
      <label id="azureKeyField">Chave de API
        <input id="azureKey" type="password" autocomplete="off" spellcheck="false" minlength="8" maxlength="512"
          placeholder="Cole a chave do recurso">
      </label>
      <small id="azureIdentity" hidden>Usa a identidade já conectada no computador. Requer o pacote azure-identity no servidor.</small>
      `+(x.cofre?.estado==="disponivel"?`
      <label><span><input type="checkbox" id="azureSave" aria-describedby="azureSaveHelp">
        `+(x.cofre.perfil?"Substituir o perfil salvo":"Salvar o perfil neste computador")+`</span></label>
      <small id="azureSaveHelp">O Gerenciador de Credenciais do Windows guardará o perfil e a chave, se usada, para o seu usuário neste diário.</small>`:
      x.cofre?.estado==="indisponivel"?'<small>Gerenciador de Credenciais indisponível. A configuração será temporária.</small>':"")+`
      <div class="azurePrivacy">`+icon("shield")+`<span>Por padrão, a configuração vale só nesta aba. Cada envio ao Azure pede sua autorização e pode gerar cobrança.</span></div>
      <p id="azureError" role="alert" class="neg"></p>
      <div class="actions"><button type="submit" class="solid">Aplicar e usar Azure</button>`+btn("mode","Voltar","outline")+`</div>
    </form>`);
  const form=$("azureForm"), key=$("azureKey"), auth=$("azureAuth");
  savedAzure(x);
  $("azureEndpoint").value=x.endpoint||x.cofre?.perfil?.endpoint||"";
  $("azureDeployment").value=x.implantacao||x.cofre?.perfil?.implantacao||"";
  auth.value=x.auth||x.cofre?.perfil?.auth||"chave";
  auth.onchange=()=>{
    const active=auth.value==="chave";
    key.value="";
    key.disabled=!active;
    key.required=active;
    $("azureKeyField").hidden=!active;
    $("azureIdentity").hidden=active;
  };
  auth.onchange();
  form.onsubmit=async event=>{
    event.preventDefault();
    if(form.inert) return;
    const data={endpoint:$("azureEndpoint").value.trim(),implantacao:$("azureDeployment").value.trim(),
                auth:auth.value,chave:key.value.trim()};
    if($("azureSave")?.checked) data.salvar=x.cofre.perfil?.revisao||"";
    key.value="";
    form.inert=true;
    $("azureError").textContent="";
    try {
      await changeAzure(data);
    } catch(error) {
      if(form.isConnected) {
        form.inert=false;
        $("azureError").textContent=error.message;
        $("azureError").scrollIntoView({block:"nearest"});
      }
    } finally {data.chave="";}
  };
  ($("azureLoad")||$("azureEndpoint")).focus();
}
async function changeAzure(data) {
  const dialog=$("dialog");
  if(offline||!intelligence?.editavel||dialog.dataset.saving) return;
  dialog.dataset.saving="1";
  const close=dialog.querySelector('[data-a="close"]');
  close.disabled=true;
  try {
    await revocation;
    intelligence=await api("azure/configurar",data);
    forgetEpisode(session);
    interrupt(session);
    remote=!data.remover&&!data.esquecer;
    renderMode();
    draw();
    preferences();
    const aviso=data.esquecer?"Perfil excluído do Windows. Português local ativo.":
      data.remover?"Configuração removida desta aba. Português local ativo.":
      (data.salvar!==undefined?"Perfil salvo no Windows. ":"")+"Azure ativo nesta aba. Nenhum dado foi enviado ao Azure.";
    $("modal").insertAdjacentHTML("afterbegin",'<p role="status" class="pos">'+aviso+'</p>');
    if(remote) $("modal").querySelector('[data-a="probe"]').focus({preventScroll:true});
  } finally {
    close.disabled=false;
    delete dialog.dataset.saving;
  }
}
function usage(receipt) {
  const cost=receipt.custo_estimado;
  return h(receipt.chamadas)+(receipt.chamadas===1?" chamada":" chamadas")+" · "+
    (receipt.tokens==null?"tokens desconhecidos":n(receipt.tokens,0)+" tokens informados")+
    (receipt.uso_completo===false?" (uso parcial)":"")+
    (cost==null?" · custo desconhecido":" · estimativa de US$ "+n(cost,6));
}
function topics(values) {
  const names={maior_queda:"Maior queda",pior_dia:"Pior pregão",desempenho:"Retorno",custos:"Custos",estresse:"Cenários",parecer:"Parecer"};
  return values.map(k=>names[k]||k).join(" · ");
}
function receiptView(receipt) {
  if(!receipt) return "";
  return '<details class="receipt"><summary>'+h(provider())+' · '+usage(receipt)+' · Recibo</summary>'+
    check("Estado",receipt.estado)+
    check("Ferramentas",receipt.ferramentas.map(x=>x.nome+(x.temas?" · "+topics(x.temas):"")).join(", ")||"Nenhuma")+
    receipt.envios.map((x,i)=>check("Chamada "+(i+1),
      [x.ms==null?"":n(x.ms,0)+" ms",x.uso?n(x.uso.entrada,0)+" tokens de entrada · "+n(x.uso.saida,0)+" de saída":"Uso desconhecido",x.falha].filter(Boolean).join(" · "))).join("")+
    (receipt.pendente?check("Pendente",receipt.pendente):"")+
    '<pre>'+h(JSON.stringify(receipt,null,2))+'</pre></details>';
}
function scopeField([key,value]) {
  if(key==="orientacao") return check("Conversa educativa","Explicação em texto, sem acesso ao motor. Cálculos e simulações ficam no computador.");
  if(key==="conversa") return '<details><summary>Contexto enviado · '+value.length+
    (value.length===1?' troca':' trocas')+'</summary>'+value.map(t=>check("Pergunta",t.pergunta)+check("Explicação",t.explicacao)).join("")+'</details>';
  if(key==="fontes") return "";
  if(key==="fundo") return check("Fundo da maior queda",dt(value));
  if(key==="obrigatorios") return check("Temas pedidos",topics(value)||"Diagnóstico geral");
  if(key==="aberta") return check("Seleção de temas",value?"O modelo pode priorizar até três temas.":"Somente os temas pedidos.");
  if(key==="leitura" && Array.isArray(value)) {
    return check("Trechos interpretados",value.map(item=>item.ref+" “"+item.trecho+"” ("+item.campo+")").join(" · ")||"Nenhum");
  }
  if(key==="contexto") {
    const labels={perfil:"Perfil",estado:"Estado",dois:"Dois papéis",filtrar:"Remover 14 datas"};
    return check("Contexto",Object.entries(value).map(([k,v])=>
      (labels[k]||k)+" · "+(v===true?"sim":v===false?"não":renderValue(v))).join(" / "));
  }
  return check(key,renderValue(value));
}
function publicSources(sources,preview=false) {
  if(!sources?.length) return "";
  const wiki=sources.some(f=>f.origem?.startsWith("Wikipédia"));
  const papers=sources.some(f=>f.origem&&!f.origem.startsWith("Wikipédia"));
  return '<div class="publicSources"><strong class="sourceNote">'+
    (preview?'Trechos para enviar ao Azure':'Fontes da explicação')+'</strong>'+
    sources.map(f=>'<div class="publication"><small>'+h([f.origem,f.ano].filter(Boolean).join(" · "))+'</small>'+
      '<a class="link" href="'+h(f.url)+'" target="_blank" rel="noopener noreferrer">'+
      h(f.titulo)+' '+icon("edit",14)+'</a><details'+(preview?" open":"")+'><summary>Trecho '+h(f.id)+
      '</summary><p class="small">'+h(f.trecho)+'</p></details></div>').join("")+
    (papers?'<small>Trechos de resumos. Confira o texto completo e a revisão por pares na publicação.</small>':"")+
    (wiki?'<small>Colaboradores da Wikipédia · CC BY-SA 4.0 · trechos abreviados.</small>':"")+'</div>';
}
function searchPreview(b) {
  if(!b) return "";
  const source=(id,label,description)=>'<label class="sourceChoice"><input type="checkbox" name="webSource" value="'+
    id+'"'+(b.selecionadas.includes(id)?" checked":"")+'><span>'+h(label)+
    '<small>'+h(description)+'</small></span></label>';
  const button=intelligence.simulado?"Simular pesquisa":"Autorizar pesquisa";
  return (b.solicitada?'<div class="webLookup">':
    '<details class="webLookup"><summary>Pesquisar fontes públicas antes de enviar</summary>')+
    '<p class="small">'+(intelligence.simulado?"Teste local sem rede. ":
      "Cada site marcado receberá o mesmo termo. Use apenas conceitos públicos. ")+
    'Você revisa os trechos antes de autorizar o Azure.</p>'+
    '<label>Termo de busca<input id="webTerm" aria-describedby="searchError" autocomplete="off" required maxlength="100" minlength="2" value="'+h(b.termo)+'"></label>'+
    '<small id="searchError" class="neg" role="alert"></small>'+
    '<fieldset class="sourceList" aria-describedby="searchError"><legend>Onde pesquisar</legend>'+
    source("ipea","Ipea · estudos brasileiros",b.destinos.ipea)+
    source("crossref","Crossref · publicações com DOI",b.destinos.crossref)+
    source("arxiv","arXiv · preprints e artigos",b.destinos.arxiv)+
    '<div class="wikiChoice">'+source("wiki","Wikipédia","Enciclopédia")+
      '<select aria-label="Idioma e destino da Wikipédia" id="webLang"><option value="pt">'+h(b.destinos.pt)+'</option>'+
      '<option value="en">'+h(b.destinos.en)+'</option></select></div></fieldset>'+
    '<p class="small">Para Crossref e arXiv, prefira o termo em inglês. O Luna responde em português.</p>'+
    btn("lookup",icon("search")+button,"outline","",button)+(b.solicitada?'</div>':'</details>');
}
function searchError(message,field=$("webTerm")) {
  $("searchError").textContent=message;
  field.setAttribute("aria-invalid","true");
  field.focus({preventScroll:true});
  $("searchError").scrollIntoView({block:"center"});
}
function prepareSearch(correction) {
  const input=$("webTerm");
  if(!input) return;
  const box=input.closest(".webLookup");
  box.oninput=()=>{
    $("searchError").textContent="";
    box.querySelector("[aria-invalid]")?.removeAttribute("aria-invalid");
  };
  if(!correction) return;
  const {choice,error}=correction;
  if(box.tagName==="DETAILS") box.open=true;
  input.value=choice.termo;
  $("webLang").value=choice.idioma;
  for(const source of box.querySelectorAll("input[name=webSource]"))
    source.checked=choice.origens.includes(source.value);
  searchError(error.message);
}
function permissionView(q) {
  const p=q.previa, r=q.recibo;
  if(p.serie) return seriesPermission(p.serie);
  if(p.busca?.solicitada) return '<section class="permission" aria-labelledby="scopeTitle">'+
    '<h2 id="scopeTitle" tabindex="-1">Pesquisar fontes públicas</h2>'+check("Pergunta",p.envio.texto)+
    searchPreview(p.busca)+btn("cancel","Cancelar","quiet")+'</section>';
  const tools={
    get_public_series:"Pedir série pública para o gráfico",list_capabilities:"Capacidades",search_datasets:"Pesquisar bases",inspect_dataset:"Conferir cobertura",
    inspect_session:"Consultar sessão",retrieve_evidence:"Ler evidências",inspect_asof:"Conferir disponibilidade",
      analyze_study:"Analisar o estudo",
    compare_studies:"Comparar estudos",validate_strategy:"Validar intenção",compile_strategy:"Compilar regra",
    prepare_backtest:"Preparar prévia do plano"
  };
  const tool=name=>tools[name]||name;
  return '<section class="permission" aria-labelledby="scopeTitle">'+
    '<h2 id="scopeTitle" tabindex="-1">'+h(provider())+' · Revisar envio</h2>'+
    '<p class="small">Envio '+(r.chamadas+1)+' · '+h(p.implantacao)+' · '+usage(r)+'</p>'+
    (!intelligence.simulado?check("Destino",p.endpoint):"")+
    (q.aviso?'<p class="warn" role="alert">'+h(q.aviso)+(p.fontes?' Confira os trechos antes de continuar.':' Revise antes de tentar novamente.')+'</p>':"")+
    (p.envio.texto?check("Pedido",p.envio.texto):"")+
    Object.entries(p.envio).filter(([k])=>k!=="texto").map(scopeField).join("")+
    searchPreview(p.busca)+publicSources(p.fontes,true)+
    (p.resultados.length?'<h3>Resultados a compartilhar</h3>'+
      p.resultados.map(x=>'<b>'+h(tool(x.nome))+'</b>'+
        (x.argumentos.temas?check("Temas selecionados",topics(x.argumentos.temas)):"")+
        '<p class="small">'+h(Object.keys(x.dados).join(" · "))+'</p>'+
        '<pre tabindex="0">'+h(JSON.stringify(x.dados,null,2))+'</pre>').join(""):"")+
    check("Ferramentas permitidas",p.ferramentas.map(tool).join(", ")||"Nenhuma")+
    check("Reserva acumulada",n(r.reserva_tokens,0)+" de "+n(intelligence.limites.tokens,0)+" tokens"+
      (r.custo_max_usd==null?"":" · até US$ "+n(r.custo_max_usd,6)))+
    details("Requisição completa, sem credenciais",p.corpo)+
    '<details><summary>Orçamento da investigação</summary>'+budget()+'</details>'+
    '<p class="small">'+(intelligence.simulado?"Simulação de contrato. Nenhum dado sai do computador.":
      "Esta chamada envia os dados acima ao Azure e pode ter custo. Ao cancelar, só é possível interromper envios futuros.")+
      ' Revise novamente antes de cada envio. Esta ação não executa estudos.</p>'+
    '<div class="actions">'+btn("authorize",intelligence.simulado?"Autorizar simulação de envio":"Autorizar este envio","solid")+
      btn("cancel","Cancelar","outline")+btn("local","Voltar ao modo local","quiet")+'</div></section>';
}
function waiting(s) {
  if(s.permission) return permissionView(s.permission);
  return '<div class="pending" role="status"><span id="pending">'+icon("wave",24)+'</span>'+
    h(s.pending)+(s.assisting?btn("cancel","Cancelar","outline"):"")+'</div>';
}
function renderValue(value) {
  if(value==null) return "Desconhecido";
  if(Array.isArray(value)) return value.map(renderValue).join(" · ")||"—";
  return typeof value==="object"?JSON.stringify(value):String(value);
}
function structuredIntent(ir) {
  if(!ir) return "";
  const fields=ir.campos.map(x=>{
    const origin=/^[a-f0-9]{64}$/.test(x.fonte)?short(x.fonte):h(x.fonte);
    const citations=x.trechos.map(t=>"“"+h(t)+"”").join(" · ");
    return '<div class="line"><b>'+h(x.campo)+'</b><span>'+h(renderValue(x.valor))+
      '<small>'+h(x.origem)+(origin?" · "+origin:"")+(citations?" · "+citations:"")+'</small></span></div>';
  }).join("");
  const summary=["pedido","herdado","padrão"].flatMap(origin=>{
    const count=ir.campos.filter(x=>x.origem===origin).length;
    const labels={pedido:"do pedido",herdado:count===1?"herdado":"herdados",padrão:count===1?"padrão":"padrões"};
    return count?[count+" "+labels[origin]]:[];
  });
  return '<details class="intent evidence"><summary>Interpretação e origem dos campos'+
    (summary.length?" · "+h(summary.join(" · ")):"")+'</summary>'+
    (ir.pendencias.length?check("A esclarecer",ir.pendencias.join(" · ")):"")+
    fields+details("Intenção completa em JSON",ir)+'</details>';
}
function references(q,s,dayLinked=false) {
  if(!q.referencias?.length) return "";
  let risk=false;
  const days=new Set();
  const rows=q.referencias.map(r=>{
    const target=r.estudo&&(r.estudo===s.study?.id?s.study:
      s.pair&&s.other?.id===r.estudo?s.other:null);
    if(r.estudo && (!target || r.memoria!==target.economia) || r.memoria&&!r.estudo)
      throw Error("Evidência sem vínculo com a memória autorizada.");
    if(target && target===s.study) {
      if(/adversario|critica|robustez|estatistica/.test(r.campo)) risk=true;
      if(r.dia&&target.memoria.saldos.some(x=>x.dia===r.dia)) days.add(r.dia);
    }
    const value=r.campo==="memoria.negocios"?n(r.valor.length,0)+" operações no livro do estudo":renderValue(r.valor);
    return check((target?target.id.slice(0,8)+" · ":"")+r.campo,value);
  });
  let links="";
  if(s.study){
    links=link("Abrir evidências","proof")+(risk?link("Ver testes","risks"):"")+
      (dayLinked?"":[...days].slice(0,5).map(d=>btn("day","Abrir livro em "+dt(d),"link",d)).join(""))+
      (s.pair&&s.other?btn("open","Ver estudo B","link",s.other.id):"");
  }
  return '<details class="evidence"><summary>Conferir referências ('+rows.length+')</summary>'+
    rows.join("")+details("Campos e vínculos completos",q.referencias)+'</details>'+
    (links?'<div class="actions">'+links+'</div>':"");
}
// Esperar a invalidação anterior evita que alcance a próxima proposta.
function revoke() {
  revocation=revocation.then(()=>api("cancelar",{})).catch(()=>{
    notify("Não foi possível confirmar a interrupção no servidor. Recarregue a página.");
  });
}
function interrupt(s) {
  if(s.assisting||s.plan||(s.pending&&!s.executing)) revoke();
  s.decide?.(false);
  s.permission=s.decide=null;
  s.assisting=false;
  if(s.plan) {
    s.lastPlan=s.plan;
    s.plan=null;
    s.reopen=true;
  }
}
function stopAssistance(s) {
  interrupt(s);
  if(s.pending) {
    const ticket=++s.request;
    s.pending="";
    s.error="Consulta interrompida. A resposta final continua pendente.";
    revocation.then(q=>{
      if(q?.recibo&&s.request===ticket) {
        s.messages.push(message(receiptView(q.recibo)));
        draw(s);
      }
    });
  }
  draw();
  if(s.tab==="talk") $("text").focus();
}
async function investigate(s,current,path,pedido) {
  await revocation;
  if(!current()) return;
  let q;
  if(!remote||s.piloto||(s.pair&&["piloto","mercado"].includes(s.other?.origem.perfil))) {
    q=await api(path,pedido);
    if(!current()||!q.consentimento) return q;
  }
  s.assisting=true;
  s.pending="Preparando a prévia local…";
  draw();
  try {
    if(!q) q=await api("assistir",{modo:"azure",pedido});
    let correction=null;
    while(current() && q.consentimento) {
      s.permission=q;
      draw();
      $("scopeTitle").focus();
      $("scopeTitle").scrollIntoView({block:"start"});
      prepareSearch(correction);
      correction=null;
      const choice=await new Promise(resolve=>{s.decide=resolve});
      if(!choice||!current()) return;
      s.permission=s.decide=null;
      if(choice.serie) {
        s.pending="Consultando "+q.previa.serie.host+"…";
        draw();
        q=await api("mercado/serie",{consentimento:q.consentimento});
        continue;
      }
      if(choice.termo) {
        s.pending="Consultando as fontes selecionadas…";
        draw();
        try {
          q=await api("pesquisar",{consentimento:q.consentimento,...choice});
        } catch(error) {
          if(!current()) return;
          // Só a validação local anterior à consulta mantém a prévia ativa.
          if(error.campo!=="termo") {
            revoke();
            throw error;
          }
          correction={choice,error};
        }
        continue;
      }
      s.pending="Envio "+(q.recibo.chamadas+1)+" · "+(intelligence.simulado?"Simulador":"Azure")+
        (q.previa.resultados.length?" · Conferindo as referências…":" · Consultando o modelo…");
      draw();
      $("review").scrollIntoView({block:"nearest"});
      q=await api("autorizar",{consentimento:q.consentimento});
    }
    if(!current()) return;
    if(q.falha) {
      if(q.recibo) s.messages.push(message(receiptView(q.recibo)));
      throw Error(q.falha+" "+(q.recibo?.pendente||""));
    }
    return q;
  } finally {
    if(current()) {
      s.permission=s.decide=null;
      s.assisting=false;
    }
  }
}
async function probe(s) {
  if(!remote || s.pending) return;
  interrupt(s);
  if(s.tab!=="talk") visit("talk");
  s.messages.push(message("Testar conexão · "+h(provider()),true));
  await request(s,"Preparando teste…",async current=>{
    const q=await investigate(s,current,null,{teste:true});
    if(current()) s.messages.push(message("<p>"+h(q.resposta)+"</p>"+receiptView(q.recibo)));
  });
}
