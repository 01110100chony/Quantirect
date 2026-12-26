# Validação da alfa 0.4.0a2

Veja a [validação da 0.6.1](RADAR.md#validação), a [validação da 0.6.0](INTEGRACOES.md#validação), a [validação da 0.5.0](MERCADO.md#validação), a [validação da A9](VALIDACAO_A9.md), a [validação da pesquisa em várias fontes](VALIDACAO_FONTES.md), a [validação da conversa e das fontes públicas](VALIDACAO_CONVERSA.md), a [validação da candidata 0.4.0a8](VALIDACAO_A8.md), a [campanha da 0.4.0a7](VALIDACAO_IA_A7.md), a [campanha da 0.4.0a6](VALIDACAO_IA_A6.md), a [campanha de assistência da 0.4.0a5](VALIDACAO_IA_A5.md) e a [validação anterior da 0.4.0a4](VALIDACAO_IA.md). As medições abaixo pertencem à versão histórica.

Execute o [roteiro de conferência diária](SESSAO_DIARIA.md) com a roda instalada e os dossiês desta versão. Para os demais contratos veja [instrumentação](INSTRUMENTACAO.md) e [execução por evento](CICLO_ORDENS.md). A matriz de aceite da candidata 0.3.2rc1 pertence àquela versão.

Os controles econômicos estão em [casos](../evidencias/casos.json), [repetição](../evidencias/repeticao.json) e [crítica](../evidencias/adversario.json). As campanhas geram 17 estudos, inclusive quatro variações de teto. São comparados estudo, memória e bytes do ZIP. Os arquivos de referência da versão 0.3.1 mantêm suas identidades históricas. Planos de versões diferentes não são intercambiáveis.

## Comece pelo pacote extraído

Com Python 3.12, pip e a roda instalada conforme o README, execute sem alterar os arquivos fornecidos. Use uma pasta privada para seus resultados. O primeiro teste valida os artefatos já publicados. O segundo usa o manifesto e instala a roda sem dependências em diretório temporário.

```sh
python -IB ferramentas/verificar_entrega.py
python -B ferramentas/testar_instalacao.py --lean --tetos --piloto PASTA
python -IB ferramentas/ensaio_mesa.py autoteste
quantirect --pasta revisao-01 reproduzir exemplos/dossies/ciclo.zip --lean --estrito
```

O modo formal exige Lean e Lake 4.19.0. Substitua `PASTA` pela pasta autorizada com os três arquivos identificados em [Dados](DADOS.md). A opção `--suite` acrescenta os testes da roda. Ao omitir os dados ou Lean, identifique a validação como parcial.

## Suíte, fontes e campanha

Na raiz do produto, defina `CRIVO_TESTAR_LEAN=1` e `CRIVO_PILOTO` com o caminho absoluto dos originais. No PowerShell use `$env:CRIVO_TESTAR_LEAN="1"` e `$env:CRIVO_PILOTO="C:\dados"`. No Linux use `export CRIVO_TESTAR_LEAN=1 CRIVO_PILOTO=/dados`.

```sh
python -B -m unittest discover -s tests -v
python -B ferramentas/validar_casos.py resultados --lean --piloto PASTA
python -IB ferramentas/demo.py resultados demonstracao-local.html
```

Use uma pasta nova para cada campanha. Confira se todos os casos estão presentes e em estado PASSOU. O gerador do HTML requer o diário gerado junto aos ZIPs. Guarde-o de forma privada. A demonstração estática apresenta estudos congelados. Novas simulações exigem o painel local.

## Navegador

Use um interpretador de testes com Playwright e Chromium. Para usar o Chrome instalado, configure `CRIVO_CHROME` com o caminho do executável. Indique o Python do ambiente limpo com a roda. A primeira chamada testa a API da roda em processo separado. A segunda usa a árvore fonte e a terceira opera offline.

```sh
python -B ferramentas/testar_fluxo.py --python CAMINHO_PYTHON_DA_RODA --saida verificacao-web
python -B -m ferramentas.testar_painel
python -B ferramentas/testar_demo.py
```

O ensaio completo inclui ausência da ferramenta, opção de exploração, falha de prova, troca de atestado, memória publicada adulterada e referência com um centavo de diferença. A opção `--rapido` exercita apenas um subconjunto.

## Onde investigar

- F1, F2 e F6 estão cobertos pelos testes de origem, publicação, acesso e reserva. F3 e F5 incluem trocas persistentes e o confronto do cabeçalho, chat, evidências e exportação com o resultado do servidor.
- F4 usa [um conferidor da cesta](EQUIPONDERADA.md) e preserva a curva de juros. Ações e juros mantêm as fronteiras descritas em [Garantias](GARANTIAS.md).
- [Revisão](REVISAO.md) distingue leitura, reprodução e autorização. [Fita e prefixo](FITA_PREFIXO.md) explica o alcance do código externo. Os testes com pessoas e as condições de uso ficam no registro do coordenador.
- A campanha desta alfa cobre regressão, desempenho e o novo modelo de compras. O aceite de campo continua em aberto.
