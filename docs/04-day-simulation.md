# Hardware choice: the day simulation

**English** · [Français](fr/04-simulation.md)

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

## Further studies

`cashlane/studies.py` runs four more questions on the same model, 10 days per scenario. Results are in `results/studies.json`.

### 1. Does the answer change with the share of cash customers?

Staff check every 25 customers.

| Build | Cash share | Refused | Top ups per day | €2 coins drained per day | Round up per day | Most customers per hour |
| --- | --- | --- | --- | --- | --- | --- |
| Note recycler + 8 hoppers | 20% | 0% | 1.6 | 37 | €0 | 84 |
| | 40% | 0% | 5.6 | 79 | €0 | 84 |
| | 60% | 0% | 7.8 | 117 | €0 | 85 |
| Note validator + 8 hoppers | 20% | 0% | 1.0 | 250 | €0 | 84 |
| | 40% | 0% | 2.4 | 489 | €0 | 84 |
| | 60% | 0% | 3.6 | 746 | €0 | 85 |
| 6 hoppers, round up to 5c | 20% | 0% | 1.0 | 251 | €1.28 | 84 |
| | 40% | 0% | 2.4 | 491 | €2.35 | 84 |
| | 60% | 0% | 3.7 | 754 | €3.66 | 85 |

**The choice holds.** From 20% to 60% cash, every build that can pay exact change refuses nobody with an hourly check. What grows with cash share is the work: the €2 drain is roughly proportional to the number of cash customers.

### 2. How big must the hoppers be for a day with no top up?

Note validator + 8 hoppers, nobody touching the lane all day, €2 and €1 floats scaled up together.

| Float | €2 coins | €1 coins | Refused | Finished by card | Earliest customer to find a hopper empty | Days with an empty hopper (of 10) |
| --- | --- | --- | --- | --- | --- | --- |
| standard | 200 | 200 | 16.3% | 12.6% | 71st | 10 |
| double | 400 | 400 | 0% | 0% | 191st | 9 |
| triple | 600 | 600 | 0% | 0% | 284th | 1 |
| four times | 800 | 800 | 0% | 0% | never | 0 |

**Doubling the €2 and €1 floats removes refusals** on a 300 customer day with no top up: when a smaller hopper empties later in the day, other coins cover it. With 800 of each, no hopper ran empty at all. So: choose **€2 and €1 hoppers that hold at least 400 coins**, ideally 800, and the lane can run a whole day on its own.

### 3. What do payout jams cost?

Note validator + 8 hoppers, staff clear a jam at their next check (every 25 customers). The jam chance is per cash sale.

| Jam chance | Jams per day | Vouchers per day | Voucher value per day | Cash customers who met a broken payout | Refused |
| --- | --- | --- | --- | --- | --- |
| never | 0 | 0 | €0 | 0 | 0% |
| 1 in 500 | 0.1 | 0.1 | €0.03 | 0.9 | 0.7% |
| 1 in 100 | 0.9 | 0.9 | €1.29 | 3.7 | 3.1% |
| 1 in 20 | 4.7 | 4.7 | €9.76 | 22.6 | 18.9% |

Every jam becomes exactly one voucher, so **no customer leaves short changed**, and the money owed is small. The real cost is the time until staff clear it: while the payout is broken the lane only takes money up to the amount due, so customers with only large notes are refused. Hopper reliability therefore matters more than voucher cost, and the jam rate of the chosen hopper should be asked of the supplier.

### 4. How long does a customer take?

Time model (seconds, rough figures to be replaced by real timings): 8 to arrive, 3 per item, 12 for a card payment, 4 per note, 1.8 per coin, 4 per refused piece, 0.15 per coin paid out plus 4 to collect change, 5 to leave.

| Cash customer | Card customer | Average | Most customers one lane can serve per hour |
| --- | --- | --- | --- |
| 42.3 s | 43.5 s | 43.0 s | 84 |

**Cash is not slower than card in this model**, because most cash customers put in one note and take their change, which is about as quick as a card with PIN. Real people fumbling with coins will be slower than this; the model is the place to put real timings once a lane can be observed.

### What the studies add to the purchase decision

* The build recommended above holds for any realistic share of cash.
* Ask for **€2 and €1 hoppers of at least 400 coins** (800 if available) so a lane can run a day alone.
* Ask suppliers for **hopper jam rates**; a jam costs little money but refuses customers until staff clear it.
* Throughput does not argue against cash.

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
| `--jam-rate` | 0 | Chance that a cash sale's payout jams; staff clear it at their next check. |
| `--profiles` | all | Which profiles to run, by name. |
| `--out` | none | Where to write the full JSON results. |

A 300 customer day takes about a second, so a full comparison takes about two minutes.

The further studies:

```
.venv\Scripts\python -m cashlane.studies --days 10 --out results\my_studies.json
```

## Limits of the model

* Customers, baskets and wallets are invented to be plausible; real till data from a shop would replace them.
* Devices never fail in the main comparison; payout jams are studied separately above, at chosen rates, not measured ones.
* The time model is a set of guesses until real people are timed.
* Only one lane, and no queue: it measures the machine, not waiting times.
