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

## Try it in two minutes

You need Python 3.12 on Windows (the commands below; Linux and macOS work with `.venv/bin/python`).

```
git clone https://github.com/cLLeB/cashlane.git
cd cashlane
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m cashlane.server
```

Open http://localhost:8400 for the customer screen. The dark panel on the right is the **hardware simulator**: click notes and coins to "insert" them, jam the change, run out of receipt paper, decline the next card.

Open http://localhost:8400/demo for the **3D demonstration**: a 3D self checkout driving the real lane, with a guided tour of every feature.

Open http://localhost:8400/operator for the staff screen. The console says which staff PIN is in use: a new one is printed the first time, or set your own any time with `CASHLANE_STAFF_PIN`.

To run the same screens on the real device drivers talking to emulated hardware:

```powershell
$env:CASHLANE_DEVICES = "emulated"; .venv\Scripts\python -m cashlane.server
```

Run the tests with `.venv\Scripts\python -m pytest`.

**New here? Read [Start here](docs/00-start-here.md)**: launching it on this computer, a tour of every part of both screens, and a list of things to try (a jam turned into a voucher, a power cut mid payment, a tampered log, and more).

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
