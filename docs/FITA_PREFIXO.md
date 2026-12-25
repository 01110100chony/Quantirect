# O que um segundo analista consegue repetir

## Comparar uma regra externa sem trocar a estratégia

O SDK registra uma fita de dados. A carteira continua sendo a da DSL confirmada. A função comparativa só é chamada durante a execução original, em Python local de confiança. A reprodução confronta a gravação com novas decisões da DSL, sem importar o código do analista. Essa repetição não demonstra que a lógica externa é correta ou estável em novas amostras.

Este exercício começa com a própria fita do modelo para testar o procedimento. Na mesa, forneça os valores preparados de forma independente. Use pasta nova e dados autorizados.

```python
import crivoq as c

a = c.Auditor("exercicio-fita", lean=False)
p = a.preparar(c.exemplos()[4]["texto"])
modelo = a.executar(p, confirmado=p["id"])
tabela = c.sinais(modelo)

def conferir(janela):
    return c.Selecao(**tabela[janela.corte[:10]])

estudo = a.executar(p, confirmado=p["id"], comparar_python=conferir,
                    modo_python="detalhado")
print(estudo["comparacao_python"]["escopo"])
repeticao = a.reproduzir(c.exportar(estudo))
assert repeticao["mesmo_id"] and repeticao["recibos_identicos"]
assert estudo["economia"] == modelo["economia"]

tabela["2024-02-01"]["notas"]["SIMA3"] = "999"
erro = a.executar(p, confirmado=p["id"], comparar_python=conferir)
print(erro["comparacao_python"]["primeira"])
assert erro["conclusao"] == "DIVERGENTE"
```

O exercício é exploratório. Para auditar formalmente, execute com Lean e Lake instalados, use `lean=True` na execução e na reprodução e exija `estrito=True` na reprodução. Uma comparação divergente continua bloqueada mesmo quando outra execução reproduz exatamente a divergência.

| Modo em ações | O que o SDK compara |
|---|---|
| `declarado` (padrão) | Todos os campos fornecidos em cada data. O relatório indica os presentes em todos os cortes. |
| `detalhado` | Exige os quatro campos de `Selecao` em todas as decisões, inclusive quando nada está alocado. |
| `pesos` | Compara somente os pesos. O relatório explicita que notas, instante declarado e plano ficam fora do escopo. |

A janela contém barras até o fechamento e documentos com disponibilidade até as 20h em UTC−03, inclusive. O SDK consulta cada janela duas vezes e rejeita respostas instáveis. Essa checagem é amostral. O tipo `Selecao` aceita os seguintes campos.

| Campo | Representação |
|---|---|
| `pesos_pb` | Dicionário por código com pesos em pontos-base inteiros. Em caixa, use `{}`. |
| `notas` | Notas dos selecionados. Prefira texto racional canônico como `"19/447"` ou `fractions.Fraction(19, 447)`. Um valor em ponto flutuante é confrontado apenas nessa precisão. |
| `planejado` | Deltas inteiros em ações. Compras positivas e vendas negativas. No Momentum, a venda de SIMA3 em 01/03/2024 é −2.300. |
| `corte` | Data e hora ISO com fuso. Pode-se devolver o valor de `janela.corte` se essa for a convenção efetiva da fonte externa. |

Uma tabela por dia ISO pode substituir a função. A ausência de uma data, inclusive de caixa, impede o registro de uma comparação completa. Para inspecionar lacunas previamente, use `c.comparar_sinais(estudo, tabela, modo="detalhado")`. Em juros, a comparação de função usa o modo padrão e uma fita booleana por data de observação. A liquidação terminal não é um sinal discricionário. Já `preparar_externo` é um mandato separado de juros, cuja fita determina os sinais da simulação.

## Congelar antes de abrir a reserva

```python
import crivoq as c

a = c.Auditor("exercicio-reserva", lean=False)
p = a.preparar(c.exemplos()[4]["texto"])
x = a.congelar("Momentum", p, "2024-10-24")
print(x["prefixo"]["saldo_corte"], x["prefixo"]["compromissos"])
r = a.avaliar(x, confirmado=p["id"])
assert r["prefixo_conferido"] and r["pares"] == 107
print(r["uso"], r["primeiro_acesso"])
```

Passe `base=...` a ambos os métodos se os dados exigirem arquivos locais. O corte requer uma sessão e dois retornos posteriores. A reserva registra o plano, o critério, o saldo no corte e os resumos SHA-256 das camadas calculadas até ali. Em ações, guarda direitos a receber e a fila ordenada de pedidos assinados. A abertura seguinte pode mudar o preço, a quantidade executada e o status da tentativa. Esses fatos posteriores ficam fora da assinatura do corte.

Em 06/08/2025, o exercício ITR conserva 500 ações de TEST3, R$ 50.000 em caixa, R$ 500 a receber e pedido de venda de 500 ações. Em juros, o motor mantém a posição no corte sem antecipar o encerramento. O PU da sessão segue a convenção retrospectiva da base, que admite revisões até o fim da sessão seguinte. Isso não cria uma ordem firmada em tempo real. O compromisso de quantidade, tratado separadamente em `mandato.py`, permanece em 8.000 centésimos quando uma revisão posterior mudaria o recálculo para 6.666.

A conferência exige a mesma base e o mesmo plano do registro. Para testar uma mudança no futuro, prepare outro plano e compare as assinaturas de prefixo. O identificador do plano completo deve mudar quando a entrada mudar. O valor econômico do prefixo pode permanecer igual.

O diário registra separadamente o trecho de desenvolvimento e o intervalo reservado, que começa na sessão seguinte ao corte. Contam acessos anteriores em famílias diferentes e trechos sobrepostos. O registro de abertura precede a execução e impede nova abertura da mesma reserva mesmo após falha. A ausência de acesso observado em um diário não comprova ineditismo.

As adaptações partem das ideias de `sdk.py` e `pesquisa.py` da candidata X. O SDK, o diário e os motores são os de Y. Para repetir os controles, rode `python -m unittest discover -s tests -p test_fita_prefixo.py -v`.
