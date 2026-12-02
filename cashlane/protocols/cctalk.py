"""ccTalk framing and constants.

Sources checked (December 2026):
- Frame [dest][data length][source][header][data...][checksum], with the
  8 bit checksum making all bytes sum to 0 mod 256; 9600 baud 8N1;
  single open collector data line pulled up to +5 V. ccTalk generic
  specification as encoded in the cc_talk_core crate, and Wikipedia.
- Header numbers below: cc_talk_core `Header` enum.

Not confirmed from a primary source, so treat as settings, not facts:
- Default addresses (1 host, 2 coin acceptor, 3+ hoppers) are the usual
  convention, not read from the spec.
- Whether a device answers an unknown header with NAK or silence.
"""

HOST = 1
COIN_ACCEPTOR = 2
HOPPER_BASE = 3

# Headers (cc_talk_core Header enum)
REPLY = 0
RESET_DEVICE = 1
NAK = 5
BUSY = 6
REQUEST_COIN_ID = 184
EMERGENCY_STOP = 172
REQUEST_HOPPER_COIN = 171
DISPENSE_HOPPER_COINS = 167
REQUEST_HOPPER_STATUS = 166
ENABLE_HOPPER = 164
TEST_HOPPER = 163
READ_BUFFERED_CREDIT = 229
MODIFY_INHIBIT_STATUS = 231
REQUEST_INHIBIT_STATUS = 230
MODIFY_MASTER_INHIBIT = 228
REQUEST_MASTER_INHIBIT = 227
REQUEST_PAYOUT_HIGH_LOW = 217
REQUEST_SOFTWARE_REVISION = 241
REQUEST_SERIAL_NUMBER = 242
REQUEST_PRODUCT_CODE = 244
REQUEST_EQUIPMENT_CATEGORY = 245
REQUEST_MANUFACTURER_ID = 246
ADDRESS_POLL = 253
SIMPLE_POLL = 254

ENABLE_HOPPER_CODE = 165  # any other value disables

# Coin acceptor error codes (result A = 0, result B = code)
ERR_NULL = 0
ERR_REJECT_COIN = 1          # did not match any programmed coin
ERR_INHIBITED_COIN = 2       # inhibited by the inhibit register
ERR_INHIBITED_TYPE_BASE = 128  # 128..159: inhibited coin type 1..32
ERR_REJECT_SLUG = 25


def checksum(data: bytes) -> int:
    return (-sum(data)) & 0xFF


def frame(dest: int, src: int, header: int, data: bytes = b"") -> bytes:
    if len(data) > 255:
        raise ValueError("ccTalk data is at most 255 bytes")
    body = bytes([dest, len(data), src, header]) + bytes(data)
    return body + bytes([checksum(body)])


class Frame:
    __slots__ = ("dest", "src", "header", "data")

    def __init__(self, dest: int, src: int, header: int, data: bytes):
        self.dest, self.src, self.header, self.data = dest, src, header, data

    def __repr__(self) -> str:
        return f"Frame(dest={self.dest}, src={self.src}, header={self.header}, data={self.data.hex(' ')})"


class Reader:
    """Splits a byte stream into checked frames. Bad checksums are dropped."""

    def __init__(self) -> None:
        self.buf = bytearray()
        self.bad = 0

    def feed(self, data: bytes) -> list[Frame]:
        self.buf += data
        out = []
        while len(self.buf) >= 5:
            total = 5 + self.buf[1]
            if len(self.buf) < total:
                break
            raw = bytes(self.buf[:total])
            if sum(raw) & 0xFF:
                # Lost sync: drop one byte and look again.
                self.bad += 1
                del self.buf[0]
                continue
            del self.buf[:total]
            out.append(Frame(raw[0], raw[2], raw[3], raw[4:-1]))
        return out


def coin_value_from_id(coin_id: str) -> int | None:
    """'EU200A' -> 200 cents. Returns None for empty or non euro ids."""
    coin_id = coin_id.strip()
    if len(coin_id) != 6 or not coin_id[2:5].isdigit():
        return None
    if coin_id[:2] != "EU":
        return None
    return int(coin_id[2:5])


def coin_id_for(cents: int) -> str:
    return f"EU{cents:03d}A"
