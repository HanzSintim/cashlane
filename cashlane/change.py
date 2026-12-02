"""Change making with a limited stock of each note and coin.

Greedy is not enough once stock runs low: owing 60c with one 50c and
three 20c and no 10c, greedy takes the 50c and gets stuck, while three
20c pay it. This search is exact: it returns the fewest pieces that pay
the amount from what is actually in the machine, or None.

How it stays fast: first it builds, for every suffix of the denomination
list, the set of amounts that suffix can pay (a bitset in a Python int,
built by shifting; counts are split into powers of two so a stock of 500
coins costs 9 shifts, not 500). After that, "can the rest still be paid?"
is one bit test, so the search never walks into a dead end, and a
branch-and-bound cut stops each level as soon as using fewer of the
current piece cannot beat the best answer found so far.
"""


def make_change(amount: int, stock: dict[int, int], optimal: bool = True) -> dict[int, int] | None:
    if amount < 0:
        raise ValueError("amount must be >= 0")
    if amount == 0:
        return {}

    denoms = sorted((d for d, n in stock.items() if n > 0 and d <= amount), reverse=True)
    n = len(denoms)
    if not n:
        return None
    counts = [stock[d] for d in denoms]
    mask = (1 << (amount + 1)) - 1

    # reach[i] has bit x set if denoms[i:] can pay exactly x.
    reach = [0] * (n + 1)
    reach[n] = 1
    for i in range(n - 1, -1, -1):
        r, left, part, d = reach[i + 1], counts[i], 1, denoms[i]
        while left > 0:
            take = min(part, left)
            r |= (r << (d * take)) & mask
            left -= take
            part *= 2
        reach[i] = r
    if not (reach[0] >> amount) & 1:
        return None

    best_pieces = [amount + 1]
    best_used: list[list[int] | None] = [None]
    used = [0] * n

    def search(i: int, rem: int, pieces: int) -> bool:
        if rem == 0:
            if pieces < best_pieces[0]:
                best_pieces[0], best_used[0] = pieces, used[:]
            return True
        d = denoms[i]
        nxt = denoms[i + 1] if i + 1 < n else 0
        after = reach[i + 1]
        for k in range(min(counts[i], rem // d), -1, -1):
            r2 = rem - k * d
            if not (after >> r2) & 1:
                continue
            # Fewest pieces still possible on this branch. It only grows as
            # k falls (each piece dropped needs >= 1 smaller piece), so once
            # it cannot beat the best, no smaller k can either.
            bound = pieces + k + (-(-r2 // nxt) if r2 else 0)
            if bound >= best_pieces[0]:
                break
            used[i] = k
            found = search(i + 1, r2, pieces + k)
            used[i] = 0
            if found and not optimal:
                return True
        return best_used[0] is not None

    search(0, amount, 0)
    return {denoms[i]: k for i, k in enumerate(best_used[0]) if k}
