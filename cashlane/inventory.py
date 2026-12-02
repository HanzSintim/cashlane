"""What cash is inside the machine.

Two places, like a real cash recycler:
- recyclers: one hopper per coin and one drum per small note. Money here
  can be paid back out as change.
- cashbox: large notes, and anything that arrives when a recycler is
  full. Locked away; only staff can take it out. Never used for change.
"""

import json
from pathlib import Path

from .money import COINS, value

# Notes the recycler can pay back out. €50 and up go to the cashbox.
RECYCLED_NOTES = (2000, 1000, 500)
RECYCLABLE = RECYCLED_NOTES + COINS

DEFAULT_CAPACITY = {d: 60 for d in RECYCLED_NOTES} | {d: 200 for d in COINS}
# The float a cashier would load in the morning.
STANDARD_FLOAT = {
    2000: 10, 1000: 15, 500: 20,
    200: 40, 100: 50, 50: 50, 20: 60, 10: 60, 5: 60, 2: 60, 1: 60,
}
LOW_THRESHOLD = {d: 5 for d in RECYCLED_NOTES} | {d: 15 for d in COINS}
CASHBOX_CAPACITY = 300  # pieces


class Inventory:
    def __init__(self, path: Path | None = None):
        self.path = path
        self.stock: dict[int, int] = {d: 0 for d in RECYCLABLE}
        self.capacity = dict(DEFAULT_CAPACITY)
        self.cashbox: dict[int, int] = {}
        if path and path.exists():
            self._load()
        else:
            self.stock.update(STANDARD_FLOAT)
            self.save()

    # --- persistence -------------------------------------------------
    def _load(self) -> None:
        data = json.loads(self.path.read_text())
        self.stock.update({int(k): v for k, v in data["stock"].items()})
        self.cashbox = {int(k): v for k, v in data.get("cashbox", {}).items()}

    def save(self) -> None:
        if self.path:
            self.path.write_text(json.dumps({
                "stock": {str(k): v for k, v in self.stock.items()},
                "cashbox": {str(k): v for k, v in self.cashbox.items()},
            }, indent=1))

    # --- money in / out ----------------------------------------------
    def deposit(self, denom: int) -> str:
        """Store an accepted piece. Returns where it went."""
        if denom in self.stock and self.stock[denom] < self.capacity[denom]:
            self.stock[denom] += 1
            where = "recycler"
        else:
            self.cashbox[denom] = self.cashbox.get(denom, 0) + 1
            where = "cashbox"
        self.save()
        return where

    def withdraw(self, pieces: dict[int, int]) -> None:
        for d, n in pieces.items():
            if self.stock.get(d, 0) < n:
                raise ValueError(f"not enough {d}c in stock")
        for d, n in pieces.items():
            self.stock[d] -= n
        self.save()

    def dispensable(self) -> dict[int, int]:
        return {d: n for d, n in self.stock.items() if n > 0}

    # --- staff operations --------------------------------------------
    def refill(self, denom: int, count: int) -> int:
        room = self.capacity[denom] - self.stock[denom]
        added = max(0, min(count, room))
        self.stock[denom] += added
        self.save()
        return added

    def load_standard_float(self) -> None:
        for d, n in STANDARD_FLOAT.items():
            self.stock[d] = max(self.stock[d], n)
        self.save()

    def empty_cashbox(self) -> int:
        taken = value(self.cashbox)
        self.cashbox = {}
        self.save()
        return taken

    # --- reporting ---------------------------------------------------
    def cashbox_pieces(self) -> int:
        return sum(self.cashbox.values())

    def alerts(self) -> list[dict]:
        out = []
        for d in RECYCLABLE:
            n, cap = self.stock[d], self.capacity[d]
            if n == 0:
                out.append({"level": "error", "denom": d, "kind": "empty"})
            elif n < LOW_THRESHOLD[d]:
                out.append({"level": "warn", "denom": d, "kind": "low"})
            elif n >= cap:
                out.append({"level": "warn", "denom": d, "kind": "full"})
        if self.cashbox_pieces() >= CASHBOX_CAPACITY * 0.8:
            out.append({"level": "warn", "denom": None, "kind": "cashbox_full"})
        return out

    def snapshot(self) -> dict:
        return {
            "recyclers": [
                {"denom": d, "count": self.stock[d], "capacity": self.capacity[d],
                 "low": LOW_THRESHOLD[d]}
                for d in RECYCLABLE
            ],
            "cashbox": [{"denom": d, "count": n} for d, n in sorted(self.cashbox.items(), reverse=True)],
            "cashbox_pieces": self.cashbox_pieces(),
            "cashbox_capacity": CASHBOX_CAPACITY,
            "recycler_value": value(self.stock),
            "cashbox_value": value(self.cashbox),
        }
