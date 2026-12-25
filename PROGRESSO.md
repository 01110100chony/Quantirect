# Quantirect 0.4.0a2

## Publicação inicial em 25 de dezembro de 2026

O projeto passou a se chamar Quantirect. A versão, os contratos e os identificadores dos estudos foram preservados. A distribuição Python, o comando principal, o notebook, os lançadores e as interfaces usam a nova marca. O módulo `crivoq`, o comando `crivo` e os diários `.crivo` permanecem compatíveis.

O repositório reúne o produto da segunda alfa, o código dos motores, os modelos Lean, as evidências e os dossiês distribuíveis. Os diários de uso, as entradas brutas do piloto, os gabaritos e o histórico de trabalho anterior à publicação permanecem fora da árvore pública.

## Conferências

- O hash das fontes do motor continua `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`.
- A instalação local do wheel em ambiente isolado reproduziu a leitura de dez dossiês. A verificação comparou 17 estudos entre duas campanhas e recusou cinco pacotes incompletos.
- O painel local passou em 1366, 390 e 320 px. A demonstração de dez estudos passou sem rede em 1366, 1024, 390 e 320 px. O painel de evidências passou com onze sessões em 1366, 820, 390 e 320 px.
- O manifesto `SHA256SUMS` cobre 344 arquivos do produto. Este diário de desenvolvimento fica fora do manifesto.
- O fluxo completo do painel passou nos seis cenários do teste de navegador com a roda instalada no Windows.
- No Linux em WSL2, a árvore exportada pelo Git passou na verificação do manifesto, na instalação isolada do wheel e na conferência dos dossiês com Python 3.13.12. Os dois comandos informaram a mesma versão.

No Windows, os 116 testes passaram em 480,912 segundos, sem falhas ou omissões. As seis reproduções estritas com Lean passaram e preservaram os identificadores e os recibos originais. O clone público gerou um ZIP idêntico ao original e passou na instalação isolada.

## Continuidade

Consulte o [roteiro de validação](docs/VALIDACAO.md) e o [roadmap](docs/ROADMAP.md). Continuam abertas a avaliação independente com uma mesa de pesquisa e a extensão da conferência por evento aos casos fora do modelo. Preserve as evidências atuais ao testar a próxima versão.
## 0.4.0a3 · AsOf Lab

Base 0.4.0a2 em f459a52. Kit extraído fora da árvore pública. A referência 0.4.0a1 passou em seis decisões ITR e 84 cenários. A suíte de controle da 0.4.0a2 passou com 116 testes, Lean e insumos autorizados do piloto.

O estudo e o recibo existentes são entradas imutáveis. O AsOf tem plano, identidade e relatório próprios. Um ITR local com fonte rastreável aceita inspeção; ausência de fonte congruente é inconclusiva. Um plano LTN integral verificado e ligado ao pai autoriza a grade finita após confirmação explícita; outra base ou pai trocado recusa.

A suíte nova cobre inspeção sem gravação, corte futuro, empate, confirmação, reserva, alteração de um centavo, cobertura parcial e custo. O painel passou nos dois fluxos e nos downloads. A projeção ITR coincide em seis decisões e a projeção LTN em 84 cenários.

### Entrega e evidências

- Base Windows 0.4.0a2: 116 testes em 511,052 s. Candidata: 116 regressões em 543,105 s e 8 controles AsOf. Lean 4.19.0 e insumos autorizados do piloto foram usados nas regressões.
- A reabertura do diário entre comandos revelou uma incompatibilidade de persistência. O plano AsOf passou a usar o tipo de objeto PLANO com contrato próprio. O diário registra ID do relatório, vínculo e cobertura. O relatório completo fica disponível em JSON. A CLI serializa o JSON em UTF-8.
- A roda final passou na instalação isolada em Windows e Linux via WSL2. No Windows, a CLI planejou, executou e reconferiu o relatório em três processos e o dossiê Ciclo reproduziu estritamente em Lean. No Linux, ITR e os 28 casos de Prêmio coincidiram integralmente com os relatórios Windows. A suíte integral foi executada no Windows.
- A demonstração histórica foi preservada byte a byte. O ZIP final passou em CRC e SHA-256 dos 361 itens do manifesto e reproduziu a inspeção local após extração. O pacote está em ../entregas-asof/Quantirect-0.4.0a3.zip e a roda em dist/.
- SHA-256 ZIP: `105a6003a19ca558e665f14aabf6df09e75b13c064da1f545dfa51e4f53b94bb`. SHA-256 wheel: `57e90c8751348ade5893e6cd3030da1013488faa85602bd7693b795b622fad08`.

A implementação está na branch local `desenvolvimento/asof-lab`. Os parâmetros e comandos estão em docs/ASOF_LAB.md. Os logs da campanha ficam em ../asof-trabalho/. A avaliação humana, as grades mais amplas e a verificação formal dos cenários permanecem no roadmap.
