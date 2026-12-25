# Proveniência dos dados

A base derivada `br-2025` foi preparada em 23/12/2026. O corte deliberado em 31/12/2025 evita o uso do ano de 2026 incompleto e permite reproduzir o mesmo período. A lista de URLs originais, comprimentos, resumos SHA-256 dos arquivos recebidos e hashes dos recortes consta no [manifesto](br-2025/manifesto.json). O ZIP do Crivo contém os dados normalizados necessários para todos os estudos. Os arquivos brutos completos são referenciados pelo manifesto.

| Instituição e conjunto | Recorte e transformação | Finalidade |
|---|---|---|
| [Tesouro Nacional, Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/taxas-dos-titulos-ofertados-pelo-tesouro-direto) | 9.857 linhas de Tesouro Prefixado, de 2018 a 2025. Taxa de compra em pb, PUs de compra e venda em centavos e datas ISO | Taxa de referência, instrumento, execução hipotética e marcação |
| [Banco Central, SGS 11](https://dadosabertos.bcb.gov.br/dataset/11-taxa-de-juros---selic) | 2.010 taxas de Selic efetiva em percentual por dia, multiplicadas por um milhão. Dividir o inteiro por 100 milhões para obter a fração | Caixa e benchmark sob calendário comum |
| [CVM, ITR](https://dados.cvm.gov.br/dataset/cia_aberta-doc-itr) | 2 registros da Embraer em 30/06/2025, identificadores 150587 e 150615 | Rastrear as duas versões arquivadas |
| [CVM, IPE](https://dados.cvm.gov.br/dataset/cia_aberta-doc-ipe) | 1 registro do release em português, protocolo 1408372, versão 2 | Comprovar a presença da reapresentação |

Os dados não utilizam coleta automatizada de cotações históricas do site da B3. O [dicionário do Tesouro](https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/1a8eb2e3-4902-4a38-a1eb-6410f23d90de/download/taxa.pdf) diferencia PU de compra, PU de venda e PU base. O último não entra no modelo. Os preços publicados não garantem que determinado volume teria sido executado.

## Caso documental da Embraer

As horas intradiárias e os valores foram transcritos em `crivo/auditoria.py`. Os CSV de distribuição da CVM registram a data de entrega e não bastam para estabelecer o horário original. Para 05/08/2025, usamos como referências a [matéria das 07h30](https://www.infomoney.com.br/mercados/embraer-embr3-resultados-segundo-trimestre-2025/), o [fato relevante da companhia](https://embraer.com/media-center/pt/?detail=20668-Fato-Relevante---Ajuste-no-Release-de-Resultados-do-2T25&mediatype=NEWS) e o [envio corrigido às 21h23min46s](https://www.rad.cvm.gov.br/ENET/frmExibirArquivoIPEExterno.aspx?NumeroProtocoloEntrega=1408372). Os números de -R$ 53,4 milhões e +R$ 675 milhões referem-se ao lucro líquido ajustado no release. As demonstrações contábeis originais foram ressalvadas pela companhia como corretas. A primeira notícia documentada neste exemplo é apenas um limite observável para a disponibilidade. Não há medição de latência de feed ou operação com ações da empresa.

## Atualizar sem destruir o histórico

```bash
python -m tools.coletar runs/base_candidata
```

O comando baixa as fontes e cria outra pasta. O filtro de 2018–2025 permanece fixo para comparação. Também aceita `--cache PASTA` com os quatro nomes do manifesto e `--coleta AAAA-MM-DD` para arquivos já obtidos. Ao comparar, diferencie mudanças no bruto, que pode ganhar linhas de 2026, de alterações no período normalizado. A rotina não troca automaticamente a base publicada. Para uma versão futura, revisar cobertura, duplicidade, escala, vencimentos, calendário, novas licenças e regras antes de mudar o caminho `BASE` e regenerar todas as evidências. Uma revisão de arquivo não autoriza atribuir a versão atual ao passado.

A base derivada é disponibilizada sob [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/), com atribuição ao Tesouro Nacional, Banco Central do Brasil e Comissão de Valores Mobiliários. Consulte [NOTICE.md](../NOTICE.md).

## Mercado secundário incorporado na 0.2.0

O [manifesto do secundário](secundario/manifesto.json) fixa as URLs, os resumos dos 96 arquivos mensais NegT e duas séries SGS, os hashes dos recortes e a data de coleta. Os arquivos originais estão disponíveis nos URLs do manifesto. O leitor verifica a versão descomprimida da tabela, para permitir diferenças de cabeçalho gzip.

| Série | Origem e interpretação |
|---|---|
| NegT 201801–202512 | [BCB/Demab, operações definitivas no Selic](https://dadosabertos.bcb.gov.br/dataset/negociacao-de-titulos-federais-no-mercado-secundario). São 110.632 linhas após filtros, 22.222 de LTN, 25.661 de LFT, 51.248 de NTN-B e 11.501 de NTN-F. Os campos são os divulgados pelo provedor. Consulte o dicionário para as condições de cálculo dos preços |
| [SGS 12 · CDI](https://www3.bcb.gov.br/sgspub/consultarvalores/consultarValoresSeries.do?method=consultarSeries&series=12) | 2.010 observações de CDI em % ao dia. Multiplicação por um milhão para arquivamento. Divisão por 100 milhões no cálculo em fração |
| [SGS 432 · Meta Selic](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom) | Série da meta anual em pb nas datas do CDI, usada na classificação posterior dos regimes |

O coletor mantém os papéis dessas quatro classes com PU médio e exige também taxa média na LTN. PUs foram arredondados a centavos. A taxa, quando disponível, foi arredondada ao ponto-base com empate para cima. Para consultar o painel, use `crivo.painel("2025-01-02")` ou especifique `tipo="NTN-B"`. A unidade de cotação de outros tipos deve ser interpretada conforme a fonte. O painel preserva o valor de referência, sem precificar cupons ou calcular rentabilidade desses instrumentos.

O motor só negocia LTNs no secundário. Seleciona o vencimento mais longo entre as emissões com pelo menos 180 dias corridos naquela data. O filtro foi escolhido durante o desenvolvimento após inspecionar lacunas em papéis novos. Ele é uma hipótese de pesquisa, sem garantia de liquidez. O universo contém 18.902 observações elegíveis em 2.010 datas. Uma cotação necessária ausente interrompe o estudo. O mesmo PU médio serve para compra e venda com tarifa adicional por lado. O caixa sintético acompanha o CDI da data anterior. Não há spread observado, aluguel, execução institucional garantida ou ajuste por quantidade real executável. Usamos centésimos para manter o experimento comparável ao Tesouro. A mesa deve especificar o lote contratual real em uma implantação.

**Qualidade dos dados.** Em 25/11/2024, o arquivo NegT202411 para o ISIN BRSTNCLTN7N2, vencimento em 01/01/2025, registra taxa média de 128,2356% e PU médio de 918,383172. Preservamos 12.824 pb e 91.838 centavos. A observação supera o limiar de revisão de 100%. O parecer guarda `dados_atipicos` com indicadores de uso. Nas três regras públicas, o papel não entrou na série de sinal nem na posição nessa data. O vencimento escolhido para a série foi 01/01/2030, com 1.325 pb. A origem econômica do valor extremo não foi apurada.

```bash
python -m tools.secundario runs/secundario_novo
```

O comando registra a data local e cria uma nova pasta. Para repetir a partir de cache use `--cache PASTA --coleta AAAA-MM-DD`. Forneça os 96 ZIP no formato NegTAAAAMM.ZIP e os arquivos bcb12.json e bcb432.json. A coleta remota pode apresentar revisões. Compare os dados e os motivos antes de substituir um snapshot.

### Contrato de disponibilidade temporal

Os arquivos públicos históricos não formam um arquivo diário com horas de primeira publicação. Adotamos disponibilidade estimada ao fim da próxima sessão e decisão a partir de duas sessões de atraso. O último dia possui um marcador posterior ao histórico. Os PUs da execução são resultados observados da sessão simulada, conhecidos para o dimensionamento ex post. Essa convenção não prova que a quantidade pudesse ser negociada ao preço médio. Um estudo prospectivo exige horários e preços registrados em tempo real.

Para `crivo.importar`, use a tabela de taxas `dia,cdi_1e8` em dias distintos e o esquema abaixo para cada título elegível.

```text
dia,vencimento,taxa_pb,compra_cent,venda_cent,quantidade,versao,conhecido_em
```

Datas de observação e vencimento em AAAA-MM-DD. Valores financeiros e versões são inteiros. Quantidade representa o volume diário em títulos. `conhecido_em` é ISO 8601 com fuso. Os cortes são calculados em UTC−03 fixo, convenção operacional sem horário de verão. Para cada par de dia e vencimento escolhe-se a última publicação conhecida até o fim da sessão seguinte, com versão para desempate. Na última data, o corte é o próprio fechamento civil. Uma versão posterior não reescreve a decisão. Ausência de versão elegível, chave temporal repetida ou lacuna de cobertura interrompe a importação. O calendário do arquivo de CDI é a referência de completude. Preserve também os originais. O Crivo inclui todas as entradas na identificação da base, inclusive revisões tardias.

No teste de integração, os preços, volumes e juros vêm do BCB. As horas e a correção inserida no DataFrame são eventos de teste. O módulo `versao` também é exercitado com os registros documentais da Embraer.
