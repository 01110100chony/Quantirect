# Quantirect

[![License: All Rights Reserved](docs/imagens/license.svg)](LICENSE)

**Uma estratégia rendeu 91,72% em uma simulação. Isso é bom?**

Com o Quantirect, você escreve uma regra de investimento em português e vê o que teria acontecido se a tivesse seguido no mercado brasileiro. Depois, pode mudar uma condição, comparar os resultados e voltar ao dia em que as duas histórias começaram a divergir.

[Baixar a demonstração offline](https://github.com/01110100chony/Quantirect/raw/refs/heads/main/Quantirect-0.4.0a2.html) · [Rodar no computador](#como-experimentar) · [Explorar as telas](#por-dentro-do-quantirect) · [Guia de pesquisa](docs/GUIA.md)

![Quantirect em uso. A serra reage ao cursor, o pesquisador escolhe uma hipótese, revisa o plano, confirma a simulação e explora o gráfico.](docs/imagens/quantirect.gif)

*Gravação do painel local, com trechos de espera abreviados. [Ver a sequência em imagens estáticas](#por-dentro-do-quantirect).*

O exemplo, as imagens e a demonstração usam dados da [base de preços e taxas](integracao/Crivo/data/), disponível sob a [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [Fontes e créditos](NOTICE.md).

## O que 14 dias mudaram

Imagine que você começou 2019 com **R$ 100 mil**. A cada 21 dias de negociação, você olha para os juros. Se a taxa caiu pelo menos 0,10 ponto percentual nesse intervalo e está abaixo da média dos últimos 42 dias de negociação, sua regra manda aplicar 60% do dinheiro em títulos públicos de taxa fixa, as LTNs. O restante acompanha o CDI, uma referência de rendimento usada no Brasil.

Na simulação histórica chamada **Ciclo**, você chegaria ao fim de 2025 com **R$ 191.721,09**. Acompanhando apenas o CDI, terminaria com R$ 183.000,81.

![A carteira de Ciclo e o CDI entre 2019 e 2025. A estratégia termina à frente, mas o parecer pede cautela.](docs/imagens/03-resultado.png)

Agora vem a pergunta que muda a leitura do gráfico. **E se a regra tivesse observado os juros e tomado decisões em datas um pouco diferentes?**

Retiramos 14 datas do calendário da estratégia e mantivemos o CDI diário. Isso mudou os dias em que a regra podia comprar ou vender.

| Mesma regra, mesmo capital inicial | Valor final | Retorno acumulado | Diferença para o CDI |
|---|---:|---:|---:|
| Calendário completo | R$ 191.721,09 | +91,72% | 8,72 pontos percentuais acima |
| Calendário com 14 datas a menos | R$ 180.970,92 | +80,97% | 2,03 pontos percentuais abaixo |

A carteira terminou com **R$ 10.750,17 a menos**. Ainda houve ganho, mas a vantagem sobre o CDI desapareceu. É por isso que você vê **RETER** na tela. A hipótese precisa de mais investigação antes de servir de base para uma decisão.

![Comparação das duas curvas com o impacto final e a primeira diferença de patrimônio destacada em 29 de novembro de 2019.](docs/imagens/05-comparacao.png)

## Por que naquele dia?

A primeira diferença foi de apenas **R$ 12,88**. Para investigar, selecione **Investigar em A** e pergunte na conversa.

> Por que em 29/11/2019?

O Quantirect abre o registro da operação. A taxa de 6,27% foi observada no dia 27 e ficou disponível no dia 28, segundo a convenção da base. No dia 29, a regra vendeu os títulos. A carteira fechou com R$ 108.067,95 em caixa.

![Livro de operações com a venda, o saldo de caixa e as datas de observação, disponibilidade e decisão.](docs/imagens/06-livro.png)

Essa sequência importa. Uma simulação pode parecer excelente se usar uma informação que só seria publicada depois da compra. O [AsOf Lab](docs/ASOF_LAB.md) permite investigar o que já se sabia em determinada data e testar outros calendários.

## Como experimentar

**Para explorar sem instalar nada**, [baixe o HTML da demonstração](https://github.com/01110100chony/Quantirect/raw/refs/heads/main/Quantirect-0.4.0a2.html) e abra o arquivo no navegador. Ele funciona sem internet e traz dez estudos prontos. Comece em **Comparar calendários** para conferir o exemplo acima. O nome do arquivo preserva a versão dos estudos, 0.4.0a2.

**Para testar sua própria ideia**, [baixe o projeto](https://github.com/01110100chony/Quantirect/archive/refs/heads/main.zip), extraia a pasta e use Python 3.11 ou superior. No Windows, abra `Iniciar-Windows.cmd`. Pelo terminal, rode na pasta do projeto

```sh
python -m quantirect painel
```

Com o Azure ativo, experimente **Covariância?** e depois **E se for negativa?**. Para pesquisar, escreva **Pesquise no Ipea sobre índice de Sharpe** ou **Pesquise artigos sobre portfolio covariance**. Escolha entre Ipea, Crossref, arXiv e Wikipédia, confira o termo público e revise os trechos antes de enviá-los ao Luna. A conversa é educativa. Os resultados de estudos continuam vinculados à memória do cálculo local. [Como pesquisar](docs/INTELIGENCIA.md#pesquisar-um-conceito).

Você também pode começar com uma dúvida. Pergunte **O que é momentum?**, depois **Como se calcula?** e **Como testo isso?**. O botão **Editar hipótese** coloca um exemplo no campo de texto. Confira a janela e envie quando quiser revisar o plano. [Conversa e limites](docs/INTELIGENCIA.md#conversar-antes-de-simular).

1. Escolha uma sugestão ou escreva uma regra. Experimente *Teste Ciclo em LTN com alvo de 60% e limite de 70%.*
2. Confira o que o sistema entendeu, a origem dos dados, as datas e os custos. Use **Confirmar e simular** quando o plano estiver certo.
3. Em **Resultado**, escolha **Testar outra agenda** e confirme o novo plano. O primeiro estudo fica guardado para comparação.

O painel roda no seu computador e dispensa chave de IA. Ele entende um conjunto definido de instruções em português. Quando falta uma escolha, como o limite por ação, pode pedir esclarecimento. O motor calcula os resultados com regras determinísticas.

### Comparar dois ativos

Escreva **Qual a correlação entre PETR4 e VALE3?** em uma conversa nova. Revise as duas consultas à brapi. O painel mostra os fechamentos na mesma escala, as quedas máximas, a volatilidade, a covariância e a correlação dos retornos. É possível baixar as séries em CSV.

Em **Mercado brasileiro → Radar local**, filtre por emissor, cobertura e volume financeiro mínimo. Escolha dois códigos do seu histórico para comparar. A seleção pode virar uma hipótese editável no modo local. [Como ler o radar e o gráfico](docs/RADAR.md).

### Consultar um ativo ou indicador

Abra **Mercado brasileiro** ou escreva **Mostre o gráfico de PETR4** em uma nova conversa. Há quatro ações, Meta Selic, CDI, IPCA e dólar. Confira a fonte e autorize a consulta. O painel também funciona sem Azure. Os gráficos públicos são descritivos e ficam fora das simulações.

Para pesquisar no seu histórico, use `python -m quantirect painel --mercado "PASTA"` e selecione **Histórico local**. Consulte preços, volumes e documentos disponíveis na data escolhida. Use **Preparar hipótese** para testar sua seleção. [Guia de mercado e limites da base](docs/MERCADO.md).

### Ações com dados históricos

Com os [três originais locais de maio de 2024](docs/DADOS.md#piloto-b3cvm), abra o painel com `python -m quantirect painel --piloto "PASTA"`. Clique em **Ações B3 · dados reais**, confira os avisos e escolha **Editar exemplo**. A conversa do piloto usa somente o computador local. O ZIP de distribuição não inclui os arquivos de mercado.

O recorte cobre ABEV3, PETR4, VALE3 e WEGE3 em 21 pregões, com preços brutos e sem proventos. A amostra é curta e cobre apenas esses quatro códigos. A opção **Nova hipótese** mantém a base sintética de ações. [Como simular e reproduzir](docs/PRIMEIROS_PASSOS.md#ações-históricas-da-b3).

### Usar um notebook ou cliente MCP

Abra **Integrações → Novo acesso** e escolha quais estudos compartilhar. O cliente pode propor uma hipótese, consultar resultados, comparar estudos e solicitar uma reprodução. Confira o pedido no painel antes de aprovar. A [API Python assíncrona e o servidor MCP local](docs/INTEGRACOES.md) usam a mesma autorização temporária e dispensam o Azure.

## Por dentro do Quantirect

| [Formule a hipótese](docs/imagens/01-abertura.png) | [Revise o plano](docs/imagens/02-plano.png) |
|:---:|:---:|
| ![Abertura com a serra e exemplos de hipóteses](docs/imagens/01-abertura.png) | ![Plano com capital, datas, custos e confirmação](docs/imagens/02-plano.png) |
| [Pergunte sobre uma operação](docs/imagens/07-pergunta.png) | [Desafie a estratégia](docs/imagens/09-adversario.png) |
| ![Conversa sobre a venda de 29 de novembro](docs/imagens/07-pergunta.png) | ![Testes de sensibilidade a custos e calendário na aba Adversário](docs/imagens/09-adversario.png) |

[Revisão de uma variante](docs/imagens/04-variante.png) · [Trilha de evidências](docs/imagens/08-prova.png) · [Decisões de interface](DESIGN.md)

## Até onde confiar no resultado?

O Quantirect guarda a regra, os dados usados e o registro das operações. Você pode exportar o estudo para outra pessoa repetir a simulação e conferir onde os resultados coincidem ou divergem. O Lean 4 pode verificar propriedades específicas do cálculo. A [documentação das garantias](docs/GARANTIAS.md) explica o alcance dessas verificações.

**Candidata 0.6.1 · alfa de pesquisa.** Há exemplos históricos, fictícios e mistos, identificados no painel. A base padrão de ações é fictícia. O exemplo de resultados trimestrais combina documentos reais e preços simulados. O Quantirect não envia ordens nem prevê retornos. A avaliação com usuários externos segue em aberto.

O painel começa em **Português local**. Você pode perguntar de onde vêm os preços, corrigir uma condição ou abrir a evidência de uma resposta. Para usar a [assistência opcional do Foundry](docs/INTELIGENCIA.md), clique em **Configurar Azure** no topo. Cada envio pede sua autorização.

Na conversa do Ciclo, escolha **Pregão da queda** e envie a pergunta. Abra o livro na data do fundo ou pergunte “E quanto demorou para recuperar?”. O botão **Editar variante de tarifa** preenche uma mudança para você revisar. [Resultados e limites da a8](docs/VALIDACAO_A8.md).

**Conversas salvas** permite retomar uma pesquisa neste computador. A [A9](docs/VALIDACAO_A9.md) preserva o tema da conversa retomada e protege o rascunho ao revisar um plano. No Windows, você pode [guardar o perfil do Azure](docs/INTELIGENCIA.md#usar-o-mesmo-perfil-depois-de-fechar-o-painel) para reutilizá-lo depois.

## Para quem quer ir mais fundo

- **Pesquisa** — [Origem dos dados](docs/DADOS.md) · [Estudos reproduzíveis](exemplos/dossies/) · [Medições de 11 sessões](evidencias/Sessoes.html) · [Piloto](docs/PILOTO.md)
- **Desenvolvimento** — [Instalação, atalhos e reprodução](docs/PRIMEIROS_PASSOS.md) · [Notebook Python](exemplos/Quantirect.ipynb) · [SDK e linguagens de estratégia](docs/DESENVOLVIMENTO.md) · [Testes](docs/VALIDACAO.md)
- **Arquitetura** — [Motor atual](docs/ARQUITETURA.md) · [Proposta de IA e agentes](docs/RFC_002_IA.md) · [Roadmap](docs/ROADMAP.md) · [Contribuição](AGENTS.md)

## Licença e propriedade intelectual

O Quantirect é software proprietário com todos os direitos reservados. Você pode consultar o código publicamente e executar o projeto no seu computador para avaliação pessoal, sem fins comerciais.

Redistribuir, modificar, incorporar o código em outro produto, revendê-lo, sublicenciá-lo ou oferecê-lo como serviço ou API exige autorização expressa e por escrito dos titulares. O licenciamento comercial pode ser negociado separadamente.

A [licença completa](LICENSE) preserva as permissões dos [termos do GitHub](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service), incluindo visualização e forks na plataforma, e as exceções legais. Bases de dados, fontes e outros componentes externos seguem seus [próprios termos](NOTICE.md).
