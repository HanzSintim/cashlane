# CashLane

A self checkout that takes cash as well as card. This is the software prototype; the hardware comes later.

Most supermarket self checkouts are card only. Paying with notes and coins means finding a cashier. CashLane puts the cash handling into the self checkout itself, with three rules:

1. **It only takes money it can give change for.** Before every insert it works out, from what is really in its change stock, which notes and coins it could still accept. The screen shows that list, and the validator refuses the rest.
2. **Cash and card mix.** Put in the coins you have and pay the rest by card.
3. **A fault never strands the customer.** If a jam or an empty hopper stops the change, the unpaid part is printed as a voucher code that any lane accepts.

## Run it

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m cashlane.server
```

Then open http://localhost:8400 for the customer screen (with a hardware simulator panel) and http://localhost:8400/operator for the staff screen.

Tests: `.venv\Scripts\python -m pytest`

Hardware profile: set `CASHLANE_PROFILE` (see `cashlane/profiles.py`) before starting the server.

Day simulation, which runs simulated customers through the real lane logic for each hardware profile:

```
.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25 --out results/daysim_hourly_refill.json
```

## Layout

| Path | What it does |
| --- | --- |
| `cashlane/money.py` | Euro amounts in whole cents |
| `cashlane/change.py` | Exact change making from a limited stock |
| `cashlane/inventory.py` | Change recyclers and the locked cashbox |
| `cashlane/profiles.py` | Hardware builds: which pieces can be paid back out |
| `cashlane/daysim.py` | Whole day simulation used to choose the hardware |
| `cashlane/devices/` | Hardware interfaces and the simulators behind them |
| `cashlane/lane.py` | Checkout rules: basket, payment, change, vouchers |
| `cashlane/server.py` | HTTP and WebSocket API |
| `static/` | Customer and staff screens |

## Hardware plan

The checkout logic only talks to the interfaces in `cashlane/devices/base.py`. Real drivers replace the simulators one at a time:

* Note validator, for example ITL NV9 (eSSP protocol)
* Coin validator and change hoppers (ccTalk protocol)
* Card terminal through a payment provider SDK
* Raspberry Pi with a touchscreen to run it all
