# RFC 002 · IA, ferramentas e pesquisa quantitativa multiagente

**Etapas 1 e 2 implementadas na candidata local 0.4.0a4.** A 0.4.0a5 acrescenta o caderno local de conversas, a leitura temática do estudo e o perfil opcional do Azure no Windows. A 0.4.0a6 usa seleção de trechos, investigação do fundo e sugestão de custo revisável. Na 0.4.0a7 o painel distingue perguntas educativas de propostas e consultas a estudos. A 0.4.0a8 abre o piloto local B3 e CVM no painel. A 0.4.0a8.post1 permite texto educativo livre e pesquisa pública com consentimento separado. A 0.4.0a8.post2 acrescenta a escolha de Ipea, Crossref e arXiv, combináveis com a Wikipédia. A 0.4.0a9 corrige a retomada do caderno e a revisão da pesquisa no painel. Esta RFC complementa a [RFC 001](ARQUITETURA.md). A referência inicial foi a 0.4.0a3 de 25/12/2026. O interpretador local permanece disponível sem modelo. Consulte o [guia de uso](INTELIGENCIA.md) e os [resultados da candidata](VALIDACAO_A9.md). Extração de documentos, pesquisa em paralelo e assistência a provas seguem como propostas.

## Decisão proposta

Usar IA para interpretar hipóteses, extrair candidatos de documentos, escolher ferramentas e explicar evidências. Manter no código determinístico a validação dos dados, a compilação, o cálculo financeiro e a atribuição do parecer. O usuário autoriza o plano exato que será executado. A pesquisa deve poder ser reproduzida com os artefatos aceitos mesmo se o provedor desaparecer.

| Camada | Disponível hoje | Evolução proposta |
|---|---|---|
| Conversa | Português controlado, DSL, intenção revisável e consulta com referências. Azure opcional no servidor | Ampliar o repertório após avaliação semântica |
| SDK | [Reescritor](DESENVOLVIMENTO.md) para uma frase, com recibo e rejeição de ferramentas. O painel tem contrato independente para ferramentas | Medir fidelidade por implantação e versão |
| Dados | Leitores específicos, origem, versões e [AsOf Lab](ASOF_LAB.md) | Extração assistida com validação temporal e revisão das exceções |
| Execução | Motor, controles, reexecução e conferência Lean dentro da [cobertura publicada](GARANTIAS.md) | Agentes coordenam investigações e consomem resultados vinculados |
| Concorrência | O servidor compartilha duas vagas entre execuções de estudos e cenários AsOf | Agendamento por dependências, limites de custo e isolamento por estudo |

## Fluxo e responsabilidades

```mermaid
flowchart TD
  U["Hipótese do usuário"] --> O["Orquestrador"]
  O --> R["Pesquisa e hipóteses alternativas"]
  O --> D["Busca e extração de dados"]
  O --> S["Interpretação da estratégia"]
  D --> V["Validar fonte, versão e corte temporal"]
  R --> I["Intenção tipada"]
  S --> I
  I --> Q{"Há escolhas pendentes?"}
  Q -- Sim --> U
  Q -- Não --> C["Compilar DSL e validar a regra"]
  V --> P["Plano vinculado aos dados e às políticas"]
  C --> P
  P --> H["Revisão e confirmação humana do ID"]
  H --> M["Motor quantitativo"]
  M --> A["Auditoria e reexecução"]
  M --> L["Conferência Lean aplicável"]
  M --> T["Testes adversariais autorizados"]
  A --> E["Consolidar evidências e lacunas"]
  L --> E
  T --> E
  E --> F["Analista explica e cita a trilha"]
```

O orquestrador organiza as dependências e o orçamento. O pesquisador propõe hipóteses e controles. O agente de dados identifica fontes e lacunas. O agente de estratégia descreve condições, restrições e escolhas pendentes. Essas três funções podem começar em paralelo. A compilação final aguarda as escolhas do usuário e a preparação do plano aguarda a validação da base.

Após a simulação, tarefas independentes podem ler a mesma memória imutável. O adversário propõe contraprovas e o auditor examina os relatórios de conciliação. O código executa os controles e registra seus estados. Uma variante que altera a regra, a agenda ou o universo volta à revisão. O analista distingue fatos conferidos, conjecturas e verificações pendentes, com links para sessões, operações e recibos.

Cada tarefa leva o identificador da investigação, a revisão, os insumos versionados e, quando disponíveis, os IDs de plano, estudo e memória. O servidor descarta respostas obsoletas, impede execução duplicada e registra falhas por etapa. Se uma chamada expirar após o envio da confirmação, consultar o diário antes de qualquer nova tentativa. A conclusão de uma tarefa não concede autorização às demais.

## Da linguagem natural à estratégia

Exemplo de pedido de pesquisa

> Aplique 60% em LTN quando a taxa estiver abaixo da média de 42 pregões e tiver caído pelo menos 10 pontos-base em 21 dias. Rebalanceie mensalmente e compare com o CDI.

Na 0.4.0a4 a chamada de estratégia carrega uma sequência de `campo`, `trecho` e `valor`. O Python confronta a proposta com os trechos e normalizações locais, inclusive a ordem. A intenção resolvida `quantirect.intencao/1` vem da gramática e das políticas nativas. Exibe a procedência, os campos incertos e as mudanças de revisão. Uma proposta divergente ou mais expressiva que a gramática não libera o plano. O exemplo conceitual abaixo ilustra a proposta original de IR. Para o formato efetivo consulte [intencao.py](../crivoq/inteligencia/intencao.py).

```json
{
  "schema": "quantirect.intencao/1",
  "mercado": "ltn",
  "alvo_pb": 6000,
  "referencia": "CDI",
  "todas": [
    {"campo": "taxa", "operador": "<", "media_pregoes": 42},
    {"campo": "queda_taxa", "operador": ">=", "valor_pb": 10,
     "janela": {"quantidade": 21, "unidade": null}}
  ],
  "rebalanceamento_solicitado": "mensal",
  "pendencias": ["unidade_da_janela", "agenda", "limite", "atraso", "custo"]
}
```

O servidor valida o esquema, rejeita campos extras e confronta valores, unidades, negações, operadores e condições com a mensagem original. Registra a origem de cada parâmetro e mostra ao usuário o que veio do pedido, das políticas da base e das respostas de esclarecimento. Uma estrutura válida ainda pode representar a intenção errada.

Perguntar se os 21 dias são corridos ou pregões. Uma agenda mensal civil pode divergir de um intervalo fixo de 21 pregões. Se a DSL não representar a escolha, informar a limitação e pedir autorização para uma alternativa. Só após o usuário escolher pregões, aceitar o intervalo de 21 pregões, definir limite de 70%, atraso de duas sessões e custo de 2 pb por lado, o compilador poderia emitir a regra abaixo.

```text
estrategia Ciclo
ativo PREFIXADO_LONGO
quando taxa < media(42) e queda(21) >= 10pb
alocar 60%
limite 70%
a_cada 21
atraso 2
custo 2pb
```

A referência CDI deve ser conferida no plano da base LTN. O backend recompila a DSL pela gramática existente e verifica se os parâmetros econômicos coincidem com a intenção resolvida. Qualquer divergência bloqueia a confirmação. Qualquer edição invalida a autorização anterior.

## Dados e tratamento temporal

1. O agente consulta o catálogo de fontes autorizadas. Conectores determinísticos recuperam APIs ou arquivos e preservam os bytes originais, versão e hash.
2. Para PDFs, tabelas irregulares e notas explicativas, OCR e IA sugerem campos. Cada candidato aponta para documento, página ou célula, trecho original, emissor, conta, valor, moeda, escala, período, publicação, disponibilidade e revisão. Conteúdo de documentos é dado sem autoridade para instruir ferramentas.
3. Leitores versionados aplicam conversão de unidades, regras de calendário, tratamento de duplicatas e eventos societários. Validadores verificam totais, correspondência de contas, cobertura e disponibilidade no instante da decisão. Ausência é distinta de zero. Conflitos vão para revisão antes de entrar na base aceita.
4. O plano fixa a versão dos dados, o leitor e o corte temporal. Uma retificação disponível depois do corte fica fora daquela simulação. A reprodução usa o conjunto congelado e os registros de transformação.

Por exemplo, investigar margem operacional trimestral contra o Ibovespa exige alinhar demonstrações, preços, proventos e composição histórica do índice. Se faltar cobertura, o agente explica a lacuna antes de propor o estudo. O [AsOf Lab](ASOF_LAB.md) fornece casos de referência para testar datas e revisões.

## Chamadas de ferramentas

O modelo pede uma operação por nome e argumentos estruturados. Um despachante no servidor confere esquema, identidade, permissão, escopo dos dados, versão e orçamento antes de chamar a função. A resposta contém estado, referências aos artefatos e lacunas. Os nomes abaixo descrevem operações lógicas, sem criar rotas HTTP.

| Ferramentas | Resultado e limite |
|---|---|
| `list_capabilities`, `search_datasets`, `inspect_dataset` | Capacidades, metadados e cobertura do catálogo permitido |
| `inspect_asof` | Disponibilidade no corte, sem poder de executar a grade |
| `extract_document`, `validate_dataset` | Futuras. Candidatos com procedência e laudo de validação. A extração sozinha não publica uma base |
| `compile_strategy`, `validate_strategy` | Prévia da regra ou do estado da validação. A DSL e as diferenças ficam na revisão local |
| `prepare_backtest` | Plano revisável com ID. A confirmação e a execução ficam fora do catálogo do modelo |
| `request_formal_check`, `run_stress_test` | Futuras. Obrigações e testes previstos no escopo já autorizado. Novo cenário exige revisão própria |
| `compare_studies`, `inspect_session`, `retrieve_evidence` | Leitura de estudos autorizados, com vínculo à memória. Um CSV de saldos não permite inferir causa |

O backend recusa ferramentas desconhecidas, acesso a outro espaço de pesquisa e pedidos acima dos limites. Nenhum agente recebe terminal, SQL livre, credenciais, acesso irrestrito ao diário, envio de ordens ou poder de aprovar um estudo. Registrar nome, versão, argumentos minimizados, hashes, duração, custo e resultado de cada chamada. A integração futura com MCP deve respeitar o mesmo despachante.

## Provedores e memória

Preservamos `Reescritor` e o recibo `crivo.reescrita/1`. O único provedor remoto é Microsoft Foundry no Azure, pelo endpoint Azure OpenAI v1 da implantação configurada. O simulador existe apenas nos testes. A disponibilidade de configuração não confirma que a implantação suporta ferramentas e esquemas estritos. A rodada real com GPT-6 Luna cobre dois pedidos sintéticos.

Um pesquisador sequencial opera sob controle de Python. Cada envio, inclusive o resultado de uma ferramenta, depende da revisão da prévia e de autorização própria. A falha local encerra a tentativa. O registro `quantirect.assistencia/1` guarda hashes e metadados técnicos separadamente dos recibos econômicos. Chaves e texto de raciocínio ficam fora desse registro.

Limitar custo total, tempo, chamadas, tentativas e concorrência por investigação. Ao atingir um limite, apresentar resultados parciais e tarefas pendentes. A memória de conversa guarda contexto de trabalho separado do diário de evidências. Registrar versão do modelo, instruções, proposta, correções humanas e referências aos insumos conforme a política de retenção. A reprodução econômica parte do plano confirmado e independe de gerar novamente a resposta do modelo.

## Lean em produção e pesquisa

Em produção, selecionar obrigações conhecidas por tipo de regra e gerar as entradas dos verificadores a partir do plano e da execução. Mostrar a propriedade verificada, suas premissas, a versão do verificador e o vínculo com a memória. Preservar os estados de falha e de cobertura parcial. O parecer econômico continua independente do êxito da prova.

Em pesquisa isolada, a IA pode propor conjecturas, lemas, contraexemplos e provas em Lean. Exigir conferência pelo kernel, inspeção de axiomas e dependências, ausência de lacunas como `sorry` e revisão humana do enunciado antes de incorporar uma prova ao produto. Uma prova correta de uma formalização equivocada não valida a intenção original. A interpretação do português e a equivalência universal Python–Lean continuam fora das [garantias atuais](GARANTIAS.md).

## Sequência proposta e critérios de aceite

| Etapa | Evidência exigida para avançar |
|---|---|
| 1. Provedores e ferramentas de leitura | Operação sem modelo preservada. Testar provedor indisponível, ferramenta proibida, envio externo sem consentimento e orçamento esgotado |
| 2. Intenção tipada e compilação | Casos anotados com negações, percentuais, pontos-base, períodos e correções parciais. Bloquear alteração silenciosa de condição e execução prematura |
| 3. Agentes em paralelo | Inverter ordem de respostas, trocar de estudo e repetir pedidos. Conferir isolamento, ausência de execução duplicada e igualdade dos resultados com o fluxo sequencial |
| 4. Ingestão assistida | Testar escala errada, campo ausente, revisão posterior e instrução maliciosa em documento. Rastrear cada valor aceito até a fonte |
| 5. Provas assistidas | Rejeitar provas incompletas e registrar cobertura exata de cada obrigação aceita |
| 6. Pesquisa com autonomia limitada | Reproduzir a investigação sem provedor, comparar custo e tempo, conferir citações e exigir aprovação para variantes fora do plano |

Em cada etapa, repetir a [validação do produto](VALIDACAO.md) e medir separadamente erros semânticos, recusas, custo, latência e divergências financeiras. Para o mesmo plano, conjunto de dados e versões do motor, a camada de IA deve preservar a memória econômica. A avaliação humana prevista no [piloto](PILOTO.md) continua necessária.
