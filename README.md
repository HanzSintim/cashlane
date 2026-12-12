# CashLane

**English** · [Français](README.fr.md)

[![tests](https://github.com/cLLeB/cashlane/actions/workflows/tests.yml/badge.svg)](https://github.com/cLLeB/cashlane/actions/workflows/tests.yml)

A self checkout that takes cash as well as card.

Most supermarket self checkouts are card only. Paying with notes and coins means queueing for a cashier. CashLane puts the cash handling into the self checkout itself, and adds three rules that existing machines do not have:

1. **It only takes money it can give change for.** Before every insert it works out, from what is really inside it, which notes and coins it could still accept. The screen shows that list and the validators refuse the rest, so nobody pushes in a €50 the machine would have to hand back.
2. **Cash and card mix.** Put in the coins you have and pay the rest by card.
3. **A fault never strands the customer.** If a jam or an empty hopper stops the change, the unpaid part is printed as a voucher with a QR code that any lane accepts.

This repository is the **software proof of concept**. All the software runs today, against simulated devices and against byte level emulators of the real ones, so the hardware can be chosen and bought with evidence in hand.

## What it looks like

| | |
| --- | --- |
| ![The 3D demonstration: a self checkout driving the real lane](docs/img/demo-3d.jpg) | ![Inside view: change hoppers filling and emptying live](docs/img/demo-inside.jpg) |
| **3D demonstration** (`/demo`): the machine driven by the real lane, with a guided tour | **Inside view**: each change hopper follows the real coin count |
| ![Customer screen paying cash](docs/img/customer-screen.jpg) | ![Receipt with a change voucher and its QR code](docs/img/voucher-receipt.jpg) |
| **Customer screen**: what the machine can take right now, in colour; the rest greyed out | **After a jam**: the missing change becomes a voucher with a real QR code |
| ![Staff screen](docs/img/staff-screen.jpg) | |
| **Staff screen** (PIN): change levels, cashbox, alerts, sealed log, activity | |

## Status

| Part | State |
| --- | --- |
| Checkout logic (basket, cash, card, change, vouchers, refunds) | Done, tested |
| Change making from a limited stock | Done, exact, fast |
| Customer screen and staff screen, both French by default with English | Done |
| Drivers for a note validator (SSP) and a coin validator with hoppers (ccTalk) | Done, tested against emulators; not yet against real units |
| Receipt printer (ESC/POS) with voucher QR codes, in the customer's language | Done, tested against an emulator |
| Staff PIN (actions and live staff data), tamper evident sales log, recovery after a power cut | Done, tested |
| Whole day simulation and studies (cash share, float size, faults, time per customer) | Done, results in `results/` |
| 3D demonstration with a guided tour, and receipts printed on the laptop with real QR codes | Done, at `/demo` |
| Card terminal | Simulated only; needs the payment provider's SDK |
| Circuit work (LTspice, KiCad) | Paused on purpose until the software is reviewed |

82 automated tests, all passing.

## Review it in 15 minutes

Everything runs on your own computer, no hardware needed. You need **Python 3.12** and **git**.

### 1. Get it and install it (2 minutes)

Windows (PowerShell):

```powershell
git clone https://github.com/cLLeB/cashlane.git
cd cashlane
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

macOS or Linux:

```bash
git clone https://github.com/cLLeB/cashlane.git
cd cashlane
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

On macOS or Linux, write `.venv/bin/python` wherever this page says `.venv\Scripts\python`.

### 2. Check that it works (1 minute)

```powershell
.venv\Scripts\python -m pytest
```

All 82 tests should pass. They cover the change calculation, every way of paying, jams, power cuts, the sealed sales log, the staff PIN, both languages, and the device drivers talking real protocol bytes to emulated devices. The same tests run on GitHub at every change (the badge at the top).

### 3. Start it and watch the guided tour (5 minutes)

```powershell
.venv\Scripts\python -m cashlane.server
```

Leave that window open (Ctrl+C stops it). Its first line prints a **staff PIN**: note it for step 5.

Open **http://localhost:8400/demo** and press **Lancer la visite** (the **English** button switches language). A 3D self checkout plays every feature by itself, explaining each step: cash with change, money refused because the machine could not give change, a jam turned into a voucher, the voucher used again, cash then card, a declined card, the receipt. Drag to turn the machine, **Voir l'intérieur** shows the coin hoppers live, and clicking the receipt lets you print it.

### 4. Try it yourself (3 minutes)

Open **http://localhost:8400**, the customer screen. Scan a few items (buttons in the dark panel on the right), pay with cash, and click notes and coins in that panel to insert them. Try **Bloquer le prochain rendu** (jam the next payout) before inserting a large note, then pay again: notes the machine cannot change are greyed out and refused.

### 5. Look at the staff side (1 minute)

Open **http://localhost:8400/operator** and enter the staff PIN from step 3: change levels, cashbox, alerts, the sealed sales log, and a plain account of everything the machine did.

### 6. Check the simulations behind the hardware choice (3 minutes)

The results of the full runs are already in `results/` and explained in [the day simulation](docs/04-day-simulation.md). To rerun them (stop the server first, or use a second window):

```powershell
.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25
```

Five hardware builds, 20 trading days each, 300 simulated customers a day, through the real checkout code. Prints, per build, how many cash customers were refused, how many had to finish by card, vouchers, rounding cost and staff top ups. About two minutes.

```powershell
.venv\Scripts\python -m cashlane.studies --days 3
```

Share of cash customers, size of the coin hoppers, payout jams and time per customer. About a minute with `--days 3` (the published results use 10). Your runs are saved to `results/my_studies.json`, so the published `results/studies.json` stays as it is.

### 7. Where to give feedback

What it does not do yet, and what is not confirmed, is listed in [limits and next steps](docs/11-limits-and-next-steps.md). For every detail, see the documentation below, starting with [Start here](docs/00-start-here.md).

## Documentation

Read in this order, from using it to how it works inside. Every page also exists in French in [docs/fr](docs/fr/).

| Document | For |
| --- | --- |
| [Start here](docs/00-start-here.md) | Launch it, tour every part, try every feature |
| [Customer guide](docs/01-customer-guide.md) | How a shopper uses the lane, screen by screen |
| [Staff guide](docs/02-staff-guide.md) | Signing in, refilling change, emptying the cashbox, handling every alert |
| [Install and run](docs/03-install-and-run.md) | Setup, run modes, settings, data files, resetting |
| [Hardware choice: the day simulation](docs/04-day-simulation.md) | What the simulation shows about which hardware to buy |
| [How cash is handled](docs/05-cash-handling.md) | The acceptance rule, change making, stock, profiles, round up, vouchers |
| [Architecture](docs/06-architecture.md) | Every module, how a sale flows through them, the state machine |
| [Devices and protocols](docs/07-devices-and-protocols.md) | SSP, ccTalk, ESC/POS, emulators, and the steps to real hardware |
| [Security and records](docs/08-security-and-records.md) | Staff PIN, sealed sales log, power cut recovery |
| [HTTP and WebSocket API](docs/09-api.md) | Every endpoint and the live state message |
| [Tests](docs/10-tests.md) | What each test file proves |
| [Limits and next steps](docs/11-limits-and-next-steps.md) | What is not done, what is not confirmed, what comes next |

## Repository map

```
cashlane/            Python package (server, checkout logic, drivers)
  lane.py            the checkout: basket, payment, change, vouchers, recovery
  change.py          exact change making from a limited stock
  inventory.py       recyclers (change) and the locked cashbox
  profiles.py        hardware builds and the round up policy
  devices/           device interfaces, simulators, combined acceptor
  protocols/         SSP and ccTalk framing and constants
  drivers/           real drivers: SSP note validator, ccTalk coins and hoppers
  emulators/         byte level emulators of those devices and of the printer
  emulated.py        a whole machine built from emulators and real drivers
  printer.py         ESC/POS receipts
  staff.py           staff PIN
  audit.py           sealed sales log
  i18n.py            French versions of customer and staff messages
  daysim.py          whole day simulation
  studies.py         cash share, float size, fault and timing studies
  server.py          HTTP and WebSocket server
static/              customer, staff and 3D demo screens (HTML, CSS, JavaScript)
data/catalog.json    demo products (the only tracked data file)
results/             day simulation results
tests/               82 tests
docs/                this documentation (docs/fr/ in French)
```
