# Validação da candidata 0.4.0a3

A implementação parte da revisão `f459a52` da 0.4.0a2. O kit 0.4.0a1 foi preservado fora da árvore do produto. O controle congelado conferiu seis decisões ITR e 84 cenários LTN antes da implementação. A base 0.4.0a2 passou nos 116 testes com Lean 4.19.0 e os insumos locais autorizados do piloto.

## Conferência da implementação

- As seis decisões publicadas no ITR coincidem com os campos históricos do kit. Veja a [projeção](../evidencias/asof/itr-projecao.json) e a [inspeção de 06/08](../evidencias/asof/itr-2025-08-06.json).
- Os 84 cenários coincidem em máscara, excesso final em centavos, número de negócios e primeira operação. Veja a [projeção conjunta](../evidencias/asof/ltn-projecao.json).
- Os relatórios completos preservam a cobertura, os vínculos e as primeiras diferenças. [Ciclo](../evidencias/asof/ciclo-relatorio.json), [Prêmio](../evidencias/asof/premio-relatorio.json) e [Contrária](../evidencias/asof/contraria-relatorio.json).
- Controles locais exercitam retificação posterior ao corte, empate sem precedência documental, diário inalterado, confirmação ausente, pai trocado, reserva fechada, máscara repetida, alteração de um centavo com ID recalculado e interrupção. O teste de custo modifica a tarifa de 4 para 100 pb e verifica que o excesso de Prêmio muda de positivo para não positivo. Essa tarifa é um controle de sensibilidade fora do domínio confirmado.
- Chromium testou inspeção a 390 px e cenários a 1366 px. O navegador recebeu JSON com o mesmo conteúdo selado pelo servidor e testou o download dos dois formatos.

O wheel foi instalado sem dependências no Windows e no Linux via WSL2. A impressão do analisador coincide entre fonte e wheel. No Windows, três processos independentes planejaram, executaram e reconferiram o mesmo relatório. No Linux, a inspeção do ITR e o relatório de 28 cenários de Prêmio coincidiram integralmente com os resultados Windows. O dossiê Ciclo 0.4.0a2 passou na reprodução estrita em Lean pelo wheel final, com o mesmo ID e recibo.

## Reexecução

```sh
python -m ferramentas.validar_asof resultados-asof
python -m unittest discover -s tests -p test_asoflab.py -v
python -m ferramentas.testar_asof_web
```

Execute a campanha em pasta nova. A projeção LTN pode ser conferida com `python -B aceite/validar.py CAMINHO/ACIMA/ltn-projecao.json` a partir do kit. O produto roda offline e não usa o kit em tempo de execução. Os resultados e os perfis temporais ficam em arquivos distintos. Na campanha Windows, cada grade de 28 cenários custou aproximadamente 4 segundos em perfil síncrono, sem incluir o carregamento inicial do interpretador. São medições descritivas de uma execução.

A cobertura formal dos estudos originais mantém-se na 0.4.0a2. Os cenários são conferências finitas. A validação humana, a grade de 16.384 máscaras, os cenários que separam agenda e sinal e as provas gerais ficam para etapas posteriores.
