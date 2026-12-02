import asyncio
import json
import shutil
from pathlib import Path

import pytest

from cashlane.devices import SimCardTerminal, SimCashAcceptor, SimDispenser
from cashlane.lane import Lane
from cashlane.money import value

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"
MILK, BUTTER, OIL = "2000000000015", "2000000000022", "2000000000091"  # 1.19, 2.89, 7.99


@pytest.fixture
def make_lane(tmp_path):
    def make(stock=None):
        shutil.copy(CATALOG, tmp_path / "catalog.json")
        if stock is not None:
            (tmp_path / "inventory.json").write_text(json.dumps({"stock": {str(k): v for k, v in stock.items()}}))
        return Lane(tmp_path, SimCashAcceptor(speed=0), SimDispenser(speed=0), SimCardTerminal(speed=0))
    return make


def run(coro):
    return asyncio.run(coro)


def test_cash_with_change(make_lane):
    async def go():
        lane = make_lane()
        await lane.scan(MILK)
        await lane.scan(BUTTER)  # 4.08
        await lane.pay_cash()
        await lane.acceptor.insert(500)
        s = lane.session
        assert s.state == "done"
        assert s.change_due == 92
        assert value(s.change_given) == 92
        assert s.voucher_out is None
    run(go())


def test_float_is_conserved(make_lane):
    async def go():
        lane = make_lane()
        before = value(lane.inventory.stock) + value(lane.inventory.cashbox)
        await lane.scan(OIL)  # 7.99
        await lane.pay_cash()
        await lane.acceptor.insert(1000)
        after = value(lane.inventory.stock) + value(lane.inventory.cashbox)
        assert after - before == 799
    run(go())


def test_refuses_note_it_cannot_change(make_lane):
    async def go():
        # Only a few 1c coins: no way to change a €5 note for a 1.19 basket.
        lane = make_lane({1: 10})
        await lane.scan(MILK)
        await lane.pay_cash()
        ok = {a["denom"]: a["ok"] for a in lane.accepted_now()}
        assert ok[500] is False and ok[100] is True and ok[200] is False
        await lane.acceptor.insert(500)
        assert lane.session.cash_in == []
        assert "change" in lane.message["text"]
        # Exact money still works.
        for d in (100, 10, 5, 2, 2):
            await lane.acceptor.insert(d)
        assert lane.session.state == "done" and lane.session.change_due == 0
    run(go())


def test_acceptance_updates_as_money_comes_in(make_lane):
    async def go():
        lane = make_lane({50: 1, 20: 3})
        await lane.scan(OIL)  # 7.99, due 799
        await lane.pay_cash()
        assert not lane.can_accept(1000)  # change 2.01 impossible
        for d in (200, 200, 200, 100, 50):  # due 7.99 -> 0.49
            await lane.acceptor.insert(d)
        await lane.acceptor.insert(50)  # would need 1c change: refused
        s = lane.session
        assert s.cash_in == [200, 200, 200, 100, 50]
        assert s.remaining == 49
    run(go())


def test_greedy_trap_in_a_real_sale(make_lane):
    async def go():
        # Change of 60c is owed; machine has 50c x1 and 20c x3 only.
        lane = make_lane({50: 1, 20: 3})
        for _ in range(4):
            await lane.scan("B01")  # 4 baguettes at 1.10 = 4.40
        assert lane.session.total == 440
        await lane.pay_cash()
        assert lane.can_accept(500)
        await lane.acceptor.insert(500)
        assert lane.session.change_given == {20: 3}
    run(go())


def test_jam_becomes_voucher_and_voucher_redeems(make_lane):
    async def go():
        lane = make_lane()
        await lane.scan(MILK)  # 1.19
        await lane.pay_cash()
        lane.dispenser.jam_next = True
        await lane.acceptor.insert(1000)  # change 8.81
        s = lane.session
        assert s.state == "done"
        assert lane.dispenser.fault
        v = s.voucher_out
        assert v and value(s.change_given) + v["amount"] == 881
        # Pieces that never left are back in stock: nothing lost on the books.
        total = value(lane.inventory.stock) + value(lane.inventory.cashbox)

        # While jammed, the lane only takes pieces that need no change.
        await lane.new_session()
        await lane.scan(OIL)
        await lane.scan(v["code"])
        assert lane.session.remaining == 799 - v["amount"]
        await lane.pay_cash()
        assert not lane.can_accept(10000)
        await lane.clear_fault()
        assert lane.can_accept(1000)
        await lane.pay_card()
        assert lane.session.state == "done"
        assert lane.vouchers[v["code"]]["used"]
        assert value(lane.inventory.stock) + value(lane.inventory.cashbox) == total

        # A used voucher is refused.
        await lane.new_session()
        await lane.scan(v["code"])
        assert lane.session.vouchers_in == []
    run(go())


def test_mixed_cash_then_card(make_lane):
    async def go():
        lane = make_lane()
        await lane.scan(OIL)
        await lane.pay_cash()
        await lane.acceptor.insert(500)
        await lane.pay_card()
        s = lane.session
        assert s.state == "done" and s.card_paid == 299 and s.change_due == 0
        assert lane.today()["cash"] == 500 and lane.today()["card"] == 299
    run(go())


def test_declined_card_returns_to_cash(make_lane):
    async def go():
        lane = make_lane()
        await lane.scan(OIL)
        await lane.pay_cash()
        await lane.acceptor.insert(500)
        lane.card.mode = "decline"
        await lane.pay_card()
        assert lane.session.state == "cash" and lane.acceptor.enabled
        assert lane.message["level"] == "error"
    run(go())


def test_cancel_refunds_cash(make_lane):
    async def go():
        lane = make_lane()
        before = value(lane.inventory.stock)
        await lane.scan(OIL)
        await lane.pay_cash()
        await lane.acceptor.insert(200)
        await lane.acceptor.insert(500)
        await lane.cancel()
        s = lane.session
        assert s.cancelled and value(s.change_given) == 700
        assert value(lane.inventory.stock) == before
    run(go())


def test_fake_and_unknown_notes_rejected(make_lane):
    async def go():
        lane = make_lane()
        await lane.scan(OIL)
        await lane.pay_cash()
        await lane.acceptor.insert(2000, fake=True)
        await lane.acceptor.insert(20000)  # €200 is not recognised
        assert lane.session.cash_in == []
    run(go())


def test_no_cash_taken_outside_payment(make_lane):
    async def go():
        lane = make_lane()
        await lane.scan(MILK)
        await lane.acceptor.insert(500)
        assert lane.session.cash_in == [] and lane.inventory.cashbox == {}
    run(go())


def test_full_recycler_overflows_to_cashbox(make_lane):
    async def go():
        lane = make_lane({500: 60, 1: 50})
        await lane.scan(OIL)
        await lane.pay_cash()
        await lane.acceptor.insert(500)
        assert lane.inventory.stock[500] == 60 and lane.inventory.cashbox == {500: 1}
    run(go())
