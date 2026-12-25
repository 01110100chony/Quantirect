# Decisões de arquitetura · RFC 001

A [RFC 002 sobre IA e pesquisa multiagente](RFC_002_IA.md) descreve a evolução proposta para provedores, ferramentas, ingestão assistida e verificação formal. O fluxo abaixo descreve a implementação atual.

A alfa 0.4.0a2 preserva os núcleos da 0.3.2rc1. O SDK oferece [instrumentação](INSTRUMENTACAO.md), [ciclo de ordens](CICLO_ORDENS.md) e [conferência de uma sessão de compras](SESSAO_DIARIA.md). O adaptador de sessão só lê os registros após a simulação.

**Decisão de produto.** A unidade entregue ao pesquisador é um estudo reproduzível que aponta para um plano confirmado. A primeira pergunta comercial é se o analista consegue localizar uma diferença, explicá-la e repetir a investigação com menos trabalho. O piloto humano ainda precisa medir esse benefício.

## Fluxo de produção

```mermaid
flowchart TD
  A["Painel, CLI ou SDK"] --> B["Auditor.propor"]
  B --> C{"Há ambiguidade?"}
  C -- Sim --> D["Esclarecer e revisar"]
  D --> B
  C -- Não --> E["Compilar e ligar à base"]
  E --> F["Confirmar o ID do plano"]
  F --> G{"Mercado"}
  G --> H["Ações"]
  G --> I["Juros"]
  H --> J["Memória de operações"]
  I --> J
  J --> K["Conferência Python e Lean"]
  J --> L["Contraprovas"]
  K --> M["Estudo e recibo"]
  L --> M
  M --> N["Consultar e comparar"]
  M --> O["Exportar e reproduzir"]
```

O diagrama mostra dependências lógicas. As verificações podem consultar também os dados e os resultados nativos. As rotinas principais rodam em sequência. O processo local usa um servidor de loopback, SQLite e arquivos compactados. O diário registra propostas, planos, acessos, falhas, estudos, reservas, comparações, reproduções e revisões. As consultas de leitura não são transcritas em um histórico global de conversas. A autorização é o envio explícito do identificador do plano pela interface ou pelo código de confiança.

## Origem do código e responsabilidade atual

| Decisão | Implementação | Razão e evidência |
|---|---|---|
| Uma aplicação Python | `quantirect.Auditor`, comando e distribuição `quantirect` | A experiência conversacional e o painel de B receberam os casos, o contrato de confirmação e a leitura de A. CLI e SDK chamam a mesma aplicação. |
| Um caminho produtivo por mercado | `integracao/QuantB3/quantb3/engine.py` e `integracao/Crivo/crivo/motor.py` | As duas 0.3 concordaram nas projeções econômicas cobertas. Os lotes, preços, horários e direitos dos mercados têm regras próprias. Foram removidos os antigos servidores, comandos e diários da árvore de produção. |
| Um modelo comum para a publicação | `contratos.py`, `memoria.py`, `legados.py` e `arquivo.py` | O livro conserva dados que a projeção usada no ensaio de paridade descartava. Os dois formatos antigos têm leitores próprios e deixam campos ausentes visíveis. |
| Formalização em camadas | `crivoq/formal`, `integracao/QuantB3/formal` e `integracao/Crivo/proofs` | Preserva os modelos de sinais e livro, acrescenta verificações de ordens e métricas e mantém o mandato por emissor como ensaio separado. |
| Revisão independente | `recontagem.py`, `adversario.py`, `contestacao.py` e `risco_metricas.py` | A recontagem alternativa dos casos conhecidos de LTN não decide operações em produção. Há recomputação independente de métricas, testes por mutação e cenários que reutilizam o simulador. Cada tipo de evidência tem alcance diferente. |
| Registro único | `diario.py`, SQLite por pasta, objetos por conteúdo e eventos encadeados | Uma mudança de família não apaga um acesso. A cópia de um dossiê não cria um aceite. |
| IA opcional | `conversa.py`, `assistente.py`, `nl_local.py` e `Reescritor` | A IA pode sugerir texto. Não recebe uma função de negociação, uma ferramenta de aprovação ou a tarefa de calcular o resultado financeiro. |
| Desempenho medido antes de migrar | `ferramentas/medir.py` | Medição separada de motor, persistência e verificações na API, serialização e ZIP. Decisão de Rust adiada até um perfil comparável. |

Os diretórios internos preservam o número histórico 0.2.0 dos núcleos de origem para leitura de recibos antigos. A versão aplicável ao contrato e à distribuição é 0.3.2rc1. O wheel contém uma cópia dos recursos em `crivoq/_nativos` e usa somente esse caminho. Na execução por fontes, `crivoq` resolve a árvore `integracao`. Use um processo limpo para evitar conflito de nomes históricos. O construtor compara os bytes do wheel com os da árvore distribuída.

## Contratos ratificados

Os exemplos mínimos exercitáveis estão no arquivo `exemplos/dossies/itr.zip`, com seis sessões e dados mistos. Abra os JSON indicados na tabela. O pacote contém também os dois calendários de juros e quatro casos de teto. Os testes equivalentes passam pela API pública.

| Contrato | Instância válida | Caso recusado ou sinalizado | Responsável |
|---|---|---|---|
| `crivo.dados/1` | `dados.json` com arquivos, transformações, universo, sessão e política de corte | Reclassificar preços sintéticos como piloto documentado, alterar uma taxa após preparar ou usar outro original de maio | C1, `Base.conferir` e `contratos.dados` |
| `crivo.plano/2` | `plano.json` com proposta, árvore, base, mandato, custos, caixa, referência, calendário e janela | Trocar apenas o teto e repetir o ID da versão anterior, mesmo recalculando o ID do novo documento | C0/C2, `checar_plano`, registro anterior e dupla compilação |
| `crivo.memoria/2` | `memoria.json` com sete camadas e unidades | Inverter duas operações que deixam o mesmo saldo final. O comparador reporta a ordem e o verificador identifica o prefixo inválido | C2/C4, `memoria`, `garantias` e `ordens` |
| `crivo.estudo/2` | `estudo.json` com plano, memória, conferências, alertas e sinal | Remover recibo, modificar resumo com o ID original ou declarar Lean concluído sem os passos correspondentes | C2/C5, `arquivo.checar`, `reabrir` e `reproduzir` |

O formato canônico usa JSON UTF-8, chaves ordenadas, sem espaços, chaves repetidas ou números não finitos. O identificador de um objeto selado é SHA-256 do conteúdo sem a própria chave `id`. A memória usa `economia` no estudo. A identidade inclui a origem, a regra e a publicação. Uma alteração no leitor da fonte pode mudar a identidade mesmo quando a trajetória financeira coincide. O recibo separado identifica plano, dados, memória e verificações. Isso evita uma dependência circular.

**Confirmação.** Antes e depois da execução, o aplicativo recompila a regra e reconstrói o plano com os dados efetivos. Um sinal externo precisa de mandato e fita próprios. Uma proposta ainda ambígua não produz simulação. O ID completo protege o vínculo entre a confirmação e o conteúdo. A tela abrevia o valor e oferece os campos completos para inspeção.

**Tempo e escala.** Use datas ISO, horários de corte explícitos, centavos de real, pontos-base inteiros e escala de quantidade 1 para ações e 100 para títulos. Um dado ausente conserva esse estado. Na comparação de versões, uma coluna ausente de um lado fica fora da cobertura. Não há preenchimento tácito com zero. O [manual de dados](DADOS.md) detalha alinhamento e proveniência. A [matriz formal](GARANTIAS.md) especifica arredondamentos e hipóteses.

## O que decidimos após reproduzir os contraexemplos

1. A concordância das 13 projeções respalda reaproveitar os motores. É insuficiente para conciliar a memória completa. As nove mutações e a exclusão de uma data passaram a integrar a suíte obrigatória.
2. O resultado de R$ 10.750,17 isolado é ambíguo. A explicação de calendário exige o par ordenado de estudos, a mesma regra, recortes identificados e decomposição recalculada. Os dois CSVs são controles negativos.
3. Pesos idênticos podem ocultar uma nota errada. O modo detalhado confere a fita de decisão e o modo simples informa sua limitação. A nota exata é texto racional nos casos que a fornecem.
4. Escolher um teto pode ser irrelevante em uma amostra e material na outra. A interface pede o teto e apresenta a política de caixa antes da confirmação.
5. Trocar dois nomes em um formulário é insuficiente para criar uma credencial institucional. O aceite exige procedência elegível, reprodução local idêntica, verificações e papéis distintos. A normalização Unicode cobre grafias equivalentes. Ainda é possível declarar um nome falso. O aceite só se refere à conferência histórica.
6. Preservamos as duas medidas de retorno do contraparecer. Uma média de diferenças diárias e uma taxa composta relativa anualizada respondem a perguntas diferentes. A análise separada de períodos já examinados não cria um teste inédito.

## Limites da confiança

A validação local verifica estrutura, vínculos e consistência selecionada. Ninguém deve tratar a simples reabertura como autenticação ou como nova prova. Uma pessoa que controla todos os arquivos pode substituir conteúdo e recalcular identificadores. Mantenha um registro externo do último elo quando precisar detectar truncamento. A versão atual não oferece autenticação institucional, assinatura da organização, isolamento de clientes, cofre de chaves ou proteção contra administrador da máquina. O piloto deve usar dados e ambiente autorizados. Nenhuma publicação externa ou conexão com corretora faz parte da entrega.

## Evolução da base Y

O SDK, o diário e o comando continuam únicos. A versão 0.3.2rc1 incorpora quatro ideias de X, sem importar seu pacote. A identidade em `contratos.motor` inclui os arquivos Python de cálculo e as fontes formais por caminho relativo, excluindo apresentação e caches. A fita e a reserva são descritas em [Fita e prefixo](FITA_PREFIXO.md). O comparador em `memoria.comparar` separa campos comuns, diferenças econômicas e estruturais, lacunas, vínculos e sequência. Em comparações históricas com ausência de campos o escopo é parcial mesmo que os saldos coincidam.

A estatística composta calcula os logaritmos e a exponencial com 34 dígitos decimais e arredondamento ao par antes da conversão para ponto flutuante. A reamostragem mantém os mesmos blocos e a mesma semente. Isso evita que uma diferença de biblioteca matemática de uma unidade na última casa altere o ID entre Windows e Linux. O ZIP de cada dossiê fixa ordem, data e sistema criador. As permissões e datas do arquivo local ficam fora do estudo.
