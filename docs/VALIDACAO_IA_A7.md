# Quantirect 0.4.0a7 · Validação da conversa

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean e Lake 4.19.0. [Como experimentar](INTELIGENCIA.md#conversar-antes-de-simular) · [Referência da a6](VALIDACAO_IA_A6.md).

## Da dúvida à revisão

Antes da mudança, “ola” e “ola, me explique oque eh momentum?” entravam em `prepare_backtest` e devolviam um pedido de esclarecimento. Agora a saudação é local, inclusive no modo Azure. A segunda mensagem abre uma explicação com preços ilustrativos. A conversa pode continuar com “e como calcula?”, “me dá um exemplo” e “como testo isso?”.

Os [nove testes da a7](../tests/test_a7.py) cobrem a reprodução, o vínculo do assunto com a conversa, a janela em pregões, condições ambíguas, uma ideia indireta, a troca de estudo, a correção de tarifa com filtro herdado, a retomada local, privacidade, cancelamento e saídas indevidas do modelo. O servidor recusa um plano inserido na resposta educativa e um tema incompatível com o pedido explícito. Uma explicação não grava proposta no diário nem autoriza execução.

No [ensaio em Chromium](../ferramentas/testar_conversa_web.py), o modo local com 1.366 pixels e o provedor simulado com 390 pixels completaram o caminho até um estudo confirmado. O teste alterou a janela de 20 para 42 pregões, conferiu a regra compilada e exigiu exatamente uma execução, após a confirmação. A explicação do drawdown ficou separada da evidência da queda do estudo. Outra verificação no navegador retomou a janela salva no caderno e reconstruiu o mesmo plano após uma pergunta durante a revisão. Essa verificação terminou sem simular.

## Amostra controlada do GPT-6 Luna

O perfil autorizado foi carregado localmente. A roda sem extras usou diários temporários. A saudação teve zero chamadas. Seis perguntas públicas tiveram uma chamada cada. A requisição educativa continha o texto e indicações de tema e foco, sem ferramentas. A explicação e os rascunhos vieram do catálogo Python.

| Pedido, na ordem do teste | Resposta identificada | Tempo |
|---|---|---:|
| ola, me explique oque eh momentum? | Momentum, conceito | 2.078 ms |
| e como calcula? | Momentum, cálculo | 1.640 ms |
| e como eu testo isso? | Momentum, hipótese | 1.594 ms |
| o que é uma LTN? | LTN, conceito | 1.703 ms |
| como formular uma hipótese sobre ações que oscilam menos? | Volatilidade, hipótese | 1.578 ms |
| quero entender por que olhar só o saldo final esconde o tombo desde o pico | Drawdown, conceito | 1.750 ms |

Os seis pares de tema e foco corresponderam ao esperado. Mediana de 1.671,5 ms, 1.445 tokens de entrada e 117 de saída. O tema estava limitado pela leitura local em cinco dessas perguntas. Na última, o modelo pôde escolher entre os temas e indicar incerteza. O resultado não mede precisão em conversa aberta.

Uma verificação adicional enviou o rascunho de momentum da terceira resposta pelo caminho normal de revisão. Em 5.813 ms e duas chamadas, o plano completo e o ID coincidiram com a preparação local independente. Nenhuma simulação foi feita no teste pago.

Total de oito chamadas reais, 3.674 tokens de entrada e 231 de saída. Estimativa de US$ 0,000483 pelas tarifas de referência da [campanha anterior](VALIDACAO_IA_A6.md), US$ 0,10 e US$ 0,50 por milhão, respectivamente. A fatura não foi consultada. A campanha paga de 250 pedidos da a6 não foi repetida.

## Regressão

O [corpus v1](../tests/avaliacao_pt_v1.json) manteve o SHA-256 `dae8fa3678582db303e2b653a59ac9dcf9f9aa1bef82f35f07c96935b9118588`. A bateria educativa é separada. As execuções dividiram o computador com outros testes.

| Modo | Acertos | Referências resolvidas | Mediana | p95 |
|---|---:|---:|---:|---:|
| Local | 250/250 | 351/351 | 188 ms | 1.281 ms |
| Simulado | 248/250 | 351/351 | 287 ms | 2.931 ms |

Os dois modos mantiveram os resultados por pedido da a6. O simulador continuou bloqueando PT173 e PT239 por privacidade. Não houve aceite indevido, troca de unidade, perda de condição, erro de recorte ou de linhagem nos casos medidos.

O motor ficou em 0.4.0a2. Os 17 casos passaram com Lean e insumos do piloto. Os relatórios coincidiram com a a6, excluída a duração. Os 17 ZIPs coincidiram byte a byte. As projeções AsOf de ITR e LTN também foram idênticas. A verificação dos dossiês recusou cinco importações incompletas. Os testes de transporte com HTTP simulado e a comparação de planos, estudos, memórias e ZIPs com e sem extras passaram na roda 0.4.0a7. A reprodução dispensou o provedor.

A suíte com Lean e piloto passou em 194 de 194 testes nas fontes (793,563 s) e em 194 de 194 na instalação isolada sem extras (785,359 s). Em Chromium passaram os ensaios de conversa, estudo da queda, assistência, configuração, caderno, interface, painel, demonstração, sessões e AsOf. Os seis fluxos integrais com a roda instalada passaram, incluindo as recusas por adulteração.

Os lançadores `quantirect` e `crivo` e o comando `python -m quantirect` informaram a versão da distribuição. A inicialização repetida dos executáveis no ambiente temporário do Windows levou dezenas de segundos por comando. A validação de entrega usou a mesma roda em dois ensaios separados, um com a suíte isolada e o outro por `python -IB -X utf8 -m quantirect` em processos distintos. Ciclo, Momentum e os quatro casos de tetos de 35% e 40% com dois e oito papéis coincidiram com o gabarito. A reprodução estrita com Lean conferiu ID e recibos sem herdar aceite. A execução redundante do instalador completo não foi usada para contabilizar esses resultados.

O primeiro comando de paridade apontou para a distribuição histórica da árvore de trabalho. A verificação de versão detectou a troca. Os resultados de transporte e paridade acima usam um novo ambiente, criado com a roda da a7 extraída do pacote de controle. A distribuição histórica ficou intacta.

## Como reproduzir

Use os [comandos de validação](VALIDACAO_IA_A5.md#como-reproduzir) em uma extração da a7, com a roda 0.4.0a7 e uma pasta nova para resultados. Os testes abaixo são locais. O segundo usa Playwright com Chromium.

```sh
python -B -m unittest tests.test_a7 -v
python -B -m ferramentas.testar_conversa_web
```

A roda `quantirect-0.4.0a7-py3-none-any.whl` tem SHA-256 `ea3ed7c343375677c7920d46562a5a6ef111bff60db7dc5543a9f4cc2b6810c1`. A cópia de distribuição conserva a roda testada. A auditoria confere fontes, manifesto, itens internos da roda, licenças, extensões privadas, nomes dos insumos restritos e a ausência literal da chave e do host do perfil em arquivos inclusive compactados. Essa busca tem alcance limitado.

A conversa trabalha com um repertório de conceitos, exemplos e hipóteses. Pode pedir esclarecimento ou interpretar incorretamente uma formulação nova. Os parâmetros do exemplo são ilustrativos e devem ser revisados. A base padrão de ações é sintética. Não houve mudança de dados ou do universo de simulação.
