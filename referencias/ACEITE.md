# Matriz de aceite para a candidata 0.3.1

A matriz descreve o comportamento esperado da candidata. Os JSON anexos caracterizam as referências 0.3.0, inclusive comportamentos a corrigir. Implementar os testes num diretório novo. Manter as expectativas originais das referências.

**P0** protege o resultado que o analista recebe. **P1** é obrigatório para anunciar o recurso correspondente. Um recurso pendente pode ficar indisponível ou explicitamente exploratório. Em cada teste, conservar entrada, saída, versão e motivo da divergência.

| ID | Frente | Entrada ou alteração isolada | Resultado esperado na candidata |
|---|---|---|---|
| P0-01 | C0/C3 | Frase de volatilidade sem teto e sem política | Perguntar antes de simular. Ao responder 35% ou 40%, atualizar só o campo autorizado e o tratamento de caixa confirmado. Ambos compilam. |
| P0-02 | C0/C2 | Confirmar e mudar separadamente universo, período, calendário, fonte, custo, teto, agenda ou mandato | Recusar o vínculo antigo. Uma execução exploratória distinta permanece identificada. Reexecutar o mesmo plano com os mesmos insumos reproduz a memória econômica. |
| P0-03 | C3 | CSV de Ciclo com 1.760 datas e diferença só no último saldo de −1.075.016 ou −1.075.017 centavos | Nos dois, comparar só saldos, indicar 31/12/2025 e uma divergência. Não oferecer explicação de calendário ou prova de duas execuções. No par legítimo, preservar a explicação e o vínculo às evidências. |
| P0-04 | C1 | Selecionar dois símbolos dos arquivos de exemplo. Em outro caso, combinar preço fictício e ITR real | Primeiro caso sintético com linhagem preservada. Segundo caso misto. Uma versão reduzida da base tem identidade de dados própria. |
| P0-05 | C2/C4 | Tentar aceite com dois nomes e dados sintéticos, com uma declaração e dados desconhecidos, ou com base mista | Recusar os três. Recusar autorrevisão, verificação exigida ausente e aceite herdado. Aceitar a conciliação de um caso elegível conferido por revisor distinto, sem promover a estratégia. |
| P0-06 | C1/C2 | Remover apenas o primeiro saldo. Acrescentar, duplicar ou inverter uma operação em ensaios separados | Localizar o saldo ausente em 02/01/2019, sem deslocar as outras 1.759 linhas. Detectar as alterações de operação na sua sequência original. |
| P0-07 | C1/C4 | Nove mutações de `achados.json` em `b.escopo.mutacoes` aplicadas antes de normalizar | Com ambos os campos disponíveis, detectar a alteração. Na falta de um lado, identificar exatamente o campo fora do escopo. Dossiê com conteúdo alterado e ID original é inválido. |
| P0-08 | C1/C4 | Ciclo completo e filtrado, com CDI diário mantido | 1.760 e 1.746 fechamentos, 53 negócios em cada, NAV final 19.172.109 e 18.097.092 centavos. CDI final 18.300.081 em ambos. Checar a curva inteira, inclusive um desvio intermediário compensado. |
| P0-09 | C0/C4 | Teto de 40% e 35% com oito e dois ativos | Oito chegam a 9.222.031 centavos. Dois chegam a 9.232.718 e 9.345.613. Verificar primeiro peso em 01/03/2024 e quantidade em 04/03. |
| P0-10 | C4 | Inverter rotação de 30/10/2019, manter saldo final. Separadamente repetir, adiantar ou omitir pagamento | Rejeitar o prefixo com déficit de 2.223.942 centavos. No ITR pagar o direito de 50.000 centavos uma vez após a venda. Conferir dia sem negócio. |
| P0-11 | C2/C4 | SIMA3 em 01/02/2024. Trocar 19/447 por 999 ou 3.333 pb por 3.332 pb | Modo detalhado detecta os dois. Modo de pesos detecta o segundo e explicita nota não conferida. Registrar cortes de caixa. |
| P0-12 | C4 | Retificação antes e após o corte, limite por emissor e caixa disputado | Preservar decisões anteriores ao novo conhecimento. Diferenciar orçamento de quantidade comprometida. Manter 8.000 centésimos quando comprometidos e 6.666 no exemplo recalculado. Não anunciar prova conjunta sem cobertura. |
| P0-13 | C2/C5 | Falta de Lean, prova recusada, alteração de um recibo ou importação parcial | Mostrar estado verdadeiro por camada, preservar exploração permitida e impedir aceite que exija cobertura ausente. |
| P0-14 | C5 | Instalar pacote único fora do repositório, executar ações e juros, exportar e reabrir em processo novo | Sem importação acidental das referências. Dossiê reproduzível, versão e escopo legíveis. Reexecutar os testes originais separadamente e verificar os cenários equivalentes na candidata. |
| P1-01 | C2 | Explorar a série e abrir o mesmo intervalo em famílias diferentes | Indicar exposição anterior observada. Preservar as 107 observações pareadas no ensaio de Momentum e impedir nova designação de inédito. |
| P1-02 | C2/C3 | Trajetória alternada do script e janela privada curta | Identificar média aritmética e retorno composto separadamente. Distinguir histórico exigido pela fórmula, início da carteira e mínimo estatístico. Uma janela inviável exige motivo específico. |
| P1-03 | C3 | 16 frases de catálogo mais amostra cega independente | Anotar antecipadamente o esperado. Preservar números explícitos, sentido da comparação, negações e contexto. Registrar recusas e dúvidas. Distinguir acerto semântico de mera compilação. |
| P1-04 | C1/C5 | Três fontes do piloto de maio com hashes esperados | Se disponíveis, repetir o piloto de ponta a ponta e confrontar com 21 sessões, 26 negócios, duas pendências e 9.754.443 centavos. Na ausência, marcar pendente. |
| P1-05 | C5 | Segunda pessoa, memória independente e uma discrepância preparada | Medir tempo, explicação correta, falsos alertas e reprodução. Registrar o que foi testado de fato em Windows e em escala. |

## Arquivos de apoio

- `achados.json` contém os casos de confirmação, classificação, revisão, reserva, comparação Python, recálculo e mutações.
- `painel_b.json` guarda os textos retornados pelo aplicativo de B durante a comparação dos dois CSVs e o controle da comparação legítima.
- `rodas.json` registra os quatro estudos executados com os dois pacotes instaláveis.
- `Crivo-Unificacao/tetos.json` e `Crivo-Unificacao/paridade.json` são referências anteriores. A situação da execução desta revisão consta de `evidencias/`.
