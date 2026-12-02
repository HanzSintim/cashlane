"""SSP host driver for a note validator (NV9 class), unencrypted.

Start up follows ITL's guide: Sync, host protocol version, read the
channel values, inhibit everything, then poll. The escrow decision is
the lane's: when a note sits in escrow the driver asks escrow_check,
and either lets the next Poll accept it or sends Reject.

Channel values are taken as whole euros (true for EUR datasets in the
guide's example). Check this against the real unit's setup request.
"""

import asyncio
import logging

from ..devices.base import CashAcceptor
from ..link import Link
from ..protocols import ssp

log = logging.getLogger("cashlane.ssp")


class SspError(Exception):
    pass


class SspNoteValidator(CashAcceptor):
    def __init__(self, link: Link, address: int = 0, poll_interval: float = 0.2,
                 timeout: float = 0.3, retries: int = 3) -> None:
        super().__init__()
        self.link, self.address = link, address
        self.poll_interval, self.timeout, self.retries = poll_interval, timeout, retries
        self.channels: dict[int, int] = {}     # channel -> cents
        self.accepted = frozenset()
        self.serial: int | None = None
        self.fault: str | None = None
        self._seq = False
        self._enabled = False
        self._allowed: set[int] = set()
        self._lock = asyncio.Lock()
        self._reader = ssp.Reader()
        self._task: asyncio.Task | None = None
        self._escrow_denom: int | None = None
        self._reject_reason: str | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    # --------------------------------------------------------- transport
    async def command(self, data: bytes, sync: bool = False) -> bytes:
        async with self._lock:
            seq = True if sync else (not self._seq)
            for _ in range(self.retries + 1):
                await self.link.drain_input()
                self._reader = ssp.Reader()
                await self.link.write(ssp.packet(seq, self.address, data))
                reply = await self._wait(seq)
                if reply is not None:
                    # Sync is sent with bit 1, so the next command toggles to 0.
                    self._seq = seq
                    return reply
            raise SspError(f"no reply to command 0x{data[0]:02X}")

    async def _wait(self, seq: bool) -> bytes | None:
        loop = asyncio.get_running_loop()
        end = loop.time() + self.timeout
        while (left := end - loop.time()) > 0:
            for p in self._reader.feed(await self.link.read(left)):
                if p.address == self.address and p.seq == seq and p.data:
                    return p.data
        return None

    async def _ok(self, data: bytes) -> bytes:
        reply = await self.command(data)
        if reply[0] != ssp.OK:
            raise SspError(f"command 0x{data[0]:02X} answered 0x{reply[0]:02X}")
        return reply[1:]

    # ----------------------------------------------------------- set up
    async def start(self) -> None:
        await self._setup()
        self._task = asyncio.get_running_loop().create_task(self._poll_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _setup(self) -> None:
        if (await self.command(bytes([ssp.SYNC]), sync=True))[0] != ssp.OK:
            raise SspError("sync failed")
        for version in (7, 6):
            if (await self.command(bytes([ssp.HOST_PROTOCOL_VERSION, version])))[0] == ssp.OK:
                break
        data = await self._ok(bytes([ssp.CHANNEL_VALUE_DATA]))
        n = data[0]
        self.channels = {i + 1: data[1 + i] * 100 for i in range(n) if data[1 + i]}
        self.accepted = frozenset(self.channels.values())
        self.serial = int.from_bytes(await self._ok(bytes([ssp.GET_SERIAL])), "big")
        await self._write_inhibits()
        await self._ok(bytes([ssp.ENABLE if self._enabled else ssp.DISABLE]))

    async def _write_inhibits(self) -> None:
        mask = 0
        for ch, cents in self.channels.items():
            if cents in self._allowed:
                mask |= 1 << (ch - 1)
        await self._ok(bytes([ssp.SET_INHIBITS, mask & 0xFF, mask >> 8]))

    # ------------------------------------------------------- interface
    async def enable(self) -> None:
        self._enabled = True
        await self._ok(bytes([ssp.ENABLE]))

    async def disable(self) -> None:
        self._enabled = False
        await self._ok(bytes([ssp.DISABLE]))

    async def set_allowed(self, denoms: set[int]) -> None:
        self._allowed = set(denoms) & set(self.accepted)
        await self._write_inhibits()

    # ------------------------------------------------------------ poll
    async def poll_once(self) -> None:
        reply = await self.command(bytes([ssp.POLL]))
        if reply[0] != ssp.OK:
            raise SspError(f"poll answered 0x{reply[0]:02X}")
        for event, ch in ssp.parse_events(reply[1:]):
            await self._handle(event, ch)

    async def _handle(self, event: int, ch: int | None) -> None:
        if event == ssp.SLAVE_RESET:
            log.warning("note validator reset, reconfiguring")
            await self._setup()
        elif event == ssp.EV_READ and ch:
            denom = self.channels.get(ch)
            self._escrow_denom = denom
            ok = denom is not None and (self.escrow_check(denom) if self.escrow_check else True)
            if not ok:
                self._reject_reason = "Not enough change in the machine for this one."
                await self.command(bytes([ssp.REJECT]))
            # If ok: the next Poll accepts the note.
        elif event == ssp.EV_CREDIT and ch:
            denom = self.channels.get(ch)
            self._escrow_denom = None
            if denom and self.on_credit:
                await self.on_credit(denom)
        elif event == ssp.EV_REJECTED:
            denom, reason = self._escrow_denom, self._reject_reason
            self._escrow_denom = self._reject_reason = None
            if self.on_reject:
                await self.on_reject(denom, reason or
                                     "Note returned: not recognised, or not taken right now.")
        elif event == ssp.EV_FRAUD:
            log.error("fraud attempt reported on channel %s", ch)
            if self.on_reject:
                await self.on_reject(None, "Note returned.")
        elif event in (ssp.EV_SAFE_JAM, ssp.EV_UNSAFE_JAM):
            self.fault = "Note jammed: staff needed" + (" (note safe in the cashbox path)" if event == ssp.EV_SAFE_JAM else "")
        elif event == ssp.EV_STACKER_FULL:
            self.fault = "Note cashbox full"

    async def _poll_loop(self) -> None:
        while True:
            try:
                await self.poll_once()
                if self.fault and self.fault.startswith("Note validator not answering"):
                    self.fault = None
            except SspError as e:
                self.fault = f"Note validator not answering ({e})"
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("note validator poll failed")
            await asyncio.sleep(self.poll_interval)
