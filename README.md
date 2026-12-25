# Quantirect 0.4.0a3

**Da hipótese em português ao dossiê de pesquisa.** O Quantirect testa uma regra, compara a carteira com uma referência, desafia o resultado e permite voltar ao dia de uma decisão. Funciona localmente com uma aplicação, um SDK Python e um diário por espaço de pesquisa.

**Alfa de desenvolvimento.** O SDK traz [medição de tempo por etapa](docs/INSTRUMENTACAO.md) e um [simulador de compras por evento](docs/CICLO_ORDENS.md) com conferência em Lean. Os dois recursos são opcionais. A [conferência de sessão diária](docs/SESSAO_DIARIA.md) liga as primeiras compras de um estudo ao modelo formal sem alterar a estratégia. O uso por uma mesa ainda depende de avaliação humana e de ambiente.

O [AsOf Lab](docs/ASOF_LAB.md) adiciona inspeção temporal do ITR e cenários de calendário LTN com confirmação separada. A demonstração offline continua sendo o registro congelado da alfa anterior.

## Início rápido

Extraia a candidata e execute na raiz com Python 3.11 ou mais recente.

```sh
python -m quantirect painel
```

No Windows, também é possível abrir `Iniciar-Windows.cmd`. Para usar a demonstração offline, abra `Quantirect-0.4.0a2.html` no navegador.

## Escolha como começar

| Se você quer… | Abra ou execute |
|---|---|
| Conhecer o produto sem instalar nada | [Demonstração interativa](Quantirect-0.4.0a2.html). Dez estudos pré-calculados, incluindo o piloto B3/CVM. |
| Examinar sessões e tempos de execução | [Painel de evidências](evidencias/Sessoes.html) com 11 sessões e as medições da alfa. Abra a cópia local no navegador. |
| Fazer sua própria simulação | Extraia todo o pacote. Com Python 3.11 ou mais recente, abra `Iniciar-Windows.cmd` ou rode `sh Iniciar.sh` no Linux. |
| Revisar uma simulação com um analista | [Guia para a mesa](docs/GUIA.md) e [dossiês reproduzíveis](exemplos/dossies/) |
| Trabalhar em Python | [Notebook](exemplos/Quantirect.ipynb) e [manual do SDK e das duas DSLs](docs/DESENVOLVIMENTO.md) |
| Auditar a entrega | [Validação por requisito](docs/VALIDACAO.md), [fronteiras das provas](docs/GARANTIAS.md) e [dados](docs/DADOS.md) |
| Continuar o desenvolvimento | [Decisões de arquitetura](docs/ARQUITETURA.md), [AGENTS.md](AGENTS.md) e [próximas entregas](docs/ROADMAP.md) |

### Primeiro teste no aplicativo

Escolha **Volatilidade mínima**. Responda **35% e saldo em caixa**. Restrinja a SIMA3 e SIMB3, reveja o plano e selecione **Confirmar e simular**. Pergunte **Por que em 04/03/2024?**. Abra a aba **Adversário** e exporte o estudo. Neste exercício os dados são sintéticos. O painel identifica a classe da base em cada estudo.

Para apresentar um resultado histórico, abra **Ciclo · LTN** no HTML e clique em **Comparar calendários**. A recontagem mostra o efeito de retirar 14 sessões da agenda e preservar o CDI diário. Em **Prêmio · LTN**, veja quais fases de rebalanceamento resistiram ao teste.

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

**Verificação formal.** Disponibilize `lean` e `lake` 4.19.0 no PATH. Com elan já instalado, use `elan toolchain install leanprover/lean4:v4.19.0`. A primeira compilação pode demorar e produzir um cache em uma pasta gravável. Sem a ferramenta, explore o resultado com o estado pendente. O botão de confirmação é obrigatório também nesse modo. As provas cobrem propriedades dos modelos e as verificações conferem instâncias finitas. [Veja o alcance por camada](docs/GARANTIAS.md).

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

No modo estrito, exija retorno zero e `integral: true` com ID e recibo idênticos. A reabertura offline apenas inspeciona o arquivo. Leia [Revisão, identidades e legado](docs/REVISAO.md) antes de registrar uma decisão.

O piloto de maio de 2024 requer três arquivos externos autorizados para nova execução. Os nomes, os hashes e a política de importação ficam em [DADOS.md](docs/DADOS.md). O HTML e o dossiê permitem examinar o resultado sem esses arquivos. [Validação](docs/VALIDACAO.md) contém o comando completo para testar o wheel instalado fora do projeto.

## Escopo desta versão

- O produto pesquisa ações, LTN e Tesouro Direto dentro das regras e bases disponíveis. A base padrão de ações é fictícia. O exemplo ITR é misto. O piloto usa quatro códigos e preços brutos de um mês. A série de ações do Ibovespa e uma composição histórica integral ficam pendentes.
- Sinais descrevem decisões simuladas nas datas exibidas. O Quantirect não envia ordens, não prevê retornos e não libera uma estratégia para investimento.
- O aceite local documenta a conciliação de uma reprodução elegível. As identidades são declaradas. O diário e os dossiês podem conter dados confidenciais.
- A alfa aguarda validação humana. Consulte as notas sobre [dados e componentes de terceiros](integracao/Crivo/NOTICE.md).
