# Verificação em Lean 4

No QuantB3 0.2, a comparação começa antes do cálculo de sinais. O Lean recebe as versões contábeis normalizadas, calcula o instante de corte de cada pregão, escolhe a divulgação, determina quais sessões rebalancear e refaz os alvos. Outra execução em Lean recalcula quantidades planejadas sobre as posições, o patrimônio e os fechamentos, e confere as ordens e o caixa.

## Reproduzir

Instale o [Elan](https://lean-lang.org/install/manual/) e abra um terminal na raiz do projeto. [lean-toolchain](lean-toolchain) fixa o Lean 4.19.0. A primeira execução pode baixar a distribuição. O projeto usa a biblioteca padrão, inclusive `Std.Internal.Rat`. Revise essa dependência interna ao trocar de versão.

```sh
cd formal
lake env lean --version
lake build
lake env lean -DwarningAsError=true Audit.lean
cd ..
python scripts/check.py --lean
python -m quantb3 verify examples/volatilidade.qb
python -m quantb3 run examples/volatilidade.qb --replay
```

- `lake build` compila [QuantB3.lean](QuantB3.lean), os exemplos de [Checks.lean](Checks.lean) e o leitor de [Replay.lean](Replay.lean).
- [Audit.lean](Audit.lean) imprime as dependências lógicas de 17 teoremas gerais. O comando `python scripts/check.py --lean` audita também quatro propriedades de [Settlement.lean](Settlement.lean). A lista permitida contém `propext`, `Quot.sound` e `Classical.choice`. O verificador rejeita axiomas adicionais e relatórios incompletos.
- `verify` compila 11 teoremas gerados a partir da árvore da regra. `run --replay` acrescenta duas comparações sobre os dados disponíveis. Sem Lean, a simulação simples permanece utilizável e registra `not_checked`.
- Em uma pasta exportada, confira `Strategy.lean`, `formal.json` e `result.json`. Para conferir a instância sem repetir a simulação, execute `lake env lean -DwarningAsError=true ../saida/Strategy.lean` dentro de `formal`. Substitua `../saida` pelo diretório da execução. Compare os hashes da árvore, da instância e do modelo.

## Garantias universais do modelo

O arquivo [proof.py](../quantb3/proof.py) emite apenas construtores tipados e números validados pelo compilador. A lista abaixo identifica a proposição de cada teorema especializado.

| Instância | Teorema geral | Propriedade |
|---|---|---|
| `filter_ok` | `rule_causal` | Históricos idênticos até a sessão dão o mesmo resultado do filtro, inclusive quando falta um dado. |
| `ranking_ok` | `signal_causal` | A nota de cada ativo só depende do histórico até aquela sessão. |
| `filings_ok` | `rule_stable_filings` | Inserir divulgações posteriores ao corte mantém o filtro. |
| `filings_rank_ok` | `signal_stable_filings` | A mesma estabilidade vale para a nota, incluindo defasagens. |
| `filings_basket_ok` | `basket_stable_filings` | A mesma estabilidade vale em conjunto para a carteira ordenada e ponderada. |
| `index_equivalence_ok` | `indexed_basket_eq` | Em listas cronológicas, a busca no índice de publicações e a busca direta produzem carteiras idênticas. |
| `portfolio_ok` | `basket_causal` | Com universo fixo e prefixos iguais em todos os históricos até o corte, a lista ordenada de alvos coincide. |
| `allocation_ok` | `basket_safe` | Cada linha respeita o teto e a soma dos pesos fica em até 10.000 pontos-base. |
| `weights_ok` | `weights_safe` | Para qualquer número de selecionados, a fórmula de equiponderação respeita o teto e o orçamento. |
| `size_ok` | `basket_size` | A carteira-alvo tem no máximo `top` linhas. |
| `cash_ok` | `affordable_correct` | Com preço e lote positivos, a compra calculada é o maior múltiplo do lote que cabe no orçamento, incluindo a tarifa arredondada. |

As três provas de estabilidade de divulgações supõem que os cortes anteriores são menores ou iguais ao corte atual. A prova de alocação vale por código. Posições efetivas podem divergir dos alvos por lotes, execução ou variação de preços.

### Duas formas de escolher versões

1. `asOf` filtra todas as versões disponíveis até o instante solicitado e toma o máximo de `(período, disponibilidade)`. `asOf_valid`, `asOf_nonempty` e `asOf_maximal` garantem, respectivamente, origem e prazo da versão, existência quando há algum registro elegível e prioridade do período fiscal mais recente.
2. `publicationIndex` percorre a lista em ordem de divulgação. Mantém uma versão se seu período for maior ou igual ao último mantido. Uma retificação tardia de um período já superado fica fora do índice. `indexedAsOf` lê o último registro desse índice disponível até o instante solicitado.

**O teorema `indexed_asOf_eq` demonstra que os dois seletores em Lean retornam o registro inteiro idêntico para qualquer lista em ordem cronológica de disponibilidade e qualquer corte.** A igualdade inclui o identificador da fonte e os campos ausentes. No caso de duas versões para o mesmo período no mesmo instante, ambas as definições em Lean dão preferência à última da lista. Os leitores deste projeto rejeitam essa duplicidade.

O teorema `indexed_basket_eq` eleva a igualdade para qualquer regra, ranking, sequência de códigos e alocação com listas cronológicas por código. A segunda definição modela o algoritmo de [signals.py](../quantb3/signals.py), onde a busca usa `bisect_right`. A prova é entre as duas definições Lean. A fidelidade da implementação Python, da ordenação, da busca binária e do código gerado é testada em execuções concretas.

### Cálculo de risco e execução

- A DSL separa preço, montante em reais e razão. A ausência de informação se propaga inclusive em `and` e `or`. O filtro, a nota e o fechamento atual determinam a elegibilidade. O desempate usa o código crescente.
- `volatility(n)` exige `n+1` fechamentos consecutivos. O Python usa preços ajustados por prefixos, calcula `E[r²] − E[r]²` e usa `math.isqrt`. O Lean calcula retornos diretamente entre pares com ajuste do split do dia, soma os desvios quadráticos em torno da média e usa bisseção inteira. Ambos truncam o desvio padrão populacional diário em uma parte por milhão. `sqrt_correct` prova `k² ≤ N < (k+1)²` para a raiz inteira do Lean. A prova estrutural de causalidade cobre o sinal novo.
- `plan_sale` prova que a venda planejada não excede a posição e respeita o lote. `plan_buy` prova que a posição marcada somada ao custo da compra planejada cabe no orçamento quando o saldo inicial já cabe nele.
- `buy_clamped` limita a compra ao pedido e ao caixa. `settlement_buy` inclui preço de abertura, slippage, ajuste de quantidade após evento e arredondamento ao lote. Para lote positivo, a subtração do custo cabe no caixa. `settlement_sell` demonstra que a tarifa de venda de até 10.000 pontos-base não faz o caixa diminuir e que o crédito mais a tarifa recompõe o valor bruto somado ao caixa anterior. A DSL limita as taxas a 500 pontos-base.

## Conferência de dados concretos

```python
from pathlib import Path
from quantb3.lab import Dataset, experiment

source = Path("examples/qualidade.qb").read_text(encoding="utf-8")
result = experiment(source, Dataset.load(), replay_lean=True)
formal = result["formal"]
comparison = formal["replay"]
assert formal["status"] == "checked"
assert comparison["status"] == formal["settlement"]["status"] == "matched"
assert comparison["rebalance_count"] == len(result["decisions"])
print(comparison["version_checks"], comparison["reading_checks"])
print(formal["settlement"])
```

### Do dado normalizado à carteira

[replay.py](../quantb3/replay.py) prepara três arquivos temporários em ASCII, sem cabeçalho, e um programa gerado a partir da estratégia. O Lean recebe as entradas abaixo. Nenhum arquivo contém a versão escolhida pelo Python, os valores dos sinais, as datas de rebalanceamento ou os alvos esperados.

| Arquivo | Campos | Convenção |
|---|---|---|
| `days.csv` | ordinal, AAAAMM | Uma linha por sessão em ordem crescente. O dia 1 é 01/01/0001. |
| `bars.csv` | índice, código, fechamento, volume financeiro, numerador e denominador do split | Índice iniciado em zero. Preço e volume em centavos. Ausência de barra significa ausência de cotação. |
| `filings.csv` | código, período, disponibilidade, hash da fonte, numerador e denominador do lucro, numerador e denominador do ROE | Todas as versões normalizadas. Período em ordinal e disponibilidade em microssegundos desde 01/01/0001 no relógio local UTC−03. Cada métrica usa uma fração exata ou `x,1` se ausente. |

O relógio Lean fixa o corte inclusivo em 20h00 locais. Um lançamento um microssegundo depois só pode entrar em um pregão posterior. A primeira sessão de cada semana é derivada de blocos de sete dias a partir da segunda-feira de ordinal 1. A primeira sessão mensal usa a mudança de AAAAMM. Mesmo uma sessão sem preços pode contar no calendário e nas defasagens.

O comparador rejeita a primeira divergência, na seguinte ordem.

1. `clock_checks` conta os instantes conferidos, um para cada sessão.
2. `version_checks` conta os pares de código e sessão, incluindo ausências. `version_matches` conta os pares que tinham divulgação disponível. `filings_count` é o número de registros de origem. A saída transmite o estado inicial de cada código e todas as mudanças de versão, com período, instante, hash da fonte e métricas. A comparação de mudanças preserva a sequência completa.
3. `quote_checks` conta filtros e pontuações por símbolo com cotação nas decisões. `reading_checks` conta as leituras exatas de cada sinal distinto, inclusive para papéis filtrados. A conferência inclui valores ausentes. Para defasagens, o verificador também confere a origem e a sessão registradas pelo motor.
4. `rebalance_count` conta as decisões. Cada uma exige a mesma data, a mesma ordem de códigos e os mesmos pesos em pontos-base. `nonempty` conta as decisões com pelo menos um alvo.

### Da ordem ao saldo

[settlement.py](../quantb3/settlement.py) reconstrói a sequência de ordens a partir das quantidades planejadas no fechamento anterior. O Lean recalcula as quantidades planejadas a partir dos saldos e pesos por código. Para a execução recebe parâmetros da estratégia, entradas de caixa por eventos, lado, quantidade planejada, abertura, razão do split e indicador de deslistagem. Recalcula quantidade pedida e executada, preço, tarifa, situação e caixa. A comparação abrange as ordens enviadas e os saldos diários. Pendências sem próxima abertura são contadas separadamente em `pending_python`.

### Fronteira da verificação

- O calendário fornecido, a normalização da B3 e da CVM, o cruzamento de códigos, os horários informados e o universo histórico são premissas. Uma data de disponibilidade incorreta ainda pode introduzir viés.
- O Lean confere a quantidade do plano por ativo com cotação. A apuração dos direitos a eventos, os créditos, as posições, a marcação da carteira e os símbolos bloqueados ainda dependem do motor Python. Consulte a revisão contábil do QuantB3 original para as verificações complementares.
- O estado `matched` cobre apenas a execução observada. Provas do modelo e testes de concordância têm escopos distintos. Nenhum dos dois demonstra rentabilidade, ausência de sobreajuste ou correção da ideia original em português.
- O replay carrega o histórico e a resposta em memória. O custo cresce com o número de símbolos e sessões, o tamanho das janelas e a quantidade de revisões contábeis. Use recortes representativos para desenvolvimento. Cada chamada de processo externo tem limite de 180 segundos.

## Como estender

Para um operador novo, documente a unidade, a janela e a política de valores ausentes. Atualize `Signal`, `evalSignal`, a prova por indução, o compilador, o interpretador e o emissor. Cubra o primeiro dia válido, uma sessão sem cotação e uma divergência intencional. A suíte `test_formal_v2.py` do QuantB3 original mostra exemplos de mutações que preservam a carteira final e mesmo assim são rejeitadas.
