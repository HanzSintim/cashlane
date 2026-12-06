# Security and records

**English** · [Français](fr/08-securite.md)

## Staff PIN

`cashlane/staff.py`.

* Every staff endpoint (`/api/op/...`) needs a token in the `X-Staff-Token` header. Without a valid one the answer is HTTP 401. The customer side is open.
* Live data is split in two. The customer feed (`/ws`) and customer answers carry only the sale in progress. Stock, takings, alerts and the activity log travel only on the staff feed (`/ws/staff`), which wants a valid token as its first message. The token is never put in a URL.
* A token comes from `POST /api/staff/login` with the right PIN. It lasts 8 hours. The staff screen keeps it in the browser's session storage, so closing the tab forgets it.
* The PIN is never stored. `staff.json` holds a random 16 byte salt and a PBKDF2 SHA 256 hash with 200,000 iterations. Checking uses a constant time comparison.
* Five wrong PINs lock sign in for 60 seconds.
* PINs are 4 to 8 digits. At every start: if `CASHLANE_STAFF_PIN` is set, it becomes the PIN (replacing the stored one); if not and none is stored, 6 random digits are created and printed; otherwise the stored PIN is kept. The console says which, every time.

## Sealed sales log

`cashlane/audit.py`.

Every finished sale and every cancelled cash payment is appended to `transactions.jsonl` as one JSON record: id, lane, time, items, total, cash pieces put in, card amount and reference, vouchers used, change due and given, voucher issued, round up.

Each record also carries:

* `prev`: the hash of the record before it (64 zeros for the first);
* `hash`: SHA 256 of the record itself (all fields except `hash`, keys sorted, compact JSON).

So the records form a chain. **Changing** any field of a past record breaks its hash; **removing** or **reordering** records breaks the next record's `prev`. Checking walks the file from the start and reports the first bad line and why.

* The lane checks the whole chain when it starts. The staff screen shows "Sales log intact: N sealed records", or a black alert with the line and the reason.
* If it is broken, selling continues and new records keep chaining from the last good one, so the break stays visible.
* Check any copy by hand: `python -m cashlane.audit path\to\transactions.jsonl` (exit code 0 intact, 1 broken).

This is the mechanism French certified till software (**NF525**) relies on, but it is **not** a certification. A real deployment needs certified software or certification of this one, plus closing periods, archives and the other requirements.

## Recovery after a power cut

`Lane._journal` and `Lane.recover` in `cashlane/lane.py`.

After every change to the sale in progress, the lane writes it to `session.json` **atomically**: to a temporary file first, then renamed over the old one, so the file is always either the old sale or the new one, never half written. At start the server calls `recover()`:

| The power went off while... | On restart |
| --- | --- |
| scanning | The basket is restored. |
| paying cash | The sale resumes on the cash screen with the cash already inserted; validators are set up and enabled; the customer sees "Sorry for the wait. Your payment is still here: carry on." |
| paying by card | The card may or may not have been charged, so the lane **does not retry**. It goes back to the basket (or the cash screen if cash was in) and raises a staff alert to check the terminal first. |
| paying out change | It cannot know how much came out. It issues a voucher for all change not confirmed as paid, records the sale, and raises a staff alert to count the hoppers. The customer is never short; the risk of paying twice is left to staff to check. |
| finished | Nothing to do. |

Staff clear recovery alerts with **Mark faults as dealt with**.

## Other protections in the design

* Money values are whole cents everywhere.
* Change is taken off the books **before** it is paid, and only what did not leave is put back: a crash cannot count coins twice.
* A piece that arrives while no cash payment is open is kept and repaid as a voucher, never lost.
* Notes are checked twice: by the validator's inhibits and again in escrow.
* The server listens on 127.0.0.1 only.
* The simulator (its panel's endpoints and the 3D demo) is open by design for demonstrations; `CASHLANE_SIMULATOR=off` removes it for a lane in a real shop.

What is **not** protected yet is listed in [limits and next steps](11-limits-and-next-steps.md).
