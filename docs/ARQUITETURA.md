# Decisões de arquitetura · RFC 001

A candidata 0.6.1 implementa as duas primeiras etapas da [RFC 002](RFC_002_IA.md). A [assistência](INTELIGENCIA.md) é opcional. O motor permanece em 0.4.0a2. O diagrama descreve o caminho determinístico compartilhado.

A alfa 0.4.0a2 preserva os núcleos da 0.3.2rc1. O SDK oferece [instrumentação](INSTRUMENTACAO.md), [ciclo de ordens](CICLO_ORDENS.md) e [conferência de uma sessão de compras](SESSAO_DIARIA.md). O adaptador de sessão só lê os registros após a simulação.

**Decisão de produto.** A unidade entregue ao pesquisador é um estudo reproduzível que aponta para um plano confirmado. A primeira pergunta comercial é se o analista consegue localizar uma diferença, explicá-la e repetir a investigação com menos trabalho. O piloto humano ainda precisa medir esse benefício.

## Fluxo de produção

```mermaid
flowchart TD
  A["Painel, CLI ou SDK"] --> B["Auditor.propor"]
  B --> C{"Há ambiguidade?"}
  C -- Sim --> D["Esclarecer e revisar"]
  D --> B
  C -- Não --> E["Compilar e ligar à base"]
  E --> F["Confirmar o ID do plano"]
  F --> G{"Mercado"}
  G --> H["Ações"]
  G --> I["Juros"]
  H --> J["Memória de operações"]
  I --> J
  J --> K["Conferência Python e Lean"]
  J --> L["Contraprovas"]
  K --> M["Estudo e recibo"]
  L --> M
  M --> N["Consultar e comparar"]
  M --> O["Exportar e reproduzir"]
```

O diagrama mostra dependências lógicas. As verificações podem consultar também os dados e os resultados nativos. As rotinas principais rodam em sequência. O processo local usa um servidor de loopback, SQLite e arquivos compactados. O diário registra propostas, planos, acessos, falhas, estudos, reservas, comparações, reproduções e revisões. As consultas de leitura não são transcritas em um histórico global de conversas. A autorização é o envio explícito do identificador do plano pela interface ou pelo código de confiança.

## Origem do código e responsabilidade atual

| Decisão | Implementação | Razão e evidência |
|---|---|---|
| Uma aplicação Python | `quantirect.Auditor`, comando e distribuição `quantirect` | A experiência conversacional e o painel de B receberam os casos, o contrato de confirmação e a leitura de A. CLI e SDK chamam a mesma aplicação. |
| Um caminho produtivo por mercado | `integracao/QuantB3/quantb3/engine.py` e `integracao/Crivo/crivo/motor.py` | As duas 0.3 concordaram nas projeções econômicas cobertas. Os lotes, preços, horários e direitos dos mercados têm regras próprias. Foram removidos os antigos servidores, comandos e diários da árvore de produção. |
| Um modelo comum para a publicação | `contratos.py`, `memoria.py`, `legados.py` e `arquivo.py` | O livro conserva dados que a projeção usada no ensaio de paridade descartava. Os dois formatos antigos têm leitores próprios e deixam campos ausentes visíveis. |
| Formalização em camadas | `crivoq/formal`, `integracao/QuantB3/formal` e `integracao/Crivo/proofs` | Preserva os modelos de sinais e livro, acrescenta verificações de ordens e métricas e mantém o mandato por emissor como ensaio separado. |
| Revisão independente | `recontagem.py`, `adversario.py`, `contestacao.py` e `risco_metricas.py` | A recontagem alternativa dos casos conhecidos de LTN não decide operações em produção. Há recomputação independente de métricas, testes por mutação e cenários que reutilizam o simulador. Cada tipo de evidência tem alcance diferente. |
| Registro único | `diario.py`, SQLite por pasta, objetos por conteúdo e eventos encadeados | Uma mudança de família não apaga um acesso. A cópia de um dossiê não cria um aceite. |
| IA opcional | `crivoq/inteligencia/` e, separadamente, `Reescritor` no SDK | O painel admite uma proposta estruturada e leituras limitadas. A compilação, a atribuição de parecer e os cálculos são locais. A reescrita antiga continua restrita a texto. |
| Desempenho medido antes de migrar | `ferramentas/medir.py` | Medição separada de motor, persistência e verificações na API, serialização e ZIP. Decisão de Rust adiada até um perfil comparável. |

Os diretórios internos preservam o número histórico 0.2.0 dos núcleos de origem para leitura de recibos antigos. O wheel contém uma cópia dos recursos em `crivoq/_nativos` e usa somente esse caminho. Na execução por fontes, `crivoq` resolve a árvore `integracao`. Use um processo limpo para evitar conflito de nomes históricos. O construtor compara os bytes do wheel com os da árvore distribuída.

## Painel e assistência na 0.6.1

1. `servidor.py` vincula cada página a uma sessão por `X-Crivo`. Mantém até 64 sessões e descarta a mais antiga ao exceder o limite. Abrir um estudo por `GET /api/estudo` ou concluí-lo concede a leitura dessa memória na página. Exportar exige esse vínculo. A comparação entre estudos exige os dois vínculos. O histórico pertence ao mesmo usuário local de confiança.
2. `/api/propor` e `/api/consultar` usam o caminho local. `POST /api/assistir` exige `modo` igual a `azure` e `pedido`. `inteligencia/sessao.py` verifica o escopo e devolve uma prévia quando há envio externo. `/api/autorizar` consome o `consentimento` de uso único e permite uma chamada. `/api/cancelar` recebe um objeto vazio, invalida a revisão e descarta retornos tardios. As vagas de transporte são independentes das duas vagas de execução.
3. `azure.py` transporta `quantirect.foundry/2` via REST. `protocolo.py` restringe ferramentas e argumentos à rota selecionada. `evidencias.py` consulta objetos locais e projeta apenas campos pertinentes. O modelo cita lotes ordenados. O painel apresenta os valores e as referências completas produzidos em Python.
4. `intencao.py` confere os trechos, resolve heranças, identifica lacunas e usa os compiladores nativos. A simulação de uma proposta durante uma chamada de ferramenta usa `registrar=False`. Ao concluir, a proposta é recompilada e conferida integralmente. O recibo `quantirect.assistencia/1` fica fora do estudo e da memória econômica.
5. Só `/api/executar` recebe `confirmado` e a escolha booleana de `lean`. Consome o plano corrente uma vez. A grade AsOf usa confirmação própria por par estudo e plano. Uma nova revisão invalida a anterior. O SDK mantém a confirmação nativa e a reprodução sem provedor.
6. `analise.py` consulta apenas a memória aberta. O servidor limita `analyze_study` a três temas e confere a seleção antes de obter a evidência. A série de fechamentos determina os extremos por razões exatas. A maior queda precisa coincidir com o resumo econômico. Os pontos relevantes recebem referências navegáveis. Esses cálculos de apresentação não entram no estudo selado.
7. Os POSTs `/api/caderno/listar`, `salvar`, `abrir` e `excluir` usam o mesmo vínculo local de página e conferem a origem. O caderno tem SQLite próprio junto ao diário. Uma cópia liga o rascunho e as perguntas a IDs da proposta, estudo e memória, sem HTML ou recibos de envio. A retomada revoga o plano anterior, confere vínculos e refaz consultas localmente. Não há execução nessa rota.
8. `inteligencia/guia.py` reconhece saudações, conceitos e ideias em linguagem informal. Uma consulta com data em um estudo ou uma comparação mantém sua própria rota. A sessão conserva o último assunto no escopo da proposta e do estudo. O cancelamento limpa o contexto. O caderno reconstrói a sequência de perguntas em português local.
9. Na conversa educativa, o modelo recebe uma pergunta sem ferramentas. O JSON separa a explicação dos metadados de tema e foco. O modelo pode explicar assuntos sem entrada no catálogo. O servidor valida os campos, filtra a prosa e a interface escapa o texto. Só o interpretador local pode sugerir um rascunho. A explicação nunca alimenta o compilador, a memória econômica nem o conjunto de evidências. A pergunta revoga a confirmação anterior. O simulador legado continua exercitando a seleção local por tema e foco.
10. Fora de um estudo, o POST `/api/pesquisar` consome uma prévia educativa da página, o termo revisado, o idioma da Wikipédia e a lista `origens`. O servidor aceita entre uma e quatro chaves distintas de `ipea`, `crossref`, `arxiv` e `wiki`. Chamadas da interface anterior, sem o campo de origens, continuam limitadas à Wikipédia. O navegador exibe as sugestões e os destinos antes da autorização. O modelo não escolhe os endereços.
11. `inteligencia/pesquisa.py` realiza uma consulta HTTPS por destino selecionado, sem redirecionamentos. Consulta publicações do [Ipea](https://repositorio.ipea.gov.br/), registros do [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/), resumos do [arXiv](https://info.arxiv.org/help/api/user-manual.html) e [introduções do MediaWiki](https://www.mediawiki.org/wiki/Extension:TextExtracts). O limite de leitura é de 64 KiB por resposta, ou 192 KiB para os metadados do Ipea. As consultas são sequenciais, com verificação da sessão entre destinos. O arXiv usa uma conexão por vez e intervalo mínimo de três segundos entre inícios de consultas no processo. Falhas parciais são informadas e nenhum outro destino é acionado para substituição.
12. O servidor intercala resultados, elimina links ou títulos repetidos e oferece até quatro trechos. Os links são montados a partir de UUID, DOI, identificador de versão do arXiv ou número de revisão do verbete. Só a pergunta, o contexto educativo limitado, a orientação e as projeções dos trechos entram na mensagem ao modelo, após nova prévia. A projeção de cada fonte inclui identificador temporário, origem, título, trecho e ano quando disponível. Citações precisam pertencer ao conjunto oferecido. A proveniência não comprova a interpretação. Os trechos não participam da memória econômica.

`POST /api/azure/configurar` exige a origem exata do painel, `X-Crivo` e JSON de até 4 KiB. A sessão guarda um adaptador opcional por página, com os mesmos limites e semáforo do servidor. A troca de configuração cancela a investigação e invalida planos pendentes. Uma chamada já autorizada permanece vinculada ao adaptador original. A chave nunca volta nas respostas. O cliente usa `httpx` quando instalado e `http.client.HTTPSConnection` do Python básico nos demais casos.

Quando solicitado no Windows, `cofre.py` acessa uma credencial genérica identificada pelo caminho normalizado do diário. A API de status expõe apenas os metadados do perfil e a revisão. Aplicar, substituir ou excluir exige a revisão exibida. O recurso é local ao mesmo usuário e computador.

O piloto da a8 é uma escolha local. O processo recebe a pasta por `painel --piloto` ou `CRIVO_PILOTO`. O POST `/api/piloto` exige sessão e origem do painel e só aceita um objeto vazio. A primeira consulta carrega os originais com `fontes.piloto`. O servidor mantém a base normalizada em memória, confere novamente os arquivos e o selo dos dados antes de reutilizá-la. O navegador envia somente o ID da base como seletor na proposta. A sessão recusa recortes sintéticos, mudanças de base na linhagem e assistência remota. O servidor consome o plano confirmado uma única vez, obtém dele o ID dos dados e passa a base conferida ao mesmo `Auditor.executar` do SDK.

Desde a a6, o servidor enumera trechos dentro de cada pedido e reconstrói a sequência de pares de referência e classificação antes de permitir a compilação. A seleção vincula o literal completo, inclusive a unidade. A resposta final de pesquisa contém somente ação e referências aos lotes. O teste de conexão mantém a lista vazia de campos. A revisão econômica e o formato dos recibos de estudo permanecem iguais.

A consulta do pregão do fundo usa a série do estudo e o leitor de sessão. A página guarda a data da resposta e a devolve com a próxima pergunta. A sessão só resolve a continuação com o vínculo local de estudo, memória e fundo, reconferido nos fechamentos. As prévias ficam sem autoridade para estabelecer esse vínculo. Cancelar, mudar de estudo, comparar ou consultar outro tema invalida a continuação. A retomada pelo caderno reconstrói a sequência localmente. A sugestão de tarifa é um rascunho sem ID de plano.

Veja a [campanha da candidata](VALIDACAO_A8.md) para os testes de isolamento, a comparação com a linha de base e os limites da avaliação.

## Contratos ratificados

Os exemplos mínimos exercitáveis estão no arquivo `exemplos/dossies/itr.zip`, com seis sessões e dados mistos. Abra os JSON indicados na tabela. O pacote contém também os dois calendários de juros e quatro casos de teto. Os testes equivalentes passam pela API pública.

| Contrato | Instância válida | Caso recusado ou sinalizado | Responsável |
|---|---|---|---|
| `crivo.dados/1` | `dados.json` com arquivos, transformações, universo, sessão e política de corte | Reclassificar preços sintéticos como piloto documentado, alterar uma taxa após preparar ou usar outro original de maio | C1, `Base.conferir` e `contratos.dados` |
| `crivo.plano/2` | `plano.json` com proposta, árvore, base, mandato, custos, caixa, referência, calendário e janela | Trocar apenas o teto e repetir o ID da versão anterior, mesmo recalculando o ID do novo documento | C0/C2, `checar_plano`, registro anterior e dupla compilação |
| `crivo.memoria/2` | `memoria.json` com sete camadas e unidades | Inverter duas operações que deixam o mesmo saldo final. O comparador reporta a ordem e o verificador identifica o prefixo inválido | C2/C4, `memoria`, `garantias` e `ordens` |
| `crivo.estudo/2` | `estudo.json` com plano, memória, conferências, alertas e sinal | Remover recibo, modificar resumo com o ID original ou declarar Lean concluído sem os passos correspondentes | C2/C5, `arquivo.checar`, `reabrir` e `reproduzir` |

O formato canônico usa JSON UTF-8, chaves ordenadas, sem espaços, chaves repetidas ou números não finitos. O identificador de um objeto selado é SHA-256 do conteúdo sem a própria chave `id`. A memória usa `economia` no estudo. A identidade inclui a origem, a regra e a publicação. Uma alteração no leitor da fonte pode mudar a identidade mesmo quando a trajetória financeira coincide. O recibo separado identifica plano, dados, memória e verificações. Isso evita uma dependência circular.

**Confirmação.** Antes e depois da execução, o aplicativo recompila a regra e reconstrói o plano com os dados efetivos. Um sinal externo precisa de mandato e fita próprios. Uma proposta ainda ambígua não produz simulação. O ID completo protege o vínculo entre a confirmação e o conteúdo. A tela abrevia o valor e oferece os campos completos para inspeção.

**Tempo e escala.** Use datas ISO, horários de corte explícitos, centavos de real, pontos-base inteiros e escala de quantidade 1 para ações e 100 para títulos. Um dado ausente conserva esse estado. Na comparação de versões, uma coluna ausente de um lado fica fora da cobertura. Não há preenchimento tácito com zero. O [manual de dados](DADOS.md) detalha alinhamento e proveniência. A [matriz formal](GARANTIAS.md) especifica arredondamentos e hipóteses.

## O que decidimos após reproduzir os contraexemplos

1. A concordância das 13 projeções respalda reaproveitar os motores. É insuficiente para conciliar a memória completa. As nove mutações e a exclusão de uma data passaram a integrar a suíte obrigatória.
2. O resultado de R$ 10.750,17 isolado é ambíguo. A explicação de calendário exige o par ordenado de estudos, a mesma regra, recortes identificados e decomposição recalculada. Os dois CSVs são controles negativos.
3. Pesos idênticos podem ocultar uma nota errada. O modo detalhado confere a fita de decisão e o modo simples informa sua limitação. A nota exata é texto racional nos casos que a fornecem.
4. Escolher um teto pode ser irrelevante em uma amostra e material na outra. A interface pede o teto e apresenta a política de caixa antes da confirmação.
5. Trocar dois nomes em um formulário é insuficiente para criar uma credencial institucional. O aceite exige procedência elegível, reprodução local idêntica, verificações e papéis distintos. A normalização Unicode cobre grafias equivalentes. Ainda é possível declarar um nome falso. O aceite só se refere à conferência histórica.
6. Preservamos as duas medidas de retorno do contraparecer. Uma média de diferenças diárias e uma taxa composta relativa anualizada respondem a perguntas diferentes. A análise separada de períodos já examinados não cria um teste inédito.

## Radar e pares

O módulo `crivoq/mercado/analise` lê a fotografia local e devolve a cobertura por código, ou compara dois históricos da mesma origem. Para um par público, `get_public_series` recebe um único alvo permitido e o servidor local constrói duas solicitações. O cálculo em Python fornece as séries e estatísticas à tela e ao CSV. A implementação fica fora dos leitores de eventos, dos artefatos de mercado e do motor. [Contrato quantitativo](RADAR.md#contrato-quantitativo).

## Integrações locais

O cliente assíncrono `quantirect.Integracao` e o transporte opcional MCP por stdio convergem no despachante de `crivoq/integracao`. O processo local associa uma chave à organização e a identificadores exatos do diário. As operações de leitura consultam o Auditor. A proposta é interpretada localmente e não é persistida. Consultas externas, edição do escopo, aprovação e execução de um plano ficam fora do catálogo.

O gestor emite e revoga acessos e decide pedidos no painel local. A transição de pendente para em curso ocupa uma transação curta, separada do recálculo. Uma segunda decisão sobre o mesmo pedido é recusada. A reprodução reutiliza as verificações estritas, os limites de concorrência do painel e os arquivos locais reconhecidos. Consulte o [contrato e os limites operacionais](INTEGRACOES.md).

## Limites da confiança

A validação local verifica estrutura, vínculos e consistência selecionada. Ninguém deve tratar a simples reabertura como autenticação ou como nova prova. Uma pessoa que controla todos os arquivos pode substituir conteúdo e recalcular identificadores. Mantenha um registro externo do último elo quando precisar detectar truncamento. A versão atual não oferece autenticação institucional, assinatura da organização, isolamento de clientes, cofre de chaves ou proteção contra administrador da máquina. O piloto deve usar dados e ambiente autorizados. Nenhuma publicação externa ou conexão com corretora faz parte da entrega.

## Evolução da base Y

O SDK, o diário e o comando continuam únicos. A versão 0.3.2rc1 incorpora quatro ideias de X, sem importar seu pacote. A identidade em `contratos.motor` inclui os arquivos Python de cálculo e as fontes formais por caminho relativo, excluindo apresentação e caches. A fita e a reserva são descritas em [Fita e prefixo](FITA_PREFIXO.md). O comparador em `memoria.comparar` separa campos comuns, diferenças econômicas e estruturais, lacunas, vínculos e sequência. Em comparações históricas com ausência de campos o escopo é parcial mesmo que os saldos coincidam.

A estatística composta calcula os logaritmos e a exponencial com 34 dígitos decimais e arredondamento ao par antes da conversão para ponto flutuante. A reamostragem mantém os mesmos blocos e a mesma semente. Isso evita que uma diferença de biblioteca matemática de uma unidade na última casa altere o ID entre Windows e Linux. O ZIP de cada dossiê fixa ordem, data e sistema criador. As permissões e datas do arquivo local ficam fora do estudo.
