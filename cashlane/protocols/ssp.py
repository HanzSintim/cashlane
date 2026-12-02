"""SSP (Smiley Secure Protocol) framing and constants, unencrypted.

Source: ITL "SSP Implementation Guide" GA973 v2.2, read December 2026.
Confirmed there:
- Packet: STX 0x7F, SEQ/ID (bit 7 sequence flag, bits 0-6 address),
  LENGTH, DATA, CRC LSB, CRC MSB. Any 0x7F after STX is sent twice.
- CRC-16 polynomial 0x8005, seed 0xFFFF, over SEQ/ID..DATA (not STX).
  Worked example in the guide: sync to address 0 = 7F 80 01 11 65 82.
- 9600 baud. Encryption (eSSP) is mandatory for payout devices and
  optional for pay in devices such as a plain note validator.
- Escrow: after Read with a channel > 0, Poll accepts the note, Reject
  returns it, Hold keeps it 5 s longer. With no command for 5 s the
  validator returns the note and inhibits itself.
Event codes also cross checked against the `ssp` crate.
"""

STX = 0x7F

# Commands
RESET = 0x01
SET_INHIBITS = 0x02
DISPLAY_ON = 0x03
DISPLAY_OFF = 0x04
SETUP_REQUEST = 0x05
HOST_PROTOCOL_VERSION = 0x06
POLL = 0x07
REJECT = 0x08
DISABLE = 0x09
ENABLE = 0x0A
GET_SERIAL = 0x0C
UNIT_DATA = 0x0D
CHANNEL_VALUE_DATA = 0x0E
SYNC = 0x11
HOLD = 0x18

# Generic responses
OK = 0xF0
SLAVE_RESET = 0xF1
UNKNOWN_COMMAND = 0xF2
WRONG_PARAMS = 0xF3
PARAM_OUT_OF_RANGE = 0xF4
CANNOT_PROCESS = 0xF5
FAIL = 0xF8
KEY_NOT_SET = 0xFA

# Note validator poll events
EV_READ = 0xEF              # + channel (0 while reading, >0 in escrow)
EV_CREDIT = 0xEE            # + channel
EV_REJECTING = 0xED
EV_REJECTED = 0xEC
EV_STACKING = 0xCC
EV_STACKED = 0xEB
EV_SAFE_JAM = 0xEA
EV_UNSAFE_JAM = 0xE9
EV_DISABLED = 0xE8
EV_STACKER_FULL = 0xE7
EV_FRAUD = 0xE6             # + channel
EV_CLEARED_FROM_FRONT = 0xE1    # + channel
EV_CLEARED_TO_CASHBOX = 0xE2    # + channel
EV_CASHBOX_REMOVED = 0xE3
EV_CASHBOX_REPLACED = 0xE4

EVENTS_WITH_CHANNEL = {EV_READ, EV_CREDIT, EV_FRAUD, EV_CLEARED_FROM_FRONT, EV_CLEARED_TO_CASHBOX}
KNOWN_EVENTS = EVENTS_WITH_CHANNEL | {
    SLAVE_RESET, EV_REJECTING, EV_REJECTED, EV_STACKING, EV_STACKED, EV_SAFE_JAM,
    EV_UNSAFE_JAM, EV_DISABLED, EV_STACKER_FULL, EV_CASHBOX_REMOVED, EV_CASHBOX_REPLACED,
}


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x8005) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def packet(seq: bool, address: int, data: bytes) -> bytes:
    body = bytes([(0x80 if seq else 0) | (address & 0x7F), len(data)]) + bytes(data)
    crc = crc16(body)
    body += bytes([crc & 0xFF, crc >> 8])
    return bytes([STX]) + body.replace(b"\x7f", b"\x7f\x7f")


class Packet:
    __slots__ = ("seq", "address", "data")

    def __init__(self, seq: bool, address: int, data: bytes):
        self.seq, self.address, self.data = seq, address, data

    def __repr__(self) -> str:
        return f"Packet(seq={int(self.seq)}, addr={self.address}, data={self.data.hex(' ')})"


class Reader:
    """Un-stuffs a byte stream and yields packets with a good CRC."""

    def __init__(self) -> None:
        self.buf = bytearray()   # un-stuffed bytes after STX
        self.in_packet = False
        self.pending_7f = False
        self.bad = 0

    def feed(self, data: bytes) -> list[Packet]:
        out: list[Packet] = []
        for b in data:
            if self.pending_7f:
                self.pending_7f = False
                if b == STX:          # 7F 7F inside a packet = one data byte 7F
                    self.buf.append(STX)
                    out += self._try_finish()
                    continue
                # A lone 7F was a new STX; this byte starts the new packet.
                self.buf.clear()
                self.in_packet = True
            elif b == STX:
                if not self.in_packet:
                    self.in_packet = True
                    self.buf.clear()
                else:
                    self.pending_7f = True
                continue
            if not self.in_packet:
                continue
            self.buf.append(b)
            out += self._try_finish()
        return out

    def _try_finish(self) -> list[Packet]:
        if len(self.buf) < 2 or len(self.buf) < 4 + self.buf[1]:
            return []
        n = 4 + self.buf[1]
        raw = bytes(self.buf[:n])
        self.buf.clear()
        self.in_packet = False
        body, crc = raw[:-2], raw[-2] | raw[-1] << 8
        if crc16(body) != crc:
            self.bad += 1
            return []
        return [Packet(bool(body[0] & 0x80), body[0] & 0x7F, body[2:])]


def parse_events(data: bytes) -> list[tuple[int, int | None]]:
    """Poll reply (without the leading OK) -> [(event, channel or None)]."""
    events, i = [], 0
    while i < len(data):
        code = data[i]
        if code not in KNOWN_EVENTS:
            events.append((code, None))
            break  # unknown length: stop rather than misread the rest
        if code in EVENTS_WITH_CHANNEL and i + 1 < len(data):
            events.append((code, data[i + 1]))
            i += 2
        else:
            events.append((code, None))
            i += 1
    return events
