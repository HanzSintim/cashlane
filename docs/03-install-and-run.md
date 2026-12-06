# Install and run

**English** · [Français](fr/03-installer-et-lancer.md)

## Requirements

* Python 3.12 (tested with 3.12.10 on Windows 11).
* A modern browser for the screens.
* For real hardware later: USB serial adapters for the devices (see [devices and protocols](07-devices-and-protocols.md)).

Python packages, pinned in `requirements.txt`: `fastapi` and `uvicorn` (web server), `pytest` and `httpx` (tests), `pyserial` (real serial ports; the simulator and emulators do not need it), `qrcode` (voucher QR codes for receipts printed on the laptop).

## Install

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

On Linux or macOS use `.venv/bin/pip` and `.venv/bin/python`.

## Run

```
.venv\Scripts\python -m cashlane.server
```

| Address | Screen |
| --- | --- |
| http://localhost:8400/ | Customer screen, with the hardware simulator panel |
| http://localhost:8400/operator | Staff screen |
| http://localhost:8400/demo | 3D demonstration, driving the real lane |

The server listens on 127.0.0.1 only. Stop it with Ctrl+C.

## Run modes

CashLane can run the same checkout on two kinds of devices. Choose with `CASHLANE_DEVICES`.

| Mode | Setting | What runs behind the screen |
| --- | --- | --- |
| Simulated (default) | `CASHLANE_DEVICES=simulated` | Simple Python stand ins for the validators, change payout and card reader. Fast and good for trying the screens. Any hardware profile. |
| Emulated | `CASHLANE_DEVICES=emulated` | The **real drivers** (SSP for notes, ccTalk for coins and hoppers) exchanging real protocol bytes with **emulators** of the devices. This is the mode that proves the drivers. Only profiles without note recycling (an NV9 class validator cannot pay notes out); default `nv9_8_hoppers`. |

The receipt printer is always the ESC/POS emulator for now, and the card reader is always simulated.

## Settings

All settings are environment variables read at start.

| Variable | Default | Meaning |
| --- | --- | --- |
| `CASHLANE_DEVICES` | `simulated` | `simulated` or `emulated` (above). |
| `CASHLANE_PROFILE` | `full_recycler` (simulated), `nv9_8_hoppers` (emulated) | Hardware build: which notes and coins can be paid back out. Names are listed in [cash handling](05-cash-handling.md#hardware-profiles). |
| `CASHLANE_DATA` | `data/` in the repository | Folder for the catalog and all runtime files. |
| `CASHLANE_STAFF_PIN` | none | Staff PIN, 4 to 8 digits. When set, it replaces the stored PIN at start. |
| `PORT` | `8400` | Web server port. |
| `CASHLANE_SIMULATOR` | `on` | `off` removes `/api/sim/*` and `/demo`. They are open to anyone who can reach the server, so switch them off on a lane in a real shop. |

Example, emulated hardware with a 6 hopper build and round up, on port 8401:

```powershell
$env:CASHLANE_DEVICES = "emulated"; $env:CASHLANE_PROFILE = "nv9_6_hoppers_roundup"; $env:PORT = "8401"
.venv\Scripts\python -m cashlane.server
```

(These are PowerShell commands. In the old Command Prompt the same is `set CASHLANE_DEVICES=emulated` and so on.)

## Data files

Everything the lane remembers lives in the data folder. Only `catalog.json` is tracked in git; the rest are created at run time and ignored.

| File | Written | Content |
| --- | --- | --- |
| `catalog.json` | by hand | Products: `barcode` (or `code` and `lookup` group for items without one), `name`, `name_fr`, `price` in cents. |
| `inventory.json` | on every piece in or out | Profile name, pieces per recycler, pieces in the cashbox. If the profile changes, stock restarts from the new profile's float. |
| `transactions.jsonl` | at the end of every sale | One sealed JSON record per finished sale and per cancelled cash payment (see [security and records](08-security-and-records.md)). Clearing a basket before paying writes nothing. |
| `vouchers.json` | when a voucher is issued or used | Every voucher: code, value, reason, time, used or not. |
| `session.json` | on every change to the sale in progress | The sale in progress, for power cut recovery. |
| `staff.json` | when a PIN is created or set | Salt and hash of the staff PIN. |

### Start from clean

Stop the server and delete `inventory.json`, `transactions.jsonl`, `vouchers.json` and `session.json`. Delete `staff.json` too to choose a new PIN. Never delete `transactions.jsonl` on a lane that has made real sales.

## Products

Edit `data/catalog.json` and restart. A barcode item:

```json
{"barcode": "2000000000015", "name": "Whole milk 1 L", "name_fr": "Lait entier 1 L", "price": 119}
```

An item without a barcode, shown on a button in a group:

```json
{"lookup": "Bakery", "lookup_fr": "Boulangerie", "code": "B01", "name": "Baguette", "name_fr": "Baguette", "price": 110}
```

Prices are whole cents. The demo barcodes start with `2`, a range for in store use, so they never clash with real products.

## Other tools

| Command | Does |
| --- | --- |
| `.venv\Scripts\python -m pytest` | Runs the 82 tests (about 15 seconds). |
| `.venv\Scripts\python -m cashlane.studies --days 10 --out results\my_studies.json` | Cash share, float size, payout fault and time per customer studies (about 3 minutes). |
| `.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25 --out results\my_run.json` | Whole day simulation for every profile. Options: `--customers`, `--cash-share`, `--profiles`. See [the day simulation](04-day-simulation.md). |
| `.venv\Scripts\python -m cashlane.audit data\transactions.jsonl` | Checks the sealed sales log. Exit code 0 if intact, 1 if not. |
