# Quantirect · pesquisa e revisão

O pesquisador vem **operar** em português. O primeiro olhar encontra a pergunta e o editor. A serra faz a assinatura da abertura. Na análise, a primeira leitura é do patrimônio junto da referência. A segunda procura o que pode invalidar a vantagem. Variação moderada na abertura, movimento pontual, densidade baixa na conversa, média na revisão e alta nos livros e evidências.

## Ponto de partida

Checkout limpo em `863c00d` na branch `quantirect/main`, distribuição 0.4.0a3. O blob da demo era `94e3cbc07d316ec1637b690f2c82540ebd0e514b`, igual ao do kit 0.4.0a2. A candidata acrescentou o AsOf Lab, inclusive rotas e confirmação própria. O motor interno permanece na 0.4.0a2. Preservar os estudos congelados e a identidade do motor. Manter a montagem em Python para entregar as mesmas fontes de interface no loopback e em arquivo único. HTML semântico, CSS e JS sem instalação ou conexão externa.

## Esboços anteriores à implementação

```text
Vazia                 Esclarecimento       Revisão                  Resultado
marca | serra         título · conversa    título · conversa        título · regra · exportar
nova  | pergunta              pedido             pedido             abas do estudo
busca | editor ↑      escolha pendente     interpretação            patrimônio   intervalo
acervo| exemplos      opções reais         plano e mudanças         série e referência
pares |               resposta livre ↑     editar / confirmar       métricas · parecer → teste
```

A barra lateral leva de volta a estudos e rascunhos. Uma resposta incompleta pede uma variável por vez conforme o serviço. Um plano em revisão oferece uma única confirmação. A data acompanha o cursor até a pergunta, o livro e a trilha. No telefone, a barra vira gaveta e as abas rolam localmente. Tabelas preservam colunas e unidades.

| Fluxo | Destino e retorno | Contrato | Ensaio |
| --- | --- | --- | --- |
| Catálogo, português, DSL | Editor, sugestões editáveis | exemplos, propor | painel, interface |
| Esclarecimento, recusa, correção | Conversa | proposta, pai, perfil | fluxo, painel |
| Teto, universo, agenda | Plano na conversa | dois, filtrar, novo ID | fluxo, painel |
| Confirmar e executar | Resultado, volta pela aba Conversa | confirmado, lean, plano.id | fluxo, interface |
| Saldo, sinal, janela, custos | Resultado e regra | resumo e controle da referência | demo, fluxo |
| Consulta por sessão | Curva, conversa, operações | consultar, estudo e memória | interface, painel |
| Livro, tentativas, eventos, CSV | Operações | memória e escala de quantidade | demo, interface |
| Cenários, fases, mutações, métodos | Adversário | crítica e controles | demo, painel |
| Origem, limites, verificação, recibos | Evidências, parecer, exportar | apresentação e ZIP | fluxo, instalação |
| Histórico, busca e troca | Estudos e recentes | historico, estudo por ID | interface, AsOf |
| Comparação de pares, agenda e CSV | Comparar, voltar ao estudo | comparar, vínculo e lacunas | painel, fluxo |
| Inspeção e cenários AsOf | AsOf Lab do estudo local | corte, plano próprio, confirmação, bytes JSON | asof_web |
| Portátil | Estudo, consulta salva, calendário e casos de teto | canônicos intactos, sem HTTP | demo |

## Sistema visual

```design-tokens
{"fundo":"#0c110f","lateral":"#101613","editor":"#151d19","texto":"#eef2ea","acao":"#b3ee9b","referencia":"#a7b8d6","atencao":"#e6bf87","perda":"#f29781"}
```

A referência 01 fixa a paisagem procedural em perspectiva ortográfica. A 02 é a gravura estática. A 03 vira uma órbita curta, apenas enquanto há trabalho real. As referências 04 a 07 dão a sequência de revisão, curva, confronto e retorno à conversa. As 08 a 10 orientam a largura do editor, a quebra de linha e a leitura em duas colunas. A antiga vitrine clara duplicava o catálogo e dividia a atenção com o editor. Os exemplos agora pertencem à conversa.

DM Sans para controles, texto e números tabulares. Fraunces regular para pergunta e títulos de estudo. Código e identidades em monoespaçada. Ritmo de 4 px, lateral de 240 px, conversa até 734 px, linhas contínuas para o estudo e tracejadas para a referência. A cor acompanha sinal e nome. O recorte da curva nunca recalcula as métricas.

## Autoridade

O painel começa em **Português local**. A partir da candidata 0.4.0a4, a escolha de Azure abre uma prévia para cada transmissão, inclusive depois de consultar uma ferramenta. O pesquisador pode cancelar e voltar ao modo local. A tela distingue o envio autorizado, a interpretação com procedência, a revisão da DSL e do plano, a confirmação e o resultado calculado. [Veja os estados e limites](docs/INTELIGENCIA.md). Somente o servidor recebe as credenciais. O modelo não confirma, consulta o diário por conta própria, atribui preços ou emite parecer.

## Revisão na tela

A crítica comparou o início com a referência 01, a pausa com a 02, a atividade com a 03 e a investigação com as demais pranchas. O protótipo e o vídeo orientaram composição e ritmo. O diário, o motor e os dossiês fornecem os dados.

- Na primeira versão, a explicação de RETER descia demais. Reduzi a altura da curva em telas baixas e liguei o parecer ao calendário e às evidências. Os botões de período mudam o recorte da curva. A legenda identifica as séries e os retornos seguem no resumo do estudo inteiro.
- A DM Sans do kit usa dígitos de larguras distintas mesmo com a propriedade de números tabulares. Os dois recortes OFL `numerais-*.woff2` conservam o contorno de cada algarismo centralizado em um avanço uniforme. A coluna de dinheiro alinha à direita. A fonte Fraunces regular atende à direção explícita da marca. Esse é o motivo de manter as ocorrências A4 do ui-humanizer e o aviso de fonte do Impeccable.
- B6 e E6 apontam para a mesma máscara de transparência da serra. Ela desfaz a borda da gravura e preserva a cor sólida da página. A malha 3D usa alturas pré-calculadas, projeção das duas rotações e oclusão por coluna. O desenho para durante a digitação, fora da tela, com a guia oculta ou por escolha do usuário.
- A pergunta da sessão mudou de posição com a perda de foco do gráfico. A linha de ações ganhou posição estável. A seleção do rascunho volta ao retomar a conversa, o toque tem indicação própria e o menu devolve o foco ao fechar. Tabelas e abas longas conservam a rolagem local.

## Integração e regressões

Só a apresentação solicita `X-Quantirect-Leitura: 1` ao comparar. O servidor fornece diferenças entre grades publicadas de um cenário vinculado. A API original permanece disponível sem esse cabeçalho. Um arquivo de saldos não fornece atribuição causal. O navegador projeta coordenadas, aplica formatos e oferece os arquivos originais.

Com o pacote importável, Playwright e Chromium disponíveis, rode também na raiz do projeto

```sh
python -m ferramentas.testar_interface
python -m ferramentas.testar_painel
python -m ferramentas.testar_demo
python -m ferramentas.testar_sessoes
python -m ferramentas.testar_asof_web
```

A bateria integrada e a instalação isolada seguem as opções de `AGENTS.md`. O teste de interface cobre envio único, contexto após erro, retorno atrasado de outra conversa, vínculos de consulta, teclado, seis larguras, uso sem rede e envio de DSL com Canvas indisponível. Na DSL de juros sem prefixo de mercado, a resposta livre **LTN** ou **Tesouro Direto** resolve o esclarecimento.
