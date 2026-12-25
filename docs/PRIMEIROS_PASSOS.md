# Primeiros passos e referência local

## Primeiro teste no aplicativo

Em **Todos os exemplos**, escolha **Volatilidade mínima**, revise o texto e pressione Enter. Responda **35% e saldo em caixa**. Restrinja a SIMA3 e SIMB3, reveja o plano e selecione **Confirmar e simular**. Na aba **Conversa**, pergunte **Por que em 04/03/2024?**. Abra **Adversário** e exporte o estudo. Neste exercício os dados são sintéticos. O painel identifica a classe da base em cada estudo.

Para investigar o efeito do calendário, selecione a primeira sugestão de **Ciclo**, envie e confira o plano. Confirme a simulação. Em **Resultado**, siga **Testar outra agenda** e confirme a variante sem 14 datas. Compare a diferença em reais e em pontos percentuais e use **Investigar em A** para voltar ao livro. Na demonstração, **Comparar calendários** abre o par que já foi verificado. Os dois estudos preservam o CDI diário.

No gráfico, use as setas para selecionar um pregão, Page Up ou Page Down para avançar ou voltar 21 sessões e Enter para abrir o livro. **Perguntar** prepara uma consulta editável. Shift+Enter insere uma linha. Ctrl+K abre a busca por título, origem ou identificador. O diário guarda estudos. Mensagens adicionais e rascunhos ficam na memória da guia até a recarga.

A serra acompanha o ponteiro e pausa durante a digitação. Use o controle de movimento no topo para trocar pela gravura. A preferência do sistema por movimento reduzido também é respeitada. Veja as [decisões de interface e a matriz de fluxos](../DESIGN.md).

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
.venv/bin/python -m pip install --no-index --no-deps dist/quantirect-0.4.0a3-py3-none-any.whl
.venv/bin/quantirect --versao
.venv/bin/quantirect painel
```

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
