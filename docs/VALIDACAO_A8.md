# Quantirect 0.4.0a8 · Piloto B3 e CVM no painel

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean e Lake 4.19.0. [Como experimentar](PRIMEIROS_PASSOS.md#ações-históricas-da-b3) · [Arquivos de origem](DADOS.md#piloto-b3cvm) · [Linha de base da a7](VALIDACAO_IA_A7.md).

## Mudança verificada

Na a7, abrir a regra `PilotoBR` como texto no painel preparava um plano sobre os oito papéis sintéticos. O piloto documentado exigia fornecer a base pelo SDK. Na a8, o menu **Ações B3 · dados reais** abre uma conversa vinculada ao ID da base local. A seleção é explícita. A hipótese padrão de ações continua usando os exemplos fictícios.

O painel aceita a pasta configurada pelo operador ao iniciar o processo. O servidor lê os arquivos com `fontes.piloto`, confere os recibos e verifica novamente o conteúdo dos originais antes de simular. A revisão mostra o universo, o período, a referência, os custos e as limitações. A confirmação só vale para aquele plano. A conversa e as variantes do piloto ficam no modo local, fora do caderno e do Azure. Os estudos ficam disponíveis pelo histórico.

## Experimento reproduzido

A instalação isolada carregou ABEV3, PETR4, VALE3 e WEGE3 de 02/05/2024 a 31/05/2024. Foram 21 pregões, 84 barras e 16 registros de fundamentos. O importador omitiu uma versão de DFP sem os campos necessários de lucro do período e patrimônio líquido. O painel expõe o aviso. O corte contábil é inclusivo às 20h UTC−03, segundo a convenção da base.

> Escolha 2 ações por menor volatilidade de 3 pregões, lucro positivo e ROE maior que 0%, rebalanceamento diário, limite de 45% e saldo em caixa.

O Chromium enviou o exemplo da interface para revisão e confirmou explicitamente o plano com Lean em um diário temporário. A execução usou R$ 100.000 de capital, lote de 100, tarifa de 2 pb por lado, deslizamento de 5 pb e tentativas na abertura seguinte. Depois da exportação, a reabertura pelo histórico trouxe 16 referências vinculadas à memória na consulta sobre retorno e custos.

| Medida | Resultado |
|---|---:|
| Saldo final | R$ 97.544,43 |
| Referência equiponderada | R$ 95.895,61 |
| Negócios | 26 |
| Tarifas | R$ 201,57 |

O estudo `fc94ae3e0548c38e99ddee59751aae3e6f3e6cdfc307e87dfc2b5b2d76d812df` foi reproduzido em outro processo com os originais, Lean e modo estrito. O resultado foi `COINCIDE`, sem motivos de recusa, com ID e recibos idênticos e sem herdar aceite.

Na comparação com o piloto do SDK da a7, os campos da regra compilada coincidiram salvo o nome, `IdeiaBR` no pedido em português e `PilotoBR` na DSL. O identificador de memória inclui texto e regra e, por isso, muda entre os dois pedidos. Todas as outras entradas da memória coincidiram, incluindo decisões, tentativas, negócios, eventos, saldos e métricas. A origem, o ID da base e o resumo integral também coincidiram.

Um segundo ensaio exploratório na roda instalada, sem Lean, repetiu a memória do exemplo. “Troque a tarifa para 4 pb” mudou somente a tarifa na regra. O novo plano preservou o ID da base. Após nova confirmação, houve 26 negócios, R$ 403,14 de tarifas e saldo de R$ 97.342,86. A comparação mediu uma diferença de −R$ 201,57 no fechamento de 31/05.

**Limites.** São quatro ações e um único mês, com preços brutos e sem proventos. O período inclui o aquecimento. A amostra não sustenta uma conclusão sobre desempenho futuro, o Ibovespa ou o mercado inteiro. A cobertura não certifica a recepção efetiva das divulgações. A distribuição não inclui os três arquivos de mercado.

## Testes e controles

Os [testes específicos](../tests/test_a8.py) verificaram ausência de arquivos, recibos divergentes, isolamento do piloto, incompatibilidade com juros e recortes sintéticos, janela insuficiente, correção de tarifa, mudança de base e confirmação única. O [teste de navegador](../ferramentas/testar_piloto_web.py) iniciou com assistência simulada selecionada, sem permitir rede externa. Não houve pedido de assistência nem autorização no piloto. Em 1.366 pixels, houve revisão, execução, exportação e criação de variante. Em 390 pixels, o teste simulou divergência no hash dos arquivos no momento da execução e confirmou a recusa e a invalidação do plano.

O motor ficou em 0.4.0a2 com `fontes_sha256` igual a `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`. Os 17 casos quantitativos passaram com Lean e o piloto local. Comparados com a a7, os 17 relatórios coincidiram exceto duração e os 17 ZIPs foram idênticos byte a byte. As projeções de ITR e LTN do AsOf também foram idênticas. A verificação dos dossiês recusou as cinco importações incompletas.

A bateria v1 conservou os resultados por pedido da a7, exceto latências. Foram 250/250 no modo local e 248/250 no provedor simulado. Os bloqueios de privacidade PT173 e PT239 persistiram. Cada modo resolveu 351/351 referências, sem aceites indevidos ou perdas de condição, unidade, recorte ou linhagem. Não houve chamadas pagas na a8.

A suíte com Lean e piloto passou em **200/200** nas fontes (770,546 s) e em **200/200** na instalação isolada sem extras (776,221 s). A execução nas fontes começou durante a integração do painel. A suíte instalada usou a roda final. O instalador conferiu os lançadores, a exportação e a reprodução estrita de Ciclo, Momentum e quatro combinações de universo e teto em processos separados. Os seis casos preservaram ID e recibos. A paridade com e sem extras e os três testes de transporte simulado passaram.

Em Chromium, os ensaios de conversa, queda, assistência, configuração, caderno, interface, painel, demonstração, sessões, AsOf e piloto passaram. Os seis fluxos integrais também passaram, incluindo os controles de adulteração. A validação do instalador usou `--lean --tetos --piloto PASTA`. A suíte da roda foi executada separadamente com o interpretador isolado, as variáveis `CRIVO_TESTAR_LEAN=1` e `CRIVO_PILOTO` e os testes da extração de controle.

## Reprodução da validação

Use os [comandos de validação](VALIDACAO_IA_A5.md#como-reproduzir) com a roda 0.4.0a8 e uma pasta nova. A suíte na instalação foi rodada em processo isolado, fora dos fontes. Para testar a base histórica, defina `CRIVO_PILOTO` no processo com a pasta dos três originais. O teste de navegador requer Playwright e Chromium. Na raiz da extração, execute também

```sh
python -B -m unittest tests.test_a8 -v
python -B -m ferramentas.testar_piloto_web
```

A roda `quantirect-0.4.0a8-py3-none-any.whl` tem SHA-256 `fb44825ae1f904cf59f2c49702b9234198d85f35dd2715f43ffb662faf8abc63`. O pacote de entrega reutiliza os bytes testados. A inspeção confere fontes, manifesto, licenças e arquivos internos da roda, extensões privadas, nomes dos originais e presença literal da chave e do domínio do perfil local em arquivos inclusive compactados. Essa busca tem alcance limitado.
