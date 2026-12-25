from tempfile import TemporaryDirectory
from test_c5 import nova_identidade
from crivoq import Auditor, exemplos, reabrir, exportar
with TemporaryDirectory() as pasta:
    a = Auditor(pasta, lean=False)
    plano = a.preparar(exemplos()[10]['texto'])
    e = a.executar(plano, confirmado=plano['id'])
    assert reabrir(exportar(e))['id'] == e['id']
    for chave, valor in [
        ('lean', {**e['lean'], 'estado': 'PASSOU'}),
        ('adversario', {'estado': 'PASSOU', 'detalhe': 'Declaração avulsa'}),
        ('conclusao', 'APROVADO')
    ]:
        falso = nova_identidade({**e, chave: valor})
        try:
            importado = reabrir(exportar(falso))
            replica = a.reproduzir(importado)
            print(chave, 'aceito na leitura', {k: replica[k] for k in ('escopo', 'recibos_identicos', 'aceite_herdado')})
        except ValueError as erro:
            print(chave, 'recusado', erro)
