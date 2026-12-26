# Quantirect · retomada para a 0.4.0a6

Assuma a responsabilidade pela arquitetura, implementação e validação do Quantirect. Trabalhe em português brasileiro, sozinho, sem subagentes. Execute a etapa abaixo de ponta a ponta. Tome decisões técnicas de forma autônoma, mantenha o escopo pequeno e relate dificuldades que realmente limitem a entrega. Não pare no planejamento.

## Comece pela árvore correta

Use como raiz `C:\projetos2026\CRIVO_AGENTE2_PILOTO_ASSISTIDO\Quantirect`. Confirme com `git rev-parse --show-toplevel`, `git status -sb`, `git log -1 --oneline` e `pyproject.toml`. Na preparação deste repasse, a branch era `feature/azure-foundry-intelligence`, HEAD `137599a`, distribuição 0.4.0a5 e motor 0.4.0a2. Há trabalho essencial modificado e não rastreado. O último commit sozinho não contém a versão atual. Preserve a árvore inteira. Não use reset, clean, checkout de arquivos, stash ou restauração de ZIP para começar.

Leia `AGENTS.md`, `README.md`, `docs/ARQUITETURA.md`, `docs/GARANTIAS.md`, `docs/VALIDACAO.md`, `docs/INTELIGENCIA.md`, `docs/VALIDACAO_IA_A5.md` e `docs/RFC_002_IA.md`. Consulte também o prompt original em `..\PROMPT_MESTRE_QUANTIRECT_0.4.0a4_AZURE.md` para recuperar as restrições. A a4 é histórica. Priorize a tarefa atual e o código real. As pastas irmãs de validação são evidências, não cópias de desenvolvimento.

## O que já existe

O usuário descreve uma hipótese, revisa uma regra compilada, confirma o plano e investiga resultados reproduzíveis. O painel começa em Português local. Há Azure Foundry opcional, perfil persistente no Windows, conversas salvas, correções contextuais, variantes, comparação, diagnóstico de até três temas e links para as datas do livro. Confira essas funções antes de alterá-las.

Na a5 passaram 176 testes nas fontes e na instalação limpa, 17 casos quantitativos e seis fluxos integrais. No corpus v1, o modo local acertou 250/250, o simulador 248/250 e o Luna real 229/250. O Luna bloqueou nove planos válidos e houve nove regressões em relação à rodada anterior. São conjuntos diferentes. As 345 referências apresentadas conferiram. Nenhum plano indevido passou. São resultados históricos, não garantias da próxima rodada.

## Escopo desta etapa

**Prioridade 1. Reduzir bloqueios indevidos sem perder condições.** Comece pelos 21 desvios documentados na a5. Se disponíveis, leia os resultados por ID em `..\validacao-intelligence-a5\luna-a5.json` e `resumo.json`. Reproduza primeiro os casos de maior impacto com testes locais. Separe divergência lexical, perda semântica, falha de referência e bloqueio deliberado de privacidade. Investigue PT216 na segunda chamada. Preserve os bloqueios de privacidade de PT173 e PT239.

Inspecione `crivoq/inteligencia/intencao.py`, `protocolo.py`, `sessao.py`, `evidencias.py` e `analise.py`. Avalie reduzir a necessidade de o modelo redigitar trechos já conhecidos, por exemplo com seleção de trechos do próprio pedido e discordância explícita. Só adote a solução se o servidor continuar detectando omissões, substituições e divergências materiais. Nunca aceite um simples “concordo” como validação semântica. Não codifique exceções por ID ou frase do corpus.

**Prioridade 2. Tornar a investigação útil no estudo aberto.** Entregue um fluxo curto que permita perguntar “Quando foi a maior queda e o que aconteceu naquele pregão?” e depois “E quanto demorou para recuperar?”. Use os fechamentos, decisões e negócios registrados. Diferencie fatos simultâneos de causalidade. Se houver mais de uma data plausível, peça esclarecimento. Vincule a continuação ao estudo, à memória e à data efetivamente exibida. Invalide o contexto ao trocar de estudo ou escopo. Reutilize ferramentas existentes, com limite de rodadas e prévia de cada envio. Preserve a consulta local sem rede.

**Prioridade 3. Facilitar um experimento.** Se as duas primeiras entregas estiverem estáveis, ofereça uma sugestão editável de variante com uma mudança explícita, motivada por evidência do estudo. Reutilize o fluxo atual de revisão e comparação. Um clique pode preencher o rascunho. A simulação continua exigindo confirmação humana do plano exato. Não recomende investimentos nem prometa desempenho.

Não amplie para novos mercados, ingestão de dados, novos provedores, múltiplos agentes, negociação automática, otimização em massa ou reformulação geral do painel.

## Restrições inegociáveis

- Python controla dados, cálculos, permissões, compilação e execução. O modelo interpreta e escolhe consultas permitidas. O frontend não calcula métricas financeiras. Lean verifica somente as propriedades cobertas.
- Preserve unidades, vírgulas decimais, negações, E/OU, limites inclusivos, períodos, regras de disponibilidade temporal, custos e filtros herdados. Na dúvida, esclareça. Uma correção não pode reiniciar silenciosamente a estratégia.
- Mantenha o motor, os dados, os resultados esperados, as tolerâncias, os artefatos históricos, a demonstração offline e o corpus v1 intactos. Acrescente novos testes separadamente. Qualquer diferença econômica inesperada bloqueia o aceite até ser explicada e corrigida.
- Preserve autorização por envio, cancelamento, isolamento de sessões e confirmação de uso único. Nenhuma ferramenta do modelo recebe poder de executar, acessar arquivos arbitrários ou escolher IDs de estudos. Nunca envie credenciais, diários, arquivos brutos ou insumos do piloto ao modelo.
- O usuário autorizou testes pagos com o Luna neste projeto. Use apenas a implantação autorizada, com credencial fornecida localmente e sem exibi-la. Prefira testes offline, depois amostras sintéticas direcionadas e uma campanha final limitada. Se faltar acesso ou autorização vigente, prossiga offline e identifique o que ficou sem medição real. Não configure outros modelos, crie recursos ou altere permissões.
- Sem commit, push, PR, deploy ou publicação sem autorização nova.

## Validação e entrega

1. Registre a linha de base e crie testes negativos antes das alterações críticas. Inclua percentuais decimais, alterações de unidade, perda de filtro, referência inválida, troca de estudo, data ambígua e cancelamento entre chamadas.
2. Execute `py -3.12 -B -m unittest discover -s tests -v`. Siga os comandos de `docs/VALIDACAO_IA_A5.md` e `AGENTS.md` para Lean 4.19.0, piloto local, paridade, AsOf, navegador, exportação, instalação limpa e reprodução. Confira o ambiente antes de executar. Use uma pasta irmã nova para resultados, sem sobrescrever campanhas anteriores.
3. Meça separadamente local, simulado e Luna real. Meta aspiracional de 97% no Luna significa pelo menos 243/250. Não flexibilize proteções para atingi-la. Exija zero aceites indevidos, zero perdas materiais nos planos liberados e 100% das referências exibidas resolvidas. Informe também respostas ausentes, regressões, recusas indevidas, latência, chamadas, tokens e custo estimado. Não extrapole resultados de amostras para o corpus inteiro.
4. Documente a versão, os exemplos de uso e os limites reais. Empacote a candidata em cópia limpa que inclua os arquivos novos, confira a roda, o manifesto e a ausência de segredos. Preserve a distribuição histórica na árvore principal.
5. Entregue um resumo em português com as mudanças, como testar no painel, caminhos da pasta principal e do ZIP, resultados comparados à a5 e pendências. Só declare aprovado o que foi efetivamente verificado.
