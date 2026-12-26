# Radar e comparação de ativos · 0.6.1

Na 0.6.0, a consulta local exigia escolher um código antes de visualizar seu histórico. A frase “Compare PETR4 e VALE3” não identificava uma consulta pública. O novo radar permite localizar os códigos cobertos pelo histórico, conferir a liquidez e escolher dois para análise.

## Contrato quantitativo

- O radar considera apenas códigos com alguma cotação no período até o corte definido no [guia de mercado](MERCADO.md). A falta de uma sessão impede classificar o papel como coberto. Cada sessão precisa alcançar o piso de volume financeiro. Se uma já fica abaixo dele, há uma quebra comprovada. Cotações ausentes não são preenchidas.
- Dois ativos distintos são comparados sobre as mesmas datas e a mesma origem. Uma falta, datas divergentes ou janela solicitada maior que a disponível bloqueiam a comparação. Datas omitidas simultaneamente por ambas as fontes só podem ser detectadas com calendário independente.
- O primeiro fechamento vale 100 para os dois gráficos. O retorno simples de cada passo é o fechamento dividido pelo anterior menos um. A volatilidade é o desvio padrão amostral desses retornos por intervalo observado. A covariância usa o mesmo denominador, número de retornos menos um. A correlação de Pearson fica indisponível com menos de três retornos ou variância nula.
- A queda máxima é a variação mais negativa entre um pico acumulado e um fechamento posterior. As datas do pico e do fundo acompanham o número. A diferença em pontos percentuais usa a variação acumulada do segundo papel menos a do primeiro.
- O cálculo é descritivo, sem anualização, execução de ordens ou estimativa de retorno total. Só os arquivos locais autorizados podem alimentar a preparação de uma hipótese. A análise não modifica o motor nem os leitores que dão identidade às bases anteriores.

## Usar a comparação

- **Na conversa**, escreva *Compare PETR4 e VALE3*, *Qual a correlação entre ITUB4 e PETR4?* ou *Covariância de VALE3 com MGLU3*. Abra uma conversa nova. Uma revisão de plano ou de estudo tem outro contexto.
- **Em Mercado brasileiro → Consulta pública**, escolha PETR4, VALE3, ITUB4 ou MGLU3 e selecione o segundo papel em **Comparar com**. A comparação solicita três meses de fechamentos diários à brapi. As séries do Banco Central têm unidades e frequências próprias e ficam na consulta individual.
- **Em Mercado brasileiro → Radar local**, informe o corte, a janela e o piso em reais por sessão. Clique em **Aplicar período e piso**. O radar usa os [arquivos de mercado autorizados](MERCADO.md#histórico-local) no seu computador, sem rede. Ele não identifica papéis que faltam totalmente nos arquivos de preço.
- **Na tabela**, procure parte do código ou do nome do emissor cadastrado. Use os filtros para ver sessões faltantes, códigos que cumprem o piso ou violações. A coluna de volume mostra o mínimo entre as observações disponíveis. Sem a última cotação, o fechamento fica em branco. Sem cobertura completa, o radar omite a variação e impede selecionar o ativo para o par. Clique no código para conferir sua ficha.
- **Para comparar pelo radar**, marque dois papéis. A seleção permanece visível ao trocar o filtro. Clique em **Comparar**. Com o ponteiro ou as teclas Home, End e setas, percorra as duas curvas na mesma data. A linha contínua representa o primeiro ativo e a tracejada o segundo. **Voltar ao radar** preserva a sua pesquisa.
- **Para testar uma ideia**, escolha **Preparar hipótese com o par**. Essa opção existe só para arquivos locais. A conversa recebe os códigos e o período. A alteração da regra e a confirmação da simulação continuam separadas. O piso do radar serve à triagem e não passa a integrar a regra. Uma seleção feita com os dados do fim da janela pode introduzir viés de seleção ao simular o próprio período.

No modo Azure, a prévia do Luna precede a autorização pública. A ferramenta recebe um par fixado a partir do texto. A prévia pública mostra as duas consultas e vale uma vez. O provedor recebe o código e os parâmetros de cada consulta. Uma falha em uma das fontes bloqueia a comparação. As séries não voltam ao modelo. Em português local, a consulta direta dispensa a etapa Azure.

## Como ler o resultado

Um índice que sai de 100 para 105 corresponde a uma alta de preço de 5%. A variação exibida cobre o período inteiro. A correlação e a covariância medem os retornos de cada intervalo entre fechamentos consecutivos. Uma correlação próxima de zero indica pouca associação linear nessa amostra. Ela pode mudar quando a janela muda. Não se deve inferir relação causal ou independência a partir dela.

Os retornos usados na covariância estão em fração. A tela arredonda a apresentação. **Baixar CSV** salva datas ISO, fechamentos em reais, séries com início em 100 e retornos em fração, com separador ponto e vírgula e vírgula decimal. A primeira linha de observações não contém retornos. A seção **Origem e conferência** identifica as fontes, as datas de consulta pública ou o corte local e os hashes.

Os preços brutos locais podem refletir desdobramentos, dividendos ou mudanças de código. Os fechamentos públicos usam o campo `close` informado pela fonte, sem reconstruir ajustes ou calendários. Uma janela curta pode produzir correlações instáveis. A comparação não estima o efeito de impostos, proventos ou custos de negociação.

## Uso pelo SDK

```python
from quantirect import Mercado, comparar_ativos, radar

mercado = Mercado("PASTA")
painel = radar(mercado, ate="2024-05-31", janela=21, minimo_cent=500_000_000)
print([r["codigo"] for r in painel["linhas"] if r["cumpre"] is True])

par = comparar_ativos(mercado, ["PETR4", "VALE3"], ate="2024-05-31", janela=21)
print(par["correlacao"], par["covariancia"], par["diferenca_pp"])
```

Os códigos do exemplo dependem dos arquivos fornecidos. Use `janela=0` para consultar todos os pregões disponíveis até o corte.

## Validação

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean 4.19.0 · [Referência anterior](INTEGRACOES.md#validação).

- No arquivo local de maio de 2024, a conferência das 7.083 cotações encontrou 395 códigos com pelo menos uma barra, 293 com os 21 pregões completos e 133 com volume de pelo menos R$ 5 milhões em cada um dos 21 pregões. Esses números descrevem o arquivo fornecido. Eles não comprovam a composição histórica de um índice.
- Uma conferência independente a partir das barras verificou a cobertura, a variação, o último preço e o piso por código. Também verificou base 100 e quedas máximas para PETR4 × VALE3, ITUB4 × ABEV3 e WEGE3 × BBAS3 em janelas de 5 e 21 pregões. Volatilidade, correlação e covariância coincidiram com os cálculos da biblioteca padrão de estatística do Python.
- A consulta direta e a pergunta **Qual a correlação entre PETR4 e VALE3?** pelo Luna retornaram 60 datas comuns e 59 intervalos de 28/09/2026 a 23/12/2026 durante o teste. A sequência com o Luna usou uma chamada ao Azure, 639 tokens informados e duas consultas autorizadas à brapi. Não houve plano nem execução. O resultado de uma nova consulta pode mudar.
- O teste do radar passou em larguras de 1.366, 390 e 320 pixels. Conferiu teclado, CSV, separação das autorizações, filtros, seleção de pares, consulta da ficha e preparação de hipótese em modo local. Os nove roteiros anteriores e o cliente MCP com Lean também passaram.
- O recorte de mercado da 0.5.0 coincidiu em reprodução estrita, com o mesmo ID e recibos idênticos. Os 17 estudos da 0.6.0 produziram ZIPs idênticos e relatórios coincidentes, exceto pelo tempo de execução. A identidade do motor e as duas projeções AsOf foram preservadas.
- A árvore e a instalação isolada passaram nos mesmos 244 testes. A roda `quantirect-0.6.1-py3-none-any.whl` tem SHA-256 `321577a301f2e54d895997f19b33e9c58151a0d6da51b0c1c54ee4beb2764c9a`.

Para testar as funcionalidades novas sem pagar por inferência, execute os comandos abaixo a partir da pasta extraída. O segundo utiliza Playwright com Chromium e respostas simuladas para as fontes externas.

```sh
python -B -m unittest discover -s tests -p test_radar.py -v
python -B -m ferramentas.testar_radar_web
```

O roteiro completo inclui os [testes da integração](INTEGRACOES.md#repetir-localmente) e os [testes de mercado e instalação](MERCADO.md#repetir-a-validação-sem-chamadas-pagas). Os registros e os originais ficam fora da distribuição.
