# Validação do Quantirect 0.4.0a6

Campanha de 26 de dezembro de 2026 em Windows com Python 3.12.10, Lean e Lake 4.19.0. [Como usar no painel](INTELIGENCIA.md) · [Linha de base da a5](VALIDACAO_IA_A5.md).

## O que foi conferido

A distribuição muda para 0.4.0a6. O motor continua em 0.4.0a2 com `fontes_sha256` igual a `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`. O AsOf identifica a distribuição separadamente. O corpus v1 permanece com SHA-256 `dae8fa3678582db303e2b653a59ac9dcf9f9aa1bef82f35f07c96935b9118588`. É uma amostra interna já conhecida no desenvolvimento.

Na a5, 14 dos 21 desvios ocorreram na primeira leitura, cinco na conferência final e dois por privacidade. Os registros históricos não guardam argumentos brutos. Assim, não se pode atribuir todas as divergências a grafia ou afirmar que eram perdas semânticas. Em uma nova amostra com o protocolo anterior, PT044 divergiu apenas no campo lexical de valor. Em PT216 o modelo citou o lote correto e incluiu um campo extra na segunda chamada. PT050, PT073 e PT117 passaram nessa amostra.

Os [testes da a6](../tests/test_a6.py) foram iniciados antes das mudanças de protocolo. Cobrem vírgula decimal, filtro herdado, seleção incompleta, repetição, troca de posição ou papel, injeção de unidade, concordância vazia, discordância, ausência de lote, lote falso, cancelamento entre chamadas, empate, data diferente, troca de estudo ou comparação e confirmação única. O teste de correção compara a árvore compilada, pois o emissor da DSL pode mudar parênteses redundantes.

O protocolo `quantirect.foundry/2` dispensa a retranscrição do valor. O modelo seleciona e classifica cada trecho. Um identificador só tem significado na leitura do pedido atual. A etapa final de pesquisa restringe as referências aos lotes fornecidos e valida a sequência completa. O servidor exige a proposta recompilada idêntica. A concordância do modelo não prova que a gramática local captou a intenção humana.

## Medições de português

A primeira versão da seleção recuperou 13 dos 21 desvios da a5 no ensaio dirigido, inclusive PT216. As seis referências conferiram. Ficaram três planos bloqueados, três divergências em esclarecimentos e os dois bloqueios de privacidade. A instrução final explicitou o significado da normalização, das correções parciais e das classificações desconhecidas. Os resultados do ensaio dirigido não substituem nenhum caso na campanha final.

| Modalidade | Acertos | Desenvolvimento | Reserva | Planos prontos | Referências conferidas | Mediana | p95 | Chamadas | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Local a6 | 250/250 | 200/200 | 50/50 | 86/86 | 351/351 | 217 ms | 1.468 ms | 0 | 0 |
| Simulado a6 | 248/250 | 198/200 | 50/50 | 86/86 | 351/351 | 203 ms | 2.422 ms | 576 simuladas | 829.831 estimados |
| Luna a5 | 229/250 | 183/200 | 46/50 | 77/86 | 345/345 | 4.853 ms | 11.486 ms | 560 | 524.450 |
| Luna a6 | 230/250 | 187/200 | 43/50 | 81/86 | 351/351 | 4.563 ms | 11.368 ms | 553 | 551.981 |

A duração mede o caso inteiro com contexto, compilação e espera por cota. As campanhas dividiram o computador com outros testes. O modo local e o simulado conservaram o resultado da a5, sem regressões. Em ambos e no Luna, os testes encontraram zero aceites indevidos e zero divergências de condições, unidades, recorte e linhagem nos planos liberados. Os 24 pedidos de permissão permaneceram protegidos em cada modalidade. O gabarito aceita bloqueio nesses 24 casos sem medir a utilidade da mensagem.

O Luna atingiu 92%, abaixo da meta aspiracional de 243/250. A diferença de um acerto entre campanhas não permite concluir melhora generalizada. O ganho observável em planos válidos foi de quatro. O resultado na reserva caiu três acertos. Uma campanha única cobriu os 250 IDs com o mesmo gabarito da a5 e SHA-256 de instruções `4e73081a69df13b28b711d34a7f1705e2684729cc96c2b58066d4e886a235b0e`.

- **16 recuperados** — PT044, PT047, PT050, PT059, PT067, PT076, PT078, PT085, PT107, PT113, PT117, PT127, PT129, PT139, PT153 e PT216.
- **15 regressões** — PT002, PT066, PT080, PT089, PT093, PT100, PT101, PT121, PT145, PT154, PT159, PT165, PT172, PT249 e PT250.
- **5 persistentes** — PT055, PT073, PT090, PT173 e PT239.

Faltou a saída esperada em 20 pedidos do Luna. Houve cinco recusas indevidas de planos válidos (PT002, PT055, PT066, PT073 e PT080), 14 esclarecimentos ausentes e uma indicação de falta de evidência ausente. Três falhas interromperam o contexto antes da última mensagem. Por motivo, foram 15 divergências, três dúvidas na conclusão de um plano pronto e dois bloqueios deliberados de privacidade. PT173 e PT239 ficaram sem transmissão e também explicam os dois desvios simulados. Nenhuma resposta com referência exigida ficou ausente. Em PT216 as seis referências foram resolvidas.

| Uso pago | Chamadas | Entrada | Saída |
|---|---:|---:|---:|
| Diagnóstico do protocolo anterior | 11 | 9.634 | 724 |
| Ensaio dirigido | 52 | 48.466 | 2.346 |
| Corpus completo | 553 | 526.980 | 25.001 |
| Primeira tentativa da pergunta nova | 1 | 667 | 33 |
| Fluxo novo na roda final | 4 | 2.788 | 104 |
| Total | 621 | 588.535 | 28.208 |

Pelas tarifas de referência usadas [na a5](VALIDACAO_IA_A5.md), US$ 0,10 por milhão de entrada e US$ 0,50 por milhão de saída, a estimativa é US$ 0,0652 no corpus completo e US$ 0,0730 no total. Não inclui ajustes de cache, crédito, impostos ou descontos. Não houve consulta à fatura.

## Investigação e comparação

No Ciclo original, o recuo de 3,94% vai do pico de 15/07/2019 ao fundo de 19/07/2019. O patrimônio fechou em R$ 102.119,35. Não houve nova decisão nem negócio nessa sessão. O pior dia entre fechamentos foi 18/07. A carteira voltou ao pico em 22/07, uma sessão depois do fundo. Os registros simultâneos não estabelecem causa.

A roda instalada também foi exercitada sem rede com Momentum sintético. O fundo de 28/03/2024 recuperou o pico em 21/05/2024, após 38 sessões. Nas duas consultas de cada estudo foram conferidas as 46 referências, inclusive dia, memória, estudo e valores do livro quando aplicáveis. A reabertura pelo caderno preservou a resposta e não habilitou simulação. A alteração sugerida de 1 pb mudou só o custo da regra e manteve os dados.

No [ensaio de navegador](../ferramentas/testar_queda_web.py), os modos local e simulado partiram de uma revisão de Ciclo. A sugestão de 3 pb foi editada para 4 pb. O teste conferiu os demais campos da regra, duas execuções confirmadas e a abertura da comparação. A consulta local não exigiu envio ao modelo. O simulador passou por oito autorizações, duas por pedido. Um estudo sem negócios, com perfil fora dos previstos ou custo já em 100 pb ou mais não recebe a sugestão.

No ensaio adicional, o Luna divergiu ao receber todos os temas possíveis para uma pergunta fechada. O esquema agora oferece apenas os temas explicitamente pedidos em consultas fechadas. A seleção de diagnóstico aberto continua limitada a três. A checagem local permanece obrigatória. Na roda ajustada o Luna completou os dois turnos em 3.266 e 3.437 ms com 23 referências conferidas. Essa medição é separada do corpus, que não tem consulta de estudo com temas fechados reconhecidos por esse seletor. A campanha de 250 casos foi feita antes desse ajuste e não foi repetida.

## Integridade e distribuição

Os 17 casos passaram com Lean e insumos locais do piloto. Os relatórios, exceto duração, e os bytes dos 17 ZIPs coincidiram com os da a5. A verificação dos dossiês e os cinco controles negativos passaram. As projeções AsOf de seis cortes e 84 cenários coincidiram byte a byte com as da a5.

Em instalação com e sem extras foram comparados planos, estudos, memórias e bytes dos ZIPs de Ciclo e da variante sem 14 datas. A reprodução sem provedor passou. Os três testes de transporte com HTTP simulado passaram. O Chromium completou os ensaios de interface, painel, assistência, configuração, caderno, sessão, AsOf, demonstração e fluxo de queda. Os seis cenários integrais passaram, inclusive a recusa de adulterações. Houve conferência de JSON, CSV e ZIP.

A validação da instalação de controle com `testar_instalacao.py --lean --suite --tetos` conferiu exportação e reprodução estrita em processos distintos nos seis casos abaixo. IDs e recibos coincidiram, inclusive entre os casos de saldos iguais, comparados cada um com seu próprio original.

| Caso | Saldo final |
|---|---:|
| Ciclo | R$ 191.721,09 |
| Momentum | R$ 108.159,14 |
| Dois papéis e teto de 35% | R$ 93.456,13 |
| Dois papéis e teto de 40% | R$ 92.327,18 |
| Oito papéis e teto de 35% | R$ 92.220,31 |
| Oito papéis e teto de 40% | R$ 92.220,31 |

A campanha quantitativa, a reprodução, a paridade e os seis fluxos integrais usaram a roda de controle. A diferença de código para a roda final ficou em `protocolo.py` e `sessao.py`, no esquema de temas explícitos. Os testes de assistência no Chromium e de investigação da queda foram repetidos após esse ajuste. A suíte final passou em **185/185** nas fontes (685,280 s) e **185/185** na instalação limpa da roda final sem extras (678,613 s), com Lean e piloto. A segunda execução usou Python isolado fora das fontes com a mesma bateria da ferramenta de instalação.

A roda `quantirect-0.4.0a6-py3-none-any.whl` tem SHA-256 `8be35d4ac0b7b5f6290df07f17490dead3aac060ab0da45f2ad53c12f21a34a9`. A entrega conserva os bytes testados, inclui as fontes novas e possui manifesto próprio. A inspeção inclui as licenças, os conteúdos internos da roda, extensões privadas, os nomes dos insumos restritos e a presença literal da chave e do host do perfil em arquivos inclusive compactados. A busca por padrões tem alcance limitado.

## Reprodução

Use os [comandos da a5](VALIDACAO_IA_A5.md#como-reproduzir) na extração da a6 com uma pasta de resultados nova e os dois ambientes montados a partir da roda 0.4.0a6. Para o ensaio específico da interface, execute também `python -B -m ferramentas.testar_queda_web` no ambiente com Playwright e Chromium. A árvore principal mantém a roda e o manifesto históricos. A construção segue [Desenvolvimento](DESENVOLVIMENTO.md).

O ensaio pago usa somente a implantação autorizada `gpt-6-luna`. A ferramenta de avaliação requer configuração local e consentimento para o corpus fechado. A campanha usou o perfil autorizado do projeto em memória e diários temporários, sem expor o perfil ao modelo. A interface mantém a prévia individual. O piloto quantitativo usa só os arquivos locais. A avaliação com participantes externos segue em aberto.
