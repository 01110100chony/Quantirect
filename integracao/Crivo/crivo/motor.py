"""Contabilidade inteira em centavos e centésimos de título, sem operações reais."""

from bisect import bisect_left

from .linguagem import Erro

CAPITAL = 10_000_000
INICIO = "2019-01-01"
CORTE = "2023-01-01"


def teto(a, b):
    return (a + b - 1) // b


def juros(caixa, taxas):
    for taxa in taxas:
        caixa += (caixa * taxa + 50_000_000) // 100_000_000
    return caixa


def ordem(q, compra, venda, custo):
    """Retorna fluxo em caixa, tarifa adicional e spread implícito de entrada."""
    bruto = teto(q * compra, 100) if q > 0 else (-q) * venda // 100
    tarifa = teto(bruto * custo, 10_000)
    return (-bruto if q > 0 else bruto) - tarifa, tarifa, teto(max(q, 0) * (compra - venda), 100)


def executar(plano, mercado, inicio=None, *, fase=0, sinais=None, fim=None, liquidar=True):
    """O corte de pesquisa não antecipa a liquidação contratada para o fim da série."""
    inicio = mercado.inicio_estudo if inicio is None else inicio
    primeiro = bisect_left(mercado.dias, inicio)
    ultimo = len(mercado.dias) - 1 if fim is None else mercado.dias.index(fim)
    if not 0 <= fase < plano.passo:
        raise Erro("Fase inválida")
    if primeiro > ultimo or primeiro == ultimo and liquidar:
        raise Erro("Período insuficiente")
    caixa = referencia = CAPITAL
    qtd = 0
    titulo = None
    dias, ordens, decisoes = [], [], []
    for i in range(primeiro, ultimo + 1):
        data, livro = mercado.dias[i], mercado.livros[i]
        if i > primeiro:
            caixa = juros(caixa, mercado.juros[i])
            referencia = juros(referencia, mercado.juros[i])
        if titulo and titulo not in livro:
            raise Erro("Falta preço para marcar posição em " + data)

        def negociar(v, delta):
            nonlocal caixa, qtd, titulo
            if not delta:
                return
            _, compra, venda = livro[v]
            fluxo, taxa, spread = ordem(delta, compra, venda, plano.custo)
            caixa += fluxo
            qtd += delta
            if caixa < 0 or qtd < 0:
                raise Erro("Operação sem cobertura")
            titulo = v if qtd else None
            ordens.append(
                dict(
                    dia=data,
                    vencimento=v,
                    q=delta,
                    pu=compra if delta > 0 else venda,
                    fluxo=fluxo,
                    tarifa=taxa,
                    spread=spread,
                    caixa=caixa,
                )
            )

        final = liquidar and i == ultimo
        rebalancear = (i - primeiro) % plano.passo == fase or final
        if rebalancear:
            alvo = (
                0
                if final
                else (plano.sinal(mercado.taxas, i) if sinais is None else sinais[i])
            )
            t = i - plano.atraso
            v = mercado.longos[t]
            if titulo and (not alvo or titulo != v):
                negociar(titulo, -qtd)
            if alvo:
                if v not in livro:
                    raise Erro("Falta cotação para o vencimento do sinal")
                _, a, b = livro[v]
                patrimonio = caixa + qtd * b // 100
                # Maior lote até o alvo bruto que ainda respeite o teto após custos.
                hi = patrimonio * alvo // (100 * a)
                lo = 0
                while lo < hi:
                    meio = (lo + hi + 1) // 2
                    saldo = caixa + ordem(meio - qtd, a, b, plano.custo)[0]
                    posicao = meio * b // 100
                    if saldo >= 0 and posicao * 10000 <= plano.limite * (saldo + posicao):
                        lo = meio
                    else:
                        hi = meio - 1
                negociar(v, lo - qtd)
        posicao = qtd * livro[titulo][2] // 100 if qtd else 0
        nav = caixa + posicao
        if rebalancear:
            if posicao * 10000 > plano.limite * nav or not 0 < plano.limite <= 8000:
                raise Erro("Limite excedido após execução")
            decisoes.append(
                dict(
                    i=i,
                    dia=data,
                    fonte=mercado.dias[t],
                    taxa=mercado.taxas[t],
                    alvo=alvo,
                    titulo=v,
                    posicao=posicao,
                    nav=nav,
                    final=final,
                )
            )
        dias.append(
            dict(
                dia=data,
                nav=nav,
                selic=referencia,
                caixa=caixa,
                posicao=posicao,
                titulo=titulo,
                q=qtd,
                acima=posicao * 10000 > plano.limite * nav,
            )
        )
    return dict(dias=dias, ordens=ordens, decisoes=decisoes)
