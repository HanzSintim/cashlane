# Staff guide

**English** · [Français](fr/02-guide-personnel.md)

The staff screen is at `/operator` (for example http://localhost:8400/operator). It shows one lane and updates live. It starts in French; the language button switches to English and the choice is remembered on that device. Everything on it, alerts and activity log included, is in both languages.

## Signing in

Everything on the staff screen needs the staff PIN: the actions, and the live data itself (stock, takings, alerts, activity), which only starts flowing after sign in.

* **Which PIN:** the first line of the server console says it at every start. If `CASHLANE_STAFF_PIN` is set (4 to 8 digits), that is the PIN, replacing any stored one. If it is not set and no PIN exists yet, a random 6 digit PIN is created and printed: `[cashlane] new staff PIN: ......`. Write it down. Otherwise the stored PIN is kept.
* The PIN is stored only as a salted hash in `data/staff.json`. Nobody can read it back from the file. To set a new PIN (or if you forgot it), stop the server and start it again with `CASHLANE_STAFF_PIN` set.
* **Five wrong tries** lock sign in for one minute.
* A sign in lasts one shift (8 hours) and is forgotten when the browser tab closes. **Sign out** ends it at once.

## What the screen shows

**Top row**

| Figure | Meaning |
| --- | --- |
| Sales today | Value and number of completed sales since midnight. Cancelled sales are not counted. |
| Of which cash (net of change) | Cash put in minus change paid out. It can be higher than the cash share of sales when vouchers were issued: that difference is money owed to customers. |
| Of which card | Card payments today. |
| Change float in recyclers | Value of everything the machine can pay back out as change. |
| In the locked cashbox | Value of the money that cannot be paid out (large notes, and overflow from full hoppers). |

**Change recyclers.** One row per hopper (and per note drum on builds that recycle notes): the piece, the count against capacity, and a level bar. A **striped** bar means the level is below its low mark. A bar with a **heavy black outline** means that hopper is empty.

**Needs attention.** Alerts, most urgent first. Black boxes are errors, grey boxes are warnings. "All good." when there is nothing.

**Cashbox.** What is in the locked cashbox, piece by piece, and how full it is.

**Activity.** The lane's recent events with times: payments started, pieces taken and where they went, pieces returned and why, change paid, vouchers issued, faults, staff actions. Above it, **Sales log intact: N sealed records** (see below).

The top right shows what the customer is doing now (scanning, paying cash, card payment, paying out, sale finished) and a dot that is filled white while the screen is connected and hollow when it is not.

## Everyday tasks

### Refill change

* **+10** adds ten pieces to one hopper.
* **Fill** fills that hopper to capacity.
* **Top up to standard float** brings every hopper up to the build's standard opening float, without removing anything above it.

Put the coins in physically first, then press the button: the button records what you added. If the lane is in the middle of a cash payment, the list of notes it can accept updates at once.

### Empty the cashbox

Remove the cashbox contents, then press **Empty the cashbox** and confirm. The amount removed is written to the activity log.

### Daily routine suggested by the day simulation

With no staff help, a lane without a note recycler runs out of €2 coins after roughly 70 to 150 customers. With a check about every 25 customers (about hourly), no customer was refused in the simulation. See [the day simulation](04-day-simulation.md) for the numbers.

## Alerts and what to do

| Alert | What happened | What to do |
| --- | --- | --- |
| `€2 is empty` | That hopper has no coins. The lane refuses notes that would need them as change. | Refill it. |
| `€2 is running low` | Below the low mark for that hopper. | Refill soon. |
| `€20 recycler is full` | New ones go to the cashbox instead. | Nothing urgent; empty or rebalance when convenient. |
| `Cashbox is nearly full` | 80% of its 1000 pieces. | Empty the cashbox. |
| `Change payout: Hopper €2 stopped with 3 unpaid` (or `Payout jammed at ...`) | A hopper jammed or ran dry while paying. The customer got a voucher for the rest. While this alert is up, the lane only accepts money up to the amount due, so it never needs change. | Clear the jam, refill if needed, then press **Mark faults as dealt with**. |
| `Note jammed: staff needed` | A note is stuck in the note validator. "Safe" means it is past the customer's reach. | Open the validator, clear it, restart the lane. |
| `Note cashbox full` | The note validator's stacker is full. | Empty it. |
| `Coin validator not answering` / `Note validator not answering` | The lane cannot talk to that device. | Check its cable and power. The alert clears by itself once it answers. |
| `Receipt printer out of paper` / `not answering` | The last receipt was not printed. If it carried a voucher, the customer was shown the code on screen. | Load paper or check the printer. |
| `Power lost during a card payment on sale ...` | The lane restarted while a card payment was in progress. It does not know whether the card was charged. | Check the card terminal's last transaction **before** the customer pays again. Then press **Mark faults as dealt with**. |
| `Power lost while paying change on sale ...` | The lane restarted while change was coming out. It gave the customer a voucher for the change it could not confirm, and its hopper counts may now be off. | Count the hoppers, correct them with the refill buttons, then press **Mark faults as dealt with**. |
| `Sales log tampered or damaged at line N` | The sealed sales log no longer checks out from line N (a record was changed, removed or moved). Selling continues. | Do not edit the log. Keep a copy and report it. See [security and records](08-security-and-records.md). |

## Vouchers

Vouchers are created by the lane when it owes a customer money it could not pay in cash: change that did not come out, a refund that could not be paid, or a voucher larger than the basket. Each has a code like `CL-1A2B3C4D`, is stored in `data/vouchers.json` with its value, reason and time, and can be used once at any lane. Every voucher issued is also in the activity log.
