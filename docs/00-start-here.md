# Start here: launch it and try everything

**English** · [Français](fr/00-pour-commencer.md)

This guide takes you from nothing to having tried every part of CashLane on this computer. Commands are for **PowerShell** on Windows.

## 1. One time setup

Open PowerShell in the project folder:

```powershell
cd C:\Users\kyere\Documents\codes\cashlane
```

Create the Python environment and install what CashLane needs (only the first time):

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

Check that everything works by running the tests (about 15 seconds, all should pass):

```powershell
.venv\Scripts\python -m pytest
```

## 2. Launch it

There are two ways to run CashLane. Both show the same screens.

### Option A: simulated devices (simplest)

```powershell
.venv\Scripts\python -m cashlane.server
```

Then open http://localhost:8400 in your browser. Leave the PowerShell window open; closing it or pressing Ctrl+C stops CashLane.

### Option B: real drivers on emulated hardware

This is the mode that proves the device drivers: the note validator driver (SSP) and the coin and hopper drivers (ccTalk) exchange real protocol bytes with emulators of the devices.

```powershell
$env:CASHLANE_DEVICES = "emulated"; .venv\Scripts\python -m cashlane.server
```

Same address, http://localhost:8400. To go back to option A in the same window, run `$env:CASHLANE_DEVICES = "simulated"` first, or open a new PowerShell window.

### From the Claude desktop app

This workspace has two launch entries in `codes\.claude\launch.json`, so you can ask Claude to "start cashlane" and it opens in the app's browser pane:

| Entry | Mode | Address |
| --- | --- | --- |
| `cashlane` | simulated (option A) | http://localhost:8400 |
| `cashlane-emulated` | emulated (option B), with a test staff PIN set in that file | http://localhost:8401 |

### The staff PIN

Every time the server starts, its first line says which staff PIN is in use. The very first time, it creates one:

```
[cashlane] new staff PIN: 482913  (write it down; set CASHLANE_STAFF_PIN to choose your own)
```

Write it down. Later starts say `staff PIN: unchanged`. To choose your own PIN, at any time, start the server like this; it replaces whatever PIN was stored:

```powershell
$env:CASHLANE_STAFF_PIN = "246810"; .venv\Scripts\python -m cashlane.server
```

The console then says `staff PIN: the one you set in CASHLANE_STAFF_PIN`. Forgot the PIN? Do the same with a new one.

## 3. Tour of the customer screen

Open http://localhost:8400.

**Top bar, left to right**

| Part | What it is |
| --- | --- |
| CashLane, Lane 1 | Name and lane. |
| Dot | Filled white when the screen is connected to the lane, hollow when not. |
| `English` / `Français` | Switches the customer's language. Each new customer starts in French. |
| Staff screen | Opens the staff screen in a new tab. |
| Hardware simulator | Shows or hides the dark panel on the right. |

**Main area.** Changes with each step of a sale: basket, cash screen, card screen, change coming out, thank you. See the [customer guide](01-customer-guide.md).

**Hardware simulator panel** (stands in for things a real customer would do with their hands, and for things that go wrong):

| Section | Does |
| --- | --- |
| Insert a note | Click a note to push it into the note validator. €200 is there to show it is refused. |
| Insert a coin | Click a coin to drop it in the coin slot. |
| Bad money | Pushes a fake €20. |
| Faults | **Jam the next payout**: the next time change is paid, the coins stop part way. |
| Card reader | Toggles whether the next card is approved or declined. |
| Receipt printer | Toggles paper loaded or out. The last printed receipt appears below, exactly as it would print. |
| Scanner | Buttons that scan a product barcode, as if you scanned it. You can also type a barcode in the scan box and press Enter. |

## 4. Tour of the staff screen

Open http://localhost:8400/operator and enter the PIN.

| Part | What it is |
| --- | --- |
| Top bar | Lane, what the customer is doing now, connection dot, language (remembered on this device), sign out. |
| Five figures | Sales today, cash (net of change), card, change you can pay out, money locked in the cashbox. |
| Change recyclers | One row per hopper: count, level bar (striped when low, black outline when empty), **+10** and **Fill**. Below: **Top up to standard float**, **Empty the cashbox**, **Mark faults as dealt with**. |
| Needs attention | Alerts, errors in black, warnings in grey. |
| Cashbox | What is locked inside. |
| Activity | Everything the lane did, newest first, with the sales log check on top. |

Every alert and what to do about it is in the [staff guide](02-staff-guide.md).

## The 3D demonstration

Open http://localhost:8400/demo (or the **3D demo** button at the top of the customer screen). It shows a 3D self checkout wired to the real lane: everything you do there is a real sale, and everything the lane does is shown on the machine and explained in the side panel.

| Part | What it does |
| --- | --- |
| The machine | Screen (shows the live sale), scanner glass, card terminal, receipt slot, note slot, coin slot and change cup. Drag to turn around it, scroll to zoom. **3/4 view**, **Front**, **Side** move the camera. |
| See inside | Makes the casing see through: one tube per change hopper, its height following the real number of coins (striped when low, heavy outline when jammed), the note validator, the coin validator and the cashbox with its value. |
| Guided tour | Plays every feature by itself, in 12 steps, with an explanation of what happens inside at each one: scanning, the acceptance rule, a coin and a note going in, change, the receipt and sealed log, a jam turned into a voucher, refusals while the payout is broken, staff clearing it, the voucher used, cash then card, a declined card. **Pause**, **Next step**, **Stop**, and speed 1×, 1.5× or 2×. |
| Basket | Product buttons: the item flies over the scanner and is added. **Pay with cash**, **Pay by card**, **Cancel**, **Next customer**. |
| Wallet | Click a note or coin: it flies into its slot. Accepted pieces disappear inside; refused ones come back out, with the reason on the screen. |
| Faults and special cases | Fake €20, use the last voucher, jam the next payout, decline the next card, paper out, and staff clearing a jam. |
| Inside the machine | The live activity log, in the page's language. |
| The receipt | Prints out of the slot after each sale. Click it to read it full size, with the voucher QR code, and **Print on this computer**. |

The page has its own French and English switch, and the printed receipt follows it.

## 5. Things to try

Have the customer screen and the staff screen side by side. Every step below works in both launch options.

### A normal cash sale

1. Click two or three products in the simulator's **Scanner** section, or a bakery button.
2. **Payer en espèces / Pay with cash**.
3. Click a **€20** note. Watch it validate, then the change comes out, drawn as real coins.
4. Look at the printed receipt in the simulator panel, and the staff screen: the sale, the €20 going to the cashbox (or a recycler), the coins leaving the hoppers.

### Watch the machine refuse money it cannot change

1. Scan one cheap item (a banana).
2. Pay with cash. Look at **The machine can take right now**: everything is shown.
3. In the simulator, click **Jam the next payout**, then insert a **€2** coin. The change jams, part comes out, and you get a **voucher**.
4. Start a new shop with any item and pay with cash: notes larger than the amount due are now **greyed out**, and inserting one hands it back with the reason. The lane will not take money it cannot change while the payout is broken.
5. On the staff screen, press **Mark faults as dealt with**. Back on the cash screen, the notes are accepted again.

### Use the voucher

On the thank you screen, note the voucher code (`CL-...`). In the next shop, type it into the scan box and press Enter. It is taken off the total. Try it a second time: it is refused.

### Cash then card

Scan items worth more than €5, pay with cash, insert a €2 coin, then **Payer le reste par carte / Pay the rest by card**. The receipt shows both.

### A declined card

In the simulator set **Next card: decline**, then pay by card. You come back with a message and nothing is charged. Set it back to approve.

### Fake and refused notes

On the cash screen, click **Insert a fake €20** and the **€200** note. Both come back with different reasons.

### Cancel and refund

Pay with cash, insert some coins, then **Annuler et rembourser / Cancel and refund**. Your money comes back out and a cancellation receipt prints.

### Out of paper

Set **Paper: out**, finish a sale. The staff screen shows the printer alert. Make a jammed payout while out of paper: the customer screen tells you to note the voucher code.

### Print a real receipt

After a sale, click **Print this receipt on this computer** under the receipt in the simulator panel (or click the receipt in the 3D demo). It prints at receipt width on your laptop's printer, or choose "Save as PDF". A voucher's QR code is real: scan it with a phone and it reads the voucher code.

### Language

Switch to English during a sale; the screen, messages and the printed receipt follow. The next customer is back in French.

### A power cut in the middle of paying

1. Start a cash payment and insert a coin or two.
2. In the PowerShell window press **Ctrl+C** (the power cut).
3. Start the server again with the same command and reload the page. The sale is still there with your money in; finish it.

### Staff tasks

* Press **+10** and **Fill** on a hopper; **Top up to standard float**.
* **Empty the cashbox** and confirm.
* Sign out, then type a wrong PIN five times: sign in locks for a minute.

### Check the sales log cannot be edited quietly

1. Stop the server and copy the log: `Copy-Item data\transactions.jsonl $env:TEMP\copy.jsonl`
2. Open the copy in Notepad and change any amount on the first line. Save.
3. Check it: `.venv\Scripts\python -m cashlane.audit $env:TEMP\copy.jsonl`. It reports the line and "record changed after it was written".

Never edit the real `data\transactions.jsonl`: the lane would report it as tampered on every start.

### Run the hardware studies

```powershell
.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25 --out results\my_run.json
```

```powershell
.venv\Scripts\python -m cashlane.studies --days 10 --out results\my_studies.json
```

The first compares the hardware builds over whole days; the second adds cash share, float size, payout faults and time per customer. Results and what they mean: [the day simulation](04-day-simulation.md).

## 6. Stop and reset

* Stop: **Ctrl+C** in the PowerShell window.
* Start from an empty, freshly filled machine: stop the server, then

```powershell
Remove-Item data\inventory.json, data\transactions.jsonl, data\vouchers.json, data\session.json -ErrorAction SilentlyContinue
```

To choose a new staff PIN, start with `CASHLANE_STAFF_PIN` set (see above).

## 7. Settings you can change

Set them in the same PowerShell window before starting, as `$env:NAME = "value"`:

| Setting | Example | Effect |
| --- | --- | --- |
| `CASHLANE_DEVICES` | `emulated` | Real drivers on emulated hardware (option B). |
| `CASHLANE_PROFILE` | `nv9_6_hoppers_roundup` | Which hardware build to run. Names in [cash handling](05-cash-handling.md#hardware-profiles). |
| `CASHLANE_STAFF_PIN` | `246810` | Staff PIN; replaces the stored one at start. |
| `CASHLANE_DATA` | `C:\cashlane-data` | Keep the machine's data somewhere else (copy `catalog.json` there first). |
| `PORT` | `8500` | Use another port. |
| `CASHLANE_SIMULATOR` | `off` | Removes the simulator panel's endpoints and the 3D demo. Use it for a lane in a real shop. |
