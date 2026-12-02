"""Staff sign in for the operator screen.

The PIN is stored only as a salted PBKDF2 hash in data/staff.json. On
first start the PIN comes from CASHLANE_STAFF_PIN, or a random one is
generated and printed once to the server console. Five wrong tries lock
sign in for a minute. Tokens last one shift (8 hours).
"""

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

ITERATIONS = 200_000
TOKEN_SECONDS = 8 * 3600
MAX_TRIES, LOCK_SECONDS = 5, 60


def _hash(pin: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, ITERATIONS).hex()


class StaffAuth:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.tokens: dict[str, float] = {}
        self.fails = 0
        self.locked_until = 0.0
        if path.exists():
            data = json.loads(path.read_text())
            self.salt, self.digest = bytes.fromhex(data["salt"]), data["hash"]
        else:
            pin = os.environ.get("CASHLANE_STAFF_PIN") or f"{secrets.randbelow(10**6):06d}"
            self.set_pin(pin)
            if not os.environ.get("CASHLANE_STAFF_PIN"):
                print(f"[cashlane] new staff PIN: {pin} (shown once; set CASHLANE_STAFF_PIN to choose it)")

    def set_pin(self, pin: str) -> None:
        if not (pin.isdigit() and 4 <= len(pin) <= 8):
            raise ValueError("PIN must be 4 to 8 digits")
        self.salt = secrets.token_bytes(16)
        self.digest = _hash(pin, self.salt)
        self.path.write_text(json.dumps({"salt": self.salt.hex(), "hash": self.digest}))
        self.tokens.clear()

    def login(self, pin: str) -> str | None:
        now = time.time()
        if now < self.locked_until:
            return None
        if hmac.compare_digest(_hash(pin, self.salt), self.digest):
            self.fails = 0
            token = secrets.token_urlsafe(24)
            self.tokens[token] = now + TOKEN_SECONDS
            return token
        self.fails += 1
        if self.fails >= MAX_TRIES:
            self.fails, self.locked_until = 0, now + LOCK_SECONDS
        return None

    def check(self, token: str | None) -> bool:
        if not token:
            return False
        exp = self.tokens.get(token)
        if exp is None or exp < time.time():
            self.tokens.pop(token, None)
            return False
        return True

    def logout(self, token: str) -> None:
        self.tokens.pop(token, None)

    @property
    def locked_seconds(self) -> int:
        return max(0, int(self.locked_until - time.time()))
