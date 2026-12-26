# Integrações locais · 0.6.0

## Contrato

Na 0.5.0 o comando `mcp` era desconhecido. Para comparar dois estudos em um notebook, era necessário dar ao código acesso ao diário completo ou exportar os arquivos. A 0.6.0 oferece um cliente Python assíncrono e uma conexão MCP local com a mesma lista explícita de estudos e o mesmo controle de acesso.

A hipótese de validação é que uma consulta ou comparação autorizada devolve os campos do próprio Auditor e que qualquer estudo fora da seleção fica inacessível pela integração. O pedido de reprodução fica pendente. Só uma aprovação separada no painel local pode executar a reprodução estrita. O resultado conserva as lacunas da verificação e nunca concede aceite histórico. A autorização não permite executar um novo plano, transmitir ordens, consultar a internet ou contratar inferência.

## Autorizar no painel

1. Abra o painel com `python -m quantirect painel`. Se usa um diário específico, inicie com `python -m quantirect --pasta "PASTA_DO_DIARIO" painel`. Para reproduzir o piloto ou um recorte de mercado, abra o painel com os mesmos originais de [mercado](MERCADO.md#histórico-local).
2. Em **Integrações → Novo acesso**, informe o nome da organização. Marque até 20 estudos. A seleção começa vazia e, nesse caso, o cliente só pode formular propostas e obter uma lista vazia.
3. Clique em **Autorizar acesso**. Guarde a chave no cliente autorizado enquanto a tela estiver aberta. Ela aparece uma vez. Evite colá-la no chat, no repositório ou nos argumentos da linha de comando.
4. Para revisar um pedido do cliente, abra **Integrações → Atualizar**. Confira organização, estudo e identificadores. **Recusar** encerra o pedido sem simular. **Aprovar e reproduzir** inicia o recálculo estrito com Lean e com a base do estudo. A seção **Histórico de pedidos** mostra o resultado. Uma reprodução pode falhar, por exemplo, se faltarem as fontes originais ou as verificações do estudo.
5. Use **Revogar** para fechar o acesso e cancelar pedidos ainda pendentes. Um cálculo já iniciado pode terminar localmente. A chave revogada não permite recuperá-lo.

## Usar no Python

O SDK básico funciona sem o extra MCP. Em um script executado no computador do diário, indique a mesma pasta que o painel utiliza. A consulta abaixo funciona com uma seleção de qualquer tamanho. Compartilhe dois estudos compatíveis para ver também a comparação.

```python
import asyncio
from getpass import getpass
from quantirect import Integracao

async def consultar():
    api = Integracao(".crivo", getpass("Chave de integração "))
    proposta = await api.propor("Teste Ciclo em LTN com alvo de 60% e limite de 70%.")
    print(proposta["proposta"]["resposta"])
    estudos = (await api.listar_estudos())["estudos"]
    if estudos:
        print(await api.consultar(estudos[0]["id"], "Quais foram os custos?"))
    if len(estudos) > 1:
        print(await api.comparar(estudos[0]["id"], estudos[1]["id"]))

asyncio.run(consultar())
```

Em um notebook com laço assíncrono ativo, use `await consultar()` no lugar da última linha. Para solicitar uma reprodução, guarde o identificador do pedido. Consulte-o com a mesma chave depois que o gestor decidir.

```python
from getpass import getpass
from quantirect import Integracao

api = Integracao(".crivo", getpass("Chave de integração "))
estudos = (await api.listar_estudos())["estudos"]
if estudos:
    pedido = await api.solicitar_reproducao(estudos[0]["id"])
    print(pedido)
    # Após a decisão no painel, rode a próxima linha em uma célula separada.
    print(await api.consultar_pedido(pedido["pedido"]))
```

## Conectar por MCP

O servidor local usa a entrada e a saída padrão do [SDK oficial do MCP para Python](https://github.com/modelcontextprotocol/python-sdk). O cliente inicia o processo. Não há porta MCP para expor nem serviço permanente para configurar. Para instalar o extra em outro ambiente, execute a partir do pacote extraído. Este comando pode baixar as dependências do índice de pacotes.

```sh
python -m pip install "./dist/quantirect-0.6.1-py3-none-any.whl[mcp]"
```

No cliente, configure o executável Python do ambiente acima, os argumentos abaixo e a variável de ambiente `QUANTIRECT_CHAVE` pelo mecanismo de segredos do próprio cliente. O exemplo usa caminhos ilustrativos. Mantenha a chave fora desse arquivo.

```json
{
  "mcpServers": {
    "quantirect": {
      "command": "C:/Quantirect/.venv/Scripts/python.exe",
      "args": ["-I", "-m", "quantirect", "--pasta", "C:/Quantirect/.crivo", "mcp"]
    }
  }
}
```

Se o cliente não herdar variáveis do processo pai, configure o segredo no próprio cliente. Para trocar de chave, reinicie a conexão MCP. Teste pedindo *Liste os estudos que posso consultar*. Em seguida, peça *Compare estes dois estudos e mostre a primeira diferença de saldo*. O cliente pode ter custos próprios e encaminhar dados a terceiros. Confira o destino antes de compartilhar um estudo.

## Operações e limites

| Operação | Argumentos | Efeito |
|---|---|---|
| `listar_estudos` | Nenhum | Mostra ID, título, classe, saldo final em centavos e estado Lean dos estudos selecionados. |
| `propor` | `texto` | Interpretação local com premissas, perguntas e código quando disponíveis. A proposta não é gravada. |
| `consultar` | `estudo`, `texto` | Resposta do Auditor e vínculo à memória. |
| `comparar` | `estudo`, `segundo` | Escopo, lacunas, diferenças e valores de saldo calculados pelo comparador local. O segundo é comparado ao primeiro. Uma diferença de saldo não identifica a causa. |
| `solicitar_reproducao` | `estudo` | Registra um pedido pendente. Uma repetição para o mesmo estudo e acesso devolve o pedido ainda em aberto. |
| `consultar_pedido` | `pedido` | Estado e resumo da conferência estrita, se disponível. Somente a chave que fez o pedido pode consultá-lo por esse canal. |

- A organização e o conjunto de IDs são definidos ao emitir a chave. O cliente não escolhe a organização, o diário, um arquivo ou um destino de rede em chamadas de ferramenta. Os textos aceitam até 2.000 caracteres. Use IDs completos.
- Cada autorização dura uma hora e inclui 60 chamadas e dois pedidos de reprodução. Consultas de estado e tentativas recusadas com chave ativa também consomem chamadas. As cotas são compartilhadas entre processos que usam a mesma chave. Evite consultar em laço contínuo. O custo externo do Quantirect neste canal é zero.
- O painel oferece os 50 eventos de acesso mais recentes, com operação, versão, horário, resultado, duração, custo externo e hashes dos campos pertinentes. Não guarda a chave em claro nem o texto das perguntas no registro de acesso.
- O diário conserva as permissões, os pedidos e os registros locais em tabelas separadas da memória financeira. A chave identifica uma autorização local por organização declarada. O programa não autentica a identidade institucional nem isola programas que já têm permissão direta de leitura ou escrita na pasta. Execute o servidor e o código Python em ambiente de confiança.
- A reprodução exige aprovação humana separada para cada pedido. O estado `NEGADA` indica decisão do gestor. `RECUSADA` indica que a conferência estrita não passou. `CONCLUIDA` exige coincidência integral. Uma queda do processo durante uma reprodução pode deixar o pedido em `EM_CURSO`. Nenhum pedido é reexecutado automaticamente.

## Validação

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean e Lake 4.19.0 · SDK MCP 1.30.0 · protocolo negociado 2025-11-25.

- O cliente MCP oficial iniciou o servidor local em outro processo e enumerou seis operações. As respostas de consulta e comparação coincidiram com as do Auditor. Um estudo externo à autorização, uma aprovação enviada como argumento extra, um comando de aprovação e uma chamada após revogação foram recusados.
- O teste de transporte exerceu o pedido negado e, na instalação isolada, a reprodução aprovada com Lean. Em um diário temporário, o painel também autorizou a leitura de um estudo de mercado da 0.5.0. O cliente solicitou a reprodução. Após a decisão pelo painel, a reprodução estrita coincidiu integralmente, com o mesmo identificador, recibos idênticos e sem aceite herdado. A chave temporária foi revogada.
- O teste do gestor passou em 1.366, 390 e 320 pixels. A chave apareceu apenas ao ser criada. A recusa não disparou uma simulação. Os oito demais roteiros de navegador também passaram. O transporte foi testado sem modelos pagos, corretoras ou clientes de terceiros conectados ao diário de trabalho.
- Os 17 casos com Lean passaram. Os relatórios, salvo o tempo de execução, coincidiram com os da 0.5.0. Os 17 ZIPs e as projeções AsOf de ITR e LTN foram idênticos byte a byte. A identidade do motor permaneceu igual. O verificador recusou cinco importações incompletas.
- A árvore e a roda instalada passaram nos mesmos 236 testes, sem omissões. As seis reproduções da instalação limpa preservaram a identidade e o recibo em processos separados. A roda `quantirect-0.6.0-py3-none-any.whl` tem SHA-256 `6a9f4745d7232325b5505f0d97207873802448b860f967bae9f778885f4d6d56`.

### Repetir localmente

Execute na árvore extraída com o extra MCP e, para o navegador, Playwright e Chromium disponíveis. A suíte básica não depende desses extras. Para verificar também o servidor instalado em vez do módulo da árvore, instale a roda no mesmo ambiente antes do último comando.

```sh
python -B -m unittest discover -s tests -p test_integracao.py -v
python -B -m ferramentas.testar_integracoes_web
python -B -m ferramentas.testar_mcp
python -B -m ferramentas.testar_mcp --instalado --lean
```

Para a regressão completa, siga o [roteiro da 0.5](MERCADO.md#repetir-a-validação-sem-chamadas-pagas) com a roda da 0.6 e os originais autorizados do piloto. Os registros locais da campanha ficam em `../validacao-06`, fora da distribuição.
