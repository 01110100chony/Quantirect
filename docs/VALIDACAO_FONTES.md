# Validação da pesquisa em várias fontes · 0.4.0a8.post2

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean e Lake 4.19.0. [Guia de uso](INTELIGENCIA.md#pesquisar-um-conceito) · [Versão anterior](VALIDACAO_CONVERSA.md).

## Objetivo e resultado

Antes, apenas as edições em português e inglês da Wikipédia estavam disponíveis. A nova versão permite selecionar Ipea, Crossref e arXiv, sozinhos ou em conjunto com a Wikipédia. Ela sugere destinos a partir da pergunta. O usuário pode editar o termo e trocar os destinos antes de autorizar a busca. Cada destino recebe uma consulta. O envio ao modelo continua exigindo uma autorização independente.

Os leitores aceitam publicações públicas do Ipea com resumo, registros do Crossref com DOI e resumo, metadados Atom do arXiv com versão e introduções de verbetes com revisão identificada. Os links são construídos pelo servidor. O painel mostra no máximo quatro trechos de introduções ou resumos e identifica as origens. Duplicatas por título ou link são removidas. Os exemplos numéricos e a execução continuam no Python.

## Teste real no painel instalado

Os dois pedidos foram feitos pelo Chromium em sessão temporária, com a roda instalada e o perfil local do gpt-6-luna. Foram usados apenas conceitos públicos. Os pedidos não acionaram ferramentas do modelo, criaram planos, emitiram confirmações nem executaram estudos. A primeira consulta e a segunda tiveram prévias de busca e de Azure separadas.

| Pedido | Consulta e uso das fontes | Entrada | Saída | Tempo total |
|---|---|---:|---:|---:|
| Pesquise no Ipea sobre índice de Sharpe e me explique para que serve esse indicador. | Ipea retornou três trechos. O Luna citou um. | 1.001 | 222 | 5,39 s |
| Pesquise na Crossref e no arXiv sobre portfolio covariance e me explique as limitações de estimar o risco de uma carteira usando dados históricos. | A prévia trouxe dois trechos de cada origem. O Luna citou dois do Crossref e um do arXiv. | 1.302 | 236 | 12,41 s |

A primeira resposta indicou [A Relevância geral do Índice de Sharpe](https://repositorio.ipea.gov.br/items/792a9990-f385-4863-bebb-d99b0ad0ca2c). A segunda indicou [Covariance Prediction in Large Portfolio Allocation](https://doi.org/10.3390/econometrics7020019), [Dynamic Portfolio Optimization with Inverse Covariance Clustering](https://doi.org/10.2139/ssrn.4092344) e [Regularizing Portfolio Risk Analysis](https://arxiv.org/abs/1404.3258v2).

O teste conferiu que todas as citações constavam da prévia e que cada link do painel correspondia ao registro selecionado. O modelo recebeu trechos curtos. Os resultados não demonstram revisão por pares, leitura dos artigos completos ou correção de todas as afirmações do modelo.

Foram duas chamadas reais, com 2.761 tokens no total e custo monetário desconhecido por falta de tarifa configurada. Os tempos incluem as consultas públicas e o fluxo local da interface. Não se extrapola essa amostra para o corpus de interpretação quantitativa.

## Testes de software

- Os sete testes novos reproduziram falhas antes da implementação. Após o ajuste, passaram os sete novos e os dez testes de conversa anteriores. Foram conferidos recusa de origens arbitrárias, redirecionamento e conteúdo incompatível, limite de leitura, dados privados, XML com declarações, links inválidos, omissão de publicações retiradas, cancelamento entre origens, resultado parcial, citações e deduplicação.
- Em 320, 390 e 1.366 px, o navegador conferiu seleção e desmarcação de fontes, bloqueio de lista vazia, edição do termo, origem e ano de cada trecho, citação de um subconjunto, destino dos links e cancelamento. O teste anterior de pesquisa na Wikipédia também passou.
- A integração respeita o [limite de uso do arXiv](https://info.arxiv.org/help/api/tou.html) por processo. Em uma busca com vários destinos, uma indisponibilidade não substitui a seleção do usuário por outra fonte. O aviso permanece visível na prévia. O recibo de pesquisa registra o hash do termo, os destinos consultados, o estado de cada consulta e os hashes das fontes exibidas.
- As duas suítes completas passaram com Lean e piloto, sem omissões. Foram 217 testes nas fontes e os mesmos 217 na roda instalada em ambiente isolado. Transporte simulado, configuração, paridade com e sem o extra Azure, caderno, painel, estudo, demonstração offline, sessões, AsOf e seis fluxos integrados também passaram.
- No corpus v1, o modo local acertou 250 de 250. O simulado manteve 248 de 250, com os mesmos bloqueios de privacidade PT173 e PT239. Ambos resolveram todas as 351 referências. Não houve aceites indevidos, perda de condição ou unidade nem mudança de resultado por pedido em relação à 0.4.0a8.post1.
- Todos os 17 casos quantitativos passaram com Lean. Os relatórios, descontada a duração, coincidiram com a versão anterior. A comparação binária confirmou os 17 ZIPs de estudo e as projeções AsOf de ITR e LTN idênticos. O verificador recusou as cinco importações incompletas. O identificador das fontes do motor permanece `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`.
- No ensaio de instalação limpa, os lançadores informaram a versão correta. Ciclo, Momentum e as quatro combinações de dois ou oito papéis com teto de 35% ou 40% passaram na reprodução estrita com Lean, preservando resultados, IDs e recibos. Depois de registrar a conclusão, o instalador terminou com código 1 durante a remoção da pasta temporária, por WinError 32. A pasta estava vazia e foi removida após a liberação pelo Windows. Os seis resultados foram comparados novamente com o registro da 0.4.0a8.post1.
- A conferência do pacote verifica manifesto, CRC, correspondência da roda instalada com as fontes e ausência de diário, perfil, chave, domínio do recurso Azure e originais de mercado.

## Reprodução

Para testar a integração sem acesso externo, execute na árvore com Python 3.12. Os testes de navegador exigem Playwright e Chromium. A classificação do modo local e o transporte simulado não consultam os provedores públicos.

```powershell
py -3.12 -B -m unittest tests.test_fontes_publicas tests.test_conversa_livre -v
python -B -m ferramentas.testar_fontes_web
python -B -m ferramentas.testar_pesquisa_web
```

O roteiro de instalação isolada, Lean, piloto, AsOf e corpus é o da [validação da conversa](VALIDACAO_CONVERSA.md#repetir-sem-chamadas-pagas). Os resultados ficam fora da distribuição, em `../validacao-intelligence-fontes`. A distribuição anterior foi mantida.

Roda `quantirect-0.4.0a8.post2-py3-none-any.whl`, SHA-256 `a4e7d222941c16a784eb60d5e45b93d0029c96a3f5191fd29c4bb5ef3345dd52`.
