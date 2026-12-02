"""Byte links between a driver and a device.

A driver only needs to write bytes and read bytes. Behind that:
- SerialLink: a real USB serial port (pyserial), for the hardware.
- PipeLink: an in-memory pair, so a driver can talk to an emulator
  byte for byte exactly as it would to the device.
"""

import asyncio


class Link:
    async def write(self, data: bytes) -> None:
        raise NotImplementedError

    async def read(self, timeout: float) -> bytes:
        """Whatever bytes arrive within `timeout` (may be empty)."""
        raise NotImplementedError

    async def drain_input(self) -> None:
        """Throw away anything already received."""
        while await self.read(0):
            pass


class PipeLink(Link):
    def __init__(self) -> None:
        self._rx: asyncio.Queue[bytes] = asyncio.Queue()
        self.peer: "PipeLink | None" = None
        self.tx_log: list[bytes] = []  # for tests and traces

    @staticmethod
    def pair() -> tuple["PipeLink", "PipeLink"]:
        a, b = PipeLink(), PipeLink()
        a.peer, b.peer = b, a
        return a, b

    async def write(self, data: bytes) -> None:
        self.tx_log.append(bytes(data))
        self.peer._rx.put_nowait(bytes(data))

    async def read(self, timeout: float) -> bytes:
        try:
            if timeout <= 0:
                first = self._rx.get_nowait()
            else:
                first = await asyncio.wait_for(self._rx.get(), timeout)
        except (asyncio.QueueEmpty, asyncio.TimeoutError):
            return b""
        chunks = [first]
        while not self._rx.empty():
            chunks.append(self._rx.get_nowait())
        return b"".join(chunks)


class SerialLink(Link):
    """A real serial port. Needs `pip install pyserial`."""

    def __init__(self, port: str, baud: int = 9600) -> None:
        import serial  # imported here so the simulator runs without pyserial

        self._port = serial.Serial(port, baud, bytesize=8, parity="N", stopbits=1, timeout=0)

    async def write(self, data: bytes) -> None:
        await asyncio.to_thread(self._port.write, data)

    async def read(self, timeout: float) -> bytes:
        loop = asyncio.get_running_loop()
        end = loop.time() + timeout
        while True:
            waiting = self._port.in_waiting
            if waiting:
                return self._port.read(waiting)
            if loop.time() >= end:
                return b""
            await asyncio.sleep(0.002)
