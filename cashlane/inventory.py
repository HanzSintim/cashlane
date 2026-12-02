"""What cash is inside the machine.

Two places, like a real cash recycler:
- recyclers: hoppers (and a note recycler, if the build has one). Money
  here can be paid back out as change.
- cashbox: everything else, and anything that arrives when a recycler
  is full. Locked away; only staff can take it out. Never used for change.

Which pieces are recyclable depends on the hardware profile.
"""

import json
from pathlib import Path

from .money import value
from .profiles import DEFAULT_PROFILE, PROFILES, Profile

CASHBOX_CAPACITY = 1000  # pieces


class Inventory:
    def __init__(self, path: Path | None = None, profile: Profile | None = None):
        self.profile = profile or PROFILES[DEFAULT_PROFILE]
        self.path = path
        self.recyclable = self.profile.recyclable
        self.capacity = dict(self.profile.capacity)
        self.stock: dict[int, int] = {d: 0 for d in self.recyclable}
        self.cashbox: dict[int, int] = {}
        if path and path.exists():
            self._load()
        else:
            self.stock.update(self.profile.float)
            self.save()

    # --- persistence -------------------------------------------------
    def _load(self) -> None:
        data = json.loads(self.path.read_text())
        if data.get("profile", DEFAULT_PROFILE) != self.profile.name:
            # Different hardware: start again from that profile's float.
            self.stock.update(self.profile.float)
            self.save()
            return
        self.stock.update({int(k): v for k, v in data["stock"].items() if int(k) in self.stock})
        self.cashbox = {int(k): v for k, v in data.get("cashbox", {}).items()}

    def save(self) -> None:
        if self.path:
            self.path.write_text(json.dumps({
                "profile": self.profile.name,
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

    def put_back(self, pieces: dict[int, int]) -> None:
        """Pieces planned for payout that never left the device."""
        for d, n in pieces.items():
            self.stock[d] += n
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
        for d, n in self.profile.float.items():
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
        for d in self.recyclable:
            n, cap = self.stock[d], self.capacity[d]
            if n == 0:
                out.append({"level": "error", "denom": d, "kind": "empty"})
            elif n < self.profile.low[d]:
                out.append({"level": "warn", "denom": d, "kind": "low"})
            elif n >= cap:
                out.append({"level": "warn", "denom": d, "kind": "full"})
        if self.cashbox_pieces() >= CASHBOX_CAPACITY * 0.8:
            out.append({"level": "warn", "denom": None, "kind": "cashbox_full"})
        return out

    def snapshot(self) -> dict:
        return {
            "profile": {"name": self.profile.name, "title": self.profile.title,
                        "round_up_max": self.profile.round_up_max},
            "recyclers": [
                {"denom": d, "count": self.stock[d], "capacity": self.capacity[d],
                 "low": self.profile.low[d]}
                for d in self.recyclable
            ],
            "cashbox": [{"denom": d, "count": n} for d, n in sorted(self.cashbox.items(), reverse=True)],
            "cashbox_pieces": self.cashbox_pieces(),
            "cashbox_capacity": CASHBOX_CAPACITY,
            "recycler_value": value(self.stock),
            "cashbox_value": value(self.cashbox),
        }
