# Primeira sessão com uma mesa de pesquisa

**Objetivo comercial.** Testar se o Quantirect reduz o tempo que outro analista leva para localizar e explicar uma divergência patrimonial. A hipótese fica em aberto até uma sessão com pessoas, dados e uma memória de cálculo independentes.

## Antes da sessão

1. Selecione uma regra autorizada de complexidade representativa. Combine o período, os ativos, as versões dos dados, o horário de corte, custos, referência e tratamento de eventos. Registre o método de revisão atual e defina com a mesa o que considera uma economia de tempo útil.
2. Peça que a mesa gere e conserve sua memória sem recorrer ao Quantirect. Separe o coordenador que conhece o gabarito do participante que fará a revisão. Mantenha tudo em pasta privada local.
3. Gere o dossiê no Quantirect. Compare primeiro as séries íntegras. Se houver divergência real, registre-a e investigue-a antes de inserir qualquer erro controlado. Preserve a versão original de cada lado.
4. Com o SDK instalado, o coordenador usa o comando abaixo, trocando os caminhos pelos da sessão. `mesa.csv` precisa de `dia,nav_cent`. A ferramenta lê o original e exige concordância dos saldos.

```sh
python ferramentas/ensaio_mesa.py preparar estudo.zip mesa.csv rodada01
```

O coordenador guarda `rodada01/gabarito.json`. O participante recebe a pasta `entregar`, a especificação e os insumos necessários para reproduzir o estudo. O exercício contém um CSV íntegro e outro com um único valor intermediário alterado. O último saldo permanece igual. Os dois arquivos têm apenas data e patrimônio.

## Durante a sessão

Use [a reprodução estrita](REVISAO.md) e guarde o JSON do processo do participante. Compare ID e recibo completos. Cronometre separadamente a preparação, o tempo até a primeira diferença correta e o tempo total de revisão, inclusive a explicação. Repita com o processo atual e com o Quantirect em casos de dificuldade comparável, alternando a ordem e o participante. Mantenha o gabarito reservado. Registre falhas de instalação, pedidos de ajuda e divergências não explicadas.

Em `entregar/resposta.json`, o participante preenche o nome ou pseudônimo, `segundos` totais, `alertas`, `explicacao`, `causa_comprovada_pelo_csv` e `estudo_reproduzido`. Este último é o novo ID retornado pela reprodução. Para cada alerta use a letra do arquivo, a data ISO e a diferença em centavos do CSV menos o Quantirect. Um exemplo de formato fictício é `{"arquivo":"A","dia":"2000-01-03","delta_cent":-15}`. Caso não encontre desvios, use `[]`.

## Revisão do coordenador

```sh
python ferramentas/ensaio_mesa.py corrigir rodada01
```

Confira detecção, falsos alertas, segundos e ID declarado. Exija o recibo de reprodução para confirmar o ID. Leia a explicação. Uma resposta correta separa o que a planilha demonstra das causas que exigem movimentos, documentos ou calendário. A ferramenta não julga texto livre nem autentica o responsável. A sessão só conta como validação humana quando realizada com pessoa e cálculo independentes.

A base sintética, a cópia da memória do Quantirect e o autoteste servem para treinar o procedimento. `python ferramentas/ensaio_mesa.py autoteste` confere o preparo e a pontuação de um caso correto e um falso alerta induzido. O resultado automatizado não entra na estimativa de economia de tempo.

| Medida | Processo atual | Quantirect | Observação a registrar |
|---|---|---|---|
| Minutos até primeira diferença correta | | | Data, lado e magnitude |
| Minutos totais, incluindo preparar e explicar | | | Incluir retrabalho |
| Discrepâncias detectadas e não detectadas | | | Separar real e induzida |
| Alertas sem erro | | | Inspecionar o controle íntegro |
| Explicação correta e reprodutível | | | Revisão por pessoa independente |
| Recibo e memória reproduzidos | | | Registrar hashes e ambiente |

A decisão de prosseguir para piloto comercial deve se apoiar no valor medido dessa revisão. Resultados históricos positivos de estratégias demonstrativas não medem a economia da instituição.
