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
