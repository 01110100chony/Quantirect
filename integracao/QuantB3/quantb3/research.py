"""Reamostragem pareada do QuantB3. O diário de pesquisa fica em crivoq."""
from random import Random


def _interval(deltas):
    """Percentis da média diária sob reamostragem circular de blocos pareados de 5 pregões."""
    n = len(deltas)
    if n < 30:
        return None
    rng = Random(2024)
    totals = [sum(deltas[(i + j) % n] for j in range(5)) for i in range(n)]
    blocks, rest = divmod(n, 5)
    means = []
    for _ in range(1000):
        total = sum(totals[rng.randrange(n)] for _ in range(blocks))
        tail = rng.randrange(n)
        total += sum(deltas[(tail + j) % n] for j in range(rest))
        means.append((total / n) * 10000)
    means.sort()
    return [means[24], means[974]]
