# Quantirect · desenvolvimento da 0.4

Comece por README.md, docs/ARQUITETURA.md, docs/VALIDACAO.md e docs/GARANTIAS.md. A RFC 001 foi aplicada. O repositório de trabalho é este. Os ZIPs antigos estão preservados fora deste pacote. Não edite o repasse nem carregue uma referência antiga no interpretador usado para validar a candidata.

## Como abrir uma frente

Escolha um problema verificável do roadmap. Reproduza o caso mínimo e grave o comportamento atual. Se afetar confirmação, tempo, unidades ou dados, registre o contrato, a hipótese e o resultado esperado antes de dividir o código. Combine arquivos de responsabilidade exclusiva para evitar alterações paralelas incompatíveis.

| Frente | Responsabilidade | Entrega esperada |
|---|---|---|
| C0 | Integração, contratos e versões | Instância aceita e recusada, justificativa de compatibilidade e migração |
| C1 | `fontes.py`, importadores, normalização e calendário | Entradas permitidas, recibos de versão, revisões antes e depois do corte e cobertura |
| C2 | Motores, API, dossiê, diário e conciliação | Estados intermediários, diferenças por campo e data, reprodução em outro processo |
| C3 | Interpretação, perguntas, painel e HTML | Casos semânticos anotados, controle negativo e testes de navegador sem cálculo financeiro duplicado |
| C4 | Verificadores, provas e adversário | Teoremas, dependências, mutações isoladas, interpretação limitada e trilha reproduzível |
| C5 | Revisão de caixa-preta e instalação limpa | Casos próprios reservados, artefato testado, comandos, ambiente e achados que permaneceram abertos |

O integrador mantém C0 e coordena trabalho paralelo após fixar as interfaces. C5 deve criar os próprios testes sem alterar o código revisado. Quando a equipe for pequena, uma pessoa pode assumir frentes compatíveis em sequência. A avaliação com pessoa externa é uma etapa própria.

## Antes de integrar

- Execute `python -m unittest discover -s tests -v` na árvore. Ative `CRIVO_TESTAR_LEAN=1` e indique `CRIVO_PILOTO` quando os arquivos autorizados estiverem presentes. Registre omissões separadamente.
- Reconstrua a roda em cópia limpa. Valide fora do projeto com `python ferramentas/testar_instalacao.py --lean --suite --tetos --piloto PASTA`. Com o SDK instalado, rode `python ferramentas/validar_casos.py resultados --lean --piloto PASTA`. Preserve os resultados anteriores.
- Qualquer nova semântica deve identificar quem muda, por quê, em qual evento e com que diferença financeira. Não altere expectativas anteriores ou tolerâncias só para passar. IDs de dados também incluem os leitores. Se esses arquivos mudarem, compare as camadas antes de versionar um novo conjunto de expectativas.
- Mantenha o recálculo independente fora do caminho de decisão. A interface deve mostrar as coberturas e lacunas que a API devolve. Não conceda aceite por semelhança de saldos, sugestão de IA, origem declarada ou exame parcial.
- Teste `ferramentas/testar_painel.py`, `ferramentas/testar_demo.py` e `ferramentas/testar_sessoes.py` após mudanças de UX. Verifique JSON, ZIP, CSV e operação sem rede. Novos resultados da demonstração exigem dossiês e verificações correspondentes.
- Registre comandos, arquivos, ambiente, esperados, resultados, regressões e lacunas. Nunca versione credenciais, diários, dados privados ou novos arquivos de mercado sem autorização. Revise o conteúdo da distribuição em área limpa antes de fechar o ZIP.

Na alfa, consulte docs/INSTRUMENTACAO.md, docs/CICLO_ORDENS.md e docs/SESSAO_DIARIA.md. O ensaio controlado de docs/PILOTO.md continua em aberto. As medições da alfa podem ser consultadas em evidencias/Sessoes.html. Rust, um provedor de IA e MCP permanecem opcionais ao fluxo determinístico.
