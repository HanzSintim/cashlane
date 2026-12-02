"""Simulate whole trading days through the real lane logic.

Each customer gets a random basket and, if they pay cash, a random
wallet. They feed it into the lane piece by piece exactly as the kiosk
would see it. When the machine refuses a note, they try smaller money,
and if nothing works they pay the rest by card. No staff refill during
the day, so the results show the worst case for one float.

Usage:
    python -m cashlane.daysim --days 20 --customers 300 --out results/daysim.json

Every number here comes from the model below, not from a real store.
The assumptions are parameters so they can be challenged and re-run.
"""

import argparse
import asyncio
import json
import math
import random
import statistics
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .devices import SimCardTerminal, SimCashAcceptor, SimDispenser
from .lane import Lane
from .money import value
from .profiles import PROFILES, Profile

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


@dataclass
class Assumptions:
    customers_per_day: int = 300        # one busy lane, about 12 open hours
    cash_share: float = 0.40            # share of customers who start paying cash
    items_mean: float = 6.0             # items per basket (geometric)
    item_price_median: int = 250        # cents
    item_price_sigma: float = 0.75      # lognormal spread of item prices
    coins_first_share: float = 0.4      # cash payers who use coins before notes
    refill_every: int = 0               # staff check every N customers (0 = never)
    # Faults: chance that a payout jams part way. Staff clear it at their
    # next check (so with refill_every = 0 it stays jammed all day).
    jam_per_payout: float = 0.0
    # Time model, seconds. Rough figures for a first estimate; change them
    # after timing real people at a real lane.
    t_start: float = 8.0                # walk up, put the basket down
    t_per_item: float = 3.0             # scan and bag one item
    t_card: float = 12.0                # insert or tap, PIN, approval
    t_note: float = 4.0                 # take out, insert, validator reads and stacks
    t_coin: float = 1.8                 # pick a coin, drop it, validate
    t_refused: float = 4.0              # piece comes back, customer picks another
    t_per_coin_out: float = 0.15        # hopper payout speed
    t_take_change: float = 4.0          # collect change from the cup
    t_end: float = 5.0                  # receipt, pick up bags


@dataclass
class DayResult:
    profile: str
    seed: int
    customers: int = 0
    cash_customers: int = 0
    refused_inserts: int = 0
    customers_refused: int = 0          # saw at least one refusal
    forced_to_card: int = 0             # cash customer had to finish by card
    vouchers: int = 0
    voucher_value: int = 0
    rounding_gifts: int = 0
    rounding_value: int = 0
    cash_taken: int = 0
    change_paid: int = 0
    change_pieces: int = 0
    first_empty_customer: int | None = None
    first_empty_denom: int | None = None
    end_stock: dict = field(default_factory=dict)
    paid_out: dict = field(default_factory=dict)      # pieces dispensed, per denomination
    taken_in: dict = field(default_factory=dict)      # pieces accepted, per denomination
    refill_visits: int = 0
    refill_pieces: dict = field(default_factory=dict)
    cashbox_pieces: int = 0
    jams: int = 0
    customers_during_fault: int = 0     # cash customers who came while change was out of order
    time_cash: float = 0.0              # total service seconds, cash customers
    time_card: float = 0.0              # total service seconds, card only customers
    time_mixed: float = 0.0             # cash customers who finished by card
    seconds: float = 0.0


# ----------------------------------------------------------------- model
def item_price(rng: random.Random, a: Assumptions) -> int:
    euros = math.exp(rng.gauss(math.log(a.item_price_median), a.item_price_sigma))
    cents = max(19, int(euros))
    # Shelf prices cluster on endings like .x9 and .x5.
    ending = rng.random()
    if ending < 0.45:
        cents = cents // 10 * 10 + 9
    elif ending < 0.65:
        cents = cents // 10 * 10 + 5
    elif ending < 0.80:
        cents = cents // 10 * 10
    return cents


def basket(rng: random.Random, a: Assumptions) -> tuple[int, int]:
    """(total in cents, number of items)"""
    n = 1
    while rng.random() > 1 / a.items_mean:
        n += 1
    return sum(item_price(rng, a) for _ in range(n)), n


COIN_WEIGHTS = {200: 6, 100: 8, 50: 8, 20: 12, 10: 14, 5: 14, 2: 18, 1: 20}


def wallet(rng: random.Random, total: int) -> list[int]:
    """Random contents of a purse. Always enough notes to cover the basket."""
    pieces: list[int] = []
    for note, lam in ((500, 0.6), (1000, 0.7), (2000, 0.9), (5000, 0.3)):
        pieces += [note] * poisson(rng, lam)
    n_coins = poisson(rng, 7)
    denoms, weights = zip(*COIN_WEIGHTS.items())
    pieces += rng.choices(denoms, weights, k=n_coins)
    while value_of(pieces) < total:  # people paying cash bring enough cash
        pieces.append(rng.choice((1000, 2000, 2000, 5000)))
    return pieces


def poisson(rng: random.Random, lam: float) -> int:
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


def value_of(pieces: list[int]) -> int:
    return sum(pieces)


def payment_plan(rng: random.Random, purse: list[int], due: int, coins_first: bool) -> list[int]:
    """Order in which this customer would like to put money in."""
    purse = sorted(purse, reverse=True)
    plan: list[int] = []
    remaining = due
    if coins_first:
        # Use coins to clear the cents part, then notes for the rest.
        coins = [c for c in purse if c < 500]
        target = remaining % 500
        chosen = exact_subset(coins, target)
        if chosen:
            for c in chosen:
                purse.remove(c)
            plan += chosen
            remaining -= sum(chosen)
    if remaining > 0:
        notes = sorted([p for p in purse if p >= 500])
        single = next((n for n in notes if n >= remaining), None)
        if single is not None:
            plan.append(single)
            purse.remove(single)
        else:
            for n in sorted(notes, reverse=True):
                if remaining <= 0:
                    break
                plan.append(n)
                purse.remove(n)
                remaining -= n
    plan += sorted(purse)  # whatever is left, smallest first, as fallbacks
    return plan


def exact_subset(coins: list[int], target: int) -> list[int] | None:
    """Small subset sum: which coins make exactly `target`."""
    if target == 0:
        return []
    reach = {0: []}
    for c in coins:
        for s, used in list(reach.items()):
            t = s + c
            if t <= target and t not in reach:
                reach[t] = used + [c]
    return reach.get(target)


# ----------------------------------------------------------------- run
async def run_day(profile: Profile, seed: int, a: Assumptions) -> DayResult:
    rng = random.Random(seed)
    res = DayResult(profile=profile.name, seed=seed)
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "catalog.json").write_text(CATALOG.read_text(encoding="utf-8"), encoding="utf-8")
        lane = Lane(tmp, SimCashAcceptor(speed=0), SimDispenser(speed=0), SimCardTerminal(speed=0),
                    profile=profile, journal=False)
        # Faults draw from their own random stream, so switching them on
        # does not change the customers, baskets or wallets.
        fault_rng = random.Random(seed + 1_000_003)
        for i in range(a.customers_per_day):
            total, n_items = basket(rng, a)
            lane.session.items = [{"code": "SIM", "name": "Basket", "price": total, "qty": 1}]
            res.customers += 1
            t = a.t_start + n_items * a.t_per_item + a.t_end
            if rng.random() >= a.cash_share:
                await lane.pay_card()
                res.time_card += t + a.t_card
            else:
                res.cash_customers += 1
                if lane.dispenser.fault:
                    res.customers_during_fault += 1
                elif a.jam_per_payout and fault_rng.random() < a.jam_per_payout:
                    lane.dispenser.jam_next = True
                await lane.pay_cash()
                purse = wallet(rng, total)
                plan = payment_plan(rng, purse, total, rng.random() < a.coins_first_share)
                refused_here = 0
                for piece in plan:
                    if lane.session.state != "cash":
                        break
                    before = len(lane.session.cash_in)
                    await lane.acceptor.insert(piece)
                    t += a.t_note if piece >= 500 else a.t_coin
                    if len(lane.session.cash_in) == before:
                        refused_here += 1
                        t += a.t_refused
                if refused_here:
                    res.customers_refused += 1
                    res.refused_inserts += refused_here
                mixed = lane.session.state == "cash"
                if mixed:
                    res.forced_to_card += 1
                    await lane.pay_card()
                    t += a.t_card
                coins_out = sum(lane.session.change_given.values())
                if coins_out:
                    t += coins_out * a.t_per_coin_out + a.t_take_change
                if mixed:
                    res.time_mixed += t
                else:
                    res.time_cash += t
                if lane.dispenser.fault and not getattr(lane, "_sim_fault_counted", False):
                    res.jams += 1
                    lane._sim_fault_counted = True
            s = lane.session
            res.cash_taken += s.cash_total
            res.change_paid += value(s.change_given)
            res.change_pieces += sum(s.change_given.values())
            for d, n in s.change_given.items():
                res.paid_out[str(d)] = res.paid_out.get(str(d), 0) + n
            for d in s.cash_in:
                res.taken_in[str(d)] = res.taken_in.get(str(d), 0) + 1
            if s.voucher_out:
                res.vouchers += 1
                res.voucher_value += s.voucher_out["amount"]
            if s.rounding_gift:
                res.rounding_gifts += 1
                res.rounding_value += s.rounding_gift
            if res.first_empty_customer is None:
                empty = [d for d in profile.recyclable if lane.inventory.stock[d] == 0]
                if empty:
                    res.first_empty_customer, res.first_empty_denom = i + 1, empty[0]
            await lane.new_session()
            if a.refill_every and (i + 1) % a.refill_every == 0:
                if lane.dispenser.fault:
                    await lane.clear_fault()     # staff clear the jam on their round
                    lane._sim_fault_counted = False
                inv = lane.inventory
                low = [d for d in profile.recyclable if inv.stock[d] < profile.low[d]]
                if low:
                    res.refill_visits += 1
                    for d in low:
                        added = inv.refill(d, profile.float[d] - inv.stock[d])
                        res.refill_pieces[str(d)] = res.refill_pieces.get(str(d), 0) + added
        res.end_stock = {str(d): n for d, n in lane.inventory.stock.items()}
        res.cashbox_pieces = lane.inventory.cashbox_pieces()
    res.seconds = round(time.perf_counter() - t0, 2)
    return res


def summarise(days: list[DayResult]) -> dict:
    def stat(key, scale=1.0):
        xs = [getattr(d, key) * scale for d in days]
        xs_sorted = sorted(xs)
        return {"mean": round(statistics.fmean(xs), 2),
                "p95": round(xs_sorted[min(len(xs) - 1, int(0.95 * len(xs)))], 2),
                "max": round(max(xs), 2)}
    cash = sum(d.cash_customers for d in days) or 1
    empties = [d.first_empty_customer for d in days if d.first_empty_customer]
    denoms = sorted({k for d in days for k in (*d.paid_out, *d.taken_in)}, key=int, reverse=True)
    # Net pieces a recycler loses per day: what it pays out minus what
    # customers feed back into it. This sizes the float.
    drain = {k: round(statistics.fmean(d.paid_out.get(k, 0) - d.taken_in.get(k, 0) for d in days), 1)
             for k in denoms}
    return {
        "net_drain_pieces_per_day": drain,
        "refill_visits_per_day": stat("refill_visits"),
        "days": len(days),
        "cash_customers_per_day": stat("cash_customers"),
        "pct_cash_customers_refused": round(100 * sum(d.customers_refused for d in days) / cash, 2),
        "pct_cash_customers_forced_to_card": round(100 * sum(d.forced_to_card for d in days) / cash, 2),
        "vouchers_per_day": stat("vouchers"),
        "voucher_eur_per_day": stat("voucher_value", 0.01),
        "rounding_gifts_per_day": stat("rounding_gifts"),
        "rounding_eur_per_day": stat("rounding_value", 0.01),
        "change_pieces_per_day": stat("change_pieces"),
        "days_with_an_empty_recycler": len(empties),
        "earliest_empty_customer": min(empties) if empties else None,
        "cashbox_pieces_per_day": stat("cashbox_pieces"),
        "jams_per_day": stat("jams"),
        "cash_customers_during_fault_per_day": stat("customers_during_fault"),
        **timing(days),
    }


def timing(days: list[DayResult]) -> dict:
    """Average seconds per customer, and the most customers a lane could
    serve in an hour if people arrived back to back."""
    cash_n = sum(d.cash_customers - d.forced_to_card for d in days) or 1
    mixed_n = sum(d.forced_to_card for d in days)
    card_n = sum(d.customers - d.cash_customers for d in days) or 1
    total_t = sum(d.time_cash + d.time_card + d.time_mixed for d in days)
    total_n = sum(d.customers for d in days) or 1
    return {
        "seconds_per_cash_customer": round(sum(d.time_cash for d in days) / cash_n, 1),
        "seconds_per_card_customer": round(sum(d.time_card for d in days) / card_n, 1),
        "seconds_per_cash_then_card_customer": round(sum(d.time_mixed for d in days) / mixed_n, 1) if mixed_n else None,
        "seconds_per_customer": round(total_t / total_n, 1),
        "max_customers_per_hour": round(3600 * total_n / total_t, 1),
    }


async def main_async(args) -> dict:
    a = Assumptions(customers_per_day=args.customers, cash_share=args.cash_share,
                    refill_every=args.refill_every, jam_per_payout=args.jam_rate)
    out = {"assumptions": asdict(a), "profiles": {}}
    for name in args.profiles:
        profile = PROFILES[name]
        days = [await run_day(profile, seed, a) for seed in range(args.days)]
        out["profiles"][name] = {
            "title": profile.title, "round_up_max": profile.round_up_max,
            "summary": summarise(days), "days": [asdict(d) for d in days],
        }
        s = out["profiles"][name]["summary"]
        print(f"{name:24} refused {s['pct_cash_customers_refused']:5.1f}%  "
              f"to card {s['pct_cash_customers_forced_to_card']:5.1f}%  "
              f"vouchers/day {s['vouchers_per_day']['mean']:5.1f}  "
              f"gift/day €{s['rounding_eur_per_day']['mean']:.2f}  "
              f"empty days {s['days_with_an_empty_recycler']}/{len(days)}  "
              f"refills/day {s['refill_visits_per_day']['mean']:.1f}")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--days", type=int, default=20)
    p.add_argument("--customers", type=int, default=300)
    p.add_argument("--cash-share", type=float, default=0.40)
    p.add_argument("--refill-every", type=int, default=0,
                   help="staff top up low recyclers every N customers (0 = never)")
    p.add_argument("--jam-rate", type=float, default=0.0,
                   help="chance that a cash sale's payout jams (0 = never)")
    p.add_argument("--profiles", nargs="+", default=list(PROFILES))
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    out = asyncio.run(main_async(args))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(out, indent=1))
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
