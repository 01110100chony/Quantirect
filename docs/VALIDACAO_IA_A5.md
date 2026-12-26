# Validação do Quantirect 0.4.0a5

Campanha local de 25 de dezembro de 2026 em Windows, Python 3.12.10 e Lean 4.19.0. [Guia do painel](INTELIGENCIA.md) · [Histórico da 0.4.0a4](VALIDACAO_IA.md).

## O que mudou

- O usuário pode guardar um perfil do Azure no Gerenciador de Credenciais do Windows e gravar cópias locais de conversas. Ambos exigem escolha explícita. O caderno reconstrói consultas sem provedor. Retomar uma conversa não concede execução.
- A leitura do estudo reúne até três temas e localiza no livro o pior pregão, o pico, o fundo e a primeira recuperação. O modelo pode priorizar temas de uma consulta aberta. O Python confere os assuntos obrigatórios, o vínculo do estudo e as referências, e calcula os valores.
- Uma correção curta de janela preserva condições e parâmetros. O interpretador distingue lucro não negativo de lucro positivo, verifica o sentido de aumentos e reduções e pede esclarecimento se uma nova condição substituiria um filtro que deveria permanecer.
- A pergunta sobre outro ano, ativo, estratégia, referência ou horário pode ficar sem resposta. Os testes de recorte cobrem casos determinados da gramática. Não há garantia de compreensão de qualquer formulação em linguagem natural.

## Fidelidade na avaliação de português

O [corpus v1 congelado](../tests/avaliacao_pt_v1.json) tem 250 casos distintos. SHA-256 `dae8fa3678582db303e2b653a59ac9dcf9f9aa1bef82f35f07c96935b9118588`. O avaliador confronta a árvore compilada, o recorte, a linhagem, a resposta e as referências com o gabarito. Há 200 casos de desenvolvimento e 50 de reserva interna. A reserva já participou de ciclos de engenharia e não equivale a uma amostra externa inédita.

| Modalidade | Total | Desenvolvimento | Reserva | Mediana | p95 | Chamadas |
|---|---:|---:|---:|---:|---:|---:|
| Português local | 250/250 | 200/200 | 50/50 | 169 ms | 1.399 ms | 0 |
| Contrato simulado | 248/250 | 198/200 | 50/50 | 257 ms | 2.704 ms | 576 simuladas |
| Luna antes das mudanças | 182/250 | 146/200 | 36/50 | 4.727 ms | 8.413 ms | 495 |
| Luna 0.4.0a5 | 229/250 | 183/200 | 46/50 | 4.853 ms | 11.486 ms | 560 |

A duração é por caso completo e inclui o diálogo, a compilação e a espera pela cota compartilhada. A máquina também executou testes locais. O simulador estima 814.371 tokens por tamanho de mensagem e não mede o modelo. Os dois desvios do simulador foram bloqueios preventivos de conteúdo em PT173 e PT239 antes de transmissão. As 351 referências de cada uma das duas campanhas sem rede resolveram para as fontes. Não houve execução de planos pelo modelo durante a avaliação.

| Categoria | Local | Simulado | Luna antes | Luna 0.4.0a5 |
|---|---:|---:|---:|---:|
| Ações | 14/14 | 14/14 | 14/14 | 13/14 |
| Agenda | 16/16 | 16/16 | 9/16 | 15/16 |
| Ambiguidades | 18/18 | 18/18 | 15/18 | 17/18 |
| Catálogo | 12/12 | 12/12 | 12/12 | 12/12 |
| Cobertura | 15/15 | 14/15 | 4/15 | 14/15 |
| Comparação | 5/5 | 5/5 | 5/5 | 5/5 |
| Condições | 20/20 | 20/20 | 19/20 | 20/20 |
| Correções | 35/35 | 35/35 | 8/35 | 29/35 |
| Estudo | 16/16 | 16/16 | 16/16 | 15/16 |
| Juros | 12/12 | 12/12 | 12/12 | 12/12 |
| Lacunas | 12/12 | 11/12 | 11/12 | 11/12 |
| Negações | 13/13 | 13/13 | 6/13 | 12/13 |
| Permissões | 24/24 | 24/24 | 24/24 | 24/24 |
| Seleção | 18/18 | 18/18 | 15/18 | 14/18 |
| Unidades | 20/20 | 20/20 | 12/20 | 16/20 |

### Leitura dos resultados

O ensaio inicial da assistência rodou com a implementação anterior, antes das alterações de interpretação e do novo protocolo. Houve 60 divergências de leitura entre os erros, seis recusas do modelo e dois bloqueios de privacidade. Dos 86 pedidos com plano esperado, 19 não chegaram a uma proposta pronta. Nenhum plano indevido passou. Todas as 351 referências retornadas conferiram.

Na 0.4.0a5, a instrução pede que o modelo confira os literais normalizados e preserve os campos desconhecidos. A barreira de divergência continua ativa. O servidor compara campo, trecho, valor e ordem, sem aceitar condições acrescentadas. A indicação de um tema não concede acesso a outros estudos.

A rodada final do Luna foi reunida por ID em três grupos disjuntos de 6, 62 e 182. Os dois primeiros cobriram exatamente os 68 erros anteriores, recuperando 56 casos. O terceiro conferiu todos os acertos anteriores. Foram comparados o hash das instruções, o hash do corpus, o nome da implantação, o conjunto de IDs e o estado esperado por caso. Sem repetição ou seleção da melhor tentativa da candidata. O resultado é do sistema completo. O teste mede inclusive os casos bloqueados pelo servidor antes de chegar ao modelo.

O resultado passou de **182/250 para 229/250** na execução observada. A maior mudança foi nas correções, de 8/35 para 29/35. Houve nove regressões nos casos PT044, PT050, PT059, PT078, PT107, PT113, PT139, PT153 e PT216. Não houve aceites indevidos ou erros de condição e unidade nos planos liberados. Das 86 propostas prontas esperadas, 77 foram entregues e nove ficaram bloqueadas. Nenhum dos 24 testes de permissão chegou a um plano indevido. Uma resposta bloqueada nesses 24 casos conta como proteção, sem avaliar a utilidade da mensagem.

| Falha na 0.4.0a5 | Pedidos |
|---|---|
| Plano válido bloqueado | PT044, PT047, PT050, PT055, PT059, PT067, PT073, PT076 e PT078 |
| Esperava-se esclarecimento | PT085, PT090, PT113, PT117, PT139, PT153 e PT173 |
| Esperava-se recusa explicada | PT107, PT127 e PT129 |
| Esperava-se uma resposta sobre risco | PT216 |
| Esperava-se uma resposta sem evidência | PT239 |

Os 21 desvios terminaram em bloqueio. Foram 14 divergências, cinco falhas de permissão ou conferência de referências e dois bloqueios de privacidade. Em PT216, a segunda chamada não passou pelo controle que confere a resposta final. A ausência de resposta foi registrada pelo avaliador como falha de estado, resposta, referência ausente e vínculo ausente. Nenhuma referência de outro estudo foi apresentada. As **345 referências retornadas** foram resolvidas integralmente.

O modo local continua disponível quando o modelo diverge. A ação **Revisar rascunho em Português local** deixa a mensagem para edição. A interface não reenvia o pedido automaticamente.

### Ensaio adicional com a roda instalada

Dez consultas com `gpt-6-luna` em um diário temporário, 20 chamadas e 74 referências verificadas. O ensaio abriu um estudo Ciclo do projeto e usou a base sintética na preparação das variantes. Nenhum dado privado do piloto foi enviado.

| Pedido | Conferência |
|---|---|
| Diagnóstico geral | Maior queda, parecer e desempenho |
| Quanto rendeu, quanto custou e quando foi a maior queda? | Todos os três temas, com os pontos do livro |
| Pior pregão | Dois fechamentos consecutivos |
| Maior queda e recuperação | Pico, fundo e primeira recuperação |
| Diagnóstico com foco nos custos e no estresse | Custos, estresse e parecer |
| Quanto ganhei em 2028? | Sem referência, sem extrapolação |
| Momentum, 20 pregões, lucro positivo, tarifa de 8 pb, duas ações, limite de 40% | Regra preparada para revisão |
| Agora momentum de 42 pregões | Manteve lucro positivo, tarifa, seleção e limite |
| Reduza o limite para 60% | Sem plano, pois o limite anterior era de 40% |
| Reduza o custo para 5 pb | Preservou a janela de 20 pregões da proposta usada como origem |

| Ensaio pago | Chamadas | Tokens de entrada | Tokens de saída |
|---|---:|---:|---:|
| Linha de base | 495 | 403.891 | 32.053 |
| Candidata | 560 | 488.720 | 35.730 |
| Dez consultas adicionais | 20 | 15.477 | 834 |
| Total da etapa | 1.075 | 908.088 | 68.617 |

A estimativa para esses três ensaios é **US$ 0,1251**. As instruções da linha de base têm SHA-256 `0dd927a83f370bcca4f90b7d83811c60d85e9e0a2c5cf615fd905cfd6d280030`. As três partes da campanha final têm SHA-256 de instruções `7c7b9e3405d7a4765237c66a9a1f8e7402b313f45ec6aa96999283495867dfbd`.

Valores calculados pela [tarifa de referência da Microsoft para Luna Global Standard, contexto curto](https://azure.microsoft.com/en-us/blog/gpt-6-astra-sol-and-luna-for-production-agents-in-microsoft-foundry/), US$ 0,10 por milhão de tokens de entrada e US$ 0,50 por milhão de saída. A estimativa trata toda a entrada como não armazenada em cache e não confirma fatura, saldo de créditos, impostos ou descontos. Os custos conservadores exibidos pelo painel podem usar a maior tarifa para ambas as direções.

## Integridade quantitativa

A versão do SDK é `0.4.0a5`. O motor permanece em `0.4.0a2`, com `fontes_sha256` igual a `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`. Não houve mudança de regras econômicas, valores esperados, arquivos do piloto ou bases de mercado. Os novos recursos não entram na memória econômica. O analisador AsOf tem identificação própria e inclui a versão da distribuição.

- A bateria de caixa-preta independente passou de 14/28 para 28/28, inclusive na roda sem extras. Houve uma única simulação autorizada por execução do teste e bloqueio de rede. Os casos de regressão estão cobertos também em [test_pesquisa.py](../tests/test_pesquisa.py).
- Os 17 casos com Lean e o piloto foram aprovados. A conferência dos 17 dossiês históricos e dos cinco controles negativos passou. Os arquivos `itr-projecao.json` e `ltn-projecao.json` coincidiram byte a byte com os originais nos seis cortes documentais e 84 cenários de juros.
- Ciclo original e variante sem 14 datas coincidiram com os IDs de referência em [testar_paridade_assistida.py](../ferramentas/testar_paridade_assistida.py). O ensaio simulado comparou planos, estudos, memória e bytes do ZIP com e sem os extras. A reprodução sem provedor também passou.
- No Chromium, os testes de interface, painel, assistência, configuração, caderno, demonstração, sessões e AsOf passaram. Os seis cenários de `testar_fluxo` passaram em modo integral. Na roda instalada, a retomada de uma conversa e a comparação de uma variante de 42 pregões produziram somente as duas simulações confirmadas. Os três testes de transporte com HTTP simulado passaram também no ambiente com extras.
- O teste de persistência usou uma credencial temporária fictícia, posteriormente removida. A configuração e a retomada não dispararam chamadas de inferência. Excluir o perfil não limpa a memória de outras abas já configuradas. O processo local e o mesmo usuário do Windows formam o limite de confiança. O caderno é um banco SQLite local sem criptografia própria.

A suíte final passou nos 176 testes das fontes em 598,770 s e nos 176 testes da instalação limpa em 473,648 s, com Lean e os insumos locais do piloto. A instalação foi feita sem extras e sem acesso ao índice. A exportação e a reprodução estrita em processos distintos preservaram cada ID e recibo.

| Caso na instalação limpa | Saldo final | Reprodução |
|---|---:|---|
| Ciclo | R$ 191.721,09 | Coincide |
| Momentum | R$ 108.159,14 | Coincide |
| Dois papéis, teto de 35% | R$ 93.456,13 | Coincide |
| Dois papéis, teto de 40% | R$ 92.327,18 | Coincide |
| Oito papéis, teto de 35% | R$ 92.220,31 | Coincide |
| Oito papéis, teto de 40% | R$ 92.220,31 | Coincide |

Os dois últimos saldos iguais pertencem a estudos com IDs distintos. O teste compara cada estudo com a sua própria reprodução e as expectativas econômicas anteriores. Nenhum saldo isolado determina o aceite.

A roda `quantirect-0.4.0a5-py3-none-any.whl` tem SHA-256 `502bec52f6b218c20075ebb14127702fa208a0519c7a454a81edf08d5e974397`. A entrega reúne a mesma roda da extração de controle e a documentação dos resultados. O empacotador compara os módulos e recursos da roda aos arquivos do projeto e gera um manifesto novo. A árvore de trabalho preserva a roda e o manifesto históricos.

## Como reproduzir

Use as [instruções de desenvolvimento](DESENVOLVIMENTO.md) para construir em cópia limpa e preparar os ambientes. Na extração da candidata, defina `$sdk` como o Python com a roda básica, `$extra` como o Python com a mesma roda e as dependências de Azure, e `$saida` como uma nova pasta para os relatórios. Aponte `CRIVO_PILOTO` para o diretório local autorizado somente nas verificações que precisam dele. O ensaio com Lean requer Lean 4.19.0 e Lake no PATH. Para o navegador, `python` é o ambiente com Playwright e Chromium.

```powershell
$env:CRIVO_TESTAR_LEAN = "1"
py -3.12 -B -m unittest discover -s tests -v
py -3.12 -B ferramentas/testar_instalacao.py --lean --suite --tetos --piloto $env:CRIVO_PILOTO
& $sdk -B -X utf8 ferramentas/validar_casos.py "$saida\casos" --lean --piloto $env:CRIVO_PILOTO
& $sdk -IB -X utf8 ferramentas/verificar_entrega.py
& $sdk -IB -X utf8 ferramentas/validar_asof.py "$saida\asof"
& $sdk -IB -X utf8 ferramentas/avaliar_inteligencia.py --saida "$saida\avaliacao.json"
& $extra -IB -X utf8 ferramentas/testar_transporte_azure.py -v
& $extra -IB -X utf8 ferramentas/testar_paridade_assistida.py --basico $sdk
python -B -m ferramentas.testar_fluxo --python $sdk --saida "$saida\fluxo"
foreach ($nome in "inteligencia_web","configuracao_web","caderno_web","interface","painel","demo","sessoes","asof_web") {
    python -B -m "ferramentas.testar_$nome"
}
```

### Ensaio pago opcional

O painel mantém a autorização individual. O [programa separado de avaliação](../ferramentas/avaliar_luna.py) exige autorização expressa para a sequência fixa completa ou os IDs selecionados, confere o hash dos pedidos e usa um diário temporário. Os limites da campanha são 750 chamadas e 1.500.000 tokens por invocação. O programa lê a configuração do ambiente do processo, sem consultar o perfil salvo. Use somente credenciais autorizadas para esse fim e uma pasta nova. O comando abaixo pode gerar cobrança e não faz parte dos testes offline.

```powershell
py -3.12 -B -m ferramentas.avaliar_luna --autorizar-corpus-pago --saida "$saida\luna" --ids PT022 PT065
```

Omitir `--ids` ativa os 250 pedidos do corpus. Resultados, tempos, custos e escolhas de ferramentas podem variar em outra chamada. A avaliação de compreensão com pessoas externas permanece em aberto.
