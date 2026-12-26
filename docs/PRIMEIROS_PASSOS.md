# Primeiros passos e referência local

## Primeiro teste no aplicativo

O painel inicia em **Português local**. Experimente perguntar “Os preços de ações são reais?”. Para usar assistência opcional, leia o [guia de consentimento e configuração do Azure](INTELIGENCIA.md). A demonstração HTML histórica continua com seus casos congelados.

Para começar sem uma regra pronta, digite “Olá” e escolha uma pergunta. Experimente “Quero descobrir se as ações que mais subiram continuam subindo”. O exemplo é editável. Para mudar a janela antes da revisão, pergunte “E com 42 pregões?” e use **Editar hipótese**. Ao abrir um estudo, experimente “O que é drawdown?” e depois **Ver queda deste estudo**. Envie a pergunta para consultar as evidências.

Em **Todos os exemplos**, escolha **Volatilidade mínima**, revise o texto e pressione Enter. Responda **35% e saldo em caixa**. Restrinja a SIMA3 e SIMB3, reveja o plano e selecione **Confirmar e simular**. Na aba **Conversa**, pergunte **Por que em 04/03/2024?**. Abra **Adversário** e exporte o estudo. Neste exercício os dados são sintéticos. O painel identifica a classe da base em cada estudo.

Para investigar o efeito do calendário, selecione a primeira sugestão de **Ciclo**, envie e confira o plano. Confirme a simulação. Em **Resultado**, siga **Testar outra agenda** e confirme a variante sem 14 datas. Compare a diferença em reais e em pontos percentuais e use **Investigar em A** para voltar ao livro. Na demonstração, **Comparar calendários** abre o par que já foi verificado. Os dois estudos preservam o CDI diário.

No gráfico, use as setas para selecionar um pregão, Page Up ou Page Down para avançar ou voltar 21 sessões e Enter para abrir o livro. **Perguntar** prepara uma consulta editável. Shift+Enter insere uma linha. Ctrl+K abre a busca por título, origem ou identificador. O diário guarda estudos. Mensagens adicionais e rascunhos ficam na memória da guia até a recarga.

A serra acompanha o ponteiro e pausa durante a digitação. Use o controle de movimento no topo para trocar pela gravura. A preferência do sistema por movimento reduzido também é respeitada. Veja as [decisões de interface e a matriz de fluxos](../DESIGN.md).

## Mercado brasileiro

Experimente **Compare PETR4 e VALE3**. Também é possível escolher uma ação em **Consulta pública** e adicionar a segunda em **Comparar com**. Em **Radar local**, procure o emissor ou o código e filtre a cobertura dos arquivos locais. [Ver o passo a passo e os cálculos](RADAR.md).

No menu lateral, abra **Mercado brasileiro → Consulta pública**, selecione um papel ou uma série do Banco Central e confira o período e o destino. Depois de consultar, mova o ponteiro sobre o gráfico ou use as setas do teclado. Abra **Origem e horário da consulta** para conferir a extração.

Em uma conversa nova, experimente **Gráfico da Selic**. Com o Luna ativo, revise o envio ao Azure e a consulta à fonte separadamente. No modo local, basta autorizar a fonte. Para trabalhar com dados próprios, consulte [Histórico local e preparação de hipóteses](MERCADO.md#histórico-local).

## Ações históricas da B3

1. Confira os arquivos e os SHA-256 em [Piloto B3/CVM](DADOS.md#piloto-b3cvm). Mantenha os originais em uma pasta autorizada fora da distribuição.
2. Inicie o painel com o comando abaixo, substituindo `PASTA` pelo diretório que contém os três arquivos. A opção de linha de comando tem precedência sobre a variável `CRIVO_PILOTO` do processo.
3. Abra **Ações B3 · dados reais** no menu lateral. Confira os códigos, as datas e a disponibilidade contábil. Expanda **Avisos da extração CVM** para ler o que ficou de fora.
4. Use **Editar exemplo** para testar uma seleção diária de até duas ações com lucro e ROE positivos. Edite o pedido e envie. O plano informa a origem, os ativos, o período, a referência, os custos e a regra. Verifique cada item antes de usar **Confirmar e simular**.
5. Em **Conversa**, pergunte “Quanto rendeu e quanto custou?”. Para alterar só a tarifa, use **Criar variante** e escreva “Troque a tarifa para 4 pb”. Confira o novo plano. Depois de confirmar, você pode comparar com o estudo original.

```sh
python -m quantirect painel --piloto "PASTA"
```

Outra opção é **Escrever minha regra**. Experimente “Dá pra testar PETR4?” e “Como testar momentum?”. O exemplo curto usa três pregões e revisão diária. A seleção considera os quatro papéis. Mencionar um código numa pergunta de cobertura não cria um filtro para esse papel.

A carteira usa o fechamento para a decisão e tenta executar na abertura seguinte. Os 21 pregões incluem o aquecimento. Uma janela de 42 pregões de volatilidade exigiria 43 sessões e será recusada. Uma regra que só produz sinal na última sessão não tem abertura posterior para execução no recorte. Preços brutos e ausência de proventos limitam a interpretação.

A base histórica vale para a conversa selecionada e suas variantes. **Nova hipótese** volta ao catálogo padrão. Se faltar um arquivo ou o conteúdo não coincidir com o recibo, confira os originais e faça uma nova revisão. O painel não substitui o piloto por dados sintéticos. Para reabrir a simulação, use **Estudos**. A conversa restrita fica fora do caderno e do Azure.

Para reproduzir um ZIP exportado, indique novamente os originais. O modo estrito exige Lean e Lake 4.19.0 e um dossiê que já tenha as verificações necessárias.

```sh
python -m quantirect reproduzir "ESTUDO.zip" --piloto "PASTA" --lean --estrito
```

## Conectar outra ferramenta

Abra **Integrações → Novo acesso**. Informe a organização, marque os estudos e guarde a chave temporária no cliente. Para acompanhar pedidos de reprodução, volte a **Integrações** e clique em **Atualizar**. Confira a organização e o estudo antes de autorizar. É possível revogar o acesso a qualquer momento. Consulte o [guia de integração local](INTEGRACOES.md).

## Ambiente local

O núcleo exige apenas Python. A versão exercitada foi 3.12.10 no Windows e 3.12.12 no Linux x86-64. O comando abaixo roda direto da pasta extraída, sem instalar dependências da aplicação.

```sh
python -m quantirect painel
```

O servidor abre uma porta local aleatória em `127.0.0.1`. Se o navegador não abrir, copie a URL do terminal. Para encerrar, use Ctrl+C. A pasta de trabalho precisa ser gravável. O diário fica em `.crivo/pesquisa.sqlite3`. Para mudar o destino, use `python -m crivoq --pasta meu-estudo painel`. Separe clientes em diretórios diferentes. A instalação local é para um usuário de confiança.

### Instalação do SDK e do comando quantirect

Na raiz extraída, crie um ambiente virtual. No Windows, use `py -3` no lugar de `python` ao criar o ambiente e `.venv\Scripts\python.exe` e `.venv\Scripts\quantirect.exe` nos comandos seguintes.

```sh
python -m venv .venv
.venv/bin/python -m pip install --no-index --no-deps dist/quantirect-0.6.1-py3-none-any.whl
.venv/bin/quantirect --versao
.venv/bin/quantirect painel
```

Esse comando usa a roda do ZIP da candidata. A árvore de desenvolvimento conserva a roda histórica 0.4.0a3. Para testar a versão nova nessa árvore, rode diretamente das fontes ou siga a [construção em cópia limpa](DESENVOLVIMENTO.md).

Escolha esse mesmo ambiente para os exemplos e o notebook. Somente a conversão em DataFrame exige pandas. O pacote não inclui Python, Lean, Lake, Jupyter, navegador ou modelo de linguagem. O chat padrão usa português controlado e dispensa credenciais.

**Verificação formal.** Disponibilize `lean` e `lake` 4.19.0 no PATH. Com elan já instalado, use `elan toolchain install leanprover/lean4:v4.19.0`. A primeira compilação pode demorar e produzir um cache em uma pasta gravável. Sem a ferramenta, explore o resultado com o estado pendente. O botão de confirmação é obrigatório também nesse modo. As provas cobrem propriedades dos modelos e as verificações conferem instâncias finitas. [Veja o alcance por camada](GARANTIAS.md).

### Uso pelo Python

```python
import quantirect as q

print(q.__version__)
for exemplo in q.exemplos():
    print(exemplo["texto"])
```

O projeto passou a se chamar **Quantirect**. O SDK anterior `crivoq` e o comando `crivo` continuam disponíveis. Os diretórios `.crivo`, os nomes das linguagens, os formatos dos dossiês e os identificadores históricos foram mantidos. Use um ambiente virtual novo para evitar sobrepor a instalação antiga.

## Para reproduzir os exemplos

Depois de instalar a roda e ativar o ambiente, execute na raiz extraída. O comando `quantirect` e `python -m quantirect` acessam a mesma interface.

```sh
quantirect exemplos
python exemplos/auditor.py
quantirect reproduzir exemplos/dossies/ciclo.zip --lean --estrito
python -m unittest discover -s tests -v
```

No modo estrito, exija retorno zero e `integral: true` com ID e recibo idênticos. A reabertura offline apenas inspeciona o arquivo. Leia [Revisão, identidades e legado](REVISAO.md) antes de registrar uma decisão.

O piloto de maio de 2024 requer três arquivos externos autorizados para nova execução. Os nomes, os hashes e a política de importação ficam em [DADOS.md](DADOS.md). O HTML e o dossiê permitem examinar o resultado sem esses arquivos. [Validação](VALIDACAO.md) contém o comando completo para testar o wheel instalado fora do projeto.

## Escopo desta versão

- O produto pesquisa ações, LTN e Tesouro Direto dentro das regras e bases disponíveis. A base padrão de ações é fictícia. O exemplo ITR é misto. O piloto usa quatro códigos e preços brutos de um mês. A série de ações do Ibovespa e uma composição histórica integral ficam pendentes.
- Sinais descrevem decisões simuladas nas datas exibidas. O Quantirect não envia ordens, não prevê retornos e não libera uma estratégia para investimento.
- O aceite local documenta a conciliação de uma reprodução elegível. As identidades são declaradas. O diário e os dossiês podem conter dados confidenciais.
- A alfa aguarda validação humana. Consulte as notas sobre [dados e componentes de terceiros](../integracao/Crivo/NOTICE.md).
