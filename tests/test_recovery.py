"""A power cut in the middle of a sale, then a restart on the same data."""

import asyncio
import shutil
from pathlib import Path

from cashlane.devices import SimCardTerminal, SimCashAcceptor, SimDispenser
from cashlane.lane import Lane
from cashlane.money import value

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"
OIL = "2000000000091"  # 7.99


class Hang:
    """A device call that never returns: the power goes off mid call."""

    async def charge(self, amount):
        await asyncio.sleep(3600)

    async def dispense(self, pieces):
        await asyncio.sleep(3600)

    fault = None
    mode = "approve"

    async def clear_fault(self):
        pass


def make(tmp_path, card=None, dispenser=None):
    shutil.copy(CATALOG, tmp_path / "catalog.json")
    return Lane(tmp_path, SimCashAcceptor(speed=0), dispenser or SimDispenser(speed=0),
                card or SimCardTerminal(speed=0))


async def cut_power(coro, until=None, timeout=2.0):
    """Start `coro`, wait until the sale reaches the point we want to cut
    at (not a fixed delay, which is flaky on a busy machine), then cut."""
    task = asyncio.create_task(coro)
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while until is not None and not until() and loop.time() < end:
        await asyncio.sleep(0.005)
    await asyncio.sleep(0.02)
    task.cancel()


def test_resume_cash_payment(tmp_path):
    async def go():
        lane = make(tmp_path)
        await lane.scan(OIL)
        await lane.pay_cash()
        await lane.acceptor.insert(500)
        # power cut here; restart:
        lane2 = make(tmp_path)
        what = await lane2.recover()
        assert "Resumed" in what
        s = lane2.session
        assert s.state == "cash" and s.cash_in == [500] and s.remaining == 299
        assert lane2.acceptor.enabled
        await lane2.acceptor.insert(500)
        assert lane2.session.state == "done" and value(lane2.session.change_given) == 201
    asyncio.run(go())


def test_card_cut_warns_staff_and_does_not_charge_again_silently(tmp_path):
    async def go():
        lane = make(tmp_path, card=Hang())
        await lane.scan(OIL)
        await cut_power(lane.pay_card(), until=lambda: lane.session.state == "card")
        lane2 = make(tmp_path)
        await lane2.recover()
        assert lane2.session.state == "scanning" and lane2.session.card_paid == 0
        assert any("card terminal" in a.get("text", "") for a in lane2.snapshot()["alerts"])
        await lane2.clear_fault()
        assert not any("card terminal" in a.get("text", "") for a in lane2.snapshot()["alerts"])
    asyncio.run(go())


def test_cut_during_payout_gives_voucher_and_records_sale(tmp_path):
    async def go():
        lane = make(tmp_path, dispenser=Hang())
        await lane.scan(OIL)
        await lane.pay_cash()
        await cut_power(lane.acceptor.insert(2000),      # 12.01 change, payout hangs
                        until=lambda: lane.session.state == "dispensing")
        lane2 = make(tmp_path)
        await lane2.recover()
        s = lane2.session
        assert s.state == "done" and s.voucher_out["amount"] == 1201
        assert any("Count the hoppers" in a.get("text", "") for a in lane2.snapshot()["alerts"])
        assert lane2.log_status["records"] == 1
    asyncio.run(go())


def test_nothing_to_recover_after_a_finished_sale(tmp_path):
    async def go():
        lane = make(tmp_path)
        await lane.scan(OIL)
        await lane.pay_card()
        assert await make(tmp_path).recover() is None
    asyncio.run(go())
