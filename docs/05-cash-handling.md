# How cash is handled

**English** · [Français](fr/05-gestion-especes.md)

This is the heart of CashLane: deciding which money to accept, working out change, and keeping track of every piece.

## Money is whole cents

Every amount in the code is an integer number of cents (`cashlane/money.py`). There are no floating point numbers anywhere near money, so `0.1 + 0.2` problems cannot happen. Notes are 500 to 50000, coins 1 to 200. Anything from 500 up is a note.

## Where the money goes

`cashlane/inventory.py` keeps the machine's books in two places, like a real cash recycler.

* **Recyclers:** one coin hopper per coin type, and on builds that have one, a note recycler for small notes. Money here **can be paid back out as change**. Each has a capacity.
* **Cashbox:** a locked box. Large notes, any piece the build cannot recycle, and anything arriving when its recycler is full go here. It is **never** used for change; only staff empty it.

When a piece is accepted, `deposit` puts it in its recycler if there is one with room, otherwise in the cashbox, and logs which. The books are saved to `inventory.json` after every movement.

## The acceptance rule

Before every insert, and again for a note sitting in the validator's escrow, the lane asks `can_accept(piece)`:

1. Not on the cash screen: **no**.
2. Nothing left to pay: **no**.
3. The piece is no more than what is left to pay: **yes** (no change needed).
4. The change payout is faulted: **no** (it could not pay change anyway).
5. Otherwise: **yes only if** the change (piece minus amount due) can be paid **exactly** from what is in the recyclers now, allowing the round up policy below.

After every accepted piece the lane recomputes this for every denomination and sends the result two ways:

* to the **validators**, as inhibit masks, so the hardware itself refuses pieces it should not take;
* to the **screen**, which greys those pieces out.

Notes get a second check in escrow (the validator holds a note before stacking it and asks the host), so even if an inhibit write were lost, a note the lane cannot change is handed back. A test deliberately breaks the inhibits to prove this.

## Change making

`cashlane/change.py`, `make_change(amount, stock)`, returns the **fewest pieces** that pay an amount **exactly** from a **limited** stock, or `None` if it cannot be done.

### Why not the simple method

The usual "take the largest coin that fits" works with unlimited coins, but not with real hoppers that run low. Owing 60c with one 50c and three 20c and no 10c: the simple method takes the 50c and is stuck with 10c it cannot pay; the right answer is three 20c. CashLane finds it.

### How it works

1. **What can still be paid.** For each suffix of the denominations (from the smallest up), build the set of every amount those pieces can pay together, as a bitset in a Python integer. Adding a stock of `n` coins of value `d` means shifting the set left by `d` once per coin. To keep this fast, `n` is split into powers of two (1, 2, 4, ...), so 500 coins cost 9 shifts instead of 500.
2. **Quick no.** If the full set does not contain the amount, return `None` straight away.
3. **Search.** Go from the largest piece down. For each, try using as many as possible first, then fewer. Skip any choice whose remainder the smaller pieces cannot pay (one bit test against the precomputed sets), so the search never walks into a dead end.
4. **Cut.** Keep the best answer so far. At each level, stop trying fewer of the current piece as soon as even the best possible use of the smaller ones could not beat it. This is safe because using one fewer of a piece always needs at least one more smaller piece.

There is also a "feasibility only" mode that stops at the first exact answer. The acceptance rule uses it, because it only needs yes or no.

A full simulated day of 300 customers went from 66 seconds to under 1 second when this replaced the first version. The tests compare it with brute force on 300 random stocks and time the worst cases.

## Paying change out

When the amount due is covered:

1. Plan the change with `make_change` (optimal mode).
2. **Take the planned pieces off the books before paying.** If the machine dies half way, nothing is counted twice.
3. Ask the dispenser to pay them. It reports **what really came out**.
4. Pieces that never left a hopper are put back on the books.
5. Anything not paid (jam, empty hopper) becomes a **voucher** for that amount, and the fault is shown to staff.

## Hardware profiles

`cashlane/profiles.py` describes each possible build: which pieces it can recycle, capacities, the standard opening float, the low marks, and the round up policy. Capacities are typical for the device class, not a quote for a specific model.

| Name | Build | Recycles | Round up |
| --- | --- | --- | --- |
| `full_recycler` | Note recycler + 8 coin hoppers | €20, €10, €5 notes and all 8 coins | none |
| `nv9_8_hoppers` | Note validator without payout + 8 hoppers | all 8 coins | none |
| `nv9_6_hoppers` | Note validator + 6 hoppers | €2, €1, 50c, 20c, 10c, 5c | none |
| `nv9_6_hoppers_roundup` | as above | as above | up to 4c |
| `nv9_4_hoppers_roundup` | Note validator + 4 hoppers | €2, €1, 50c, 10c | up to 9c |

Choose one with `CASHLANE_PROFILE`. [The day simulation](04-day-simulation.md) compares them.

## Round up policy

On builds without small coin hoppers, many change amounts cannot be paid exactly. With `round_up_max` set, if the exact change is impossible the lane tries the exact amount plus 1c, plus 2c, and so on up to the limit, and pays the first that works. **The difference is always in the customer's favour.** It is shown on the receipt ("incl. rounded up in your favour") and counted per sale (`rounding_gift`). The acceptance rule uses the same policy, so a piece is accepted exactly when its change can be paid this way.

## Vouchers

A voucher is issued when the lane owes a customer money it cannot pay in cash:

| Reason | When |
| --- | --- |
| change could not be paid | jam or empty hopper during payout |
| refund could not be paid | cancelling a cash payment when the refund cannot be paid out |
| voucher larger than basket | a voucher was worth more than the basket; the rest is never paid as cash |
| power lost during payout | see [recovery](08-security-and-records.md#recovery-after-a-power-cut) |
| cash arrived outside payment | a piece credited while no cash payment was open (should not happen; kept and repaid) |

Codes look like `CL-1A2B3C4D` (8 random hexadecimal characters). They are stored in `vouchers.json`, printed with a QR code, accepted at any lane by scanning, and can be used once. Vouchers are applied before cash or card.

## Cancelling and refunds

Before any cash is in, **Back to basket** simply leaves the cash screen. After cash is in, **Cancel and refund** pays back the same total as change (through the same plan, pay, check steps), issues a voucher for anything it could not pay, records the cancellation in the sales log, and prints a receipt marked "PAYMENT CANCELLED".
