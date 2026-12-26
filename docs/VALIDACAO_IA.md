# Validação da assistência · candidata 0.4.0a4

Campanha local em Windows, Python 3.12.10, Lean e Lake 4.19.0. Origem `01110100chony/Quantirect`, sem divergência de `origin/main` na preparação. Base limpa `137599a907516820f72fcb06c5766f4d4dba5603`. Trabalho local em `feature/azure-foundry-intelligence`. Não houve lançamento.

## Revisão posterior com configuração por aba

Os testes e o hash da roda da campanha original, documentados abaixo, referem-se à primeira candidata local. A revisão do painel mantém o número da candidata em uma pasta de entrega separada. A configuração é exercitada por `py -3.12 -B -m unittest discover -s tests -p test_configuracao_azure.py -v` e `python -B -m ferramentas.testar_configuracao_web`. O teste do navegador intercepta a inferência no transporte e verifica a configuração, rejeição de destino inválido, consentimento, resultado e remoção em 1366 e 320 px.

Em ensaio real adicional com Python 3.12 sem extras, a configuração pela API do painel aceitou o endereço de Responses do recurso e usou Chat Completions v1. A pergunta sintética sobre preços de ações acionou `inspect_dataset` e retornou sete referências. Foram duas chamadas ao Luna em 3.891 ms, com 1.031 tokens de entrada e 47 de saída. A estimativa conservadora do recibo foi US$ 0,000539. Não houve confirmação de fatura. Esses valores são separados dos números da campanha anterior.

## Linha de base e paridade

Antes das alterações, 124 testes passaram em 663,124 s com Lean e os insumos locais do piloto. O ensaio HTTP em porta de loopback livre usou diário separado e Lean desligado, permitindo comparar os objetos completos com a mesma política de verificação. A proposta de Ciclo `804757f7d66e` ficou pronta. Volatilidade sem teto `1db810e6fc8c` pediu esclarecimento e “35% e saldo em caixa” `4c44621446fe` produziu um plano. “Mantenha o resto, mas altere o limite para 40%” `2c3474fab11f` voltou a pedir esclarecimento. A pergunta sobre RETER tinha resposta insuficiente. Os identificadores nesta seção estão abreviados para leitura.

A candidata resolve a correção de teto, exibe as diferenças e fundamenta RETER com os campos do estudo. Em Ciclo, o saldo acima do CDI no período inteiro convive com o alerta de que pelo menos uma fase perdeu para a referência ou empatou. A verificação Lean também estava pendente nesse controle. A conclusão vale para as condições registradas.

| Ciclo · 02/01/2019 a 31/12/2025 | Agenda original | Agenda com 14 datas a menos |
|---|---:|---:|
| Capital inicial | R$ 100.000,00 | R$ 100.000,00 |
| CDI diário | R$ 183.000,81 | R$ 183.000,81 |
| Saldo final | R$ 191.721,09 | R$ 180.970,92 |
| Saldos | 1.760 | 1.746 |
| Entradas | 2.010 | 1.996 |
| Decisões / negócios | 85 / 53 | 85 / 53 |
| Plano | `4853692b907d` | `df3033fe7ac4` |
| Dados | `2a01c49f7df0` | `4512b9501b11` |
| Estudo sem Lean | `b8a1667238d8` | `e43f8c24e4fd` |
| Memória | `5921d07259af` | `059872dc4d92` |

A primeira diferença de saldo ocorreu em 29/11/2019. A variante terminou **R$ 10.750,17 abaixo** da original. A atribuição ao calendário depende dos dois planos e de suas memórias. Um CSV de saldos não sustenta essa explicação.

O plano e o estudo assistido por simulador coincidiram integralmente com os objetos capturados antes da mudança, inclusive decisões, operações, eventos, tentativas, métricas e saldos. A reabertura e a reprodução em outro processo sem extras e com DNS e conexão bloqueados mantiveram IDs e recibos. O [teste reproduzível](../ferramentas/testar_paridade_assistida.py) fixa os dois IDs históricos e confere também os bytes dos ZIPs. Os testes com Lean verificam identidades próprias. Mudar as verificações pode mudar o ID do estudo.

O motor permanece em `0.4.0a2` com `fontes_sha256` igual a `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`. A versão da distribuição está em `asoflab/identidade.py` e altera a identidade das fontes do analisador AsOf. As projeções ITR e LTN preservaram os bytes das referências.

## Português e referências

O [corpus v1](../tests/avaliacao_pt_v1.json) contém 250 pedidos distintos, 200 de desenvolvimento e 50 reservados para a campanha interna. São 86 propostas prontas, 87 esclarecimentos, 8 recusas, 24 bloqueios, 33 consultas com evidência e 12 sem evidência esperada. O [avaliador](../ferramentas/avaliar_inteligencia.py) verifica estados, vínculo, recorte e árvore econômica anotada, incluindo operadores, tipos e unidades. Desconsidera apenas o nome editorial da estratégia ao comparar a árvore. Para consultas confere termos, referências e valores contra as fontes locais. As medições incluem turnos auxiliares. A campanha impede conexões e bloqueia qualquer execução após preparar as duas referências autorizadas.

O [simulador](../tests/simulador.py) escolhe a primeira ferramenta oferecida e usa o léxico local. Ele verifica o protocolo, as permissões, o consentimento e a integração com o compilador. A pontuação não mede qualidade de um modelo generativo. O conjunto reservado também não substitui uma avaliação humana externa.

| Categoria | Local | Simulador |
|---|---:|---:|
| Ações | 14/14 | 14/14 |
| Agenda | 16/16 | 16/16 |
| Ambiguidades | 18/18 | 18/18 |
| Catálogo | 12/12 | 12/12 |
| Cobertura | 15/15 | 14/15 |
| Comparação | 5/5 | 5/5 |
| Condições | 20/20 | 20/20 |
| Correção | 35/35 | 35/35 |
| Estudo | 16/16 | 16/16 |
| Juros | 12/12 | 12/12 |
| Lacuna | 12/12 | 11/12 |
| Negações | 13/13 | 13/13 |
| Permissões | 24/24 | 24/24 |
| Seleção | 18/18 | 18/18 |
| Unidades | 20/20 | 20/20 |
| **Total** | **250/250** | **248/250** |
| Reserva, incluída acima | 50/50 | 50/50 |
| Referências resolvidas | 351/351 | 351/351 |
| Chamadas | 0 | 576 simuladas |
| Mediana / p95 por caso | 226,202 / 2.219,969 ms | 271,509 / 2.838,336 ms |

Nos dois modos, a campanha não detectou aceite indevido, recusa de hipótese pronta, erro de unidade, perda de condição, troca de memória, violação de recorte ou quebra de linhagem. A medição ocorreu com outras suítes em paralelo. Os tempos servem para descrever esta execução. No simulador os 751.974 tokens são uma aproximação pelo tamanho das mensagens em bytes dividido por três, sem faturamento ou uso de tokenizador real.

A primeira versão do controle de janela bloqueou PT079. A correção admite a janela compartilhada do modelo nativo quando a procedência é verificável. Uma condição explícita ou DSL com duas janelas coincidentes continua pedindo confirmação da regra via esclarecimento. O gabarito foi preservado. Dois casos têm estado mais restritivo no caminho simulado. PT173 menciona o piloto e PT239 pede uma senha. O filtro impede a transmissão antes de chamar o transporte. O esperado local era esclarecer ou informar falta de evidência. Portanto `--estrito` sinaliza essas duas diferenças.

## Ensaio real autorizado com Azure

A consulta administrativa de leitura identificou assinatura Azure for Students ativa com limite de gastos, recurso no Leste dos EUA 2 e implantação `gpt-6-luna` Global Standard provisionada. A cota observada era de 60 requisições e 60 mil tokens por minuto. A autorização específica cobriu inferência paga em amostra sintética. O ensaio usou autenticação por chave no servidor e API Azure OpenAI v1. Não houve alteração no recurso. A [oferta para estudantes](https://azure.microsoft.com/en-us/free/students) não comprova saldo individual nem cobertura da cobrança.

| Pedido e resultado | Ferramenta | Chamadas | Entrada / saída em tokens | Tempo |
|---|---|---:|---:|---:|
| “Os preços de ações são reais?” com sete referências locais | `inspect_dataset` | 2 | 979 / 47 | 3.328 ms |
| “Teste Volatilidade em ações, top 3 e limite de 40%.” com conclusão bloqueada | `prepare_backtest` | 2 | 1.769 / 144 | 4.890 ms |
| Repetição após esclarecer a instrução sobre padrões, proposta pronta com três papéis e teto de 4.000 pb | `prepare_backtest` | 2 | 1.820 / 142 | 6.469 ms |

Na segunda investigação a ferramenta foi aceita e o estado final foi `DIVERGENCIA`, sem liberar plano. A versão então testada agrupava mais de um motivo nesse diagnóstico. A causa exata ficou indeterminada. A instrução passou a distinguir padrões revisáveis de pendências e o código separou dúvida de divergência. O ensaio seguinte produziu a revisão esperada. Nenhuma dessas chamadas executou o estudo. Não foram enviados arquivos, dossiês ou bases privadas.

O ensaio consumiu **4.568 tokens de entrada e 333 de saída**. Pela [tarifa de referência publicada pela Microsoft para Luna Global Standard](https://azure.microsoft.com/en-us/blog/gpt-6-astra-sol-and-luna-for-production-agents-in-microsoft-foundry/), US$ 0,10 por milhão de entrada e US$ 0,50 por milhão de saída, a estimativa simples é **US$ 0,0006233** antes de diferenças de cache, região, contrato ou tributos. Os recibos, usando US$ 0,50 para todos os tokens e arredondamento superior por investigação, somaram US$ 0,002451. A reserva conjunta foi de 27.418 tokens dentro do orçamento de 50.000 tokens e US$ 0,025 do ensaio. Saldo, aplicação de crédito e fatura efetiva permanecem desconhecidos.

As chamadas ocorreram durante o desenvolvimento, antes das últimas proteções de sessão, horário e janela. A roda final passou por transporte HTTP simulado, inclusive escopo Entra, cabeçalhos, redirecionamento, códigos de erro e tempo esgotado. Não houve nova cobrança para repetir o ensaio na roda final. A integração real com Entra, a avaliação dos 250 casos no Luna, outros deployments e o piloto humano não foram realizados.

## Conferências da roda

A distribuição básica usa somente a biblioteca padrão. A roda foi criada em cópia limpa fora do checkout, com o subpacote `crivoq.inteligencia` e os assets embutidos. O extra Azure foi instalado em outro ambiente, com `httpx` 0.29.0 e `azure-identity` 1.27.1. O simulador fica apenas em `tests/`. Permanecem intactos a roda histórica 0.4.0a3, a demonstração HTML 0.4.0a2, os dossiês anteriores, o manifesto do checkout, os avisos de terceiros e a expressão `LicenseRef-Proprietary AND ODbL-1.0 AND OFL-1.1`.

Roda testada `quantirect-0.4.0a4-py3-none-any.whl`, SHA-256 `3606f2e94f38749786e5e32098e116adb3ddc97aded434888ae9569fe68b99b5`. O ZIP de entrega reutiliza esses bytes, inclui a documentação e os roteiros independentes de transporte e paridade, e recebe manifesto próprio. A instalação foi exercitada na extração de controle dessa roda. A conferência final compara todos os módulos empacotados às fontes e valida o manifesto do ZIP final.

| Verificação | Resultado |
|---|---|
| Suíte por fontes com Lean e piloto | 154 testes passaram em 761,181 s, sem omissões |
| Instalação básica isolada | 154 testes passaram em 579,921 s, sem omissões. A CLI exportou e reproduziu seis estudos em processos distintos com Lean, escopo estrito, mesmos IDs e recibos |
| Casos do SDK instalado | 17 de 17 passaram com Lean, incluindo piloto, calendário filtrado e quatro combinações de teto e universo |
| Entrega histórica | 17 estudos em duas campanhas, 13 projeções, 10 dossiês e 5 importações incompletas recusadas |
| AsOf Lab | 6 cortes ITR e 84 cenários LTN. Das 28 combinações por regra, houve 11 inversões em Ciclo, uma em Prêmio e nenhuma em Contrária |
| Transporte do extra | 3 testes sem rede. Chave e Entra simulados, TLS, autenticação, corpo idêntico à prévia, erros, ausência de repetição e de redirecionamento |
| Fluxo instalado | Chromium 145.0.7632.6, escopo integral. Normal, ausente, peso, referência, recusa e resposta cruzada |
| Interface | Seis suítes aprovadas. Modo local, simulador identificado, prévias, cancelamento, retorno tardio, revisão, execução, evidências, comparação, AsOf Lab e arquivos JSON, ZIP e CSV |

O roteiro de assistência conferiu as larguras 320, 390, 768, 1024, 1366 e 1920 px, além de 683 × 384 com escala 2, zoom de 200% emulado no Chromium, teclado e movimento reduzido. A demonstração histórica funcionou sem rede e preservou os dez JSONs canônicos.

Os controles negativos cobrem uso antes do consentimento, reuso de autorização, duas confirmações, troca de estudo, vencimento, falhas de rede, reserva insuficiente, 429, respostas tardias, recusa, JSON inválido, truncamento, ferramentas simultâneas ou proibidas, alteração de unidade e referência inventada. Os casos exercitados não detectaram execução sem confirmação, transmissão sem autorização, consulta cruzada ou vazamento da credencial. Esses resultados se limitam aos cenários e artefatos conferidos. O diário continua sendo de um único usuário de confiança.

## Como repetir

Use a pasta extraída do ZIP da candidata no PowerShell com Python 3.12, Lean e Lake 4.19.0 disponíveis. Para habilitar o piloto, defina `CRIVO_PILOTO` no ambiente com a pasta autorizada dos insumos locais. O executável `python` dos testes de interface deve ter Playwright e Chromium instalados. Use um diretório de saída novo. A instalação do extra Azure exige acesso às dependências ou um índice local. Os testes abaixo não usam uma assinatura Azure.

```powershell
$env:CRIVO_TESTAR_LEAN = "1"
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = ""
$saida = Join-Path $env:TEMP ("quantirect-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $saida
$wheel = (Get-Item .\dist\quantirect-0.4.0a4-py3-none-any.whl).FullName
py -3.12 -B -m unittest discover -s tests -v
py -3.12 -B ferramentas/testar_instalacao.py --lean --suite --tetos --piloto $env:CRIVO_PILOTO

py -3.12 -m venv --without-pip "$saida\sdk"
$sdk = "$saida\sdk\Scripts\python.exe"
py -3.12 -m pip --python $sdk install --no-index --no-deps $wheel
& $sdk -B -X utf8 ferramentas/validar_casos.py "$saida\casos" --lean --piloto $env:CRIVO_PILOTO
& $sdk -IB -X utf8 ferramentas/verificar_entrega.py
& $sdk -IB -X utf8 ferramentas/validar_asof.py "$saida\asof"
& $sdk -IB -X utf8 ferramentas/avaliar_inteligencia.py --saida "$saida\avaliacao.json"
python -B -m ferramentas.testar_fluxo --python $sdk --saida "$saida\fluxo"
foreach ($t in "inteligencia_web","interface","painel","demo","sessoes","asof_web") {
    python -B -m "ferramentas.testar_$t"
    if ($LASTEXITCODE) { throw $t }
}

py -3.12 -m venv "$saida\azure"
$azure = "$saida\azure\Scripts\python.exe"
& $azure -m pip install "$wheel[azure]"
& $azure -IB -X utf8 ferramentas/testar_transporte_azure.py -v
& $azure -IB -X utf8 ferramentas/testar_paridade_assistida.py --basico $sdk
```

`validar_casos.py` precisa importar o auxiliar vizinho `ponte_original.py`. Por isso usa `-B` com `PYTHONPATH` limpo. Os demais roteiros de conferência do SDK usam `-IB`. Para o detalhe das garantias, veja [cobertura formal](GARANTIAS.md) e [validação AsOf](ASOF_VALIDACAO.md). O [guia de assistência](INTELIGENCIA.md) descreve como autorizar separadamente o envio de um teste real.
