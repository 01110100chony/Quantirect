# Mercado brasileiro · 0.5.0

## Contrato e linha de base

Na 0.4.0a9, o painel restringia a consulta da B3 a quatro ações e 21 pregões. O leitor local reconheceu 7.083 barras de 395 códigos no mesmo arquivo de maio. O teste do mercado usa essa fotografia sem modificar o piloto nem dar aos demais papéis a homologação dos quatro.

- O instante de consulta é o fim do dia escolhido às 20h em UTC−03. Barras só entram até essa data. Formulários cadastrais (FCA) e documentos periódicos e eventuais (IPE) com data de entrega sem hora entram no dia seguinte, à meia-noite. É uma convenção conservadora. A recepção pelo investidor não está comprovada.
- Um cadastro liga código CVM e CNPJ ao documento e às vigências declaradas. Uma nova versão sem detalhe utilizável deixa a situação em aberto. A última barra, sozinha, nunca comprova saída nem determina um valor de liquidação.
- A janela contém N sessões até o corte. Uma falta torna a cobertura incompleta. Para R$ 5 milhões, a comparação inclusiva é com 500.000.000 centavos em cada sessão. Uma média alta não compensa um dia abaixo do mínimo. O diagnóstico descritivo não escolhe os ativos da carteira.
- Uma revisão de evento entra apenas no seu instante de conhecimento. O livro recebe só eventos já conhecidos antes da data de efeito. Correções posteriores que afetariam a carteira bloqueiam a simulação do recorte. O direito a um dividendo surge na data ex, permanece após a venda e entra em caixa na data de pagamento. Um desdobramento exato altera a quantidade. Uma saída exige um valor de liquidação explícito. Avisos da CVM, isoladamente, não geram lançamentos.
- O usuário escolhe o recorte, revisa a regra e confirma o plano. As fontes e a política de leitura são vinculadas por conteúdo. A alteração de um arquivo invalida a revisão. O resultado usa o mesmo motor, o mesmo livro e a mesma referência equiponderada da versão anterior. A classe é local, sem aceite histórico.
- O exemplo com Ibovespa, cinco ações, piso por sessão e teto de 25% fica indisponível. A série de referência, sozinha, não prova a composição histórica nem a cobertura de fundamentos e proventos. O painel não presume licença ou rentabilidade total.

## Consulta pública

Abra **Mercado brasileiro** no menu lateral. Em **Consulta pública**, selecione o ativo ou indicador. Revise o destino e clique em **Consultar**. O ponteiro, as setas, Home e End permitem percorrer os pontos. A data ao lado do valor identifica a observação selecionada. Em **Origem e horário da consulta**, confira o endereço, a hora de extração e o SHA-256 dos bytes recebidos.

| Peça em uma nova conversa | Séries disponíveis | Janela solicitada e unidade |
|---|---|---|
| Mostre o gráfico de PETR4 | PETR4, VALE3, ITUB4 e MGLU3, via [brapi](https://brapi.dev/faq/api-e-gratis-mesmo) | Três meses de fechamentos diários em reais |
| Gráfico da Selic | Meta Selic, [SGS 432](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom) do Banco Central | Dois anos, % ao ano |
| Série do CDI | CDI, SGS 12 | Dois anos, % ao dia |
| Dados do IPCA | IPCA, SGS 433 | Dois anos, % no mês de referência |
| Gráfico do dólar | Dólar de venda, SGS 1 | Dois anos, reais por dólar |

A partir da 0.6.1, o [radar e o gráfico comparativo](RADAR.md) também aceitam pares de ações. Para um indicador, use um código de cada vez. A cobertura depende do provedor. O último ponto pode estar defasado. A data de referência do indicador pode preceder sua publicação. As séries podem ser revisadas e não são uma fotografia do que se sabia no passado.

A consulta direta funciona sem chave do Azure. Na conversa com Luna, a primeira prévia autoriza o envio do pedido ao Azure. A ferramenta `get_public_series` só pode pedir a série ou o par identificado no texto. A segunda prévia autoriza uma requisição HTTPS por código do servidor local à fonte indicada. A fonte recebe o código e os parâmetros da série. A aplicação desenha os pontos diretamente, sem enviar seus valores de volta ao modelo. Não há chamada de ajuste do gráfico pela IA. O gráfico público não altera bases, planos ou resultados.

## Histórico local

Execute na pasta do projeto ou no ambiente com o SDK instalado. Use uma pasta separada para os arquivos que está autorizado a utilizar.

```sh
python -m quantirect painel --mercado "PASTA"
```

A variável `QUANTIRECT_MERCADO` também configura essa pasta. É possível acrescentar `--piloto "OUTRA_PASTA"` para abrir o [piloto B3/CVM](DADOS.md#piloto-b3cvm) no mesmo painel. Ele mantém seu próprio recorte.

1. Em **Mercado brasileiro → Histórico local**, escolha um código, o último dia de consulta e a janela. **Todos** considera o calendário disponível até o corte. Clique em **Consultar histórico**.
2. Confira os fechamentos brutos, a cobertura e o volume por sessão. Uma lacuna permanece visível. A variação de preço pode incluir o efeito mecânico de um desdobramento. O cadastro e os avisos abaixo do gráfico ajudam a conferir o emissor.
3. Em **Universo da carteira**, informe de 1 a 32 códigos distintos separados por vírgulas. Se o arquivo tiver os dados do exemplo, use `ABEV3, PETR4, VALE3, WEGE3`. Selecione **Preparar hipótese**. O painel cria uma conversa local e preenche um texto editável quando há mais de quatro sessões.
4. Edite e envie a regra, confira o plano e confirme a simulação. Um recorte manual pode incluir viés de sobrevivência. A escolha dos códigos e a inspeção do piso de volume ficam a cargo de quem formula o estudo. Para regras com lucro ou ROE, forneça fundamentos com datas de disponibilidade.
5. Preserve uma cópia dos originais. Para reproduzir um ZIP de estudo em outro diário, use o mesmo SDK, os mesmos arquivos e, para a conferência estrita, o Lean configurado.

```sh
python -m quantirect --pasta "OUTRO_DIARIO" reproduzir "estudo.zip" --mercado "PASTA" --lean --estrito
```

### Arquivos aceitos

| Arquivo | Conteúdo |
|---|---|
| `COTAHIST_A…ZIP`, `COTAHIST_M…ZIP` ou `COTAHIST_D…ZIP` | Um ou mais arquivos autorizados de [cotações históricas da B3](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/historico/mercado-a-vista/cotacoes-historicas/), sem duplicar observações. |
| `precos.csv` | Alternativa aos ZIPs. Cabeçalho `date,symbol,open,close,volume_brl`. Preços brutos e volume financeiro em reais. Use datas ISO, vírgula para separar colunas e ponto decimal. |
| `calendario.csv` | Opcional, coluna `date`. Sem ele, o calendário observado pode ocultar uma sessão ausente de todos os papéis. |
| `fca_cia_aberta_AAAA.zip` e `ipe_cia_aberta_AAAA.zip` | Opcionais. Use os arquivos anuais do [cadastro FCA](https://dados.cvm.gov.br/dataset/cia_aberta-doc-fca) e das [divulgações IPE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe) da CVM. O vínculo de ações ON e PN depende do FCA. Um aviso do emissor não comprova direito para uma classe. |
| `fundamentos.csv` | Opcional. Cabeçalho `available_at,period,symbol,profit_brl,roe,source`. Indique quando cada versão ficou disponível, com hora e fuso. |
| `eventos.json` | Opcional. Lista de eventos e versões. Exemplo fictício abaixo. |
| `referencia.csv` e `licenca.json` | Opcionais, sempre em conjunto. A referência é restrita à consulta descritiva. |

```json
[
  {"id":"D1","codigo":"TEST3","data":"2024-05-10","tipo":"DIVIDENDO","versao":1,
   "conhecido_em":"2024-05-03T17:30:00-03:00","valor":"0.12","pagamento":"2024-05-20"},
  {"id":"D1","codigo":"TEST3","data":"2024-05-10","tipo":"DIVIDENDO","versao":2,
   "conhecido_em":"2024-05-07T18:00:00-03:00","valor":"0.15","pagamento":"2024-05-20"}
]
```

O campo `data` marca a data de efeito. Para `DIVIDENDO` e `JCP`, use a data ex, o valor por ação a creditar e a data de pagamento. Informe o JCP líquido aplicável. O leitor não calcula tributos. Em `DESDOBRAMENTO` e `GRUPAMENTO`, forneça `num` e `den` inteiros, com a razão entre a quantidade nova e a antiga. Use `SAIDA` com `valor` por ação ou `TROCA` com `destino` e inclua ambos os códigos no recorte. Para cancelar, use uma versão posterior com `tipo` igual a `CANCELADO` e somente os campos comuns. Preserve o identificador e o código. A data de conhecimento precisa crescer com a versão.

A referência tem cabeçalho `data,nivel,conhecido_em,versao`. Em `licenca.json`, preencha as chaves de texto `nome`, `provedor`, `autorizacao`, `sha256` do CSV e `uso` igual a `consulta_local`. Use uma identificação da autorização sem credenciais. O programa confere a correspondência entre arquivo e declaração. A verificação dos direitos de uso e da cobertura cabe ao responsável pela base. O painel só calcula a variação da referência com a janela completa.

### SDK

```python
from quantirect import Mercado

mercado = Mercado("PASTA")
consulta = mercado.consultar("PETR4", ate="2024-05-31", janela=21)
print(consulta["barras"], consulta["liquidez"], consulta["cadastro"]["estado"])
base = mercado.base(["ABEV3", "PETR4", "VALE3", "WEGE3"], ate="2024-05-31", janela=21)
```

Passe `base=base` a `Auditor.preparar` e `Auditor.executar`. O valor de `minimo_cent` em `consultar` é expresso em centavos. Se mudar os originais, reabra o painel e revise o recorte.

## Validação

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean 4.19.0 · [Comparação com a A9](VALIDACAO_A9.md).

- No arquivo COTAHIST de maio de 2024, o leitor encontrou 7.083 barras de 395 códigos. O conjunto com os FCA de 2023 a 2025 e o IPE de 2024 continha 3.841 documentos cadastrais e 5.437 divulgações das categorias lidas. Em 31 de maio, a lista combinada tinha 525 opções, incluindo códigos sem preço no período. PETR4 tinha 21 barras, 33 divulgações e detalhe ausente no último cadastro disponível. CSAB3 aparecia com negociação encerrada e sem cotação. A consulta local funcionou sem conexão externa.
- O recorte com ABEV3, PETR4, VALE3 e WEGE3 usou os preços brutos de maio, sem arquivo de eventos. A regra escolheu duas ações pela menor volatilidade de três pregões, com rebalanceamento diário, teto de 45% e saldo em caixa. A reprodução em outro diário retornou `COINCIDE`, escopo `ESTRITO`, verificação integral, mesmo identificador e recibos idênticos. Lean, garantias e referência passaram. O estudo continuou classificado como `LOCAL_DESCONHECIDO`.
- A janela de 252 sessões, as mudanças de código, o desdobramento, a saída com liquidação, os dividendos, as revisões e a referência com autorização declarada foram exercitados com dados de teste. A validação não comprova cobertura econômica de um ano de ações reais.
- A consulta às oito séries públicas retornou 60 observações para cada ação, 731 de Meta Selic, 500 de CDI, 24 de IPCA e 501 de dólar. Em uma verificação separada com o SDK instalado, o pedido **Mostre o gráfico de PETR4** acionou `get_public_series` no GPT-6 Luna. Houve uma chamada ao Azure, 619 tokens informados e uma consulta direta autorizada à brapi. O recibo correspondeu ao conteúdo do gráfico. As quantidades podem mudar conforme a data e o provedor.
- Os oito roteiros de navegador passaram. O novo roteiro verificou o gráfico e o teclado, o cancelamento, as autorizações separadas, a seleção da base e a confirmação local nas larguras de 1.366, 390 e 320 pixels.
- Os 17 casos quantitativos com Lean passaram. Os 17 ZIPs de estudo e as projeções AsOf de ITR e LTN foram idênticos aos da A9. Os relatórios coincidiram excluindo o tempo de execução. A identidade do motor permaneceu igual. O verificador recusou cinco importações incompletas.

- A suíte passou com 228 testes distintos na árvore e os mesmos 228 na roda instalada em ambiente isolado. Após o reinício, a execução da árvore preservou 58 resultados e concluiu os 170 restantes. A suíte instalada rodou de uma vez. A instalação limpa também concluiu seis reproduções estritas em processos separados, incluindo as quatro variações de teto.
- A roda `quantirect-0.5.0-py3-none-any.whl` tem SHA-256 `178dcd173695c77c64b192a11b73475cd5fe6305a98fde5936813c29a0b6135d`. O componente de cálculo `crivoq` conserva sua identificação histórica `0.4.0a2`. O SDK e o painel estão na versão 0.5.0.

### Repetir a validação sem chamadas pagas

Defina `CRIVO_TESTAR_LEAN=1` e `CRIVO_PILOTO` com a pasta dos originais autorizados. Deixe Lean e Lake no PATH. Use Python 3.12 com Playwright e Chromium para os roteiros web. Para os verificadores, use o ambiente onde instalou a roda. Veja também o [roteiro de instalação isolada](VALIDACAO_CONVERSA.md#repetir-sem-chamadas-pagas).

```sh
python -B -m unittest discover -s tests -v
python -B -m ferramentas.testar_mercado_web
python -B -m ferramentas.testar_piloto_web
python -B -m ferramentas.testar_a9_web
python -B -m ferramentas.testar_pesquisa_web
python -B -m ferramentas.testar_painel
python -B -m ferramentas.testar_demo
python -B -m ferramentas.testar_sessoes
python -B -m ferramentas.testar_inteligencia_web
python -B ferramentas/testar_instalacao.py --lean --tetos --suite --piloto "PASTA_PILOTO"
python -B -X utf8 ferramentas/validar_casos.py "PASTA_RESULTADOS" --lean --piloto "PASTA_PILOTO"
python -IB ferramentas/verificar_entrega.py
python -IB ferramentas/validar_asof.py "PASTA_ASOF"
```

O teste de mercado no navegador usa séries simuladas. Para validar a consulta real, revise e autorize o destino pelo painel. Os originais de mercado, os diários, as credenciais e os registros locais de validação ficam fora da distribuição.
