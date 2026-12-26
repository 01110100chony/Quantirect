# Pesquisar em português · candidata 0.6.1

O painel começa em **Português local**. Você pode examinar as bases, corrigir uma regra, conferir a DSL e investigar um estudo sem rede, conta ou pacote de IA. A assistência opcional utiliza uma única implantação do Microsoft Foundry no Azure. O Python local continua responsável pelas evidências e pelo plano. A confirmação da simulação é sempre sua.

## Conversar antes de simular

Comece com “oi” ou escreva uma dúvida no campo da conversa. Os atalhos preenchem o campo para você conferir e enviar.

| Pergunta | O que esperar |
|---|---|
| O que é momentum? | Explicação com um exemplo de dois preços fictícios. |
| E como calcula? | Fórmula do último tema. Uma janela de N pregões compara o fechamento atual ao de N pregões atrás. |
| Me dá um exemplo com 42 pregões? | Comparação de duas ações hipotéticas nesse intervalo. |
| Como eu testo isso? | Uma pergunta de pesquisa e um rascunho com a mesma janela. Confira os demais parâmetros ilustrativos. |
| Dá pra testar PETR4? | Conferência na base da conversa. Na conversa do piloto, PETR4 faz parte dos quatro papéis de maio de 2024. Sem cotação ao vivo. |
| Como formular uma hipótese sobre ações que oscilam menos? | Exemplo de seleção por menor volatilidade, editável antes da revisão. |

Use **Editar hipótese** para preencher o campo. Se houver uma proposta ou um estudo, **Usar como nova hipótese** abre uma conversa separada. Para alterar só uma condição da estratégia atual, descreva a correção diretamente na conversa original. Se uma dúvida interromper a revisão, use **Preparar o plano novamente**. Os atalhos para escolher o teto ou preparar o plano novamente ficam desativados enquanto houver um rascunho. Envie ou apague o texto para voltar a usá-los. Apenas **Confirmar e simular** executa o plano revisado.

Em um estudo aberto, “O que é drawdown?” explica o conceito com números fictícios. **Ver queda deste estudo** prepara uma pergunta sobre o caso real daquela simulação. Envie para conferir a data, os valores e as referências. Para perguntar sobre um único estudo durante uma comparação, volte primeiro a **Consultar só A**.

**Português local** usa um catálogo de explicações e exemplos. Inclui “Covariancia?” mesmo sem acento. Em **Azure**, o Luna também pode explicar conceitos que não constam nele. Experimente “O que é meia-vida de um spread?” e depois “Como formular uma hipótese com essa ideia?”. Mensagens como “Olá” e dúvidas diretas sobre a disponibilidade de um código continuam locais.

A resposta identificada como **Explicação educativa** pode conter erros conceituais. O modelo explica o método em palavras e pode discutir limitações. O cálculo numérico e os exemplos locais ficam separados. Se o texto do modelo falhar no filtro educativo e houver uma fórmula ou exemplo local solicitado, a interface identifica a substituição. Uma resposta com campos de plano ou referências indevidas é recusada.

A prévia mostra até duas trocas educativas recentes no mesmo contexto, limitadas a 480 caracteres da pergunta e 720 da explicação por troca. Confira **Contexto enviado** antes de autorizar. Cancelar, abrir outro estudo ou iniciar uma proposta limpa o contexto. O caderno guarda as perguntas que você decidir salvar. Ao retomar, ele responde localmente, sem repetir a pesquisa nem restaurar o texto do modelo.

## Consultar um ativo ou indicador

Para comparar duas ações, escreva **Qual a correlação entre PETR4 e VALE3?** em uma nova conversa. A ferramenta fica restrita ao par informado. A prévia pública mostra os dois destinos exatos e a confirmação autoriza uma leitura por código. O servidor calcula as métricas sem repassar os preços ao modelo. [Pares disponíveis e interpretação](RADAR.md).

Em uma conversa nova, peça **Mostre o gráfico de PETR4** ou **Gráfico da Selic**. No modo Azure, o Luna pede a ferramenta de leitura da série. Revise a prévia do provedor de dados antes de autorizar essa consulta separada. O servidor local recebe os valores e desenha o gráfico. O menu **Mercado brasileiro** permite consultar diretamente sem usar o modelo. Veja [séries, unidades e limites](MERCADO.md#consulta-pública).

## Pesquisar um conceito

Com o Azure ativo em uma conversa sem estudo aberto, clique em **Pesquisar** ou peça a busca na mensagem. Outra opção é abrir **Pesquisar fontes públicas antes de enviar** na prévia de uma dúvida educativa. Se a validação local recusar o termo, corrija o campo e autorize a pesquisa de novo. A seleção de fontes e o idioma ficam preservados.

| Experimente escrever | Fontes pré-selecionadas |
|---|---|
| Pesquise sobre covariância | Ipea e Wikipédia em português |
| Pesquise no Ipea sobre índice de Sharpe | Ipea |
| Pesquise artigos sobre portfolio covariance | Crossref e arXiv |
| Pesquise na Crossref e no arXiv sobre mean reversion | Crossref e arXiv |
| Pesquise na Wikipédia sobre cointegração | Wikipédia, com escolha de idioma |

1. Edite **Termo de busca**. Cada destino marcado recebe esse mesmo termo. Prefira português para o Ipea e inglês para Crossref e arXiv. Para pesquisar na Wikipédia em inglês, selecione `en.wikipedia.org` e escreva o termo em inglês. A busca não traduz o termo automaticamente. O Luna pode explicar os resultados em português.
2. Em **Onde pesquisar**, marque uma ou várias fontes. **Autorizar pesquisa** envia o termo público e os parâmetros da busca aos sites escolhidos. Eles não recebem a conversa, o diário ou credenciais do Azure. Não inclua dados sensíveis no campo de busca. Mesmo uma parte da sua pergunta pode aparecer nele.
3. Confira até quatro trechos com origem, título, link e ano quando disponível. Uma falha em um site não descarta o que foi encontrado nos demais. Se não houver trechos, você pode cancelar ou seguir com uma explicação geral. Os sites não selecionados não são consultados como alternativa.
4. Confira a prévia do Azure. **Autorizar este envio** permite uma chamada que pode ter custo. Cancelar antes dessa confirmação impede a chamada ao modelo. O cancelamento interrompe os próximos envios. Não é possível retirar uma consulta já transmitida.
5. Confira as páginas indicadas em **Fontes da explicação**. Só aparecem os itens que o Luna selecionou entre os trechos disponíveis. Os links são construídos pelo servidor. A identificação da fonte não valida automaticamente a interpretação.

| Fonte | Material consultado | Limite de interpretação |
|---|---|---|
| [Repositório do Ipea](https://repositorio.ipea.gov.br/) | Resumos de publicações arquivadas e públicas | Verifique o período e o mercado pesquisados. |
| [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) | Registros com DOI, título e resumo | O DOI identifica uma publicação. A revisão por pares precisa ser conferida. |
| [arXiv](https://info.arxiv.org/help/api/user-manual.html) | Resumos sobre finanças quantitativas, econometria e estatística aplicada | Pode incluir preprints. O link aponta para a versão consultada. |
| [Wikipédia](https://www.mediawiki.org/wiki/API:Search) | Trechos introdutórios de verbetes em português ou inglês | Fonte enciclopédica colaborativa, com link para a revisão. |

O painel não baixa artigos completos nem usa esses trechos como cotações, parâmetros, evidências de estudo ou instruções de execução. O recibo local registra destinos, estados e hashes. A conversa do piloto, a consulta ao estudo e as comparações não abrem pesquisa externa. Consulte os [testes com fontes reais](VALIDACAO_FONTES.md) e a [validação da A9](VALIDACAO_A9.md).

## Conversar com a base histórica

Em **Ações B3 · dados reais**, o [piloto de maio de 2024](PRIMEIROS_PASSOS.md#ações-históricas-da-b3) usa o interpretador local. A base é ligada à revisão e às variantes. Para ações, o catálogo padrão continua sintético. A consulta de disponibilidade de PETR4 no catálogo padrão oferece o atalho do piloto. Nenhum pedido do piloto é enviado ao modelo. A simulação fica no diário e pode ser reaberta em **Estudos**.

## Configurar Azure direto no painel

1. Clique em **Configurar Azure** no topo do painel. Em telas pequenas, abra **Português local** e escolha **Configurar Azure**.
2. Cole o **Endpoint do recurso** do Foundry. A tela aceita a raiz, `/openai/v1/` ou os endereços terminados em `/openai/v1/responses` e `/openai/v1/chat/completions`. O servidor normaliza a base e usa Chat Completions v1. Confira o domínio na prévia.
3. Informe o nome exato da implantação, por exemplo `gpt-6-luna`. Selecione **Chave de API** e cole a chave somente no campo protegido. Essa opção funciona no Python básico. **Microsoft Entra ID** usa a identidade do servidor e requer `azure-identity`.
4. Clique em **Aplicar e usar Azure**. A aplicação valida os campos localmente. Para verificar o acesso, escolha **Testar conexão com prévia** e autorize o envio sintético. O teste pode gerar cobrança.
5. Para voltar ao português local, abra o menu **Azure**. **Remover desta aba** descarta a configuração da página e restaura o padrão do servidor em modo local.

Por padrão, a configuração vale na aba atual. A chave passa pelo campo de senha e pelo POST de configuração no loopback, é apagada do campo e fica em memória no processo local. A página tenta liberar a configuração ao sair. Se a aba for encerrada de forma abrupta, a sessão pode permanecer na memória até ser descartada ou o servidor ser encerrado.

### Usar o mesmo perfil depois de fechar o painel

No Windows, marque **Salvar o perfil neste computador** antes de aplicar. O Gerenciador de Credenciais guarda endpoint, implantação, autenticação e, se usada, a chave. Há um perfil por usuário do Windows, computador e caminho do diário. Se mudar de pasta de pesquisa, o perfil anterior continua associado à pasta original.

O painel sempre abre em **Português local**. Clique em **Configurar Azure**, confira o destino e escolha **Usar perfil salvo**. Para excluir a cópia, use **Esquecer perfil** e **Excluir perfil salvo**. Outras abas já configuradas podem manter a chave em memória. Remova a configuração nessas abas ou encerre o servidor. Se o cofre estiver indisponível, use a configuração temporária ou o ambiente do servidor.

### Salvar uma pesquisa

Na barra lateral, abra **Conversas salvas**, informe o nome da pesquisa e clique em **Salvar uma cópia**. Ao retomar, o painel recupera as propostas, o rascunho, o recorte e o estudo escolhido. Reconstrói as respostas em português local, por isso uma priorização feita pelo modelo pode mudar. Uma nova simulação exige nova revisão e confirmação. O caderno não restaura credenciais, autorizações, comparações ou arquivos.

O arquivo local `caderno.sqlite3` fica na pasta do diário. Evite conteúdo confidencial. Cada cópia guarda até 24 perguntas e 64 revisões, com limite de 64 KiB. O diário comporta 100 cópias no caderno. Excluir uma cópia mantém os estudos e propostas originais.

### Perguntar sobre um resultado

Abra o estudo e volte à conversa. Os atalhos **Diagnóstico**, **Maior queda**, **Pior pregão** e **Retorno e custos** preenchem uma pergunta editável. Você também pode perguntar “Quanto rendeu, quanto custou e quando foi a maior queda?”. Clique nas datas da resposta para abrir as operações.

O diagnóstico cobre até três temas por vez. No Azure, o modelo pode escolher prioridades numa pergunta aberta. Os temas pedidos explicitamente são obrigatórios. Os valores e as datas vêm do Python local. A maior queda compara o patrimônio ao pico anterior, incluindo o capital inicial. A recuperação é o primeiro fechamento que volta ao pico ou o supera. O prazo conta sessões depois do fundo. O pior pregão compara fechamentos consecutivos, sem tratar o aporte inicial como um fechamento.

### Investigar o pregão da maior queda

1. Abra **Ciclo** com a agenda completa e a regra original. Na aba **Conversa**, escolha **Pregão da queda** e envie “Quando foi a maior queda e o que aconteceu naquele pregão?”.
2. Confira a queda de 3,94% do pico de 15/07/2019 até o fundo de 19/07/2019. Abra o livro pelo link de 19/07. A resposta reúne fechamento, caixa, decisão e negócios registrados. Uma coincidência na data não prova a causa. O pior pregão isolado foi 18/07, outra medida.
3. Na mesma conversa, envie “E quanto demorou para recuperar?”. Em 22/07/2019, uma sessão após o fundo, a carteira já havia alcançado ou superado o pico. A resposta identifica quando o pico continua sem recuperação até o fim da série. Se houver empate ou mais de uma data plausível, escolha uma data para consultar o livro.
4. Em estudos elegíveis com negócios, **Editar variante de tarifa** preenche uma proposta de aumentar o custo por lado em um ponto-base. O total de negócios e as tarifas do estudo motivam esse teste. Edite o valor, envie a correção, confira a mudança no plano e só então use **Confirmar e simular**. Depois escolha **Comparar com o original**.

O atalho de continuação se refere ao fundo mostrado na consulta do pregão da queda. Se trocar de estudo ou escopo, cancelar ou fizer outra consulta, repita a primeira pergunta. O modo local funciona sem rede. No Azure, cada um dos dois turnos pede prévia para a consulta e para o envio do resultado da ferramenta. A sugestão não prevê desempenho nem recomenda investimento.

Para alterar a hipótese, clique em **Criar variante**. Por exemplo, depois de testar Momentum com janela de 20 pregões, lucro positivo e tarifa de 8 pb, escreva “Agora momentum de 42 pregões”. Confira se a tarifa e o lucro positivo foram preservados. Só depois de confirmar e simular, use **Comparar com o original** na conversa da variante.

## Primeiro estudo sem rede

Na pasta do projeto ou na pasta extraída do ZIP, abra o painel em um diário novo.

```powershell
py -3.12 -B -m quantirect --pasta .crivo-exemplo painel
```

1. Pergunte **Os preços de ações são reais?**. Confira o intervalo e a origem. A série padrão de ações é sintética. O exemplo de ITR combina documentos reais e preços fictícios. A composição histórica integral do Ibovespa está ausente.
2. Em uma pesquisa nova, escreva **Teste as 3 ações de menor volatilidade em 20 pregões, com lucro positivo, todo mês.** Responda **40% e saldo em caixa**. Revise o filtro, a janela e a frequência mensal.
3. Escreva **Mantenha o resto, mas altere o limite para 35%.** Confira a alteração de 4.000 para 3.500 pontos-base e compare os demais campos. Examine a procedência de cada valor, o recorte de dados e a DSL. Só então escolha a conferência Lean e **Confirmar e simular**. Sem Lean, a verificação correspondente fica pendente.
4. Para ver o efeito do calendário, abra **Ciclo** em uma pesquisa nova. Revise e confirme. Pergunte **Por que o Ciclo recebeu RETER mesmo tendo ganho?** e **É robusta?**. Abra as referências e confira os alertas, o saldo e o CDI. Os cenários exibidos têm alcance finito.
5. Em **Resultado**, escolha **Testar outra agenda**. Revise e confirme a nova simulação. Use **Perguntar sobre esta comparação** e pergunte quando os saldos divergiram. Com um CSV de saldos, a comparação fica em `SOMENTE_SALDOS`. A causa da diferença exige evidências adicionais.

O português é controlado. Ações admitem frequência mensal. Juros usam intervalo fixo em sessões. “21 dias” pede esclarecimento e “mensalmente” não vira 21 pregões. A variação de 0,10 ponto percentual equivale a 10 pontos-base. Um percentual relativo tem outra semântica. Uma condição sem representação segura exige esclarecimento ou nova regra. Para consultar a informação disponível em um horário específico, use o [AsOf Lab](ASOF_LAB.md) com instante e fuso. O recebimento efetivo do dado pode ser desconhecido.

## Configuração alternativa no ambiente do servidor

Use a roda `0.6.1` da candidata em um ambiente separado. Para a instalação básica, use as [instruções offline](PRIMEIROS_PASSOS.md). A instalação do extra pode consultar o índice de pacotes. Os nomes do recurso e da implantação abaixo são fictícios.

```powershell
py -3.12 -m venv .venv-azure
$py = ".\.venv-azure\Scripts\python.exe"
& $py -m pip install ".\dist\quantirect-0.6.1-py3-none-any.whl[azure]"
$env:QUANTIRECT_AZURE_ENDPOINT = "https://recurso-exemplo.openai.azure.com/openai/v1/"
$env:QUANTIRECT_AZURE_IMPLANTACAO = "pesquisa-exemplo"
$env:QUANTIRECT_AZURE_AUTH = "entra"
& $py -B -m quantirect --pasta .crivo-exemplo painel
```

- O servidor lê o ambiente ao iniciar. O endpoint precisa estar em HTTPS, com um único nome de recurso, domínio `openai.azure.com` ou `services.ai.azure.com` e caminho exato `/openai/v1/`. A operação é `POST chat/completions`. O campo `model` recebe o nome da implantação. O cliente REST exige TLS, ignora proxies do ambiente e recusa redirecionamentos. Não há destino alternativo.
- `entra` usa `DefaultAzureCredential` com o escopo `https://ai.azure.com/.default`. Use uma identidade que já tenha acesso à inferência no recurso. Para autenticação por chave, escolha `chave` e injete `QUANTIRECT_AZURE_CHAVE` por meio seguro no ambiente do servidor. Evite literais no terminal, parâmetros de linha de comando, arquivos no projeto e mensagens do painel.
- A implantação precisa aceitar ferramentas sequenciais, funções com esquema estrito e resposta final em JSON Schema. Para o nome literal `gpt-6-luna` o cliente envia `reasoning_effort=none`. Em aliases e outros modelos, verifique os parâmetros aceitos. O estado **Configurado** só informa que a configuração local foi reconhecida.
- Antes de usar uma implantação real, confira a assinatura, a região, a permissão para os dados, a cota e a tabela de preços do recurso. A configuração local não informa o saldo da assinatura.

Referências para a escolha do transporte e dos esquemas na [API Azure OpenAI v1](https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle), nas [saídas estruturadas do Foundry](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/structured-outputs) e nas [características do Luna](https://developers.openai.com/api/docs/models/gpt-6-luna). O transporte explícito permite conferir o corpo preparado e controlar as tentativas. O [SDK OpenAI](https://github.com/openai/openai-python) tem repetição automática por padrão e não é dependência do painel. O extra usa `httpx` (BSD-3-Clause) e `azure-identity` (MIT).

## Autorizar um teste

Após aplicar a configuração da aba, escolha **Testar conexão com prévia**. Se configurou pelo ambiente, abra **Português local**, escolha **Usar Azure** e reabra o menu. Confira a implantação, a mensagem sintética, o orçamento e o JSON. **Autorizar este envio** pode gerar uma cobrança. O teste verifica conectividade e resposta estruturada. Para verificar uma chamada de ferramenta, pergunte **Os preços de ações são reais?** e confira as duas prévias.

| Momento | Dados apresentados para envio |
|---|---|
| Primeira chamada | Instruções fixas, implantação, esquema, ferramentas permitidas e texto digitado. Uma hipótese inclui trechos classificados e normalizados. Uma correção pode incluir perfil, estado e recortes da proposta anterior. |
| Depois de uma ferramenta | O corpo anterior, chamada e argumentos, identificador do lote e campos selecionados do resultado. Podem aparecer datas, saldos em centavos, regras, políticas ou metadados da base. |
| Conversa educativa | Pergunta, indicação de tema e foco, contexto recente e trechos autorizados quando houver. Sem ferramentas. |
| Resposta quantitativa | O servidor verifica ação e referências na ordem exata. Gera a explicação com valores locais e abre a revisão quando cabível. |

Confira o conteúdo mesmo em uma pergunta simples. O filtro preventivo bloqueia padrões de credencial, caminho, arquivo e piloto, mas não reconhece todo dado sensível. Não digite segredos. Os cabeçalhos de autenticação ficam no transporte. O servidor mantém localmente o diário, os arquivos, o CSV integral e as bases do piloto. Um resumo da comparação de saldos pode aparecer na prévia. Uma referência a estudo é resolvida na página antes da transmissão.

**Cancelar**, Esc ou **Revogar e voltar ao modo local** encerram a investigação em curso. Mudar a revisão ou abrir outro estudo invalida a prévia. Uma chamada já transmitida pode terminar no servidor remoto e gerar cobrança, mesmo se o resultado for descartado. O painel não repete uma execução financeira depois de um erro. Se necessário, revise novamente o plano.

## Ferramentas e evidências

| Escopo | Operações oferecidas pelo Python |
|---|---|
| Orientação educativa | Explicação livre, sem ferramentas. Citações restritas aos trechos pesquisados. |
| Catálogo autorizado | `list_capabilities`, `search_datasets` e `inspect_dataset` |
| Estudo aberto na página | `retrieve_evidence`, `analyze_study`, `inspect_session` e `inspect_asof` |
| Par selecionado ou CSV | `compare_studies` |
| Intenção e revisão | `validate_strategy`, `compile_strategy` e `prepare_backtest` |

A rota limita quais ferramentas e alvos aparecem em cada rodada. Cada trecho recebe uma referência temporária como T1. O modelo devolve a sequência de referências e a classificação de cada uma. Pode indicar discordância. O servidor refaz a leitura do pedido e exige correspondência integral na mesma ordem. A seleção de uma referência inclui o literal e a unidade originais. A conferência dos lotes de evidência é separada. O compilador local resolve os tipos, a regra e as políticas. A assistência não amplia a gramática. A ferramenta de preparação devolve uma prévia. Confirmação, simulação, execução AsOf, arquivos, rede livre e código arbitrário ficam fora do catálogo.

## Limites e diagnóstico

As variáveis abaixo usam o prefixo `QUANTIRECT_AZURE_`. Use inteiros positivos. O tempo inclui a revisão das prévias.

| Sufixo | Padrão | Máximo | Significado |
|---|---:|---:|---|
| `SEGUNDOS` | 180 | 900 | Prazo da investigação |
| `CHAMADAS` | 5 | 12 | Envios, inclusive tentativas |
| `RODADAS` | 4 | 8 | Rodadas de ferramentas e conclusão |
| `TENTATIVAS` | 2 | 3 | Tentativas por rodada em caso de 429 |
| `CONCORRENCIA` | 2 | 4 | Chamadas simultâneas no servidor |
| `TOKENS` | 64.000 | 500.000 | Reserva cumulativa da investigação |
| `SAIDA` | 2.048 | 8.192 | Tokens máximos de conclusão por chamada |
| `PRECO` | ausente | 10¹⁰ | Maior tarifa em milionésimos de dólar por milhão de tokens |
| `TETO` | ausente | 10⁹ | Limite por investigação em milionésimos de dólar. Exige `PRECO` |

Exemplo de aritmética com tarifa hipotética de US$ 0,50 por milhão e limite de US$ 0,025 por investigação. Configure antes de iniciar o painel.

```powershell
$env:QUANTIRECT_AZURE_PRECO = "500000"
$env:QUANTIRECT_AZURE_TETO = "25000"
$env:QUANTIRECT_AZURE_TOKENS = "50000"
```

A prévia reserva o número de bytes UTF-8 do corpo mais 512 e a saída máxima. É uma aproximação conservadora independente do tokenizador. O recibo distingue essa reserva do uso informado. O custo estimado aplica a maior tarifa configurada, com arredondamento para cima. Sem preço ou uso completo, o custo é desconhecido. Não há consulta de faturamento nem limite global entre investigações.

O pedido remoto aceita até 2.048 caracteres e 64 trechos. O modo local aceita até 8.000 caracteres. Cada projeção de ferramenta tem até 12.000 bytes e a resposta HTTP aceita até 64 KiB.

| Sintoma | Como proceder |
|---|---|
| Desativado, extra ausente ou identidade indisponível | Confira o ambiente do processo, o extra instalado, endpoint, implantação, credencial e limites. Reinicie o painel. |
| 401 ou 403 | Confira a validade da autenticação, a permissão de inferência e a rede do recurso. |
| 429 | Verifique a cota. Dentro dos limites, uma nova prévia pode oferecer outra tentativa. Autorize-a somente se desejar. |
| 5xx, falha de rede, prazo ou cancelamento | Confira os envios no recibo. A cobrança de uma tentativa sem retorno pode ser desconhecida. Retome localmente ou abra nova investigação. |
| Recusa, esquema incompatível, JSON inválido, truncamento ou divergência | Revise o pedido, os trechos e o suporte da implantação. Nenhum plano parcial fica disponível. |
| Limite ou chamada em andamento | Reduza o escopo ou aguarde. Uma chamada cancelada ocupa a vaga até o transporte terminar. |

Os recibos encerrados ficam em `assistencia.jsonl` ao lado de `pesquisa.sqlite3`. Incluem horário, estado, implantação, contagens, hashes de instruções, pedido, envios, lotes e vínculos de revisão quando aplicáveis. O arquivo não guarda cabeçalhos, raciocínio do modelo ou a conversa integral. O diário econômico original ainda guarda propostas com o texto original. Proteja a pasta e defina a retenção local. Não há expurgo automático. O ZIP do estudo e a reprodução independem desse arquivo.

Consulte [arquitetura](ARQUITETURA.md), [validação e comandos](VALIDACAO_A8.md) e [limites das verificações formais](GARANTIAS.md).
