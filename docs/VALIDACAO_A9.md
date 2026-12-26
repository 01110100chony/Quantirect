# Validação da A9 · 0.4.0a9

26 de dezembro de 2026 · Windows · Python 3.12.10 · Lean e Lake 4.19.0 · [Versão anterior](VALIDACAO_FONTES.md).

## O que mudou no painel

| Caso reproduzido na 0.4.0a8.post2 | Resultado na A9 |
|---|---|
| Retomar uma conversa sobre covariância enquanto havia um plano aberto fazia “Como se calcula?” perder o tema. | A revisão antiga é cancelada antes da abertura. A pergunta volta a tratar de covariância e o plano anterior exige nova revisão. |
| Os atalhos de teto podiam substituir o texto em edição e preparar uma proposta diferente. | Os atalhos de teto e de reabertura ficam desativados enquanto houver texto no rascunho. |
| Uma busca por “covariância?” perdia a seleção ao recusar a pontuação. | O campo mostra o erro e mantém termo, idioma e fontes. A correção exige uma nova ação do usuário. Clicar duas vezes em Pesquisar preserva um único prefixo. |
| Em 320 × 520 px, a explicação começava 155 px acima da área visível. | A conversa mostra o início da resposta longa. |

Só o erro de termo detectado pelo servidor antes da consulta permite corrigir a prévia. O teste isolado recusou pontuação, texto privado e número longo sem consultar fontes. Ao corrigir o termo, houve uma única consulta simulada. A autorização original ficou inutilizável e o cancelamento impediu o envio ao modelo. A A9 não realizou chamadas pagas nem mediu a qualidade do Luna.

## Conferência

- Os 18 testes direcionados de prévia, conversa e fontes públicas passaram. O Chromium conferiu a correção nos tamanhos de 320, 390 e 1.366 px. Também passaram as rotinas de fontes, pesquisa, caderno, conversa, painel, demonstração offline, sessões e assistência.
- Os 17 casos quantitativos passaram com Lean, incluindo o piloto local. Os relatórios, exceto o tempo decorrido, e os 17 ZIPs de estudo coincidiram com a 0.4.0a8.post2. As projeções AsOf de ITR e LTN também foram idênticas. O verificador recusou cinco importações incompletas.
- A identificação das fontes do motor 0.4.0a2 continua `6c14b9bee5c48d492eb3347827f5cc1039ed1a604e17773501fd7f02fe3a075c`. Dados, tolerâncias, testes anteriores e resultados esperados foram preservados.
- A instalação temporária agora tenta remover novamente a pasta vazia quando o Windows informa que ela ainda está em uso. O teste simulado verificou que o erro de compartilhamento 32 admite nova tentativa e que o erro de acesso 5 é propagado. A mensagem de conclusão só aparece após a limpeza.
- A roda `quantirect-0.4.0a9-py3-none-any.whl` tem SHA-256 `708cbc90179545fbe5fa48c0ee5a221de00466469b4eec89457c5a36f99335b6`. No painel servido pela roda instalada, “Covariancia?”, “Oque e "Covariancia" Em quant?” e “E como se calcula?” foram respondidas localmente, sem plano nem tentativa de envio ao modelo.

## Reprodução

Na raiz das fontes, com Playwright e Chromium para o segundo comando, execute os testes da correção sem rede externa.

```powershell
py -3.12 -B -m unittest tests.test_a9 tests.test_conversa_livre tests.test_fontes_publicas -v
python -B -m ferramentas.testar_a9_web
```

A [validação da conversa](VALIDACAO_CONVERSA.md#repetir-sem-chamadas-pagas) descreve a instalação limpa e a reprodução com Lean e os originais autorizados do piloto. Os registros locais da A9 ficam em `../validacao-intelligence-a9`, fora do pacote.
