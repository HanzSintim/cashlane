"""Several cash acceptors (note validator + coin validator) seen as one."""

from .base import CashAcceptor


class CombinedAcceptor(CashAcceptor):
    def __init__(self, *parts: CashAcceptor) -> None:
        super().__init__()
        self.parts = parts
        for p in parts:
            p.on_credit = self._credit
            p.on_reject = self._reject
            p.escrow_check = self._escrow

    @property
    def accepted(self) -> frozenset[int]:
        return frozenset().union(*(p.accepted for p in self.parts))

    @property
    def enabled(self) -> bool:
        return any(p.enabled for p in self.parts)

    @property
    def fault(self) -> str | None:
        return next((f for p in self.parts if (f := getattr(p, "fault", None))), None)

    async def _credit(self, denom: int) -> None:
        if self.on_credit:
            await self.on_credit(denom)

    async def _reject(self, denom, reason: str) -> None:
        if self.on_reject:
            await self.on_reject(denom, reason)

    def _escrow(self, denom: int) -> bool:
        return self.escrow_check(denom) if self.escrow_check else True

    async def enable(self) -> None:
        for p in self.parts:
            await p.enable()

    async def disable(self) -> None:
        for p in self.parts:
            await p.disable()

    async def set_allowed(self, denoms: set[int]) -> None:
        for p in self.parts:
            await p.set_allowed(set(denoms) & set(p.accepted))
