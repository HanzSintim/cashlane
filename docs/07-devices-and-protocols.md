# Devices and protocols

**English** · [Français](fr/07-appareils-et-protocoles.md)

CashLane talks to four kinds of device. For each one this page gives the protocol, what the driver does, how it was checked, and what is still unconfirmed.

| Device | Example class | Protocol | Driver | Emulator |
| --- | --- | --- | --- | --- |
| Note validator | ITL NV9 (no payout) | SSP over USB serial, 9600 baud | `drivers/ssp.py` | `emulators/nv9.py` |
| Coin validator | ccTalk coin acceptor | ccTalk, 9600 baud 8N1 | `drivers/cctalk.py` | `emulators/cctalk_devices.py` |
| Coin hoppers (one per coin) | ccTalk payout hopper | ccTalk, same bus | `drivers/cctalk.py` | `emulators/cctalk_devices.py` |
| Receipt printer | Epson TM-T20 class, 80 mm | ESC/POS | `printer.py` | `emulators/escpos.py` |
| Card terminal | payment provider's terminal | provider SDK | simulated only | `devices/simulated.py` |

## Sources

Protocol details were checked in December 2026 against:

* ITL **SSP Implementation Guide GA973 v2.2** (framing, CRC with a worked example, commands, poll events, escrow, Hold, the 5 second rule, 9600 baud, encryption rules), and the `ssp` Rust crate for event codes.
* The ccTalk generic specification as encoded in the `cc_talk_core` crate (header numbers, buffered credit format, error codes, hopper status, enable code, master inhibit), and Wikipedia (frame examples, 8N1, 9600 baud).
* Epson ESC/POS command reference (as widely implemented) for the printer.

Anything not confirmed from those is marked in the code and listed at the end of this page.

## Links

A driver only reads and writes bytes through a `Link` (`cashlane/link.py`):

* `PipeLink.pair()`: two connected in memory ends. A driver holds one, an emulator the other.
* `SerialLink("COM5")`: a real USB serial port through `pyserial` (8 data bits, no parity, 1 stop bit).

Going to hardware means replacing the emulator's end with a `SerialLink`. Nothing in the driver changes.

## SSP: the note validator

### Framing

```
7F  SEQ/ID  LEN  DATA...  CRC_LSB  CRC_MSB
```

* `7F` starts a packet. Any `7F` inside the rest is sent twice (byte stuffing).
* `SEQ/ID`: bit 7 is the sequence flag, bits 0 to 6 the device address (0 for a note validator).
* `LEN`: number of data bytes.
* CRC 16, polynomial 0x8005, seed 0xFFFF, over SEQ/ID to the last data byte, low byte first.
* The guide's own example, sync to address 0, is `7F 80 01 11 65 82`. The test suite checks CashLane produces exactly those bytes.

The sequence flag alternates on every new command. If the device sees the same flag twice it assumes the host missed the reply and **resends it without acting again**. Sync (sent with flag 1) resets it, so the next command uses 0.

### Commands used

| Command | Code | Use |
| --- | --- | --- |
| Sync | 0x11 | First command; resets the sequence flag. |
| Host protocol version | 0x06 | Asks for 7, falls back to 6. |
| Channel value data | 0x0E | Number of channels and the value of each. |
| Get serial number | 0x0C | Recorded at start up. |
| Set inhibits | 0x02 + 2 bytes | Bit set = channel allowed. Low byte is channels 1 to 8. |
| Enable / Disable | 0x0A / 0x09 | Open or shut the bezel. |
| Poll | 0x07 | Read events; also **accepts** a note in escrow. |
| Reject | 0x08 | Hand a note in escrow back. |
| Hold | 0x18 | Keep a note in escrow 5 more seconds (supported by the emulator; the driver decides at once so it does not need it). |

### Poll events handled

| Event | Code | Driver action |
| --- | --- | --- |
| Slave reset | 0xF1 | Run the whole start up again (power blip). |
| Read, channel 0 | 0xEF 00 | Note being read; nothing yet. |
| Read, channel n | 0xEF n | Note in escrow: ask the lane; accept with the next Poll or send Reject. |
| Credit | 0xEE n | Note safely in: credit the lane. |
| Rejected | 0xEC | Tell the lane, with the reason if the lane refused it. |
| Fraud attempt | 0xE6 n | Log it; tell the customer the note was returned. |
| Safe jam / Unsafe jam | 0xEA / 0xE9 | Fault for staff. No credit. |
| Stacker full | 0xE7 | Fault for staff. |
| Disabled, Stacking, Stacked, Rejecting | 0xE8, 0xCC, 0xEB, 0xED | Status only. |

### Escrow, step by step

From the guide: while a note is read the unit reports `Read 0`; when it is valid it reports `Read n` once and waits. The **next command decides**: Poll accepts it, Reject returns it, Hold keeps it. If nothing comes for 5 seconds the unit returns the note and inhibits itself. The CashLane driver polls every 200 ms and decides as soon as it sees `Read n`, using the same acceptance rule as everything else.

### Encryption

ITL's guide says encryption (eSSP) is **mandatory for payout devices and optional for pay in devices**. A plain note validator therefore works unencrypted, which is what this driver does. A note recycler (for the `full_recycler` build) would need eSSP: key exchange and AES, not written yet.

## ccTalk: coin validator and hoppers

### Framing

```
DEST  LEN  SRC  HEADER  DATA...  CHECKSUM
```

All bytes, checksum included, add up to 0 modulo 256. Example from the spec: request equipment category from address 2 is `02 00 01 F5 08`. The host is address 1, the coin validator 2, hoppers 3 upwards (the usual convention; check each device's label). Replies use header 0; header 5 is NAK.

ccTalk is one shared data wire, so **the host hears its own bytes** (echo). The driver ignores any frame that is not addressed to the host from the device it asked.

### Coin validator

| Step | Header |
| --- | --- |
| Read which coin is in each of 16 positions (`EU200A` means €2.00) | 184 Request coin id |
| Allow or refuse each coin | 231 Modify inhibit status (2 byte mask, bit set = allowed) |
| Open or shut the whole validator | 228 Modify master inhibit (bit 0: 1 = accept) |
| Read events | 229 Read buffered credit or error codes |

The event reply is an **event counter** then the last 5 results, newest first. Result A is the coin position for a credit, or 0 for an error with result B as the error code. The driver polls every 100 ms and:

* works out how many events are new from the counter, **including the wrap from 255 to 1**;
* processes them oldest first;
* if more than 5 arrived between polls, counts the lost ones and logs an error;
* if the counter goes back to 0, knows the device reset, and sets it up again;
* turns error codes into customer reasons: 1 (reject coin) and 25 (slug) are "not recognised"; 128 to 159 (coin type n inhibited) are "not enough change" or "not taking cash".

### Hoppers

| Step | Header |
| --- | --- |
| Check which coin the hopper holds | 171 Request hopper coin |
| Enable payout | 164 Enable hopper, data 165 |
| Pay n coins (up to 255 per command) | 167 Dispense hopper coins |
| Watch progress | 166 Request hopper status: counter, remaining, paid, unpaid |
| Stop a stalled hopper | 172 Emergency stop |
| Low level sensor | 217 Request payout high/low status |

For each coin in the change plan, the hopper bank enables the hopper, asks for the coins, polls the status until nothing remains, and **reports what was really paid**. If the paid count stops moving for 1.5 s, it stops the hopper and reads the final paid and unpaid counts. The hopper is disabled again afterwards, whatever happens.

## ESC/POS: the receipt printer

Receipts are 42 characters wide (font A on 80 mm paper). Commands used: `ESC @` (reset), `ESC t 19` (code page 858, which has the euro sign), `ESC a` (align), `ESC E` (bold), `GS !` (size), `GS ( k` (QR code: model 2, module size 6, error level M), `GS V` (feed and partial cut). Before printing, `DLE EOT 4` asks for the paper status; bits 5 and 6 mean paper end.

The receipt shows the shop name, lane, date, sale number, items, total, each payment (voucher, cash with the pieces put in, card with its reference), change, any round up, and for a voucher a large code and a QR code.

## The emulators

They exist so the drivers can be built and tested with real bytes before any device arrives.

* **Note validator** (`nv9.py`): channels €5 to €100, power up disabled with all channels inhibited, read time, escrow with the 5 s rule, Hold, Reject, stacking then credit, sequence flag resends, slave reset, and a switch for a safe jam.
* **ccTalk bus** (`cctalk_devices.py`): a shared bus with echo, a coin validator (positions, inhibits, master inhibit, 5 event buffer and counter, error codes) and hoppers (stock, payout timing, jam after n coins, empty, low level, emergency stop).
* **Printer** (`escpos.py`): decodes the bytes back into text lines, records QR contents, answers the paper status, and drops receipts when out of paper.

`emulated.py` wires them into a whole machine and routes accepted coins into their hopper, as the coin sorter would. The server runs on it with `CASHLANE_DEVICES=emulated`.

## Moving to real hardware

1. Buy the build chosen with [the day simulation](04-day-simulation.md).
2. Plug each device into a USB serial adapter (the ccTalk bus needs a ccTalk interface: open collector data line pulled up to 5 V).
3. In `emulated.py` (or a copy of it), replace `self.nv9.host_end` and `self.bus.host_end` with `SerialLink("COMx")` for each port.
4. Set the ccTalk addresses to those on the devices, and the hopper list to the coins actually fitted.
5. Run the driver tests' scenarios by hand on the real units and compare.

## Not yet confirmed

These are written down as settings, not facts, until checked on the real parts:

* Default ccTalk addresses (1, 2, 3 upwards are the convention).
* Whether a device answers an unknown header with NAK or stays silent (the emulator NAKs).
* The **security code** some hoppers require with Dispense hopper coins. The driver sends only the count; hoppers with a cipher need extra handshake code.
* Channel values are read as whole euros; check against the unit's own setup data.
* The printer's code page number for CP858 on the exact model.
* eSSP encryption, needed only for a note recycler.
