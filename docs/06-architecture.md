# Architecture

**English** · [Français](fr/06-architecture.md)

## Layers

```
  Browser screens          static/kiosk.*, static/operator.*
        |  HTTP + WebSocket
  Web server               cashlane/server.py
        |
  Checkout lane            cashlane/lane.py   (+ change.py, inventory.py, profiles.py,
        |                                         audit.py, i18n.py, printer.py)
        |  device interfaces (devices/base.py)
  +-----+--------------------+---------------------+
  Simulators                 Real drivers           Printer driver
  devices/simulated.py       drivers/ssp.py         printer.py
                             drivers/cctalk.py
                                  |  bytes over a Link (link.py)
                             Emulators  -- or later --  USB serial ports
                             emulators/*.py             to the real devices
```

The lane never knows what is behind the interfaces. Swapping simulators for drivers, and emulators for real devices, changes nothing above that line.

## Modules

| Module | Responsibility |
| --- | --- |
| `money.py` | Denominations, formatting, `is_note`, value of a set of pieces. |
| `change.py` | Exact change making from limited stock ([details](05-cash-handling.md#change-making)). |
| `inventory.py` | Recyclers and cashbox: deposit, withdraw, put back, refill, alerts, persistence. |
| `profiles.py` | Hardware builds and the round up policy. |
| `lane.py` | The checkout: session, state machine, acceptance rule, payment, change, vouchers, staff actions, journal and recovery, snapshot for the screens. |
| `devices/base.py` | Interfaces: `CashAcceptor`, `CashDispenser`, `CardTerminal`. |
| `devices/simulated.py` | Quick stand ins for all three, with realistic timings and switches for faults. |
| `devices/combined.py` | Joins a note validator and a coin validator into one `CashAcceptor`. |
| `link.py` | Byte links: `PipeLink` (in memory pair) and `SerialLink` (USB serial). |
| `protocols/ssp.py`, `protocols/cctalk.py` | Framing, checksums, constants. |
| `drivers/ssp.py` | Note validator driver. |
| `drivers/cctalk.py` | Coin validator driver and hopper bank driver. |
| `emulators/nv9.py`, `emulators/cctalk_devices.py`, `emulators/escpos.py` | Byte level device emulators. |
| `emulated.py` | Builds a whole machine from emulators and real drivers. |
| `printer.py` | ESC/POS receipt builder and printer driver. |
| `staff.py` | Staff PIN and tokens. |
| `audit.py` | Sealed sales log: seal and verify. |
| `i18n.py` | French for customer messages. |
| `daysim.py` | Whole day simulation, with payout faults and a time model. |
| `studies.py` | Sweeps built on it: cash share, float size, faults, time per customer. |
| `server.py` | HTTP routes, WebSocket, run modes, start up. |

## The sale state machine

```
            scan, qty, vouchers
   +-----------------------------+
   |                             v
 scanning --pay cash--> cash --covered--> dispensing --> done --new--> scanning
   |   ^                 | ^ |                ^           ^
   |   +--back (no cash)-+ | +--cancel--------+           |
   |                       |   (refund)                   |
   +--pay card--> card ----+--approved--------------------+
                   |  declined: back to scanning or cash
```

| State | Screen | What can happen |
| --- | --- | --- |
| `scanning` | basket | scan, change quantity, apply voucher, clear basket, pay cash, pay card, finish (voucher covers all) |
| `cash` | cash screen | insert pieces, pay the rest by card, back (no cash yet), cancel and refund |
| `card` | follow the reader | approved: finish; declined: back to where it came from |
| `dispensing` | change coming out | payout runs, then done |
| `done` | thank you, receipt | new session (button or 20 s / 45 s timer) |

Any action not allowed in the current state raises `LaneError`, which the server turns into HTTP 409 with English and French text.

## A cash sale, step by step

1. **Scan.** `/api/scan` → `Lane.scan` adds the item. `broadcast` journals the session and pushes a snapshot to every screen.
2. **Pay cash.** `Lane.pay_cash` sets state `cash`, computes the allowed pieces, writes them to the validators as inhibits, enables them.
3. **A coin drops.** The coin validator records a credit in its event buffer. The ccTalk driver's poll loop reads it, calls `on_credit`; the lane deposits it, updates the totals, recomputes the allowed pieces and rewrites the inhibits.
4. **A note goes in.** The note validator reads it and holds it in escrow. The SSP driver's poll sees it, asks the lane's `can_accept`; yes: the next poll accepts it and it is stacked, then credited; no: the driver sends Reject and the customer gets it back with the reason.
5. **Covered.** `_finish` disables the validators, plans the change, takes it off the books, asks the hopper bank to pay, puts back anything not paid, issues a voucher if needed, marks vouchers used, writes the sealed sales record, logs, and prints the receipt.

## Concurrency

The server is a single asyncio event loop.

* `Lane._lock` serialises every change to a sale: device callbacks, button presses and staff actions can never interleave half way.
* Each driver has its own lock so one request at a time goes on its bus, and a poll loop task per validator.
* A card payment releases the lane lock while the terminal works, then takes it again for the result, so the screens stay live.

## Live updates

Every change ends with `broadcast()`: it journals the session to `session.json`, then, if any screen is connected, builds one **snapshot** (session, accepted pieces, message, stock, alerts, events, device status, today's totals, log status). Staff feeds get all of it; customer feeds get a cut down **customer view** with only the sale in progress. Both screens simply redraw from the latest message. The snapshot is described in the [API](09-api.md#the-snapshot).

## The screens

Plain HTML, CSS and JavaScript modules, no build step, served by the same server with `Cache-Control: no-cache` so a kiosk left open for days picks up updates.

* `common.js`: API calls (adds the staff token), WebSocket with automatic reconnect, money drawing.
* `i18n.js`: every customer string in French and English.
* `kiosk.js`: builds each screen once per state, then updates only the parts that change (so the barcode box keeps its focus), plus the simulator panel.
* `operator.js`: the staff screen and sign in.
* `app.css`: neutral white, black and grey throughout; the euro notes and coins are the only colour. Scrollbars are hidden; areas still scroll.
