"""Studies built on the day simulation, to support the hardware decision.

    python -m cashlane.studies --days 10 --out results/my_studies.json

1. Cash share: does the answer change if 20% or 60% of customers pay cash?
2. Float size: how big must the €2 and €1 hoppers be for a whole day
   with nobody topping them up (build without a note recycler)?
3. Faults: what do payout jams cost in vouchers and refused customers?
4. Time: how long does a cash customer take compared with card, and how
   many customers can one lane serve per hour?

Same model and caveats as daysim.py: every number comes from the model.
"""

import argparse
import asyncio
import json
import time
from dataclasses import asdict, replace
from pathlib import Path

from .daysim import Assumptions, run_day, summarise
from .profiles import PROFILES


async def cell(profile, days: int, **kw) -> dict:
    a = Assumptions(**kw)
    results = [await run_day(profile, seed, a) for seed in range(days)]
    return summarise(results)


def pick(s: dict) -> dict:
    return {
        "refused_pct": s["pct_cash_customers_refused"],
        "to_card_pct": s["pct_cash_customers_forced_to_card"],
        "refills_per_day": s["refill_visits_per_day"]["mean"],
        "eur2_drain_per_day": s["net_drain_pieces_per_day"].get("200"),
        "round_up_eur_per_day": s["rounding_eur_per_day"]["mean"],
        "vouchers_per_day": s["vouchers_per_day"]["mean"],
        "voucher_eur_per_day": s["voucher_eur_per_day"]["mean"],
        "jams_per_day": s["jams_per_day"]["mean"],
        "cash_customers_during_fault_per_day": s["cash_customers_during_fault_per_day"]["mean"],
        "earliest_empty_customer": s["earliest_empty_customer"],
        "days_with_an_empty_recycler": s["days_with_an_empty_recycler"],
        "seconds_per_cash_customer": s["seconds_per_cash_customer"],
        "seconds_per_card_customer": s["seconds_per_card_customer"],
        "seconds_per_customer": s["seconds_per_customer"],
        "max_customers_per_hour": s["max_customers_per_hour"],
    }


def table(title: str, cols: list[str], rows: list[list]) -> None:
    print(f"\n{title}")
    widths = [max(len(str(x)) for x in [c, *(r[i] for r in rows)]) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    for r in rows:
        print("  ".join(str(x).ljust(w) for x, w in zip(r, widths)))


async def main_async(days: int) -> dict:
    out: dict = {"days_per_cell": days, "assumptions": asdict(Assumptions())}

    # 1. Cash share sensitivity, staff check about hourly.
    rows, data = [], {}
    for name in ("full_recycler", "nv9_8_hoppers", "nv9_6_hoppers_roundup"):
        for share in (0.2, 0.4, 0.6):
            r = pick(await cell(PROFILES[name], days, cash_share=share, refill_every=25))
            data[f"{name}@{share}"] = r
            rows.append([name, f"{int(share * 100)}%", r["refused_pct"], r["refills_per_day"],
                         r["eur2_drain_per_day"], r["round_up_eur_per_day"], r["max_customers_per_hour"]])
    out["cash_share"] = data
    table("1. Cash share (staff check every 25 customers)",
          ["build", "cash", "refused %", "top ups/day", "€2 drain/day", "round up €/day", "max cust/h"], rows)

    # 2. Float size for a day with no top up (no note recycler).
    base = PROFILES["nv9_8_hoppers"]
    rows, data = [], {}
    for scale in (1, 2, 3, 4):
        flt, cap = dict(base.float), dict(base.capacity)
        for d in (200, 100):
            flt[d] = base.float[d] * scale
            cap[d] = max(cap[d], flt[d])
        prof = replace(base, name=f"nv9_8_hoppers_x{scale}", float=flt, capacity=cap)
        r = pick(await cell(prof, days, refill_every=0))
        data[f"x{scale}"] = {"eur2_float": flt[200], "eur1_float": flt[100], **r}
        rows.append([f"x{scale}", flt[200], flt[100], r["refused_pct"], r["to_card_pct"],
                     r["earliest_empty_customer"] or "never", r["days_with_an_empty_recycler"]])
    out["float_size"] = data
    table("2. Float size, no top up all day (note validator + 8 hoppers)",
          ["float", "€2 coins", "€1 coins", "refused %", "to card %", "earliest empty", "days empty"], rows)

    # 3. Payout faults, staff check about hourly.
    rows, data = [], {}
    for rate in (0.0, 0.002, 0.01, 0.05):
        r = pick(await cell(base, days, refill_every=25, jam_per_payout=rate))
        data[str(rate)] = r
        rows.append([f"1 in {int(1 / rate)}" if rate else "never", r["jams_per_day"], r["vouchers_per_day"],
                     r["voucher_eur_per_day"], r["cash_customers_during_fault_per_day"], r["refused_pct"]])
    out["faults"] = data
    table("3. Payout jams (note validator + 8 hoppers, staff check every 25 customers)",
          ["jam chance per cash sale", "jams/day", "vouchers/day", "voucher €/day", "cash customers met a fault", "refused %"], rows)

    # 4. Time per customer.
    r = data["0.0"]
    out["timing"] = {k: r[k] for k in ("seconds_per_cash_customer", "seconds_per_card_customer",
                                       "seconds_per_customer", "max_customers_per_hour")}
    table("4. Time per customer (note validator + 8 hoppers, 40% cash)",
          ["cash customer s", "card customer s", "average s", "max customers/hour"],
          [[r["seconds_per_cash_customer"], r["seconds_per_card_customer"], r["seconds_per_customer"],
            r["max_customers_per_hour"]]])
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--days", type=int, default=10)
    # Reruns go to their own file so the published results/studies.json stays put.
    p.add_argument("--out", type=Path, default=Path("results/my_studies.json"))
    args = p.parse_args()
    t0 = time.perf_counter()
    out = asyncio.run(main_async(args.days))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=1))
    print(f"\nwrote {args.out} in {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    main()
