import itertools
import random
import time

from cashlane.change import make_change
from cashlane.money import value


def brute_force(amount, stock):
    denoms = sorted(stock)
    best = None
    for combo in itertools.product(*(range(stock[d] + 1) for d in denoms)):
        if sum(d * k for d, k in zip(denoms, combo)) == amount:
            n = sum(combo)
            if best is None or n < best:
                best = n
    return best


def test_zero():
    assert make_change(0, {}) == {}


def test_plain_greedy_case():
    assert make_change(380, {200: 5, 100: 5, 50: 5, 20: 5, 10: 5}) == {200: 1, 100: 1, 50: 1, 20: 1, 10: 1}


def test_greedy_trap_is_avoided():
    # Greedy takes the 50c and cannot finish. Three 20c work.
    assert make_change(60, {50: 1, 20: 3}) == {20: 3}


def test_impossible_returns_none():
    assert make_change(30, {20: 5}) is None
    assert make_change(500, {200: 2}) is None
    assert make_change(5, {}) is None


def test_respects_stock_limits():
    got = make_change(1000, {500: 1, 200: 1, 100: 10})
    assert value(got) == 1000
    assert got.get(500, 0) <= 1 and got.get(200, 0) <= 1


def test_feasibility_only_mode_still_pays_exactly():
    stock = {200: 3, 100: 1, 50: 2, 20: 4, 10: 1, 5: 2}
    got = make_change(735, stock, optimal=False)
    assert value(got) == 735
    assert all(got[d] <= stock[d] for d in got)


def test_matches_brute_force_on_random_small_stocks():
    rng = random.Random(7)
    denoms = [200, 100, 50, 20, 10, 5, 2, 1]
    for _ in range(300):
        stock = {d: rng.randint(0, 3) for d in rng.sample(denoms, 5)}
        amount = rng.randint(1, 600)
        got = make_change(amount, stock)
        want = brute_force(amount, stock)
        if want is None:
            assert got is None, (amount, stock)
        else:
            assert value(got) == amount and sum(got.values()) == want, (amount, stock, got)
            assert all(got[d] <= stock[d] for d in got)


def test_fast_enough_on_a_full_machine():
    stock = {2000: 60, 1000: 60, 500: 60, 200: 200, 100: 200, 50: 200, 20: 200, 10: 200, 5: 200, 2: 200, 1: 200}
    t = time.perf_counter()
    for amount in range(1, 10000, 37):
        assert value(make_change(amount, stock)) == amount
    assert time.perf_counter() - t < 2.0


def test_fast_when_exact_change_is_impossible_with_big_hoppers():
    # No 1c or 2c: every odd amount is impossible, and must fail fast even
    # with hundreds of coins per hopper (this used to take seconds).
    stock = {200: 500, 100: 500, 50: 500, 20: 500, 10: 500, 5: 500}
    t = time.perf_counter()
    for amount in range(1, 9999, 2):
        if amount % 5:
            assert make_change(amount, stock, optimal=False) is None
    assert time.perf_counter() - t < 2.0


def test_fast_when_large_coins_are_missing():
    # Only small coins left: the worst shape for the search.
    stock = {10: 200, 5: 200, 2: 200, 1: 200}  # €36 in total
    t = time.perf_counter()
    for amount in (3600, 3599, 3333, 2501, 1):
        got = make_change(amount, stock)
        assert value(got) == amount
    assert make_change(3601, stock) is None
    # Infeasible only after real searching: odd amount, one 5c, one 2c.
    assert make_change(3999, {10: 400, 5: 1, 2: 1}) is None
    assert time.perf_counter() - t < 2.0
