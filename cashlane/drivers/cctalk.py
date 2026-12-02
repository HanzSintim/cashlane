"""ccTalk host drivers: coin validator and a bank of coin hoppers.

They implement the CashAcceptor / CashDispenser interfaces, so the lane
does not know whether it is talking to real hardware or an emulator.
"""

import asyncio
import logging

from ..devices.base import CashAcceptor, CashDispenser
from ..link import Link
from ..money import label
from ..protocols import cctalk as cc

log = logging.getLogger("cashlane.cctalk")


class CcTalkError(Exception):
    pass


class CcTalkHost:
    """Sends one request at a time on a shared bus and waits for the reply."""

    def __init__(self, link: Link, timeout: float = 0.25, retries: int = 2) -> None:
        self.link = link
        self.timeout = timeout
        self.retries = retries
        self._lock = asyncio.Lock()
        self._reader = cc.Reader()

    async def request(self, address: int, header: int, data: bytes = b"") -> bytes:
        async with self._lock:
            last = "timeout"
            for _ in range(self.retries + 1):
                await self.link.drain_input()
                self._reader = cc.Reader()
                await self.link.write(cc.frame(address, cc.HOST, header, data))
                reply = await self._wait(address)
                if reply is None:
                    continue
                if reply.header == cc.NAK:
                    raise CcTalkError(f"NAK from {address} for header {header}")
                if reply.header == cc.BUSY:
                    last = "busy"
                    await asyncio.sleep(0.05)
                    continue
                return reply.data
            raise CcTalkError(f"{last} from {address} for header {header}")

    async def _wait(self, address: int) -> cc.Frame | None:
        loop = asyncio.get_running_loop()
        end = loop.time() + self.timeout
        while (left := end - loop.time()) > 0:
            for f in self._reader.feed(await self.link.read(left)):
                # Frames from the host itself are the bus echo: skip them.
                if f.src == address and f.dest == cc.HOST:
                    return f
        return None


class CcTalkCoinAcceptor(CashAcceptor):
    def __init__(self, host: CcTalkHost, address: int = cc.COIN_ACCEPTOR, poll_interval: float = 0.1) -> None:
        super().__init__()
        self.host, self.address, self.poll_interval = host, address, poll_interval
        self.positions: dict[int, int] = {}   # coin position -> cents
        self.accepted = frozenset()
        self._enabled = False
        self._allowed: set[int] = set()
        self._counter = 0
        self._task: asyncio.Task | None = None
        self.fault: str | None = None
        self.lost_events = 0

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def start(self) -> None:
        await self.host.request(self.address, cc.SIMPLE_POLL)
        await self._setup()
        self._task = asyncio.get_running_loop().create_task(self._poll_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _setup(self) -> None:
        self.positions = {}
        for pos in range(1, 17):
            coin_id = (await self.host.request(self.address, cc.REQUEST_COIN_ID, bytes([pos]))).decode("ascii", "replace")
            cents = cc.coin_value_from_id(coin_id)
            if cents:
                self.positions[pos] = cents
        self.accepted = frozenset(self.positions.values())
        reply = await self.host.request(self.address, cc.READ_BUFFERED_CREDIT)
        self._counter = reply[0]
        await self._write_inhibits()
        await self.host.request(self.address, cc.MODIFY_MASTER_INHIBIT, bytes([int(self._enabled)]))

    async def _write_inhibits(self) -> None:
        mask = 0
        for pos, cents in self.positions.items():
            if cents in self._allowed:
                mask |= 1 << (pos - 1)
        await self.host.request(self.address, cc.MODIFY_INHIBIT_STATUS, bytes([mask & 0xFF, mask >> 8]))

    async def enable(self) -> None:
        self._enabled = True
        await self.host.request(self.address, cc.MODIFY_MASTER_INHIBIT, b"\x01")

    async def disable(self) -> None:
        self._enabled = False
        await self.host.request(self.address, cc.MODIFY_MASTER_INHIBIT, b"\x00")

    async def set_allowed(self, denoms: set[int]) -> None:
        self._allowed = set(denoms) & set(self.accepted)
        await self._write_inhibits()

    async def poll_once(self) -> None:
        reply = await self.host.request(self.address, cc.READ_BUFFERED_CREDIT)
        counter, pairs = reply[0], [(reply[i], reply[i + 1]) for i in range(1, len(reply) - 1, 2)]
        if counter == self._counter:
            return
        if counter == 0:
            # The device reset (power blip): set it up again.
            log.warning("coin acceptor reset, reconfiguring")
            self._counter = 0
            await self._setup()
            return
        new = counter - self._counter if counter > self._counter else counter + 255 - self._counter
        self._counter = counter
        if new > len(pairs):
            self.lost_events += new - len(pairs)
            log.error("coin acceptor: %d events lost (polled too slowly)", new - len(pairs))
            new = len(pairs)
        for a, b in reversed(pairs[:new]):  # oldest first
            await self._handle(a, b)

    async def _handle(self, a: int, b: int) -> None:
        if a:
            cents = self.positions.get(a)
            if cents and self.on_credit:
                await self.on_credit(cents)
            return
        if not self.on_reject or b == cc.ERR_NULL:
            return
        if cc.ERR_INHIBITED_TYPE_BASE <= b < cc.ERR_INHIBITED_TYPE_BASE + 32:
            cents = self.positions.get(b - cc.ERR_INHIBITED_TYPE_BASE + 1)
            reason = ("Not enough change in the machine for this one." if self._enabled
                      else "The machine is not taking cash right now.")
            await self.on_reject(cents, reason)
        elif b in (cc.ERR_REJECT_COIN, cc.ERR_REJECT_SLUG):
            await self.on_reject(None, "Coin not recognised. Please take it back.")
        elif b == cc.ERR_INHIBITED_COIN:
            await self.on_reject(None, "Not enough change in the machine for this one.")
        else:
            await self.on_reject(None, f"Coin returned (validator code {b}).")

    async def _poll_loop(self) -> None:
        while True:
            try:
                await self.poll_once()
                self.fault = None
            except CcTalkError as e:
                self.fault = f"Coin validator not answering ({e})"
            except asyncio.CancelledError:
                raise
            except Exception:  # keep polling whatever happens in a callback
                log.exception("coin acceptor poll failed")
            await asyncio.sleep(self.poll_interval)


class CcTalkHopperBank(CashDispenser):
    """One hopper per coin. Pays out by count and checks what really left."""

    def __init__(self, host: CcTalkHost, hoppers: dict[int, int], stall_timeout: float = 1.5,
                 poll_interval: float = 0.05) -> None:
        self.host = host
        self.hoppers = dict(hoppers)  # cents -> address
        self.stall_timeout = stall_timeout
        self.poll_interval = poll_interval
        self._fault: str | None = None

    @property
    def fault(self) -> str | None:
        return self._fault

    async def clear_fault(self) -> None:
        self._fault = None

    async def start(self) -> None:
        for cents, addr in self.hoppers.items():
            await self.host.request(addr, cc.SIMPLE_POLL)
            coin = (await self.host.request(addr, cc.REQUEST_HOPPER_COIN)).decode("ascii", "replace")
            if cc.coin_value_from_id(coin) != cents:
                raise CcTalkError(f"hopper at {addr} holds {coin}, expected {label(cents)}")

    async def low_levels(self) -> dict[int, bool]:
        out = {}
        for cents, addr in self.hoppers.items():
            status = (await self.host.request(addr, cc.REQUEST_PAYOUT_HIGH_LOW))[0]
            out[cents] = bool(status & 0x10 and status & 0x01)
        return out

    async def dispense(self, pieces: dict[int, int]) -> dict[int, int]:
        out: dict[int, int] = {}
        for cents in sorted(pieces, reverse=True):
            want = pieces[cents]
            if self._fault or want <= 0:
                continue
            addr = self.hoppers.get(cents)
            if addr is None:
                self._fault = f"No hopper for {label(cents)}"
                break
            try:
                paid = await self._pay(addr, cents, want)
            except CcTalkError as e:
                self._fault = f"Hopper {label(cents)} not answering ({e})"
                paid = 0
            if paid:
                out[cents] = paid
            if paid < want and not self._fault:
                self._fault = f"Hopper {label(cents)} stopped with {want - paid} unpaid"
        return out

    async def _pay(self, addr: int, cents: int, want: int) -> int:
        await self.host.request(addr, cc.ENABLE_HOPPER, bytes([cc.ENABLE_HOPPER_CODE]))
        total = 0
        try:
            while total < want:
                chunk = min(255, want - total)
                await self.host.request(addr, cc.DISPENSE_HOPPER_COINS, bytes([chunk]))
                paid, unpaid = await self._watch(addr)
                total += paid
                if paid < chunk or unpaid:
                    break
        finally:
            await self.host.request(addr, cc.ENABLE_HOPPER, b"\x00")
        return total

    async def _watch(self, addr: int) -> tuple[int, int]:
        loop = asyncio.get_running_loop()
        last_paid, last_change = -1, loop.time()
        while True:
            _, remaining, paid, unpaid = await self.host.request(addr, cc.REQUEST_HOPPER_STATUS)
            if remaining == 0:
                return paid, unpaid
            if paid != last_paid:
                last_paid, last_change = paid, loop.time()
            elif loop.time() - last_change > self.stall_timeout:
                await self.host.request(addr, cc.EMERGENCY_STOP)
                _, _, paid, unpaid = await self.host.request(addr, cc.REQUEST_HOPPER_STATUS)
                return paid, unpaid
            await asyncio.sleep(self.poll_interval)
