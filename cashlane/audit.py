"""Tamper evident sales log: every record carries the hash of the one
before it, so changing, removing or reordering any past sale breaks the
chain from that point on.

This is the mechanism French certified till software (NF525) relies on;
it is not a certification by itself.

    python -m cashlane.audit data/transactions.jsonl
"""

import hashlib
import json
import sys
from pathlib import Path

GENESIS = "0" * 64


def record_hash(tx: dict) -> str:
    body = {k: v for k, v in tx.items() if k != "hash"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def seal(tx: dict, prev: str) -> dict:
    tx = dict(tx, prev=prev)
    tx["hash"] = record_hash(tx)
    return tx


def verify(path: Path) -> dict:
    """{'ok': bool, 'records': n, 'last': hash, 'bad_line': int | None, 'why': str}"""
    prev, n = GENESIS, 0
    if not path.exists():
        return {"ok": True, "records": 0, "last": prev, "bad_line": None, "why": ""}
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            tx = json.loads(line)
        except json.JSONDecodeError:
            return {"ok": False, "records": n, "last": prev, "bad_line": i, "why": "not valid JSON"}
        if tx.get("prev") != prev:
            return {"ok": False, "records": n, "last": prev, "bad_line": i, "why": "chain broken (record removed or reordered)"}
        if tx.get("hash") != record_hash(tx):
            return {"ok": False, "records": n, "last": prev, "bad_line": i, "why": "record changed after it was written"}
        prev, n = tx["hash"], n + 1
    return {"ok": True, "records": n, "last": prev, "bad_line": None, "why": ""}


if __name__ == "__main__":
    result = verify(Path(sys.argv[1] if len(sys.argv) > 1 else "data/transactions.jsonl"))
    print(json.dumps(result, indent=1))
    sys.exit(0 if result["ok"] else 1)
