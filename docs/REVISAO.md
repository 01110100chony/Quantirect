# Como revisar uma execução local

## Repetição integral

Com a roda instalada, em ambiente próprio com Lean e Lake 4.19.0 disponíveis, execute na raiz extraída. A pasta do diário deve ser nova e privada.

```sh
quantirect --pasta revisao-01 reproduzir exemplos/dossies/ciclo.zip --lean --estrito
```

Para o piloto histórico, acrescente `--piloto PASTA` e use `exemplos/dossies/piloto.zip`. As três impressões esperadas estão em [Dados](DADOS.md). Guarde o JSON e o código de saída. Zero exige `integral` verdadeiro, mesmo estudo e recibo, memória e resumo idênticos, nenhuma pendência obrigatória na origem ou no novo cálculo e conferência da referência. Uma recusa traz `motivos` e, se aplicável, `detalhe`. Sem o modo estrito, `COINCIDE` pode abranger apenas a memória e o resumo.

```python
from pathlib import Path
import crivoq as c

z = Path("exemplos/dossies/ciclo.zip")
e = c.reabrir(z)
esperado = c.recibo(e)["id"]
a = c.Auditor("revisao-sdk")
r = a.reproduzir(z, lean=True, estrito=True)
assert r["integral"], r
assert e["id"] == r["estudo"] == r["id_novo"]
assert esperado == r["recibo"] == r["recibo_novo"]
```

Uma reprodução externa registra acesso e resultado no diário de quem repete. O aceite do autor não acompanha o arquivo. Para uma revisão local elegível, o espaço precisa ter a execução original identificada e sua repetição por ID local.

## Responsabilidade

Use códigos estáveis do cadastro mantido pelo coordenador, por exemplo `c.Auditor("privado", autor=("au-01","Autor local"), executor=("ex-02","Executor local"))`. Se omitidos, o programa usa o usuário local e o resumo do nome normalizado. Para a mesa, guarde a relação com as pessoas em local restrito. Identificações declaradas no software não autenticam o titular.

1. A pessoa responsável confirma e executa o plano. O diário guarda autor e executor.
2. Repita por `a.reproduzir(id_local, lean=True, estrito=True)`. Exija resultado integral. Registre qualquer divergência antes de prosseguir.
3. Quem verificou os dados registra `a.revisar_origem(id_local, (id_origem, nome_origem), motivo)`. Descreva os arquivos, as edições e o escopo verificado.
4. Outra pessoa registra `a.aceitar_historico(id_local, (id_revisor, nome_revisor), motivo)` somente após revisão independente. Os identificadores e nomes passam por normalização NFKC, caixa e espaços. Caracteres invisíveis de formatação são recusados. O revisor precisa diferir de autor, executor e responsável pela origem.
5. Preserve o último elo fora do diário. Uma conciliação material divergente mantém o bloqueio. Investigue e emita um estudo corrigido em ambiente separado, preservando a trilha anterior.

Apenas históricos documentados com mandato DSL e verificações completas são elegíveis. Um aceite documenta uma conferência histórica. Recomendação, aprovação de estratégia, autenticação institucional e envio de ordens ficam fora do produto.

## Dossiês 0.3.1 e retorno

Use apenas o leitor isolado de Y para consultar os documentos antigos. O formato anterior usa plano, estudo e recibo na revisão 1. A candidata adota revisão 2 devido à identidade do motor, fita, vínculos e escopo das verificações. Mantém a memória econômica na revisão 2.

```python
import crivoq as c
anterior = "arquivo-antigo.zip"
historico = c.ler_legado(anterior)
a = c.Auditor("migracao")
pedido = a.atualizar_legado(anterior)
assert pedido["anterior"] == historico["estudo"]["id"]
print(pedido["plano"])  # inspecione antes de confirmar
```

Após conferir, use `a.atualizar_legado(anterior, confirmado=pedido["plano"]["id"], lean=True)`. Forneça `base=` nas duas chamadas quando a origem exigir arquivos locais. O resultado inclui `anterior`, `estudo` e `diferencas`. O diário liga o novo ID ao antigo em `estudo_anterior`. Mandatos externos devem ser preparados de novo. Não há transporte de poderes, fabricação de prova histórica nem reprodução estrita cruzando contratos.

Para voltar à consulta da versão 0.3.1, interrompa o painel, preserve originais, recibos e diário da candidata, confira o manifesto da distribuição anterior e instale-a em outro ambiente e outra pasta. Mantenha os diários separados. Consulte apenas os arquivos da versão correspondente. Preserve as ressalvas da auditoria sobre a versão anterior.
