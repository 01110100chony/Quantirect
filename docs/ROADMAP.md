# Próximas entregas

## Proposta transversal de IA

A [RFC 002](RFC_002_IA.md) propõe começar com um provedor local, um remoto e ferramentas de leitura. As etapas seguintes cobrem intenção tipada, agentes em paralelo, ingestão assistida, provas em Lean e pesquisa com autonomia limitada. A proposta define critérios de aceite por etapa. A alocação em versões e as datas permanecem em aberto.

## 0.3.2 · Primeira revisão acompanhada

- Executar o [protocolo de mesa](PILOTO.md) com memória independente, erro preparado e controle íntegro. Medir tempo total, falso alerta, explicação e reprodução. Preservar casos em que o resultado do produto está errado.
- Testar a instalação nativa em Windows em caminho com espaços e acentos, com e sem Lean. Conferir o mesmo ID de memória em outro computador nas mesmas versões.
- Medir cobertura de perguntas reais reservadas por terceiro antes da avaliação, com negações e alterações parciais. Tratar a substituição silenciosa de uma condição como falha crítica.
- Definir a custódia da amostra de avaliação e o mecanismo de identidade institucional com o primeiro parceiro.

## 0.4 · Correspondência formal e desempenho

A alfa 0.4.0a1 cobre o primeiro recorte do [ciclo de ordens](CICLO_ORDENS.md) e a [instrumentação opcional](INSTRUMENTACAO.md). A alfa 0.4.0a2 liga [compras de uma sessão do simulador diário](SESSAO_DIARIA.md) ao modelo e experimenta o reuso local de módulos Lean. Continuam pendentes posições prévias, política de caixa comum acima da verba por papel, vendas, provas da semântica declarativa e o experimento Rust. O protocolo da 0.3.2 segue aberto e não é substituído por ensaios automatizados.

- Conectar versão de documento, ordem aceita, orçamento, reserva por emissor, preenchimentos e posições marcadas. Formalizar em Lean o invariante por indução sobre cada prefixo do modelo e confrontar o mesmo fluxo de eventos brasileiro. Incluir mudanças de preço, dois emissores, caixa comum, cancelamento e reenvio.
- Avançar na semântica da árvore intermediária. Confrontar a compilação de expressões fechadas com uma definição declarativa. Preservar a distinção entre prova do modelo, teste diferencial e verificação de código do usuário.
- Medir separadamente leitura, transformação, controles, emissão de recibos e primeiro resultado exploratório. Testar reuso apenas de entradas imutáveis com chave completa. Preservar a verificação independente.
- Experimento Rust isolado com Ciclo integral e filtrado, executável em lote com arquivos idênticos e depois medição da fronteira com Python. Comparar Python atual, Python otimizado e Rust na mesma máquina. Publicar entradas, código, latências, vazão, pico de memória e custo da integração. Impedir promoção com qualquer divergência econômica inexplicada. A referência de gestão da RFC é ganho de pelo menos 25% no tempo total ou 2× em lotes úteis, sem regressão relevante de memória. Reavaliar o limiar com a carga real da mesa.
- Avaliar reescrita por API em frases públicas autorizadas, registrando preço por pedido, latência, recusas corretas, alteração de intenção e dados enviados. Preservar modo local e confirmação por plano.

A candidata 0.4.0a3 integra o [AsOf Lab](ASOF_LAB.md) para inspeção documental e 28 calendários por regra. Grades completas, famílias independentes de agenda e sinal e novas provas seguem como experimentos separados.

## 0.5 · Mercado brasileiro e governança

Priorizar cadastro histórico por emissor, ações que deixaram a bolsa, proventos e eventos societários versionados, referências oficiais licenciadas e calendário de conhecimento das revisões. Só habilitar o exemplo de cinco ações com Ibovespa, mínimo de liquidez por sessão e teto de 25% quando houver semântica explícita, séries e testes de ponta a ponta. Ampliar horizontes e análises de ações antes de interpretar diferenças econômicas.

A [candidata 0.5.0](MERCADO.md) permite consultar séries públicas, investigar cadastros e divulgações da CVM e testar recortes locais com eventos versionados. A referência com autorização declarada é apenas descritiva. O exemplo com Ibovespa continua bloqueado. A amostra local disponível para validação econômica tem somente 21 pregões e não contém a série licenciada nem o histórico completo de proventos.

## 0.6 · Integração com outras ferramentas

Projetar API assíncrona e MCP para propor, consultar, comparar e solicitar reprodução de estudos autorizados. Preservar autorização humana separada, escopo por organização, limites de custo, observabilidade e registro de acesso. Uma integração com terminais começaria pela leitura e conciliação. Não há envio de ordens na 0.3.2rc1.

A [candidata 0.6.0](INTEGRACOES.md) implementa a conexão local pela API assíncrona e por MCP com seleção de estudos, chave temporária por organização, cotas, registro de acessos e decisão separada sobre reproduções estritas. O limite de custo externo do Quantirect é zero. O escopo é local, com identidade declarada e sem conexão a corretoras.
