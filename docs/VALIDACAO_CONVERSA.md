# Validação da conversa e das fontes públicas · 0.4.0a8.post1

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean e Lake 4.19.0. [Como usar](INTELIGENCIA.md#pesquisar-um-conceito) · [Linha de base da A8](VALIDACAO_A8.md).

## O que mudou

Na A8, “Covariancia?” seguia para a preparação de estratégia. A pergunta “Oque e "Covariancia" Em quant?” chegava ao guia, mas só havia uma seleção de tema e foco. Na reprodução inicial, quatro dos seis testes novos falharam. A versão revisada reconhece a dúvida, mantém um exemplo local e permite explicações abertas no Azure. O motor econômico continua em 0.4.0a2.

- A consulta educativa não tem ferramentas. O servidor não aceita proposta, plano ou evidências de estudo vindas da resposta educativa. Um rascunho, se oferecido, vem de um exemplo local. O servidor invalida uma confirmação anterior e exige a revisão de um novo plano antes de executar.
- A busca só consulta o idioma escolhido da Wikipédia após revisão do termo. O termo, o destino e os trechos podem ser diferentes a cada consulta. O modelo recebe títulos, trechos e identificadores numa autorização independente. O servidor associa cada fonte citada à revisão obtida e recusa IDs externos àquela consulta.
- A amostra fictícia de três pares de retornos tem médias zero, soma dos produtos dos desvios de 0,0004 e covariância amostral de 0,0002 quando os retornos são frações. O exemplo usa Decimal no Python. Nenhum valor passou a integrar um estudo.

## Ensaio real com gpt-6-luna

Somente perguntas educativas públicas, em diretório temporário. O perfil foi lido no computador. Nenhuma credencial, carteira, arquivo, operação ou base do piloto fez parte das mensagens. Cada pedido teve limite de uma chamada sem repetição automática.

| Ensaio | Resultado | Tokens de entrada e saída somados |
|---|---|---:|
| Sessão inicial | Sete respostas, inclusive as duas perguntas da captura, uma continuação sobre sinal negativo, cálculo, meia-vida de um spread, formulação de hipótese e consulta com fontes | 6.304 |
| Primeiro ensaio no painel instalado | Busca e explicação aprovadas. A resposta seguinte sobre o cálculo foi recusada pelo filtro educativo | 1.929 |
| Painel instalado após revisão | Pesquisa e continuação aprovadas. A tela exibiu a explicação, as fontes e o exemplo local de 0,0002 | 1.839 |

A revisão passou a distinguir marcações de lista e o denominador amostral “n − 1” de resultados numéricos. Se a prosa for recusada pelo filtro educativo e houver um exemplo de cálculo ou demonstração aplicável, ela é descartada por inteiro. O exemplo local aparece com aviso. Um teste separado força essa substituição com um rendimento inventado.

Nas três pesquisas em português, o modelo indicou os textos de [Covariância](https://pt.wikipedia.org/w/index.php?oldid=66098685) e [Matriz de covariância](https://pt.wikipedia.org/w/index.php?oldid=73217128). Não indicou o trecho sobre covariância de Lorentz. Os links apontam para revisões específicas, de autoria dos colaboradores da Wikipédia, sob [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). A recuperação de uma página e a validade do identificador não certificam cada afirmação do modelo.

No total foram 11 chamadas pagas autorizadas, 8.053 tokens de entrada e 2.019 de saída. Mediana de 2.828 ms incluindo as etapas locais de cada pedido. Não havia tarifa configurada para estimar o custo monetário. Esta amostra não mede acerto geral do modelo. Não houve campanha paga do corpus inteiro.

## Conferência da distribuição

Os arquivos de trabalho e logs de validação ficam fora do projeto, em `../validacao-intelligence-conversa`. A primeira montagem serviu aos ensaios de regressão. A pasta `revisao` contém a roda final. A comparação das cópias extraídas identificou mudanças apenas em `protocolo.py`, `sessao.py` e `test_conversa_livre.py` após o primeiro ensaio. As duas alterações no código executável estão restritas ao tratamento da resposta educativa. O ZIP de entrega inclui a documentação atualizada e a mesma roda da revisão.

- SHA-256 da roda final `af1482975007de26c68510b9c98d5315ce610f2b8077bce44fef74b4ee480def`.
- Motor `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`.
- Os 17 casos com Lean e piloto passaram. Os 17 relatórios, descontando a duração, e os 17 dossiês ZIP foram comparados à A8. Todos os ZIPs coincidiram byte a byte. Dados de entrada e limites de aceitação foram preservados.
- A montagem inicial passou em 209 testes nas fontes e nos mesmos 209 testes da instalação isolada. A suíte final da roda revisada passou em 210 testes, sem omissões, com Lean e piloto. O teste adicional distingue uma fórmula amostral de um rendimento inventado. A bateria direcionada de dez testes novos também passou nas fontes.
- No corpus v1, o modo local acertou 250 de 250 e o simulado 248 de 250. Os bloqueios deliberados de privacidade PT173 e PT239 permanecem. Cada modo resolveu 351 de 351 referências. Zero aceites indevidos ou perdas de unidades e condições. A comparação com a A8 não apontou mudanças por pedido, desconsiderado o tempo.
- As projeções AsOf de ITR e LTN coincidiram byte a byte. O verificador conferiu os dossiês e recusou cinco importações incompletas. Os seis fluxos integrados passaram. Os testes de transporte e paridade com o extra Azure também passaram na revisão. As reproduções sem provedor mantiveram as identidades.
- Chromium passou nos fluxos de conversa, pesquisa, piloto, configuração, autorização, caderno, maior queda, interface, painel, demonstração, sessões e AsOf. O teste de pesquisa verificou 390 e 1.366 px, troca de idioma, edição do termo, origem dos links, duas autorizações distintas, cancelamento e ausência de execução. A roda revisada também consultou “cointegração” em português e “mean reversion” em inglês sem enviar os trechos ao modelo.
- Na instalação limpa da primeira montagem, os lançadores quantirect e crivo e o comando por módulo informaram a versão esperada. Ciclo, Momentum e as quatro combinações de dois ou oito papéis com tetos de 35% ou 40% passaram na reprodução estrita com Lean, mesmos IDs e mesmos recibos. A inicialização de processos no Windows tornou esse ensaio demorado.
- As verificações do pacote comparam roda, fontes, manifesto e conteúdo dos arquivos compactados, inclusive a ausência dos originais do piloto, diário, credencial configurada e nome do recurso Azure. Os empacotamentos anteriores foram preservados.

## Repetir sem chamadas pagas

Na árvore, com Lean 4.19.0 no PATH e a variável CRIVO_PILOTO apontando para a pasta dos originais locais, use os comandos abaixo. Os ensaios de navegador precisam de Playwright e Chromium. A busca e a resposta no teste de navegador são simuladas.

```powershell
$env:CRIVO_TESTAR_LEAN = "1"
py -3.12 -B -m unittest tests.test_conversa_livre -v
py -3.12 -B -m unittest discover -s tests -v
python -B -m ferramentas.testar_pesquisa_web
python -B -m ferramentas.testar_conversa_web
python -B -m ferramentas.testar_piloto_web
```

Para a validação limpa, extraia o pacote fora do repositório e instale a roda em ambiente novo. O ensaio de instalação dos lançadores e a suíte isolada podem correr em processos separados. Use diretórios de saída novos.

```powershell
py -3.12 -B ferramentas/testar_instalacao.py --lean --tetos --piloto $env:CRIVO_PILOTO
$testes = (Resolve-Path tests).Path
& $sdk -IB -X utf8 -m unittest discover -s $testes -v
& $sdk -B -X utf8 ferramentas/validar_casos.py resultados --lean --piloto $env:CRIVO_PILOTO
& $sdk -IB -X utf8 ferramentas/verificar_entrega.py
& $sdk -IB -X utf8 ferramentas/validar_asof.py resultados-asof
& $sdk -IB -X utf8 ferramentas/avaliar_inteligencia.py --saida avaliacao.json
```

Neste bloco, `$sdk` é o caminho do executável Python do ambiente que recebeu a roda básica. Para paridade, há outro ambiente com o extra Azure. Os testes de transporte e paridade desse extra usam simulação local.
