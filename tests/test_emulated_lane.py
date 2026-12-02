"""The full lane on real drivers talking to byte level emulators."""

import asyncio
import shutil
from pathlib import Path

from cashlane.devices import SimCardTerminal
from cashlane.emulated import EmulatedMachine
from cashlane.inventory import Inventory
from cashlane.lane import Lane
from cashlane.money import value
from cashlane.profiles import PROFILES

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"
OIL = "2000000000091"  # 7.99


async def make(tmp_path, stock=None):
    shutil.copy(CATALOG, tmp_path / "catalog.json")
    inv = Inventory(tmp_path / "inventory.json", PROFILES["nv9_8_hoppers"])
    if stock is not None:
        inv.stock = {d: stock.get(d, 0) for d in inv.stock}
    m = EmulatedMachine(inv, speed=0.02, poll=0.005)
    await m.start()
    lane = Lane(tmp_path, m.acceptor, m.dispenser, SimCardTerminal(speed=0),
                profile=inv.profile, inventory=inv)
    return m, lane


async def until(cond, timeout=3.0):
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while not cond():
        assert loop.time() < end, "timed out"
        await asyncio.sleep(0.005)


def test_note_and_coins_with_change_from_real_hopper_driver(tmp_path):
    async def go():
        m, lane = await make(tmp_path)
        await lane.scan(OIL)
        await lane.pay_cash()
        assert m.nv9.enabled and m.coin.master_enabled
        m.insert(200)                                    # coin first
        await until(lambda: lane.session.cash_in == [200])
        m.insert(1000)                                   # note: 4.01 change
        await until(lambda: lane.session.state == "done")
        s = lane.session
        assert value(s.change_given) == 401 and s.voucher_out is None
        # Hopper emulators agree with the books.
        for c, h in m.hoppers.items():
            assert h.coins == lane.inventory.stock[c], c
        assert m.nv9.stacked == [10]
        await m.stop()
    asyncio.run(go())


def test_note_needing_impossible_change_is_refused_in_escrow(tmp_path):
    async def go():
        m, lane = await make(tmp_path, stock={1: 5})
        await lane.scan(OIL)
        await lane.pay_cash()
        assert m.nv9.inhibits == 0b00001     # only €5 (no change needed); €10+ shut
        m.nv9.inhibits = 0xFF                # pretend the inhibit write was lost
        m.insert(1000)
        await until(lambda: lane.message is not None)
        assert "change" in lane.message["text"] and lane.session.cash_in == []
        assert m.nv9.stacked == []           # the escrow check caught it
        await m.stop()
    asyncio.run(go())


def test_hopper_jam_becomes_voucher_and_books_stay_right(tmp_path):
    async def go():
        m, lane = await make(tmp_path)
        before = value(lane.inventory.stock)
        await lane.scan(OIL)
        await lane.pay_cash()
        m.jam_next_payout()
        m.insert(2000)                                   # 12.01 change
        await until(lambda: lane.session.state == "done")
        s = lane.session
        assert s.voucher_out and value(s.change_given) + s.voucher_out["amount"] == 1201
        assert lane.dispenser.fault
        for c, h in m.hoppers.items():
            assert h.coins == lane.inventory.stock[c], c
        assert value(lane.inventory.stock) == before - value(s.change_given)
        await m.stop()
    asyncio.run(go())


def test_coins_refused_while_not_paying(tmp_path):
    async def go():
        m, lane = await make(tmp_path)
        m.insert(100)
        await until(lambda: lane.message is not None)
        assert "not taking cash" in lane.message["text"]
        assert lane.session.cash_in == []
        await m.stop()
    asyncio.run(go())
