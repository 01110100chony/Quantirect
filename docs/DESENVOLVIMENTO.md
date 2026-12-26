# Guia do SDK, contratos e linguagens

## Fluxo básico em Python

Instale o wheel conforme o README. Use uma pasta de diário por espaço de pesquisa. Os exemplos supõem que o operador leu a proposta antes de enviar o ID de confirmação. `Auditor` usa Lean por padrão. A CLI exige `--lean` para a conferência. No painel o operador pode alterar a opção antes de confirmar.

```python
import crivoq as c
a = c.Auditor("trabalho", lean=False)
pergunta = a.propor(c.exemplos()[11]["texto"])
assert pergunta["estado"] == "ESCLARECER"
proposta = a.propor("35% e saldo em caixa", pergunta)
plano = a.preparar(proposta, simbolos=("SIMA3", "SIMB3"))
print(plano["id"], plano["politicas"], plano["proposta"]["codigo"])
```

```python
e = a.executar(plano, confirmado=plano["id"])
print(e["conclusao"], e["resumo"], e["sinal"])
print(a.consultar(e["id"], "Por que em 04/03/2024?")["resposta"])
conteudo = a.exportar(e["id"])
assert c.reabrir(conteudo) == e
repeticao = a.reproduzir(conteudo)
assert repeticao["estado"] == "COINCIDE"
print(repeticao["escopo"], repeticao["mesmo_id"], repeticao["recibos_identicos"])
```

A proposta carrega o texto original, revisão anterior, premissas, representação compilada por hash e alterações. `ESCLARECER` pede uma escolha, `RECUSADA` explica o bloqueio e `PRONTA` permite montar o plano. Os modelos tipados são estruturas de dados validadas no compilador. Um dicionário Python arbitrário não se torna uma estratégia executável por possuir as mesmas chaves.

### Comparações que respondem a perguntas diferentes

| Chamada | Cobertura |
|---|---|
| `a.comparar(id_base, id_segundo)` | Memórias completas com explicação de calendário somente para par identificado. Impacto = segundo menos base. |
| `a.comparar(id_base, csv=texto_utf8)` | Apenas as colunas fornecidas. Para comparar uma planilha use vírgulas e centavos inteiros. |
| `c.comparar(x, y)` | Memórias, estudos ou caminhos JSON. `c.migrar` converte o formato anterior e registra lacunas. |
| `c.sinais(e)` | Fita de decisões validada, incluindo os cortes em caixa. |
| `c.comparar_sinais(e, fita)` | Ações com notas exatas dos selecionados, pesos, quantidades e corte. Em juros compara os campos publicados da decisão. |
| `c.comparar_sinais(e, fita, modo="pesos")` | Ações, apenas pesos nas datas correspondentes. |
| `c.tabela(e, "negocios")` | DataFrame pandas da camada escolhida. Também aceita entradas, decisões, tentativas, eventos, saldos ou métricas com os nomes sem acentos. |
| `a.reproduzir(dossie, base=b, lean=True)` | Reexecução da memória e resumo com a base fornecida. Alterar a verificação pode conservar a memória e mudar o ID. |

Uma função comparativa em ações recebe `JanelaAcoes` com o corte, as barras e os documentos até aquele horário e devolve `Selecao(pesos_pb)`. Em juros recebe `Janela` e devolve um booleano. A função roda duas vezes para detectar instabilidade simples. O caso abaixo controla o sinal de limiar de Prêmio.

```python
p = a.preparar(c.exemplos()[1]["texto"])
def premio(janela):
    return janela.taxa_pb >= 1200

e = a.executar(p, confirmado=p["id"], comparar_python=premio)
print(e["comparacao_python"]["estado"], e["comparacao_python"]["escopo"])
```

`comparar_python` conserva a execução da DSL. Em ações ela confere os campos declarados, inclusive notas exatas quando fornecidas. O modo de pesos tem escopo parcial. Consulte [Fita e prefixo](FITA_PREFIXO.md) para informar quantidade assinada, datas em caixa, pesos e corte. Para transformar um callback no próprio sinal de juros use `a.preparar_externo(premio, c.Mandato())`. A preparação registra o acesso, executa o código do analista e congela sinais e parâmetros no plano. Uma fita externa requer 20 sessões anteriores. O callback comparativo aceita um histórico privado mais curto e começa pelo primeiro índice disponível.

A reprodução de um mandato externo usa a fita congelada. Ela não executa novamente o código do pesquisador. O modo estrito revalida os campos gravados na fita. Para auditar o produtor da fita é preciso examinar sua lógica separadamente. O programa não isola funções Python. Elas podem acessar arquivos ou usar dados externos e ficam fora das provas. A API HTTP não aceita callbacks.

### Uso da reserva temporal e da revisão

```python
p = a.preparar(c.exemplos()[4]["texto"])
reserva = a.congelar("Momentum", p, "2024-10-24")
r = a.avaliar(reserva, confirmado=p["id"])
print(r["pares"], r["uso"], r["inedito_comprovado"])
```

A avaliação mantém o estado da carteira no corte. No exemplo são 107 retornos posteriores. Se houve uma execução, reprodução, callback externo ou acesso sobreposto nesse diário, a resposta é retrospectiva. Uma reserva aberta uma vez não pode ser reutilizada. A ausência de acesso observado no diário não atesta sigilo, e uma abertura fracassada também deixa registro. Para medir novidade real, separe a custódia dos dados e registre os critérios antes da liberação.

`a.reproduzir(id_local, lean=True, estrito=True)` com identidade e recibo preservados precede `a.revisar_origem(id_local, nome, motivo)` e `a.aceitar_historico(id_local, outro_nome, motivo)`. Informe pares `(id, nome)` e atribua o aceite a pessoa distinta do autor, do executor e de quem conferiu a origem. Consulte [Revisão](REVISAO.md). Uma origem histórica catalogada é necessária. Regras externas, falhas, falta de cobertura obrigatória e conciliações integrais divergentes impedem o aceite. Estudos de cenário não são emitidos como conciliações da mesma estratégia. Um aceite humano não altera o dossiê exportado e fica apenas no diário. Para conferir a cadeia use `a.diario.verificar(ultimo=elo_conservado)` sobre a fotografia correspondente.

## Linguagem de juros

Escolha o mercado com `LTN:` ou `Tesouro:` antes da DSL no chat. As oito diretivas são obrigatórias. O compilador produz um `Plano` com uma tupla de regras. A projeção em JSON remove a fita, que permanece no mandato.

```text
LTN:
estrategia Ciclo
ativo PREFIXADO_LONGO
quando taxa < media(42) e queda(21) >= 10pb
alocar 60%
limite 70%
a_cada 21
atraso 2
custo 2pb
```

| Diretiva | Domínio |
|---|---|
| `estrategia`, `ativo` | Identificador ASCII de até 40 caracteres começando por letra. O ativo desta edição é `PREFIXADO_LONGO`. |
| `quando` | De uma a quatro condições unidas pelo mesmo operador `e` ou `ou`. Admite `taxa < media(n)`, `taxa > media(n)`, `queda(n) >= kpb`, `alta(n) >= kpb` e limiares inclusivos `taxa >= kpb` ou `taxa <= kpb`. Janela de 1 a 180. |
| `alocar`, `limite` | Percentuais inteiros de 1 a 80. O alvo não pode exceder o limite. |
| `a_cada`, `atraso` | De 1 a 63 sessões entre decisões e de 2 a 20 sessões de defasagem. |
| `custo` | De 0 a 100 pontos-base inteiros. |

No início da sessão, remunere o caixa e a referência com as taxas do intervalo, exceto no primeiro saldo. Use a informação defasada e descubra o vencimento elegível. Liquide a posição anterior antes de trocar de título. Escolha a maior quantidade válida dentro da verba, do caixa e do teto. O último dia liquida os títulos. O PU médio de LTN é uma convenção retrospectiva. Compra e venda no Tesouro Direto têm preços separados.

## Linguagem de ações

```text
strategy IdeiaBR {
  universe B3;
  rebalance monthly;
  where profit > 0;
  rank volatility(20) asc;
  top 3;
  weight equal;
  cap 35%;
  execution next_open;
  fee 2 bps;
  slippage 5 bps;
  lot 100;
  cash 100000;
}
```

As doze cláusulas são obrigatórias e terminam em ponto e vírgula. A configuração suporta `daily`, `weekly` e `monthly`, ordenação `asc` ou `desc`, de 1 a 100 selecionados, pesos iguais limitados por ativo, teto de 0,01% a 100%, lote de 1 ou 100, custos e deslizamento de 0 a 500 pontos-base. O valor monetário na DSL usa reais com ponto decimal e até duas casas. A memória usa centavos.

A árvore de sinais distingue preço (`close`, `sma(n)`), reais (`profit`, `liquidity(n)`) e razão (`roe`, `momentum(n)`, `volatility(n)`). `lag(sinal,n)` preserva a unidade. Os predicados aceitam as seis comparações usuais e `not`, `and`, `or` com parênteses. Literais de razão exigem `%`. Preço e valor financeiro exigem números em reais. O filtro `liquidity(5) > 1000000` testa média, não o mínimo diário. O limite interno de janela é 10.000 sessões, sujeito à suficiência do histórico.

As decisões usam o fechamento e corte informacional às 20h UTC−03. Registra-se a quantidade planejada antes de conhecer o preço de abertura seguinte. O livro considera eventos corporativos, lote, vendas, saldo disponível e custos. Uma ordem pode ficar parcial, rejeitada ou pendente. No fim do histórico preservam-se as posições marcadas e os direitos. A referência equipondera os papéis disponíveis na sessão, com a frequência e os custos da mesma simulação. Não equivale a um índice oficial.

## Contrato para agentes de linguagem

A candidata 0.6.1 implementa as etapas 1 e 2 da [RFC 002](RFC_002_IA.md) no painel. [Configuração, consentimento e ferramentas](INTELIGENCIA.md) usam um contrato separado. O contrato de reescrita do SDK permanece restrito a texto.

A aplicação local funciona sem modelo. O SDK pode receber `Auditor(modelo="http://127.0.0.1:8080/v1/chat/completions")` para reescrever uma frase fora da gramática. Também aceita `Auditor(modelo=c.Reescritor("nome", transportar))`, onde `transportar` recebe bytes JSON com a frase e as instruções e devolve bytes JSON no formato de uma resposta de chat. O código injetado é de confiança e o seu autor controla qualquer envio externo. A implementação padrão não envia dados para a nuvem.

O corpo em `choices[0].message.content` deve ser uma string JSON com a única chave `reescrita`. O adaptador rejeita ferramentas, respostas maiores que 64 KiB, texto vazio ou com mais de 2.048 caracteres, alterações nos números e unidades reconhecidos e omissões de qualificadores cobertos. A saída volta à gramática fechada. O recibo `crivo.reescrita/1` contém nome e hashes do pedido e da resposta. Os controles não garantem equivalência semântica. Releia as premissas. O teste de reescrita usa um transporte simulado. A avaliação ampla da qualidade do modelo Azure continua pendente.

## Recriar a entrega

Com Python, setuptools 77.0.3 ou posterior e wheel no ambiente de construção, execute `python -m pip wheel . --no-index --no-deps --no-build-isolation -w dist` numa cópia limpa sem a roda histórica em `dist/`. O construtor inclui os módulos financeiros e as fontes Lean. Execute os testes de [VALIDACAO.md](VALIDACAO.md). `python ferramentas/empacotar.py ../entregas` confere os bytes da roda, os ZIPs antigos e cria um pacote novo. O script se recusa a substituir um arquivo existente. Rode em árvore limpa e revise os arquivos incluídos, pois dados particulares não devem entrar em exemplos, evidências ou testes.

### Licenças nos pacotes

A roda e a distribuição de fontes incluem a [licença do projeto](../LICENSE), os [avisos de terceiros](../NOTICE.md), a nota do Crivo e as duas licenças de fontes. Verifique os campos `License-Expression` e `License-File` em `METADATA` e `PKG-INFO`. No wheel, confira os arquivos em `.dist-info/licenses/`. A expressão usa `AND` para os diferentes materiais reunidos no pacote.

O ZIP inclui LICENSE e NOTICE.md na raiz do produto. A roda histórica em `dist/` antecede esses metadados. Preserve o arquivo publicado. Para uma nova publicação, use uma nova versão e valide a roda reconstruída em uma cópia isolada.
