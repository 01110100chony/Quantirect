# AsOf Lab na Quantirect 0.4.0a3

O AsOf Lab inspeciona o que estava disponível em um corte e confronta cenários de calendário com um estudo LTN já confirmado. O painel local oferece **AsOf Lab** ao abrir um estudo. Para ver o ITR ou Prêmio pela interface, selecione o exemplo no catálogo, confirme o plano do estudo e abra o laboratório quando a simulação terminar.

## Auditoria temporal

A data sem hora indica 20h UTC−03. Um instante ISO com fuso pode cair antes do corte ou entre sessões. O relatório distingue o documento elegível naquele instante, a decisão efetivamente registrada no corte e as execuções posteriores vinculadas a ela. A expressão pode ter usado uma leitura de uma sessão defasada. Essa leitura continua visível separadamente.

```sh
python -m quantirect asof inspecionar exemplos/dossies/itr.zip 2025-08-05 TEST3
python -m quantirect asof inspecionar exemplos/dossies/itr.zip 2025-08-06T20:00:00-03:00 TEST3
```

Use `py -3` no Windows se o comando `python` não estiver disponível. Ao consultar diretamente o ZIP, o programa abre o dossiê e confere a base local sem criar um diário. O SDK permite informar `base=` em estudos com insumos próprios. A base precisa corresponder à identidade do estudo. Sem dados congruentes, a resposta é inconclusiva.

O dossiê ITR permanece classificado como **MISTO**. A versão 1 do segundo trimestre está incompleta no recorte. A versão 2 é elegível a partir de 06/08 pela convenção DT_RECEB + 1 dia. A conta 3.11 registra R$ 397.478.000 no trimestre e R$ 868.372.000 no acumulado do ano. Em 05/08, a regra ainda leu R$ 470.895.000 do trimestre anterior. No corte de 06/08, o alvo passou de 5.000 para 0 pb e a quantidade planejada foi −500. O negócio simulado ocorreu em 07/08. Os avisos descrevem o recorte arquivado. O acervo não estabelece quando uma mesa recebeu cada documento.

## Cenários LTN

O domínio contém 28 máscaras em que se omite um prefixo ou sufixo das 14 datas, contando as extremidades uma vez. O bit 0 representa a primeira data em ordem crescente. Cada omissão afeta conjuntamente agenda e sinal. A referência CDI conserva a ordem e o arredondamento de cada crédito diário. O plano mostra custos, janela, fase, política de caixa, liquidação e os hashes do estudo pai e da origem.

```sh
python -m quantirect --pasta revisao-asof asof planejar exemplos/dossies/premio.zip
python -m quantirect --pasta revisao-asof asof executar exemplos/dossies/premio.zip --confirmado ID_DO_PLANO > relatorio.json
```

Copie o ID completo exibido no primeiro comando. O plano fica registrado no diário escolhido, que também conserva o vínculo e a cobertura da execução. Salve o JSON do relatório na sua pasta de pesquisa. Em ambos os comandos, o ZIP também pode ser substituído pelo ID de um estudo já existente nesse diário. Use `--limite N` para uma execução parcial. O SDK aceita uma função de cancelamento, consultada entre cenários. Os acessos à série ficam registrados. Uma reserva sobreposta ainda fechada bloqueia a execução.

O relatório liga cada máscara à primeira entrada omitida, à primeira divergência de decisão, de ordem e de saldo em data comparável. Publica a primeira compra e os hashes da origem e da trilha. A tabela abaixo usa o critério de excesso final sobre o CDI estritamente positivo. O custo é o número de datas omitidas.

| Regra | Inversões no domínio | Menor custo demonstrado |
|---|---:|---:|
| Ciclo | 11 | 9 |
| Prêmio | 1 | 7 |
| Contrária | 0 | — |

Em Prêmio, o excesso base é de +269.802 centavos. A máscara 127 leva a −51.319 centavos e desloca a primeira compra de 04/11/2021 para 16/03/2022. A máscara 255 volta a +223.604 centavos. O mínimo vale para o domínio confirmado e exige que todos os cenários de menor custo tenham sido conferidos. O resultado de uma execução parcial informa quantas máscaras ficaram pendentes. Uma inversão neste critério não altera o parecer do estudo pai.

## SDK e verificação

```python
from quantirect import Auditor, asoflab

app = Auditor("revisao-asof", lean=False)
pai = "exemplos/dossies/premio.zip"
plano = asoflab.planejar(app, pai)
# Revise as hipóteses e a grade antes de confirmar.
relatorio = asoflab.executar(app, pai, plano["id"], confirmado=plano["id"])
```

O relatório usa `crivo.asof/1` e pode ser baixado na interface. A inspeção usa `crivo.asof.inspecao/1`. O ID verifica conteúdo. Para conferir de novo, use `asof conferir ESTUDO RELATORIO --confirmado ID_DO_PLANO` no mesmo diário, ou registre novamente o plano congruente em um diário vazio. A reexecução confere o cálculo e os vínculos. A autoria e a ingestão efetiva de documentos exigem evidência externa.

O motor é o da 0.4.0a2. A distribuição, a CLI e o módulo `quantirect` identificam a candidata 0.4.0a3. `crivoq.__version__` identifica a versão interna que sela planos e estudos. A análise registra sua identidade por conteúdo separadamente. A conferência de cenários usa o motor, a verificação contábil e a recontagem independente em Python. Não há execução de Lean nas variantes nem herança de atestados. Os dossiês publicados na alfa continuam utilizáveis com o fluxo formal existente.

As evidências foram produzidas com `python -m ferramentas.validar_asof DESTINO`. O diretório recebe o diário, que deve permanecer local. Veja [os resultados da validação](ASOF_VALIDACAO.md).
