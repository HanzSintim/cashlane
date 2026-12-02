"""Change making with a limited stock of each note and coin.

Greedy is not enough once stock runs low: owing 60c with one 50c and
three 20c and no 10c, greedy takes the 50c and gets stuck, while three
20c pay it. This search is exact: it returns the fewest pieces that pay
the amount from what is actually in the machine, or None.
"""

from functools import lru_cache


def make_change(amount: int, stock: dict[int, int], optimal: bool = True) -> dict[int, int] | None:
    if amount < 0:
        raise ValueError("amount must be >= 0")
    if amount == 0:
        return {}

    denoms = sorted((d for d, n in stock.items() if n > 0 and d <= amount), reverse=True)
    if not denoms:
        return None
    counts = [stock[d] for d in denoms]
    n = len(denoms)

    # suffix[i] = most money payable using denoms[i:]
    suffix = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        suffix[i] = suffix[i + 1] + denoms[i] * counts[i]

    @lru_cache(maxsize=None)
    def feasible(i: int, rem: int) -> bool:
        if rem == 0:
            return True
        if i == n or rem > suffix[i]:
            return False
        d = denoms[i]
        if i == n - 1:
            return rem % d == 0 and rem // d <= counts[i]
        for k in range(min(counts[i], rem // d), -1, -1):
            if feasible(i + 1, rem - k * d):
                return True
        return False

    if not feasible(0, amount):
        return None

    best: list = [None, float("inf")]
    used = [0] * n

    def search(i: int, rem: int, pieces: int) -> bool:
        if rem == 0:
            if pieces < best[1]:
                best[0], best[1] = list(used), pieces
            return True
        if i == n or not feasible(i, rem):
            return False
        d = denoms[i]
        # Lower bound: even using only this (largest remaining) piece.
        if pieces + -(-rem // d) >= best[1]:
            return False
        for k in range(min(counts[i], rem // d), -1, -1):
            used[i] = k
            if search(i + 1, rem - k * d, pieces + k) and not optimal:
                return True
        used[i] = 0
        return best[0] is not None

    search(0, amount, 0)
    return {denoms[i]: k for i, k in enumerate(best[0]) if k}
