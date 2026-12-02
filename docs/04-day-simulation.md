# Hardware choice: the day simulation

Before buying hardware, the key question is: **which build lets cash customers pay without being turned away, and how much staff work does it need?** `cashlane/daysim.py` answers it by running whole trading days of simulated customers through the real checkout code.

## How it works

For each hardware profile, and for each simulated day:

1. A fresh lane starts with that profile's standard float.
2. 300 customers come through, one after another.
3. Each gets a random basket. 40% start paying cash, the rest pay by card.
4. A cash customer gets a random wallet and puts money in **piece by piece through the same code path the kiosk uses**, including the acceptance rule and the validator inhibits.
5. If the lane refuses a piece, the customer tries their other money, smallest first. If nothing in the wallet is accepted, they pay the rest by card.
6. Optionally, staff check the lane every N customers and top up any hopper below its low mark back to the standard float.
7. Everything is counted: refused pieces, customers forced to card, vouchers, round up gifts, coins paid out and taken in per piece, when the first hopper ran empty, refills.

20 days per profile, each day with its own random seed, so results are repeatable.

## The model, and why

Every number comes from this model, not from a real shop. Each assumption is a setting that can be changed and the study re-run.

| Assumption | Value | Reasoning |
| --- | --- | --- |
| Customers per day | 300 | One busy lane over about 12 opening hours. |
| Share paying cash | 40% | A middle value for France; change with `--cash-share` to test 20% or 60%. |
| Items per basket | geometric, mean 6 | Self checkout baskets are small. |
| Item price | lognormal, median €2.50 | Typical grocery prices. |
| Price endings | 45% end in 9, 20% in 5, 15% in 0, the rest any | Shelf prices cluster on these endings. |
| Wallet notes | Poisson counts: €5 (0.6), €10 (0.7), €20 (0.9), €50 (0.3); topped up with notes until the basket is covered | People paying cash bring enough. |
| Wallet coins | about 7 coins, weighted towards small coins | Purses fill up with 1c, 2c and 5c. |
| Payment habit | 40% clear the cents with coins first, then use a note; 60% use the smallest single note that covers the total | Two common habits. |
| Staff | none, or a check every 25 customers (about hourly) | The two extremes worth comparing. |

## Results

Two runs of 20 days each are saved in `results/`: `daysim_no_refill.json` and `daysim_hourly_refill.json`. Each file holds the assumptions, a summary per profile, and every day in full.

### With a staff check about every hour

| Build | Cash customers refused at least once | Top ups per day | Round up given away per day | €2 coins drained per day |
| --- | --- | --- | --- | --- |
| Note recycler + 8 coin hoppers | 0% | 5.5 | €0 | 79 |
| Note validator + 8 coin hoppers | 0% | 2.3 | €0 | 493 |
| Note validator + 6 hoppers (no 1c, 2c), exact change only | **74.5%** | 0.3 | €0 | 135 |
| Note validator + 6 hoppers, change rounded up to 5c | 0% | 2.3 | €2.41 | 496 |
| Note validator + 4 hoppers, change rounded up to 10c | 0% | 2.2 | €5.54 | 501 |

### With no staff help all day

| Build | Cash customers refused at least once | Forced to finish by card | Earliest customer who found a hopper empty |
| --- | --- | --- | --- |
| Note recycler + 8 coin hoppers | 17.1% | 11.5% | 99th |
| Note validator + 8 coin hoppers | 17.4% | 13.4% | 71st |
| Note validator + 6 hoppers, exact change only | 74.5% | 67.1% | never (nobody gets change) |
| 6 hoppers, rounded up to 5c | 18.4% | 14.4% | 71st |
| 4 hoppers, rounded up to 10c | 12.5% | 10.1% | 91st |

## What it means for the purchase

1. **Exact change needs 1c and 2c hoppers, or a round up policy.** Without either, three quarters of cash customers get a note refused, because almost every change amount ends in an odd cent. Rounding change up in the customer's favour costs about €2.40 a day (to 5c) or €5.50 a day (to 10c) on this model.
2. **Coins flow one way.** Notes go into the cashbox but change comes out in coins. Without a note recycler the €2 hopper loses about 490 coins (about €990) a day, so it must be large and topped up about twice a day.
3. **A note recycler cuts that drain by about six times** (79 €2 coins a day), because small notes come back out as change. It is the expensive part, so the simulation lets the shop weigh its price against staff time.
4. **Someone has to look at the lane.** With an hourly check, no build that can pay exact change refused anyone. With nobody, every build starts refusing notes part way through the day.

For a first prototype the evidence points to **a note validator (no payout) with 8 coin hoppers**, or 6 hoppers with the round up policy if 1c and 2c hoppers are hard to get, plus large €2 and €1 hoppers.

## Run it yourself

```
.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25 --out results\my_run.json
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--days` | 20 | Days per profile. |
| `--customers` | 300 | Customers per day. |
| `--cash-share` | 0.40 | Share of customers who start paying cash. |
| `--refill-every` | 0 | Staff check every N customers; 0 means never. |
| `--profiles` | all | Which profiles to run, by name. |
| `--out` | none | Where to write the full JSON results. |

A 300 customer day takes under a second, so a full study takes about two minutes.

## Limits of the model

* Customers, baskets and wallets are invented to be plausible; real till data from a shop would replace them.
* Devices never fail in the study, so it shows the change stock, not jams. Faults are covered by the [tests](10-tests.md).
* Only one lane, and no queue: it measures the machine, not waiting times.
