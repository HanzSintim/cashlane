"""A thermal printer emulator: decodes ESC/POS bytes back to what would
be printed, so the screens and tests can see the real receipt."""

import asyncio

from ..link import PipeLink


class PrinterEmu:
    def __init__(self) -> None:
        self.host_end, self._dev = PipeLink.pair()
        self.paper = True
        self.receipts: list[str] = []
        self.qr_codes: list[str] = []          # every QR ever printed
        self.receipt_qr: list[list[str]] = []  # QR codes of each receipt, in order
        self._page_qr: list[str] = []
        self._page: list[str] = []
        self._line = ""
        self._buf = bytearray()
        self._task = None

    def start(self) -> None:
        self._task = asyncio.get_running_loop().create_task(self._serve())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _serve(self) -> None:
        while True:
            data = await self._dev.read(1.0)
            if data:
                await self._feed(data)

    async def _feed(self, data: bytes) -> None:
        self._buf += data
        b, i = self._buf, 0
        while i < len(b):
            c = b[i]
            need = None
            if c == 0x10 and b[i + 1:i + 2] == b"\x04":            # DLE EOT n: status
                need = 3
                if len(b) >= i + 3:
                    await self._dev.write(bytes([0x12 | (0x60 if not self.paper else 0)]))
            elif c == 0x1B:                                       # ESC x [n]
                need = 2 if b[i + 1:i + 2] == b"@" else 3
            elif c == 0x1D and b[i + 1:i + 2] == b"(":            # GS ( k pL pH ...
                if len(b) < i + 5:
                    break
                n = b[i + 3] | b[i + 4] << 8
                need = 5 + n
                if len(b) >= i + need and b[i + 5:i + 8] == b"\x31\x50\x30":
                    code = bytes(b[i + 8:i + need]).decode("ascii")
                    self.qr_codes.append(code)
                    self._page_qr.append(code)
                    self._page.append("[QR]")  # printed as its own block
            elif c == 0x1D and b[i + 1:i + 2] == b"V":            # GS V m n: cut
                need = 4
                if len(b) >= i + 4:
                    self._finish()
            elif c == 0x1D:                                       # GS ! n and others
                need = 3
            elif c == 0x0A:
                self._page.append(self._line.rstrip())
                self._line = ""
                need = 1
            else:
                self._line += bytes([c]).decode("cp858", errors="replace")
                need = 1
            if len(b) < i + need:
                break
            i += need
        del self._buf[:i]

    def _finish(self) -> None:
        if self.paper:
            while self._page and not self._page[-1]:
                self._page.pop()
            self.receipts.append("\n".join(self._page))
            self.receipt_qr.append(self._page_qr)
        self._page, self._line, self._page_qr = [], "", []
