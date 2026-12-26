# Procedência, janelas e conciliação na versão 0.4.0a2

## Como trabalhar com as bases

O catálogo local fornece ações fictícias, LTN do mercado secundário e preços do Tesouro Direto. O caso ITR combina um documento histórico com preço e dividendo fictícios. Cada revisão de plano incorpora a identidade de sua base e o intervalo efetivo.

```python
from crivoq import Auditor, fontes, exemplos, comparar, migrar
from crivoq.memoria import conferir_referencia

a = Auditor("pesquisa-local", lean=False)
pedido = exemplos()[0]["texto"]
p = a.preparar(pedido)
print(p["dados"]["origem"]["classe"], p["politicas"]["janela"])

# O operador inspeciona a proposta e o ID antes de confirmar.
original = a.executar(p, confirmado=p["id"])
print(conferir_referencia(original["memoria"]))

q = a.preparar(pedido, filtrar=True)
alternativa = a.executar(q, confirmado=q["id"])
print(a.comparar(original["id"], alternativa["id"])["final"])
```

A confirmação vale para um plano. O modo sem Lean permite explorar a regra e permanece pendente de verificação formal.

### Dados brasileiros

- `fontes.padrao("ltn")` usa PU médio e remuneração do caixa pela série CDI. O PU é uma aproximação retrospectiva. O instante de disponibilidade segue a convenção do fim da sessão seguinte.
- `fontes.padrao("ltn", filtrar=True)` omite 14 datas da agenda e do sinal e preserva a sequência das taxas diárias. Trata-se de um cenário retrospectivo com dados históricos.
- `fontes.padrao("tesouro")` separa os preços de compra e venda e usa Selic para referência. Cada vencimento faz parte do livro de uma data.
- `fontes.padrao("acoes", simbolos=("SIMA3", "SIMB3"))` filtra a base sintética, conserva a classe e os hashes brutos e produz uma identidade própria. O total de papéis observados na série serve ao inventário. A seleção em cada sessão usa suas barras e os fundamentos disponíveis no corte.
- `fontes.documento()` associa o código CVM 020087 a TEST3. O preço, o dividendo e o apelido são fictícios. O ITR vem do recorte arquivado. O direito de R$ 500 aparece em 06/08/2025 e é pago em 08/08, após a venda do dia 07. O identificador do direito une os registros.
- `fontes.acoes(precos, fundamentos, eventos=..., calendario=...)` importa arquivos locais CSV ou COTAHIST. Para gerar os fundamentos com o conversor de documentos locais, omita o segundo argumento e forneça `cvm=[...], mapa=...`. O mapa e o calendário seguem os exemplos em QuantB3. Um arquivo de origem desconhecida não ganha validade histórica por conter o mesmo nome da fonte.
- `fontes.juros_cliente(cotacoes, juros, inicio="2025-01-07")` recebe arquivos nas escalas de `exemplos/cliente_pu.csv` e `exemplos/cliente_cdi.csv`. A leitura preserva os arquivos recebidos por digest. Seleciona a última versão disponível até o corte de cada data. Rejeita uma data ausente no calendário privado e exige ao menos duas sessões de carteira.

A origem registra em `linhagem` a classificação de cada arquivo a partir de seu conteúdo, em `normalizados` o identificador dos dados efetivamente utilizados e em `politica` as versões dos leitores e convenções. `cobertura` contém números de sessões e registros, além do hash do universo observado por data em ações. A cadeia local reconhece apenas os conjuntos históricos catalogados pelo par de digests bruto e normalizado. Copiar uma classificação ou obter duas declarações humanas não transforma um arquivo desconhecido em referência homologada.

Em ações, os dias de publicação de fatos fora das sessões permanecem na memória. As decisões preservam corte, leituras, valores e fonte dos fundamentos utilizados. Os documentos recebem a disponibilidade determinada pelo importador. A data de ingestão real, se ausente, fica desconhecida. A cobertura não certifica recebimento pelo investidor, histórico completo de instrumentos ou eventos corporativos, licenças de dados, nem ausência de viés de sobrevivência.

### Piloto B3/CVM

Na a8, o [painel local](PRIMEIROS_PASSOS.md#ações-históricas-da-b3) acessa a mesma base de `fontes.piloto`. O servidor recebe o diretório na inicialização. A seleção histórica é explícita por conversa. O estudo e o plano identificam a base por conteúdo.

Use uma pasta local autorizada com os seguintes arquivos originais. Os bytes externos permanecem fora do pacote.

| Arquivo | SHA-256 |
|---|---|
| COTAHIST_M052024.ZIP | `f4d29ea46f0b30629539e6b99a35273eb4eddbe7549129e2e3f6e63346e18594` |
| dfp_cia_aberta_2023.zip | `1764c73cf973f5a5dd9c0849005cc3477c8ebc992936c0f6b7360c245553a58f` |
| itr_cia_aberta_2024.zip | `e575b8a840ded109ae8e7505d659904103de046b711b14f1ce5ae7abce229336` |

```python
from pathlib import Path
from crivoq import Auditor, fontes

pasta = Path("/dados/autorizados")
base = fontes.piloto(pasta / "COTAHIST_M052024.ZIP", pasta)
regra = (fontes.QB / "examples" / "piloto.qb").read_text(encoding="utf-8")
a = Auditor("revisao-maio", lean=True)
p = a.preparar(regra, base=base)
print(p["dados"]["origem"]["cobertura"])
# Após conferir as premissas e a fonte usada.
e = a.executar(p, confirmado=p["id"], base=base)
print(e["resumo"])
```

Na reprodução local, a base gerou 84 barras de quatro papéis, 16 registros de fundamentos e 21 pregões. O estudo produziu 26 negócios, duas ordens pendentes e R$ 97.544,43 ante R$ 95.895,61 de uma referência equiponderada. As conferências finitas passaram em Lean 4.19.0. Um documento DFP não tinha os campos necessários e foi omitido com aviso. A amostra usa preços brutos e não inclui uma base externa de proventos. Uma fotografia mais recente deve gerar outra referência avaliada em separado.

## Janela da fórmula e evidência estatística

A antiga exigência uniforme de 200 observações impedia uma regra de limiar simples em sete sessões. Agora o importador mantém a trava do calendário original de juros e permite uma base privada mais curta. O plano e o verificador Lean conferem o histórico exigido pela regra.

Em juros a exigência é o máximo das janelas dos átomos mais o atraso. Um limiar usa uma sessão de referência na convenção conservadora da DSL. A primeira decisão de Prêmio requer três sessões anteriores. Ciclo requer 44. O replay calcula a necessidade sobre cada átomo compilado e rejeita o mesmo testemunho curto para Ciclo. O teorema `Crivo.delayed` vale sob a hipótese de atraso já transcorrido e mantém a defasagem mínima de duas sessões. A declaração universal não comprova a veracidade dos dados importados.

Na base privada de dez datas, Prêmio inicia em 07/01/2025, observa sete saldos e fecha em R$ 100.249,36 com Lean concluído. Permanecem seis retornos pareados e origem desconhecida. A média diária e o resultado relativo anualizado têm mínimos de 30 e 42 retornos, respectivamente, para os intervalos correspondentes. O resultado estatístico segue inconclusivo.

Em ações a carteira começa no primeiro pregão e o sinal pode permanecer indisponível durante o aquecimento. Uma volatilidade de 20 retornos precisa de 21 cotações consecutivas por instrumento. A janela é necessária e pode ser insuficiente em caso de lacunas ou falta de documentos.

## Comparação de memórias

`comparar(a,b)` confronta o segundo conteúdo com o primeiro. Pode receber memórias, estudos ou caminhos JSON. O CSV de saldos exige pelo menos `dia,nav_cent`. Os valores são inteiros em centavos. Uma variação de saldo não permite deduzir a causa financeira.

`crivo.memoria/2` mantém sete camadas. O leitor examina a ordem física antes de alinhar por data e identificador local de registro. Esse identificador usa a camada, a data, a chave da operação e a ocorrência de uma mesma chave. A sequência original permanece separada. O confronto distingue inclusão, remoção, inversão, duplicação e alteração de conteúdo. Em listas com chaves ausentes, usa data e sequência e informa o escopo parcial. Os IDs são locais à memória, sem pretensão de reproduzir identificadores de uma corretora. Um negócio de ação referencia sua decisão e sua tentativa. Não se infere uma ordem financeira global de listas legadas.

A resposta inclui `camadas`, o primeiro campo divergente por camada, as quantidades, tipos de divergência, `fora_escopo`, o primeiro desvio patrimonial comum e o impacto na data final comparável. A comparação de campos discretos é exata. Entre valores de ponto flutuante das métricas, usa tolerâncias relativa e absoluta de 10⁻¹². Os critérios próprios dos verificadores de métricas estão documentados na frente formal.

`migrar(mem)` reconhece `memoria/0.3` da distribuição A e `crivo.memoria/1` de B. A saída preserva o digest do original e registra ausências e conversões. A não armazenava a curva de referência de ações nem o aquecimento integral de juros em sua memória. A falta aparece explicitamente. A comparação não confere autorização histórica. Preserve o original para investigação.

A referência de juros é recalculada em aritmética decimal, com arredondamento ao centavo a cada taxa diária, desde o saldo inicial até o último fechamento. O primeiro dia começa com o capital integral. Em B, as chaves históricas Selic de uma LTN só recebem o nome CDI quando mercado e referência concordam e curva, saldo final e retorno foram conferidos. Em caso de erro o leitor guarda a divergência em `migracao.referencia_pendente` e conserva as chaves originais para diagnóstico. O conjunto de taxas é uma premissa de entrada.

## Repetir os testes

Na raiz do projeto, com Python 3.12 e Lean/Lake 4.19.0 disponíveis, execute em Linux.

```bash
CRIVO_TESTAR_LEAN=1 CRIVO_PILOTO=/dados/autorizados python -m unittest discover -s tests -p test_dados.py -v
```

Sem o diretório de dados o piloto é omitido. Consulte a entrada `piloto` em `evidencias/casos.json`. As amostras de compatibilidade em `tests/casos_dados` são as memórias de Ciclo e Momentum geradas em processo isolado com a distribuição A congelada e as memórias históricas de Ciclo e ITR dos casos 0 e 10 de B. As nove alterações do repasse são testadas em B e na candidata antes de normalizar, incluindo a variante com campo unilateral ausente. Foram verificadas também a recusa do estudo original alterado, a remoção de um único fechamento, a ligação a tentativas e direitos e a divergência intermediária da referência preservando o final.
