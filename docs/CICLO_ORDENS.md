# Compras por evento na alfa 0.4.0a2

O módulo `crivoq.ciclo_ordens` estuda compras hipotéticas de ações em unidades inteiras. Começa com caixa em centavos e nenhuma posição. O exemplo exercita dois emissores, execução parcial a preço diferente da marca, cancelamento, reenvio e novas marcas. A [conferência diária](SESSAO_DIARIA.md) usa esse modelo após a simulação, sem modificar os recibos originais. Nenhuma ordem sai do computador.

Com a roda instalada, execute a partir da raiz do produto.

```sh
python -IB exemplos/ciclo_ordens.py --lean --saida auditoria-local.json
python -IB exemplos/ciclo_ordens.py --lean --piloto PASTA
```

O primeiro comando cria um arquivo novo com plano, eventos, estados e parecer. O segundo usa os [três arquivos autorizados](DADOS.md). Toma os fechamentos de ABEV3 e PETR4 na primeira e na última sessão comum de maio de 2024. O mapa de emissores segue o recorte do piloto. Horários de disponibilidade, revisões, negócios e preços de execução são hipóteses sintéticas. Nem a existência de negócios nem os instantes de publicação são inferidos das barras. Sem `--lean`, o exemplo apenas simula. Com a opção, a ausência do Lean ou uma divergência termina com erro.

Para conferir o arquivo salvo com o SDK instalado, execute em Python.

```python
import json
from pathlib import Path
from crivoq import ciclo_ordens as co

x = json.loads(Path("auditoria-local.json").read_bytes())
r = co.simular(x["plano"], x["eventos"])
assert r == x["resultado"]
parecer = co.verificar(x["plano"], x["eventos"], r)
assert parecer["estado"] == "PASSOU", parecer
```

## Contrato de entrada

O plano informa `corte_em`, `caixa_cent`, `teto_pb`, `tarifa_pb` e `pedidos`. A lista ordenada de 1 a 8 pedidos define prioridade. Cada pedido traz `instrumento` único, `emissor`, `lote`, quantidade desejada `q` e uma lista de 1 a 32 versões de uma mesma observação de preço unitário (PU). Valores monetários são inteiros. Dez mil pontos-base equivalem a 100%.

Cada versão identifica o instrumento, `metrica="PU"`, `observado_em`, `conhecido_em`, `versao` positiva e `pu_cent`. Pode ter `id` de conteúdo e `retifica`. Os instantes têm fuso explícito e até seis casas de segundo. Vale a última revisão publicada até o corte, inclusive. A seleção aplica as regras de `mandato.versao_no_corte`. Alterar um preço futuro válido não muda a decisão congelada. A fonte de conferência pode mudar porque o Lean recebe as séries completas. Um ID de conteúdo não autentica a origem.

A reserva inicial usa `dimensionar_compras`. Cada pedido recebe lotes inteiros que cabem no caixa e no teto agregado por emissor após as tarifas projetadas. Reservar bloqueia recursos. O caixa só diminui em negócios. Uma quantidade aceita nula fica inativa. A verba de cada papel começa no valor aceito ao PU congelado, somado à tarifa projetada.

São aceitos de 1 a 32 eventos, com `seq` consecutivo desde 1, `ocorrido_em` não decrescente desde o corte, `instrumento` e `tipo`. O contrato recusa campos extras.

| Tipo | Campos adicionais | Efeito |
|---|---|---|
| NEGOCIO | tentativa, negocio, q, pu_cent | Exige tentativa ativa, identificador numérico positivo único no ciclo, lote, quantidade e verba residuais. Credita posição à marca vigente e debita execução e taxa. |
| CANCELAR | tentativa | Desativa a tentativa e libera o caixa bloqueado. Conserva quantidade, verba residual e posição. |
| REENVIAR | tentativa | Exige a tentativa seguinte, saldo de quantidade e verba, e volta a bloquear somente a verba residual. |
| MARCA | pu_cent | Remarca toda a quantidade já comprada. Um excesso sobre o teto fica visível em `acima_do_teto`. |

Toda compra ou reenvio precisa terminar com exposição enquadrada em todos os emissores. Uma marca ou cancelamento pode revelar ou conservar um excesso. Não há liquidação automática. A conclusão da quantidade libera a sobra de orçamento. A tarifa de cada negócio é `(q * pu_cent * tarifa_pb + 5000) // 10000`. O arredondamento por parcial pode consumir mais que a tarifa projetada para uma compra única. Nesse caso, o negócio que excede a verba é recusado.

## O que foi demonstrado

[Execucao.lean](../crivoq/formal/Execucao.lean) contém seis teoremas do ciclo e dois sobre custo e lote máximo para a conferência diária. A troca de um papel preserva o valor das demais posições. Uma compra aceita respeita a tentativa e consome quantidade e verba. Cancelamento e reenvio mantêm os saldos do papel. O passo aceito e, por indução, todo prefixo de uma sequência aceita a partir de um estado coberto preservam as seguintes relações, aqui especializadas ao início em caixa.

- Caixa bloqueado ≤ caixa total.
- Caixa + gasto acumulado com compras e tarifas = caixa inicial.
- Patrimônio marcado + tarifas + perdas = caixa inicial + ganhos.

Ganhos e perdas acumulam diferenças entre execução e marca e as mudanças de valor das posições. Patrimônio é caixa mais o valor das posições marcadas. Não se subtrai a reserva duas vezes.

O verificador primeiro reproduz os objetos em Python e localiza o primeiro prefixo divergente. Em seguida, [Mandato.lean](../crivoq/formal/Mandato.lean) recalcula a seleção de PU e verifica cada reserva concreta. O segundo arquivo Lean confere a abertura, cada transição e os saldos publicados, incluindo as exposições e avisos de teto. O adaptador fornece o vínculo de nomes a índices, o calendário e a conversão para microssegundos UTC. Os nomes dos papéis não são inseridos no código Lean.

Uma entrada inválida ou um objeto alterado gera `ValueError`. O parecer formal registra `NAO_EXECUTADO` sem Lean 4.19.0, `FALHOU` se o compilador recusar a instância e `PASSOU` após a auditoria das dependências. Estas provas se referem ao modelo e às instâncias verificadas. Não demonstram equivalência geral do Python, autenticidade de dados, prioridade de execução no mercado, vendas, liquidação financeira, custódia ou posição trazida de outra sessão.
