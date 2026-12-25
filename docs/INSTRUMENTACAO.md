# Instrumentação do SDK 0.4

A medição começa na entrada do bloco e termina na saída, mesmo se uma chamada lançar exceção. A aplicação não cria relatórios por padrão. O relógio monotônico mede tempo de parede e inclui espera de disco, do sistema operacional e de processos Lean. A unidade é o nanossegundo. A resolução efetiva depende da máquina.

```python
from tempfile import TemporaryDirectory
import crivoq as c

with TemporaryDirectory() as pasta:
    app = c.Auditor(pasta, lean=False)
    with c.perfilar() as perfil:
        plano = app.preparar(c.exemplos()[0]["texto"])
        estudo = app.executar(plano, confirmado=plano["id"])
        recibo = c.recibo(estudo)
        pacote = app.exportar(estudo["id"])
        assert c.reabrir(pacote) == estudo
    dados = perfil.relatorio()

for etapa, linha in sorted(dados["etapas"].items(), key=lambda x: -x[1]["proprio_ns"]):
    print(etapa, linha["chamadas"], round(linha["proprio_ns"] / 1e6, 2), "ms")
```

## Leitura do relatório

- `inclusivo_ns` soma a duração de cada chamada, incluindo suas etapas internas. Somar todas as linhas assim duplicaria tempo.
- `proprio_ns` desconta as etapas filhas medidas pelo mesmo perfil. Sua soma com `fora_ns` reproduz `total_ns`. O resíduo inclui código sem marcação e parte da própria medição.
- `excecoes` conta saídas excepcionais por etapa. Uma exceção propagada pode atravessar várias etapas. Um resultado de controle com estado FALHOU pode retornar normalmente.
- `fontes.carregar` e `fontes.restaurar` incluem leitura e normalização. `dados.projetar` mede a projeção do contrato de dados. `motor.*`, `reexecucao.*`, `referencia.*`, `controles.*`, `lean.*`, `diario.*` e `arquivo.*` distinguem simulação, verificações e publicação. `ciclo.simular` e `ciclo.verificar` pertencem ao exemplo por evento.

Abra um perfil por bloco síncrono em cada tarefa ou thread. Um bloco aninhado tem relatório próprio. A duração desse bloco continua no tempo de parede externo. Não compartilhe um perfil entre operações concorrentes. Chame `relatorio()` após o encerramento. O perfil do SDK contém somente rótulos fixos, tempos e contadores. Não é gravado no diário ou no dossiê.

## Ensaio repetível

Com a roda instalada em ambiente limpo, use nomes de saída novos.

```sh
python -IB ferramentas/perfilar.py exploratorio.json --repeticoes 3
python -IB ferramentas/perfilar.py formal.json --lean --repeticoes 1
```

Cada amostra abre um processo e diário novos para Ciclo e Momentum. A ordem entre controle e perfil alterna. O tempo até o estudo inclui a preparação e a execução. O total também cobre o recibo, a exportação e a reabertura. Não inclui o início do interpretador e a criação do diário. O comparador confere o saldo final, os estados exigidos, o plano, o estudo, a economia, o recibo e o hash dos bytes do ZIP. O JSON deste ensaio contém identificadores de conteúdo e metadados do ambiente além do perfil.

Para comparar outra versão, use o mesmo script com o interpretador dessa roda e `--controle`. Compare memória e economia entre versões. A identidade do plano incorpora o motor. As amostras curtas localizam custos e não sustentam metas de velocidade, vazão ou memória. O ensaio não reutiliza entradas nem dispensa conferências.

## Fases do Lean na 0.4.0a2

Nos verificadores de ordens, métricas e livro, as linhas terminadas em `versao`, `compilar` e `executar` medem a consulta da ferramenta, a compilação estática e a execução sobre a trilha. Para juros, o verificador complementar de métricas aparece como `lean.juros.compilar` e `lean.juros.executar`. A etapa nativa de juros `lean.juros` continua distinta. Uma compilação pode não ocorrer se um módulo já estiver disponível no processo.

Na [conferência de sessão](SESSAO_DIARIA.md), `lean.instancia.integral` mede a chamada padrão com modelo e instâncias em um arquivo. No bloco opcional de reuso, `lean.instancia.identidade` mede a chave, `compilar` mede o módulo isolado, `reusar` mede a restauração do módulo e `conferir` mede a importação e elaboração das provas da instância atual. A consulta de versão continua separada. Cada comando inclui inicialização do processo e espera. Nenhum desses valores isola tempo puro de CPU ou apenas do núcleo lógico.
