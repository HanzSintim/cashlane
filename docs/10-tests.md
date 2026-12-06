# Tests

**English** · [Français](fr/10-tests.md)

```
.venv\Scripts\python -m pytest
```

82 tests, about 15 seconds. Device tests run the emulators 50 times faster than real time.

| File | Tests | Proves |
| --- | --- | --- |
| `test_change.py` | 10 | Change making: plain cases, the greedy trap (60c from 50c + 3 × 20c), impossible amounts, stock limits, the yes or no mode, agreement with brute force on 300 random stocks, speed on a full machine, speed when exact change is impossible with 500 coin hoppers. |
| `test_lane.py` | 12 | The checkout on simulators: cash with change, float conserved to the cent, refusing a note it cannot change, the accepted list changing as money comes in, the greedy trap in a real sale, jam turned into a voucher and the voucher redeemed (and refused a second time), cash then card, declined card returning to cash, cancel and refund, fake and €200 notes refused, no cash taken outside a payment, full recycler overflowing to the cashbox. |
| `test_protocols.py` | 10 | SSP: ITL's sync example byte for byte, the CRC vector, stuffing round trip, packets split at random points and back to back, bad CRC dropped, parsing the guide's event example. ccTalk: the spec's checksum vectors, the Wikipedia frame, resync after garbage, coin ids. |
| `test_cctalk.py` | 9 | Coin and hopper drivers against the emulators on a bus with echo: coin table read and safe start up, credits only for allowed coins with the right refusal reasons, event order with several events between polls and lost event counting, counter wrap 255 to 1, device reset detected and reconfigured, exact payout, jam mid payout reporting the true count, empty hopper, low level sensor. |
| `test_ssp.py` | 8 | Note driver against the NV9 emulator: start up reads channels and leaves the unit safe, note accepted through escrow, lane refusing a note in escrow, inhibited and fake notes returned, escrow time out when the host goes quiet, resend on a repeated sequence flag, safe jam fault with no credit, unit reset reconfigured. |
| `test_emulated_lane.py` | 4 | The whole lane on real drivers and emulators: coin plus note sale with change from the hopper driver and hopper counts matching the books, a note the lane cannot change refused in escrow even with inhibits deliberately broken, hopper jam to voucher with books still matching, coins refused outside a sale. |
| `test_printer.py` | 7 | Euro sign and cut through the emulator, English receipt content and 42 column width, French receipt by default (French names, accents, 7,99 €), voucher QR code holding the voucher code, each receipt keeping its own QR codes, the QR endpoint drawing voucher codes only, paper out raising an alert and showing the code on screen. |
| `test_audit.py` | 3 | Chain valid and continuing across a restart; edit, delete and reorder each detected at the right line; broken log shown on the staff screen. |
| `test_recovery.py` | 4 | Power cut while paying cash (resumes and finishes), during a card payment (no silent retry, staff alert, cleared by staff), during payout (voucher for unconfirmed change, sale recorded), and after a finished sale (nothing to do). |
| `test_staff.py` | 7 | PIN stored only as a hash and surviving restart, a PIN set at start replacing the stored one, the console saying where the PIN comes from at every start, lockout after five tries, token expiry, PIN rules, staff endpoints refusing missing or wrong tokens while the customer side stays open, customer answers and the customer live feed carrying no stock or takings, the staff live feed refusing a bad token and accepting a good one. |
| `test_i18n.py` | 6 | Every customer message found in the source has French, messages with values translate, staff fault alerts translate, every activity line of a busy sequence has French, the jam case logged as a complete story, and the search really finds the messages. |
| `test_demo.py` | 2 | The 3D demo page and its inside view and fault clearing; the simulator switched off removing `/api/sim/*` and `/demo` while the real screens stay. |
