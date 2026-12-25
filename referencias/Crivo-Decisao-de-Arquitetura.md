# Crivo Quant Brasil • Acordo de desenvolvimento

**RFC 001 · 24 de dezembro de 2026 · Proposta para ratificação neste chat**  
Escopo de decisão entre as duas distribuições 0.3.0. A etapa seguinte recebe o nome de **0.3.1 de convergência**. Este documento e seus experimentos são a preparação para essa etapa.

## 1. Decisão recomendada

Construir **um produto local de pesquisa e reconciliação para o mercado brasileiro**. O auditor descreve uma hipótese ou traz uma memória de cálculo, confirma as premissas efetivas, examina o resultado e consegue explicar a primeira divergência em reais. Outro analista precisa conseguir repetir a investigação.

Um repositório, um pacote instalável, uma API de aplicação, um diário e um contrato de cálculo. Ações e juros têm regras específicas. Cada perfil terá uma implementação de produção de cada operação. As implementações de referência e o verificador independente continuam separados. O papel de cada componente fica explícito em cada dossiê.

| Decisão | Base inicial | Condição para rever |
|---|---|---|
| Aplicação e experiência | Painel de B com seu histórico, edição da proposta e consulta por data. O painel passa a usar a API comum. | Testes de uso mostrarem um bloqueio que justifique outra interface. |
| SDK e coordenação | Evoluir `crivoq.Auditor` de A. Migrar o SDK de ações e a importação de B. Um comando `crivo` proposto para o pacote único. | Perda de uma função pública sem adaptador e sem teste de migração bloqueia a troca. |
| Motor | Uma cópia de QuantB3, uma cópia de Crivo com início parametrizado. Dois perfis no domínio comum. | Uma implementação nova passa por comparação financeira e de custo antes de virar padrão. |
| Verificação | Somar coberturas por propriedade e por exemplo. Manter Lean, recontagem e testes adversariais independentes do motor. | Uma propriedade só substitui outra quando cobre as mesmas premissas e rejeita os mesmos defeitos. |
| Rust | Experimento paralelo em Ciclo LTN após fixar o contrato. Python continua na pesquisa e como referência executável. | Paridade integral e benefício medido na carga que importa. |
| IA e MCP | Português controlado e operação local desde o início. Contrato para IA já na 0.3.1. Serviço remoto opcional. MCP depois da API estável. | Avaliação cega, tratamento de dados aprovado e custo limitado. |

**A** designa `CrivoQuant-0.3.0.zip`, produzido neste fluxo. **B** designa `Crivo_Quant_BR_0.3.0.zip`, recebido com o repasse. As duas versões têm o mesmo número. Toda identificação deve incluir a distribuição e seu SHA-256.

## 2. O que os experimentos permitem concluir

As duas suítes integradas passaram em Linux com Lean 4.19.0. A executou 71 testes e B, 77. Em B também foram reproduzidos sete estudos com o mesmo ID e verificado o painel em Chromium. Há sobreposição entre suítes. Os 90 arquivos de QuantB3 são idênticos. Dos 198 caminhos comparados em Crivo, 169 coincidem. Sete módulos Python diferem e há alterações em evidências e demonstrações. Grande parte do trabalho está acima dos motores.

| Verificação | Observação | Consequência |
|---|---|---|
| Mesma regra, duas aplicações | 13 de 13 projeções iguais, inclusive os hashes. Foram 12.158 fechamentos somados entre cenários, 854 decisões, 512 tentativas, 840 negócios e 33 eventos na camada de eventos. | Há uma base de compatibilidade. Código compartilhado também pode compartilhar erros. |
| Fontes brasileiras | Com os três arquivos locais do piloto B3/CVM de maio de 2024, ambas produziram 21 sessões, 26 negócios, duas pendências e R$ 97.544,43 ante R$ 95.895,61 da carteira equiponderada. | O bloqueio indicado no repasse era a ausência dos arquivos naquele ambiente. A amostra de quatro papéis, com preços brutos e cobertura limitada, serve à integração. |
| Conversa | Em 16 frases dos próprios catálogos, A produziu código para 7 e B para 14. Cinco foram comuns. Em quatro, os textos coincidiram ao ignorar formatação e nome. Na quinta houve um conflito material. | Preservar os dois conjuntos de exemplos. Uma resposta de esclarecimento pode ser o resultado correto. Construir avaliação externa antes de medir acurácia. |
| Referência da LTN | Em B, a memória anuncia CDI e os valores coincidem com o CDI de A, mas as métricas usam `selic_cent` e `retorno_selic`. No Tesouro Direto, Selic é a referência legítima. | Ler o campo pelo perfil, pela versão e pelo recálculo da curva. Rejeitar ambiguidade. Conservar o nome original junto ao registro de migração. |
| Janela | Ciclo tem 1.760 fechamentos em ambos. B guarda 2.010 entradas, incluindo aquecimento. O exemplo privado curto de A gerou sete sessões, com parecer RETER e resultado inconclusivo. B recusou por cobertura ou aquecimento. | Guardar a história consumida. Distinguir aquecimento da fórmula, início da carteira e mínimo necessário para a análise estatística. |
| Origem e revisão | No mesmo Momentum sintético, A barrou o mesmo nome e registrou aceite histórico com dois nomes distintos. B recusou o aceite por procedência. O método de revisão de B permite que um responsável declare a conferência e o aceite. | Exigir procedência elegível e segregação de funções simultaneamente. Nenhum desses ensaios promoveu estratégia ou enviou ordens. |

A comparação reutilizou a DSL compilada em B nos dois percursos. Em Ciclo filtrado, A usou a recontagem independente de calendário. Comparamos a projeção comum durante as sessões avaliadas, em ordem, incluindo dados lidos representados por campos ou hashes, decisões, tentativas, negócios, eventos, saldos, curva de referência e métricas. Ficam fora da igualdade global os documentos originais completos, os metadados exclusivos, o aquecimento extra, os IDs, os pareceres e o contexto do usuário. No ITR, A recebeu o CSV convertido e marcou origem local desconhecida. B conhecia a composição e marcou a mistura de documento real com preços artificiais. A procedência é uma condição separada da paridade financeira.

### A primeira funcionalidade de valor

> Teste as 3 ações de menor volatilidade em 20 pregões, com lucro positivo, todo mês.

A escolheu 40% por papel. B escolheu 35%. Mantive motor, preços, regra, custos e abertura idênticos em cada par. Com oito ações sintéticas, ambos terminaram com R$ 92.220,31. Restringi o universo às mesmas duas ações SIMA3 e SIMB3 nas duas variantes, preservando a seleção de até três nomes.

| Momento | Teto de 40% | Teto de 35% |
|---|---:|---:|
| Primeiro peso diferente, 01/03/2024 | 4.000 pb | 3.500 pb |
| Primeira quantidade diferente, 04/03 | 1.900 | 1.700 |
| Primeiro patrimônio diferente, 04/03 | R$ 100.410,38 | R$ 100.367,19 |
| Fechamento em 24/03/2025 | R$ 92.327,18 | R$ 93.456,13 |

O efeito final foi **R$ 1.128,95** a favor do limite de 35% nesse teste construído. As quatro execuções passaram pelas verificações Lean da aplicação A. O verificador confere a regra recebida. O texto não determina o teto desejado. Escolher pelo resultado introduziria viés.

**Comportamento de aceite da próxima interface** — Mostrar os campos informados, inferidos e herdados. Destacar o teto ausente antes de mostrar desempenho. Perguntar “Qual é o limite por ação? O caixa restante pode ficar sem alocação se faltarem papéis elegíveis?”. Oferecer a opção de comparar cenários, identificados como exploração. Exigir confirmação do plano efetivo. Repetir o teste com oito e dois papéis.

## 3. Contrato do produto

### Um estudo do começo ao fim

1. **Propor.** O chat, a DSL ou o SDK produzem uma minuta com trechos de origem, lacunas, parâmetros e política de dados. A frase original permanece disponível.
2. **Revisar.** O auditor vê o que será simulado, qual série será usada, quando cada informação estava disponível, custos, exposição, referência e condições de encerramento. Ele pode abrir o código e comparar a revisão anterior.
3. **Confirmar.** A confirmação vincula pessoa, versão e hash do plano efetivo. Mudar dados, período, custo, agenda, teto ou regra cria outra proposta. A IA não gera a autorização.
4. **Executar.** A API monta um estudo imutável, registra inclusive tentativas interrompidas e produz sinais históricos, ordens simuladas, direitos e patrimônio. Um sinal inclui a observação que o motivou, o instante de decisão e o destino da ordem.
5. **Revisar em separado.** O verificador Lean, o recálculo do livro e das métricas, o controle da origem e o adversário recebem o material congelado. Exibir separadamente execução, cobertura formal, procedência, robustez e revisão humana. Um único selo verde esconderia a hipótese frágil.
6. **Confrontar e entregar.** A resposta principal mostra premissas, desempenho histórico contra referência, risco, primeira diferença, impacto e limitações. A pergunta “por que em 29/11/2019?” abre os registros da sessão. Um CSV só de saldos permite comparar saldos. A causa permanece indeterminada se faltarem movimentos.
7. **Aprender.** Uma correção aprovada vira teste, versão de regra ou alteração identificada da política. Manter família, tentativas e amostra reservada. Depois de consultada, a reserva é registrada como usada. Sem retreinamento automático sobre dados do cliente.

### Interfaces propostas para a convergência

| Contrato | Conteúdo obrigatório |
|---|---|
| `crivo.plano/1` | Perfil, regra tipada, universo por data, capital, moeda, unidade, janela, atraso, referência, agendas de sinal e execução, início e fim, custos, ordem de operações, limite, compromisso e encerramento. Para cada parâmetro, valor, origem e política. |
| `crivo.dados/1` | Identidade de cada arquivo, hash bruto, transformação versionada, hash normalizado, cobertura, ausências, revisão, instante observado, instante disponível e corte com fuso. Vincular o cadastro e o calendário. |
| `crivo.memoria/2` | Um registro por evento, com sessão e sequência original, IDs estáveis de instrumento, plano, tentativa, execução e direito, efeitos e estado após o evento. Preservar fechamentos sem operações e ordens pendentes. |
| `crivo.estudo/1` | Hash do plano confirmado, dados, versão do motor, políticas, memória, métricas, configuração, divergências e cobertura por campo. A prova, o parecer e o aceite têm identidade própria e apontam para o estudo exato. |

Os nomes são propostas. `crivo.memoria/1` já existe em B. Os leitores `crivoq@0.3.0` e `crivo_lab@0.3.0` devem importar em cópia nova, com o digest original e relatório de campos preservados, ausentes e convertidos. Uma observação ausente nunca vira zero por conveniência. Manter os arquivos históricos intactos e impedir herança de aceite.

**Regra de cálculo.** Representar dinheiro em centavos, pesos em pontos-base e quantidades em unidades mínimas com escala explícita. Em LTN uma unidade mínima vale 0,01 título. Para ações, separar quantidade inteira de lote de negociação. Registrar o arredondamento de cada operação, a escala da taxa e o tratamento de valores fora do intervalo. Em Rust usar aritmética verificada, com erro identificável. Ordenar por sessão e sequência original. Empates sem regra definida geram erro.

**Regra de comparação.** Conciliar integralmente quando as políticas e dados exigidos coincidirem. Divergência de política gera comparação de cenários. Dados incompletos geram escopo parcial. Apontar por camada o primeiro campo, instante, valores e unidade. Comparar centavos, quantidades, estados discretos e datas exatamente. Definir fórmula e tolerância para cada razão, incluindo caso indefinido. A ponte exploratória usa `math.isclose` com tolerâncias absoluta e relativa de 10⁻¹² só entre métricas de ponto flutuante. Os hashes dos 13 pares também coincidiram sem usar essa tolerância.

**Regra de elegibilidade.** Dados sintéticos, mistos, desconhecidos ou sem cobertura comprovada ficam em exploração até existir uma nova base elegível. O aceite histórico requer conferência da origem, reexecução local, verificadores exigidos concluídos e revisor distinto. Aprovar uma conciliação histórica não autoriza operar. Nomes digitados são insuficientes como autenticação institucional. Registrar identidade autenticada e evidência de revisão antes de um piloto que dependa dessa garantia.

## 4. Composição de código e garantias

| Área | Incorporar de A | Incorporar de B |
|---|---|---|
| Python | `crivoq/sdk.py`, `Auditor`, `Sinal`, `Resultado`, `pesquisa.py` para família e reserva em juros e ações | `crivo_lab/sdk.py`, `JanelaAcoes`, `Selecao`, interação com pandas, sinais externos, importação parcial e dossiê reproduzível |
| Experiência | Registro de proposta, comparação, reexecução e visualização das premissas | `conversa.py`, `assistente.py`, `nl_*`, `consulta.py`, painel e perguntas sobre datas |
| Dados | `origem.py`, controle dos arquivos, observações e leituras detalhadas, piloto real e janela curta | `fontes.py`, período de aquecimento, identidade de fonte e caso de ITR com direito a receber |
| Verificação | Livro, compromissos e conferência Lean das 15 métricas de ações e 12 de juros nos perfis suportados | Propriedades de revisão tardia e de preenchimentos acumulados, mandato, conferência independente de risco e controles de cenário |
| Governança | Reexecução, vínculo ao conteúdo e nomes distintos | Bloqueio por classe de dado, histórico de alterações, parecer explícito para mistura de fontes |

**Separação dos mercados.** A transição comum recebe estado e evento, valida unidades, sequência e pré-condições e devolve estado ou erro localizado. Juros especificam PU de compra e venda, escala, vencimento, rotação, caixa remunerado e liquidação. Ações especificam documentos disponíveis no corte, emissor, lotes, próxima abertura, tentativas, direitos e eventos corporativos. As duas DSLs compilam para uma representação com variantes tipadas. Uma operação sem semântica definida deve ser recusada.

**Fronteira formal.** As provas gerais cobrem propriedades do modelo Lean sob hipóteses explícitas. O replay recalcula execuções finitas a partir das entradas fornecidas. A igualdade entre arquivos normalizados, calendários, classificação de dados e ordem de ingestão precisa de controles externos. As métricas de juros dependem do livro de entrada, das quantidades, preços e contagens informadas. Um sinal produzido por callback Python é entrada externa. Arquivar sua sequência e confrontá-la com a DSL quando aplicável. Em B o modelo de compromisso tem escopo de um plano, instrumento e tentativa por chamada. A cobertura geral de múltiplos instrumentos simultâneos continua aberta.

Para o próximo recorte exigir uma matriz por campo com a origem, quem calcula, quem confere, precisão e um teste negativo. Conferir cada prefixo financeiro e cada fechamento. Auditar axiomas e recusar provas admitidas. Um controle ausente aparece como pendente na exploração e bloqueia a auditoria estrita. Não há prova universal da tradução do português, da equivalência de programas Python e Rust arbitrários, da autenticidade de uma fonte externa ou da rentabilidade.

### Casos que bloqueiam uma regressão

| Caso | Resultado necessário |
|---|---|
| Ciclo LTN completo | 1.760 sessões, 53 negócios, R$ 191.721,09 ante R$ 183.000,81 do CDI. |
| Mesma regra com 14 datas retiradas, CDI diário mantido | 1.746 sessões, 53 negócios, R$ 180.970,92. Primeira ausência em 20/11/2019. Decisão de 29/11 deslocada para 02/12. Efeito de +R$ 12,88 no primeiro desvio patrimonial e −R$ 10.750,17 no final. Testar agenda e janela de sinal também separadamente. |
| Rotação de 30/10/2019 | Inverter os fluxos conserva o fechamento e cria déficit intermediário de R$ 22.239,42. Rejeitar no primeiro prefixo inválido. |
| Retificação do PU | Recalcular de 80,00 para 66,66 títulos sob orçamento. Compromisso de quantidade já firmado permanece em 8.000 centésimos. |
| Abertura, documentos e direitos | Distinguir 40% de alvo de 48% realizado. Revisão recebida após o corte não pode antecipar informação. Pagar uma única vez o direito de R$ 500 devido após a venda. |
| Falsas garantias | Detectar um centavo em 24/03/2025, volatilidade zerada, evento extra, referência ambígua, classe sintética com duas assinaturas nominativas e teto ausente. |

## 5. O que justifica Rust

Medi Ciclo LTN em A com Python 3.12.16, Linux x86-64 e CPU virtualizada AMD EPYC 9V74, nove CPUs visíveis. As medições usam a regra fixa e execução sequencial com aquecimento. Os números descrevem este ambiente compartilhado. A coluna p95 usa o posto superior quando há pelo menos 20 amostras.

| Trecho medido | Repetições válidas | Mediana | p95 |
|---|---:|---:|---:|
| Simulação, plano compilado e mercado em memória | 51 | 2,26 ms | 3,11 ms |
| API local com `atacar=False`, sem Lean | 21 | 1.196,96 ms | 1.277,14 ms |
| API local com `atacar=True`, sem Lean | 21 | 1.238,33 ms | 1.309,85 ms |
| Gerar ZIP de um resultado já pronto | 21 | 79,87 ms | 88,51 ms |
| API com ensaios e Lean | 3 | 5.922,66 ms | amostra curta |

Na primeira chamada a preparação do mercado levou 310 ms. A medição da API começa com proposta já montada e termina antes de gerar o ZIP. Desligar os ensaios de adulteração preserva outros cálculos de robustez. O perfil separado de uma chamada sem Lean contou **71 chamadas ao simulador**, com 12,86% do tempo inclusivo sob instrumentação. Uma única execução de 2,26 ms e o estudo inteiro fazem trabalhos diferentes. O perfil indica onde investigar chamadas repetidas, materialização das memórias, serialização e tempo de verificação. Não sustenta uma estimativa de ganho de Rust.

1. Separar a latência até o primeiro resultado exploratório da latência até o dossiê verificado. Exibir o estado pendente até a conclusão. Medir custos por etapa e testar reutilização por conteúdo de entradas imutáveis. Nunca substituir conferência independente pelo resultado do cálculo auditado.
2. Comparar Python atual, Python otimizado, Rust para trechos críticos e uma fatia Rust completa de Ciclo. Começar com CLI e arquivos idênticos nos dois calendários. Depois medir o custo de cruzar a fronteira Python–Rust em lote. Considerar [PyO3](https://pyo3.rs/main/) e [maturin](https://www.maturin.rs/) quando o contrato estiver estável.
3. Usar a carga real e séries sintéticas graduais de 252 mil, 2,52 milhões e 50 milhões de observações, com 1, 100 e 1.000 estratégias distintas, respeitando memória disponível. Registrar construções, sementes, versões, threads, hash, leitura, compilação, cálculo, transferência, auditoria, exportação, pico de memória e falhas. Ensaiar Arrow/Parquet apenas se conversão ou I/O forem relevantes.
4. **Critério proposto para promoção** — zero diferença financeira sem explicação, revisão de garantias e instalação limpa. Escolher previamente uma carga do piloto e medir nela um ganho de pelo menos 25% no tempo total ou 2× na vazão de lotes contra Python otimizado, sem regressão relevante em memória. Uma motivação de segurança ou manutenção exige decisão separada com evidência. Esses limiares são hipóteses de gestão. Rust, PyO3 e as cargas de escala ainda não foram medidos.

## 6. IA, MCP e agentes

Um modelo externo opcional produz a minuta estruturada e perguntas sobre lacunas. A aplicação recompila tudo e permite somente operadores conhecidos. Mostrar uma diferença legível entre pedido, regra, valores padrão e revisão. O mesmo núcleo atende chat, notebook e CLI. Por padrão, dados privados ficam locais. Configurar envio explícito por campo, provedor, versão, limite de custo e tentativas. Persistir a resposta aprovada para repetição sem depender de outra geração.

A IA pode sugerir uma explicação e uma tentativa de refutação. Cada afirmação quantitativa aponta para um cálculo guardado. O adversário determinístico muda uma variável por vez, testa controles positivos e negativos e registra a primeira falha, impacto, família pesquisada e uso da reserva. Uma segunda opinião de outro modelo pode levantar dúvidas. O recálculo independente e o aceite humano têm autoridade própria.

O primeiro servidor MCP, quando a API estiver estável, expõe [recursos de leitura](https://modelcontextprotocol.io/specification/2025-11-25/server/resources) para planos, sessões, estudos e evidências. As [ferramentas](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) iniciais ficam limitadas a consultar e comparar estudos permitidos ao usuário. Uma etapa seguinte poderá criar minutas e solicitar execução pelo ID de uma autorização válida. O servidor não expõe aprovação, terminal, execução de Python livre, caminhos arbitrários ou corretora.

## 7. Sequência de entrega com agentes

**Primeiro marco, 0.3.1.** Uma pessoa integra o contrato e seus testes antes de dividir a implementação. Os pacotes originais ficam imutáveis e executados em processos isolados. Os dois hoje manipulam `sys.path` e usam os mesmos nomes `crivo` e `quantb3`. Importá-los no mesmo interpretador pode carregar a cópia errada ou provocar uma recusa. O pacote definitivo deve usar uma única árvore de módulos.

| Ordem | Responsável e fronteira | Critério de conclusão |
|---|---|---|
| C0 | Integração, versões dos quatro contratos e casos mínimos | Um exemplar aceito e um recusado por campo crítico, compatibilidade dos IDs legados e congelamento dos resultados atuais. |
| C1, após C0 | Dados, leitores A/B, calendário e proveniência | Recuperar o histórico de aquecimento, normalizar o CDI apenas quando comprovado, classificar o caso ITR misto e repetir o piloto quando presentes os arquivos. |
| C2, após C0 | SDK, diário, comandos e migração | Executar os dois perfis, comparar memória completa ou parcial, impedir herança de aprovação e reabrir o ZIP em instalação limpa. |
| C3, após C0 | Chat e painel | Atender os 16 exemplos com comportamento anotado, esclarecer o teto, consultar por data e explicar o primeiro desvio. Incluir avaliação cega adicional separada. |
| C4, após C0 | Verificação e adversário independente | Conferir os dois calendários e os controles negativos. Publicar a matriz de garantias e os casos de governança. Esta frente não redefine os resultados esperados do motor. |
| C5 | Integrador independente | Repetir as duas suítes de referência e a comparação. Exigir justificativa e revisão para mudanças de contrato. Verificar em ambiente limpo, incluindo Windows antes de anunciá-lo como suportado. |

C1 a C4 são paralelizáveis. Se houver três agentes disponíveis, agrupar C1 com C2 e manter a revisão independente. Nenhum agente altera uma expectativa para esconder uma divergência.

**Segundo marco, 0.4.** Ciclo LTN da regra até o dossiê no Rust experimental, dois calendários, recontagem congelada, comparação por prefixo e decisão medida de promoção. Um conector opcional de IA pode ser testado em paralelo com pedidos públicos e custo controlado. **0.5** amplia ações e cadastro histórico conforme os dados autorizados. **0.6** estabiliza API assíncrona e interoperabilidade MCP. A demanda do piloto pode reordenar essas últimas frentes.

**Piloto comercial desde a convergência.** Pedir a uma mesa uma única regra, dados autorizados e uma memória independente. Registrar quanto tempo a revisão atual consome. Medir tempo até a primeira divergência explicada, proporção reproduzida por outro analista, alertas indevidos, divergências sem explicação, suporte e disposição a pagar. O teste comercial central é se a mesa repetiria e pagaria pela revisão. Os resultados históricos dos exemplos não estimam esse valor.

### Mandato curto para abrir o repositório

> Preservar as duas referências 0.3.0 e desenvolver uma única aplicação local para o auditor. Primeiro fixar o plano confirmado, a origem e a memória de cálculo. Convergir os dois perfis sem perder exemplos, recálculo independente ou cobertura Lean. A entrega seguinte deve detectar uma premissa omitida, localizar a primeira divergência, explicar seu efeito e permitir a reprodução por outro analista. Qualquer mudança de linguagem, interface ou autoridade depende de evidência registrada.

A base de reprodução está em `Crivo-Unificacao.zip`. O pacote contém os dois ZIPs originais, o repasse, os ensaios, medições e instruções. Os três arquivos externos do piloto B3/CVM permanecem fora da distribuição.
