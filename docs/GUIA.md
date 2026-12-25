# Guia para o auditor e para a mesa de pesquisa

## Uma demonstração em três minutos

Abra o HTML da raiz. Tudo nele foi pré-calculado. Há cinco abas para cada caso e botões para abrir uma resposta registrada, trocar o horizonte do gráfico e baixar o estudo em JSON. A versão instalada permite enviar mensagens, montar novos planos, comparar arquivos e exportar dossiês ZIP.

1. Abra **Ciclo · LTN**. O capital inicial de R$ 100.000 chegou a R$ 191.721,09 no histórico usado. O CDI chegou a R$ 183.000,81. A diferença acumulada foi de +8,72 pontos percentuais. O cálculo usa o preço médio do dia como aproximação de execução.
2. Clique em **Comparar calendários**. Com 14 datas a menos, o patrimônio terminou em R$ 180.970,92. O mesmo CDI ficou à frente. As duas carteiras fizeram 53 negócios. O número de negócios sozinho não revela a mudança.
3. A primeira data retirada foi 20/11/2019. A decisão de 29/11 passou para 02/12. Confira o livro antes de aceitar uma explicação. A recontagem alterou separadamente os dias de decisão e as observações disponíveis ao sinal.

| Experimento histórico de Ciclo | Patrimônio final | Excesso acumulado sobre o CDI |
|---|---:|---:|
| Base completa | R$ 191.721,09 | +8,72 p.p. |
| Retirar datas só da agenda | R$ 180.970,92 | −2,03 p.p. |
| Retirar datas só do sinal | R$ 191.799,56 | +8,80 p.p. |
| Retirar dos dois | R$ 180.970,92 | −2,03 p.p. |

A alteração da agenda sozinha reproduz a perda de R$ 10.750,17 nessa comparação. As quatro simulações usam o mesmo calendário diário de remuneração do CDI. Não conclua que o mesmo mecanismo explica um CSV com saldo final parecido.

**Segunda investigação.** Em **Prêmio · LTN**, abra **Adversário**. A carteira terminou 2,70 p.p. acima do CDI em 2019–2025. Na análise de 2023–2025, só 3 dos 21 deslocamentos do dia de rebalanceamento ganharam do CDI. As janelas são diferentes. A regra merece revisão mesmo com a contabilidade conferida.

## Uma hipótese nova no aplicativo local

Comece por uma pergunta que o programa consegue transformar em plano.

> Teste as 3 ações de menor volatilidade em 20 pregões, com lucro positivo, todo mês.

1. Responda **35% e saldo em caixa**. O Quantirect preserva o indicador, o sentido, o filtro e a janela. Confira o código se quiser acompanhar a tradução.
2. Selecione **Restringir a SIMA3 e SIMB3**. São códigos fictícios. Observe o identificador do plano e confira as datas, a fonte, a referência, os custos e o lote.
3. Use **Confirmar e simular**. Ative Lean quando disponível. A primeira compilação pode levar mais tempo. Se alterar o plano, leia as mudanças e confirme de novo.
4. Pergunte **Por que em 04/03/2024?**, **Quanto custou?** ou **Qual foi o último sinal?**. Cada resposta lê o estudo aberto. A primeira decisão com diferença entre os tetos foi em 01/03 e a primeira negociação diferente em 04/03.
5. Faça uma **Nova hipótese** com a mesma frase, responda **40% e saldo em caixa** e selecione os mesmos dois papéis. Em **Comparar**, escolha outro estudo do histórico. A tela usa o segundo menos a base.

| Universo sintético | 35% por ação | 40% por ação |
|---|---:|---:|
| Oito papéis | R$ 92.220,31 | R$ 92.220,31 |
| Dois papéis | R$ 93.456,13 | R$ 92.327,18 |

O teto é um máximo. Uma carteira com três pesos próximos de um terço pode dar o mesmo resultado nos dois testes. No recorte de dois papéis, SIMB3 passou de 1.700 para 1.900 ações conforme o teto. A concentração efetiva ainda pode variar entre a decisão, a abertura e a marcação. Veja essa medição no adversário.

## Como interpretar as abas

| Aba | Pergunta útil |
|---|---|
| Visão geral | Quanto sobrou após os custos modelados, qual era a referência e qual foi a maior queda desde um pico? |
| Sinais e livro | O que se sabia no corte? Qual era o peso pretendido, quanto foi efetivamente negociado e quanto ficou pendente? |
| Adversário | A conclusão resiste a outras datas, fricções, mudanças de janela ou alterações do histórico futuro? Quais testes não se aplicam? |
| Evidências | Qual a versão da regra, a procedência da base e o alcance da conferência em Lean? |
| Comparar | Em qual campo e dia os estudos diferem pela primeira vez? As memórias são completas ou faltam camadas? |

**Dados mistos.** Abra ITR e recebíveis. Há um documento histórico associado a preços e evento simulados. O direito de R$ 500 nasceu em 06/08/2025. A ação foi vendida em 07/08 e o pagamento entrou em 08/08. Verifique por que o crédito sobrevive à venda e por que seria errado pagá-lo duas vezes.

**Piloto histórico.** Em B3 e CVM · maio de 2024, o saldo caiu para R$ 97.544,43 enquanto a referência equiponderada caiu para R$ 95.895,61. A diferença positiva de 1,65 p.p. convive com uma perda de 2,46% no capital. Foram 21 pregões, quatro papéis e duas intenções pendentes ao fim da amostra. Faltam proventos, um horizonte longo e um universo representativo para inferir vantagem. A nova execução exige os [arquivos documentados](DADOS.md).

## Comparar com a planilha da casa

No aplicativo, abra um estudo e clique em **Comparar → Baixar saldos**. Use o arquivo para conferir as unidades e o calendário. Para comparar uma fonte externa, selecione **Importar saldos CSV**. O formato é UTF-8 com vírgulas. O patrimônio de R$ 100.000,00 corresponde ao inteiro 10000000.

```csv
dia,nav_cent
2019-01-02,10000000
2019-01-03,10001000
```

Esse trecho é apenas um exemplo de formato. Use a série inteira. Pode incluir `caixa_cent`, `posicao_cent` e `receber_cent`. Datas ausentes e divergências aparecem separadamente. O CSV só permite conferir os campos presentes. Para investigar a causa, peça decisões, operações, eventos e versões dos dados, ou compare dois estudos completos no diário.

## O que pode ser encaminhado para revisão

- **Exemplo** indica dados sintéticos ou mistos. **Reter** sinaliza pendência ou fragilidade. **Revisar** pede avaliação do responsável. **Divergente** sinaliza falha ou conflito.
- O cabeçalho, o chat e a aba **Evidências** separam o cálculo nativo, a publicação e a referência. Se houver divergência, localize a primeira data e confira o campo. Uma prova do cálculo nativo pode coexistir com erro na publicação. Sem Lean a exploração fica pendente de verificação.
- O último sinal é uma posição desejada em uma data passada. A carteira pode ter liquidado depois ou ter ordens pendentes. Um ponto-base equivale a 0,01 ponto percentual.
- O aplicativo local exporta o ZIP com o estudo, as fontes identificadas, a regra, a memória, os recibos e os testes. O ZIP pode conter informações confidenciais. Confira a autorização antes de compartilhá-lo. Preserve os insumos originais usados.
- A pergunta sobre cinco ações, mínimo diário de R$ 5 milhões e Ibovespa ainda exige decisões. O Quantirect avisa que falta o índice e que um filtro de média difere de um mínimo em cada dia. A referência equiponderada e uma janela de média só podem entrar em uma hipótese revista.
