# Conferência de uma sessão de compras

O SDK 0.4.0a2 confronta uma sessão da DSL de ações com o [modelo de execução por evento](CICLO_ORDENS.md). A análise é opcional, feita depois da simulação. O motor diário continua tomando suas decisões com as mesmas regras. A conferência não grava no diário, não altera o dossiê e não concede aceite.

Abra [Sessoes.html](../evidencias/Sessoes.html) localmente para consultar os onze resultados do ensaio. O painel mostra as sessões cobertas e as que ficaram fora do modelo. As medições de tempo descrevem a campanha original da alfa.

## Comece pelo exemplo

Na raiz do produto, use o Python de um ambiente com a roda desta versão instalada. A data é a da **execução**. A decisão vem da sessão anterior do calendário do estudo.

```sh
python -IB exemplos/sessao.py exemplos/dossies/dois35.zip 2024-03-04 --lean --saida sessao.json
python -IB exemplos/sessao.py exemplos/dossies/itr.zip 2025-08-05 --lean
python -IB exemplos/sessao.py exemplos/dossies/momentum.zip 2024-02-02 --lean
python -IB exemplos/sessao.py exemplos/dossies/piloto.zip 2024-05-08 --lean --piloto PASTA
```

A terceira chamada sai com código 2 porque o custo de SIMC3 ultrapassou a reserva por papel. A última exige os [três originais autorizados](DADOS.md). A saída JSON precisa ser nova. Contém o relatório e os tempos separados. Armazene localmente quando houver dados de pesquisa.

```python
import crivoq as c

e = c.reabrir("exemplos/dossies/dois35.zip")
r = c.conferir_sessao(e, "2024-03-04", lean=True)
assert r["estado"] == "COINCIDE" and r["formal"]["estado"] == "PASSOU"
for v in r["vinculos"]:
    print(v["instrumento"], v["tentativa_id"], v["negocio_id"])
print(r["ciclo"]["prefixos"][-1]["nav_cent"])
```

O exemplo dois35 tem uma compra de 1.700 ações de SIMB3. O último fechamento conhecido era de R$ 20,08. Com deslizamento de 5 pontos-base, o preço previsto era R$ 20,09. A abertura de R$ 20,03 levou a uma execução simulada a R$ 20,04. Depois dos R$ 6,81 de tarifa, restaram R$ 65.925,19 em caixa. A marca final de R$ 20,26 produziu patrimônio de R$ 100.367,19.

## Como interpretar o resultado

| Estado | Alcance | Saída do exemplo |
|---|---|---:|
| COINCIDE | A reexecução e as verificações do ciclo coincidiram. Com Lean solicitado, exige também PASSOU no parecer formal. | 0 |
| FORA_DO_MODELO | O caso requer uma regra fora do recorte. O campo motivo identifica a condição. Nenhum parecer positivo é emitido. | 2 |
| NAO_EXECUTADO | Lean solicitado e indisponível ou incompatível. A comparação Python pode ter coincidido. | 1 |
| FALHOU | O compilador recusou uma instância solicitada. A causa está em formal.detalhe. | 1 |

Sem `lean=True`, o campo `formal.estado` fica em `NAO_EXECUTADO`. O campo `comparacao` descreve apenas o confronto Python quando realizado. Dossiê corrompido, plano incompatível, ausência dos insumos corretos ou divergência entre os registros e a reexecução geram erro. As comparações de registros usam a ordem física e identificam camada, data e campo divergente. Os tempos não entram no ID do relatório.

## Limites do contrato

1. A API confere a versão, o dossiê, os dados e o plano. Reexecuta a DSL na base vinculada e compara as sete camadas, inclusive IDs de registro e vínculos. O estudo precisa pertencer à mesma versão do motor. A janela de conferência é uma sessão, embora a reexecução para validar a origem percorra o estudo completo.
2. Admite caixa sem posições ou direitos anteriores, até oito compras integrais, uma por instrumento, sem ajustes de papel ou eventos na sessão. Uma tentativa pendente do encerramento não é uma execução. O teto diário é por instrumento. Cada papel ocupa seu próprio grupo no ciclo. Para uma reserva com vários papéis do mesmo emissor, use diretamente o módulo de ciclo com cadastro explícito.
3. No corte anterior, o preço previsto inclui o deslizamento arredondado. O orçamento resulta do patrimônio vezes o peso em pontos-base, arredondado para baixo. A quantidade precisa ser múltipla do lote e caber com a tarifa. O lote adicional deve exceder o orçamento. A conferência usa a versão 1 do preço derivado da barra disponível. Não se atribuem revisões de mercado inexistentes nem se certifica a hora de publicação de uma barra.
4. A abertura é usada somente para confrontar a execução. Os negócios aparecem na ordem da memória, seguidos pelas marcas finais na mesma ordem de instrumentos. Os horários sintéticos de 10h e 20h UTC−03 apenas ordenam as fases. A marca provisória do ciclo é o preço previsto. Durante a transição, os patrimônios intermediários são do modelo de auditoria. O motor diário publica o caixa após cada negócio e o patrimônio de fechamento.
5. Se o custo de uma compra superar a reserva individual, a conferência para no primeiro excesso. A rotina diária pode usar o caixa comum. Em Momentum, SIMC3 custou R$ 105,02 a mais que a verba congelada. O código `VERBA_INDIVIDUAL` não invalida o estudo diário. Aumentar retroativamente a reserva violaria o corte. Pode também ocorrer `REDUCAO_NA_RESERVA` se os limites simultâneos do ciclo reduzirem um pedido.
6. Os cálculos inteiros de preço e de custo usam pontos-base e centavos com meio centavo arredondado para cima. Em Lean, `custo_monotono` e `lote_diario_maximo` justificam o teste do lote seguinte. As instâncias `plano_diario_i` conferem preço previsto, lote máximo, preço de execução, quantidade, marca, caixa e tarifa. A prova de conservação do ciclo vale para todos os prefixos aceitos. A seleção de dados, os identificadores, o vínculo de símbolos e a reexecução da estratégia permanecem no adaptador Python.

## Lotes experimentais

```python
import crivoq as c

with c.reutilizar_modelos():
    for nome, dia in [("dois35", "2024-03-04"), ("itr", "2025-08-05")]:
        e = c.reabrir("exemplos/dossies/" + nome + ".zip")
        r = c.conferir_sessao(e, dia, lean=True)
        assert r["formal"]["estado"] == "PASSOU", r
```

O bloco é opcional, síncrono e local ao contexto. A primeira chamada separa os módulos estáticos Mandato e Execucao e compila cada um. As seguintes podem importar o módulo correspondente em um novo diretório temporário. A chave inclui nome, conteúdo-fonte, caminho resolvido e hash do executável, versão completa e opções. Pressupõe uma instalação fixa do Lean 4.19.0 e de sua biblioteca padrão durante o bloco. Não compartilhe o contexto entre tarefas nem troque a instalação durante uma medição.

Os bytes dos módulos e as respectivas listagens de dependências ficam na memória do processo até a saída do bloco. A execução consulta a versão, reconstitui as entradas e submete as instâncias ao Lean a cada chamada. Não reutiliza um parecer, uma transição, um resultado financeiro ou um atestado. O identificador da fonte se refere ao texto lógico completo nos dois modos. Uma chamada isolada pode ser mais lenta com esse recurso. Consulte [instrumentação](INSTRUMENTACAO.md) para medir o lote.
