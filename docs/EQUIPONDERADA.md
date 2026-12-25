# Conferência da referência de ações

A referência responde como teria evoluído uma carteira comprada com o mesmo capital e a mesma regra de execução, dividida igualmente entre os papéis cotados em cada revisão. A data de revisão depende da agenda da estratégia. A cesta independe do filtro, das notas, do número de papéis selecionados e do teto individual da estratégia.

## Cálculo e confronto

O executor em `quantb3/review.py` entrega a série, o retorno e a trilha da cesta. O conferidor em `crivoq/equiponderada.py` reconstrói a carteira em Python com os dados normalizados e a política confirmada. Ele só lê os valores alegados depois de terminar o recálculo. A reexecução obrigatória do próprio motor continua sendo um controle separado.

| Etapa | Verificação independente |
|---|---|
| Calendário | Percorre cada sessão, inclusive quando não há barras. Seleciona o primeiro pregão de cada período diário, semanal iniciado na segunda-feira ou mensal. |
| Peso | Para N símbolos com fechamento no dia da revisão, cada um recebe a parte inteira de 10.000/N pb. O resto fica em caixa. Sem barras não há novos alvos. Até 100 símbolos por revisão. |
| Plano | Marca posições ao fechamento disponível e mantém o último preço na ausência de cotação. Inclui direitos no patrimônio. Desconta o valor da posição atual da verba por símbolo. Na compra procura por busca binária o maior lote financiável depois da tarifa. Na venda apura o excesso em ações e arredonda a ordem para o lote inferior. |
| Abertura | Tenta cada ordem somente na sessão seguinte, ajustando os lotes aos desdobramentos. Vende antes de comprar e desempata por código estável. Arredonda preço com deslizamento e tarifa em centavos, com empate para cima. Recalcula compra parcial com o caixa disponível. Distingue cancelamento por lote, caixa, ausência de abertura ou deslistagem. |
| Eventos | Liquida direitos vencidos uma única vez, mesmo após venda ou saída de bolsa. Confere trocas de código e deslistagens. Calcula o provento sobre a quantidade anterior ao desdobramento e arredonda frações de centavo sobre a posição inteira. Posição fracionária sem política de liquidação bloqueia a cobertura. |
| Encerramento | Conserva posições, recebíveis e planos sem abertura posterior. Confere tentativas, negócios, custos, eventos, pendências, caixa e todas as marcas diárias antes de conferir o retorno e o excesso. |

Cada etapa compara a ordem original dos registros. A primeira diferença identifica dia, sequência, lado, campo, unidade, valores esperado e recebido. O livro usa centavos inteiros e quantidades exatas. Razões usam tolerância absoluta e relativa de 10⁻¹². Nas estimativas pareadas a tolerância absoluta é de 10⁻⁸, conforme o protocolo da auditoria, por causa da soma de retornos e da diferença entre composição direta e logarítmica.

## Leitura do dossiê

Em `verificacao.json`, consulte `referencia.estado`, `primeira`, `curva` e `evidencia`. A curva contém os centavos recalculados, inclusive quando divergem do publicado. A evidência registra o resumo da trilha, sua impressão SHA-256, o retorno e a série alegados e a primeira diferença encontrada no livro. O laudo se vincula à origem, à regra, aos fechamentos e aos agregados apresentados.

Em caso de falha, o resumo preserva a alegação original para investigação. O comparativo financeiro fica bloqueado. O valor `excesso_pp` no laudo resulta da diferença entre carteira publicada e referência reconstruída, em pontos percentuais sobre o capital inicial. Se a própria carteira divergir da trilha, investigue também essa camada antes de usar o comparativo.

O recálculo da referência cobre a média simples do excesso diário em pb e o acumulado relativo, com anualização quando houver 42 retornos pareados válidos. Intervalos por reamostragem têm implementação própria. A verificação de ações em Lean trata da estratégia. Esta contraprova da cesta é independente em Python e pressupõe a mesma ingestão, política e seleção de ativos disponíveis. A leitura sem os brutos confere o vínculo e os agregados preservados. Para refazer negócios e eventos, reproduza o dossiê com os mesmos insumos e o modo estrito.

## Regressão

Na raiz do produto, execute `python -m unittest discover -s tests -p test_equiponderada.py -v`. Defina `CRIVO_PILOTO` com a pasta dos três originais verificados e `CRIVO_TESTAR_LEAN=1` com Lean e Lake 4.19.0 disponíveis para incluir todos os casos.

Os controles usam o ITR misto, o Momentum sintético, uma cesta com mudança de universo e eventos, e o piloto de maio de 2024. O teste do piloto exige que os 21 pares de data e patrimônio reproduzam a impressão da leitura independente do COTAHIST registrada na auditoria. As negativas incluem tarifa incorreta, centavos compensados, pagamento antecipado sem alteração de patrimônio, troca de pendência, retorno falso com curva correta e inversão do excesso com a carteira intacta.
