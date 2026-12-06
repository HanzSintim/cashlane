"""Staff sign in for the operator screen.

The PIN is stored only as a salted PBKDF2 hash in data/staff.json.
At every start:
- CASHLANE_STAFF_PIN set: that PIN is used, replacing any stored one;
- not set, a PIN already stored: it is kept, and the console says so;
- not set, nothing stored: a random PIN is created and printed.
Five wrong tries lock sign in for a minute. Tokens last one shift (8 hours).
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


def say(text: str) -> None:
    """Startup notice in the server console, shown before uvicorn's lines."""
    print(f"[cashlane] {text}", flush=True)


def _hash(pin: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, ITERATIONS).hex()


class StaffAuth:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.tokens: dict[str, float] = {}
        self.fails = 0
        self.locked_until = 0.0
        chosen = os.environ.get("CASHLANE_STAFF_PIN", "").strip()
        if path.exists():
            data = json.loads(path.read_text())
            self.salt, self.digest = bytes.fromhex(data["salt"]), data["hash"]
        if chosen:
            # A PIN given at start always wins over the stored one.
            if not path.exists() or not hmac.compare_digest(_hash(chosen, self.salt), self.digest):
                self.set_pin(chosen)
            say("staff PIN: the one you set in CASHLANE_STAFF_PIN")
        elif path.exists():
            say(f"staff PIN: unchanged (stored in {path}). Forgot it? Stop the server and start it "
                'again after: $env:CASHLANE_STAFF_PIN = "your PIN"')
        else:
            pin = f"{secrets.randbelow(10**6):06d}"
            self.set_pin(pin)
            say(f"new staff PIN: {pin}  (write it down; set CASHLANE_STAFF_PIN to choose your own)")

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
