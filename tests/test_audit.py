import asyncio
import json
import shutil
from pathlib import Path

from cashlane.audit import verify
from cashlane.devices import SimCardTerminal, SimCashAcceptor, SimDispenser
from cashlane.lane import Lane

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


def make(tmp_path):
    shutil.copy(CATALOG, tmp_path / "catalog.json")
    return Lane(tmp_path, SimCashAcceptor(speed=0), SimDispenser(speed=0), SimCardTerminal(speed=0))


def sell(lane, n):
    async def go():
        for _ in range(n):
            await lane.scan("B01")
            await lane.pay_card()
            await lane.new_session()
    asyncio.run(go())


def test_chain_is_valid_and_survives_restart(tmp_path):
    lane = make(tmp_path)
    sell(lane, 3)
    r = verify(tmp_path / "transactions.jsonl")
    assert r["ok"] and r["records"] == 3
    lane2 = make(tmp_path)          # restart continues the same chain
    sell(lane2, 2)
    r = verify(tmp_path / "transactions.jsonl")
    assert r["ok"] and r["records"] == 5


def test_edit_delete_and_reorder_are_detected(tmp_path):
    lane = make(tmp_path)
    sell(lane, 4)
    path = tmp_path / "transactions.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()

    edited = json.loads(lines[1]); edited["total"] = 1
    path.write_text("\n".join([lines[0], json.dumps(edited), *lines[2:]]) + "\n", encoding="utf-8")
    r = verify(path)
    assert not r["ok"] and r["bad_line"] == 2 and "changed" in r["why"]

    path.write_text("\n".join([lines[0], *lines[2:]]) + "\n", encoding="utf-8")
    r = verify(path)
    assert not r["ok"] and r["bad_line"] == 2 and "chain" in r["why"]

    path.write_text("\n".join([lines[1], lines[0], *lines[2:]]) + "\n", encoding="utf-8")
    assert not verify(path)["ok"]


def test_broken_log_shows_on_staff_screen(tmp_path):
    lane = make(tmp_path)
    sell(lane, 2)
    path = tmp_path / "transactions.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text(lines[1] + "\n", encoding="utf-8")   # first sale deleted
    snap = make(tmp_path).snapshot()
    assert snap["log"]["ok"] is False
    assert any("Sales log" in a.get("text", "") for a in snap["alerts"])
