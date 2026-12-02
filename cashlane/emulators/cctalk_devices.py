"""Byte level emulators for ccTalk devices on one shared bus.

They answer frames the way the ccTalk generic specification describes,
so the real drivers can be developed and tested before any hardware
arrives. Physical events (a coin dropped in, a hopper jamming) are
triggered from Python.

Choices the spec leaves to the device (marked as emulator choices):
- an unknown header is answered with NAK;
- coins arriving while the master inhibit is active are rejected and
  logged as "inhibited coin" for their coin type (128 + position - 1).
"""

import asyncio

from ..link import PipeLink
from ..protocols import cctalk as cc


class CcTalkDevice:
    category = "Unknown"
    address = 0

    def __init__(self) -> None:
        self.serial = b"\x01\x02\x03"

    def handle(self, header: int, data: bytes) -> bytes | None:
        """Return reply data (header 0 is added by the bus) or None for NAK."""
        if header == cc.SIMPLE_POLL:
            return b""
        if header == cc.REQUEST_EQUIPMENT_CATEGORY:
            return self.category.encode()
        if header == cc.REQUEST_MANUFACTURER_ID:
            return b"CashLane emulator"
        if header == cc.REQUEST_PRODUCT_CODE:
            return type(self).__name__.encode()
        if header == cc.REQUEST_SERIAL_NUMBER:
            return self.serial
        if header == cc.REQUEST_SOFTWARE_REVISION:
            return b"emu-1.0"
        if header == cc.RESET_DEVICE:
            self.reset()
            return b""
        return None

    def reset(self) -> None:
        pass


class CoinAcceptorEmu(CcTalkDevice):
    category = "Coin Acceptor"

    def __init__(self, address: int = cc.COIN_ACCEPTOR, coins=(200, 100, 50, 20, 10, 5, 2, 1)) -> None:
        super().__init__()
        self.address = address
        self.positions = {i + 1: c for i, c in enumerate(coins)}  # position -> cents
        self.reset()

    def reset(self) -> None:
        self.inhibit_mask = 0          # all coins inhibited at power up
        self.master_enabled = False    # master inhibit active at power up
        self.counter = 0
        self.results: list[tuple[int, int]] = []  # newest first, max 5

    def _event(self, a: int, b: int) -> None:
        self.counter = 1 if self.counter == 255 else self.counter + 1
        self.results = [(a, b)] + self.results[:4]

    def insert(self, cents: int, fake: bool = False) -> str:
        """A coin drops through the validator. Returns what happened."""
        pos = next((p for p, c in self.positions.items() if c == cents), None)
        if fake or pos is None:
            self._event(0, cc.ERR_REJECT_COIN)
            return "rejected"
        if not self.master_enabled or not (self.inhibit_mask >> (pos - 1)) & 1:
            self._event(0, cc.ERR_INHIBITED_TYPE_BASE + pos - 1)
            return "inhibited"
        self._event(pos, 0)  # sorter path 0: no sorter
        return "accepted"

    def handle(self, header: int, data: bytes) -> bytes | None:
        if header == cc.REQUEST_COIN_ID:
            if len(data) != 1:
                return None
            c = self.positions.get(data[0])
            return (cc.coin_id_for(c) if c else "......").encode()
        if header == cc.MODIFY_INHIBIT_STATUS:
            if len(data) != 2:
                return None
            self.inhibit_mask = data[0] | data[1] << 8
            return b""
        if header == cc.REQUEST_INHIBIT_STATUS:
            return bytes([self.inhibit_mask & 0xFF, self.inhibit_mask >> 8])
        if header == cc.MODIFY_MASTER_INHIBIT:
            if len(data) != 1:
                return None
            self.master_enabled = bool(data[0] & 1)
            return b""
        if header == cc.REQUEST_MASTER_INHIBIT:
            return bytes([int(self.master_enabled)])
        if header == cc.READ_BUFFERED_CREDIT:
            pairs = self.results + [(0, 0)] * (5 - len(self.results))
            return bytes([self.counter] + [x for ab in pairs for x in ab])
        return super().handle(header, data)


class HopperEmu(CcTalkDevice):
    category = "Payout"

    def __init__(self, address: int, cents: int, coins: int = 500, low_level: int = 40,
                 seconds_per_coin: float = 0.15) -> None:
        super().__init__()
        self.address = address
        self.cents = cents
        self.coins = coins
        self.low_level = low_level
        self.seconds_per_coin = seconds_per_coin
        self.jam_after: int | None = None  # jam after paying this many coins
        self.reset()

    def reset(self) -> None:
        self.enabled = False
        self.counter = 0
        self.remaining = self.paid = self.unpaid = 0
        self._task: asyncio.Task | None = None

    def handle(self, header: int, data: bytes) -> bytes | None:
        if header == cc.REQUEST_HOPPER_COIN:
            return cc.coin_id_for(self.cents).encode()
        if header == cc.ENABLE_HOPPER:
            if len(data) != 1:
                return None
            self.enabled = data[0] == cc.ENABLE_HOPPER_CODE
            return b""
        if header == cc.DISPENSE_HOPPER_COINS:
            # Plain variant: last byte is the count. Hoppers that need a
            # cipher code put it before the count (not implemented here).
            if not data or not self.enabled or self.remaining:
                return None
            n = data[-1]
            self.counter = 1 if self.counter == 255 else self.counter + 1
            self.remaining, self.paid, self.unpaid = n, 0, 0
            self._task = asyncio.get_running_loop().create_task(self._pay())
            return bytes([self.counter])
        if header == cc.REQUEST_HOPPER_STATUS:
            return bytes([self.counter, self.remaining, self.paid, self.unpaid])
        if header == cc.EMERGENCY_STOP:
            left = self.remaining
            self._stop()
            return bytes([left])
        if header == cc.REQUEST_PAYOUT_HIGH_LOW:
            return bytes([0x10 | int(self.coins < self.low_level)])  # bit4: low level supported
        if header == cc.TEST_HOPPER:
            return bytes([0])
        return super().handle(header, data)

    def _stop(self) -> None:
        if self._task:
            self._task.cancel()
        self.unpaid += self.remaining
        self.remaining = 0

    async def _pay(self) -> None:
        while self.remaining:
            await asyncio.sleep(self.seconds_per_coin)
            if self.coins == 0 or (self.jam_after is not None and self.paid >= self.jam_after):
                self.jam_after = None
                self._stop()  # empty or jammed: the rest stays unpaid
                return
            self.coins -= 1
            self.paid += 1
            self.remaining -= 1


class CcTalkBus:
    """One ccTalk bus: the host on one end, several devices sharing it."""

    def __init__(self, echo: bool = True, reply_delay: float = 0.002) -> None:
        self.host_end, self._bus_end = PipeLink.pair()
        self.devices: dict[int, CcTalkDevice] = {}
        self.echo = echo          # a single data wire: the host hears itself
        self.reply_delay = reply_delay
        self._reader = cc.Reader()
        self._task: asyncio.Task | None = None

    def attach(self, device: CcTalkDevice) -> CcTalkDevice:
        self.devices[device.address] = device
        return device

    def start(self) -> None:
        self._task = asyncio.get_running_loop().create_task(self._serve())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _serve(self) -> None:
        while True:
            data = await self._bus_end.read(1.0)
            if not data:
                continue
            if self.echo:
                await self._bus_end.write(data)
            for f in self._reader.feed(data):
                dev = self.devices.get(f.dest)
                if dev is None:
                    continue  # nobody at that address: silence
                reply = dev.handle(f.header, f.data)
                await asyncio.sleep(self.reply_delay)
                if reply is None:
                    await self._bus_end.write(cc.frame(f.src, dev.address, cc.NAK))
                else:
                    await self._bus_end.write(cc.frame(f.src, dev.address, cc.REPLY, reply))
