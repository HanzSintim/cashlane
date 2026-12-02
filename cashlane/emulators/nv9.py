"""Byte level emulator of an SSP note validator (NV9 class, unencrypted).

Behaviour follows ITL's SSP Implementation Guide (GA973):
- all channels inhibited and the unit disabled at power up;
- while reading, each poll reports Read with channel 0;
- a valid note in escrow is reported once as Read with its channel; the
  next Poll accepts it, Reject returns it, Hold keeps it 5 s longer;
- with no command for 5 s, a note in escrow is returned;
- accepted notes report Stacking, then Credit and Stacked;
- a repeated sequence bit means the host missed the reply: resend it.
Timings are scaled by `speed` so tests can run fast.
"""

import asyncio

from ..link import PipeLink
from ..protocols import ssp


class NoteValidatorEmu:
    def __init__(self, address: int = 0, channels_eur=(5, 10, 20, 50, 100), speed: float = 1.0) -> None:
        self.address = address
        self.channels = {i + 1: v for i, v in enumerate(channels_eur)}
        self.speed = speed
        self.host_end, self._dev_end = PipeLink.pair()
        self._reader = ssp.Reader()
        self._task = None
        self.serial = 2722470
        self.stacked: list[int] = []  # notes in the cashbox (euros)
        self.jam_next = False
        self.reset()

    def reset(self) -> None:
        self.enabled = False
        self.inhibits = 0
        self.protocol = 6
        self.events: list[int] = [ssp.SLAVE_RESET]
        self.phase = None  # reading, escrow, stacking, rejecting, jammed
        self.channel = 0
        self.escrow_reported = False
        self.escrow_deadline = 0.0
        self._last_seq = None
        self._last_reply = b""
        self._note_task = None

    def start(self) -> None:
        self._task = asyncio.get_running_loop().create_task(self._serve())

    async def stop(self) -> None:
        for t in (self._task, self._note_task):
            if t:
                t.cancel()

    # physical side
    def insert(self, euros: int, fake: bool = False) -> bool:
        """A customer pushes a note in. False if the slot is busy or shut."""
        if self.phase or not self.enabled:
            return False
        ch = next((c for c, v in self.channels.items() if v == euros), 0)
        self.phase, self.channel = "reading", 0
        self._note_task = asyncio.get_running_loop().create_task(self._read(ch, fake))
        return True

    async def _read(self, ch: int, fake: bool) -> None:
        loop = asyncio.get_running_loop()
        await asyncio.sleep(0.6 * self.speed)
        if fake or ch == 0 or not (self.inhibits >> (ch - 1)) & 1:
            await self._reject()
            return
        self.phase, self.channel = "escrow", ch
        self.escrow_reported = False
        self.events.append(ssp.EV_READ)
        self.escrow_deadline = loop.time() + 5.0 * self.speed
        while self.phase == "escrow":
            await asyncio.sleep(0.05 * self.speed)
            if loop.time() > self.escrow_deadline:
                await self._reject()  # host went quiet: hand the note back
                return

    async def _reject(self) -> None:
        self.phase = "rejecting"
        await asyncio.sleep(0.4 * self.speed)
        self.events.append(ssp.EV_REJECTED)
        self.phase, self.channel = None, 0

    async def _stack(self) -> None:
        self.phase = "stacking"
        await asyncio.sleep(0.5 * self.speed)
        if self.jam_next:
            # Safe jam: past the customer's reach; by default no credit
            # event is given (GA973, Safe Jam).
            self.jam_next = False
            self.phase = "jammed"
            self.enabled = False
            return
        ch = self.channel
        self.stacked.append(self.channels[ch])
        self.events += [ssp.EV_CREDIT, ch, ssp.EV_STACKED]
        self.phase, self.channel = None, 0

    # protocol side
    async def _serve(self) -> None:
        while True:
            data = await self._dev_end.read(1.0)
            for p in self._reader.feed(data):
                if p.address != self.address:
                    continue
                if p.data[:1] == bytes([ssp.SYNC]):
                    reply = bytes([ssp.OK])
                elif p.seq == self._last_seq and self._last_reply:
                    reply = self._last_reply  # retransmission: same answer, no action
                else:
                    reply = self._command(p.data)
                self._last_seq, self._last_reply = p.seq, reply
                await self._dev_end.write(ssp.packet(p.seq, self.address, reply))

    def _command(self, data: bytes) -> bytes:
        if not data:
            return bytes([ssp.WRONG_PARAMS])
        cmd, args = data[0], data[1:]
        loop = asyncio.get_running_loop()
        if self.phase == "escrow" and self.escrow_reported:
            # The first command after the escrow report decides the note.
            if cmd == ssp.POLL:
                self._note_task.cancel()
                self._note_task = loop.create_task(self._stack())
            elif cmd == ssp.REJECT:
                self._note_task.cancel()
                self._note_task = loop.create_task(self._reject())
                return bytes([ssp.OK])
            elif cmd == ssp.HOLD:
                self.escrow_deadline = loop.time() + 5.0 * self.speed
                return bytes([ssp.OK])
        if cmd == ssp.POLL:
            return bytes([ssp.OK]) + self._poll_events()
        if cmd == ssp.HOLD:
            return bytes([ssp.CANNOT_PROCESS])  # no note in escrow
        if cmd == ssp.REJECT:
            return bytes([ssp.OK])
        if cmd == ssp.RESET:
            self.reset()
            return bytes([ssp.OK])
        if cmd == ssp.HOST_PROTOCOL_VERSION:
            if len(args) != 1:
                return bytes([ssp.WRONG_PARAMS])
            if args[0] > 7:
                return bytes([ssp.FAIL])
            self.protocol = args[0]
            return bytes([ssp.OK])
        if cmd == ssp.SET_INHIBITS:
            if len(args) < 2:
                return bytes([ssp.WRONG_PARAMS])
            self.inhibits = args[0] | args[1] << 8
            return bytes([ssp.OK])
        if cmd == ssp.ENABLE:
            if self.phase != "jammed":
                self.enabled = True
            return bytes([ssp.OK])
        if cmd == ssp.DISABLE:
            self.enabled = False
            return bytes([ssp.OK])
        if cmd in (ssp.DISPLAY_ON, ssp.DISPLAY_OFF):
            return bytes([ssp.OK])
        if cmd == ssp.GET_SERIAL:
            return bytes([ssp.OK]) + self.serial.to_bytes(4, "big")
        if cmd == ssp.CHANNEL_VALUE_DATA:
            return bytes([ssp.OK, len(self.channels)]) + bytes(self.channels.values())
        return bytes([ssp.UNKNOWN_COMMAND])

    def _poll_events(self) -> bytes:
        out = bytearray()
        events, self.events = self.events, []
        i = 0
        while i < len(events):
            e = events[i]
            if e == ssp.EV_READ:  # escrow report
                out += bytes([ssp.EV_READ, self.channel])
                self.escrow_reported = True
            elif e == ssp.EV_CREDIT:
                out += bytes([ssp.EV_CREDIT, events[i + 1]])
                i += 1
            else:
                out.append(e)
            i += 1
        if self.phase == "reading":
            out += bytes([ssp.EV_READ, 0])
        elif self.phase == "stacking":
            out.append(ssp.EV_STACKING)
        elif self.phase == "rejecting":
            out.append(ssp.EV_REJECTING)
        elif self.phase == "jammed":
            out.append(ssp.EV_SAFE_JAM)
        if not self.enabled:
            out.append(ssp.EV_DISABLED)
        return bytes(out)
