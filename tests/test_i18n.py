import re
from pathlib import Path

from cashlane.i18n import fr, has_french

SRC = Path(__file__).resolve().parent.parent / "cashlane"
# Calls whose text reaches the customer screen.
CALL = re.compile(r"""(?:_say|_reject|on_reject|LaneError)\((?:[^"')]*?,\s*)?(f?)"([^"]+)\"""")


def customer_messages():
    for path in SRC.rglob("*.py"):
        for is_f, text in CALL.findall(path.read_text(encoding="utf-8")):
            if text not in ("info", "ok", "warn", "error"):  # message levels, not text
                yield path.name, bool(is_f), text


def test_every_plain_message_has_french():
    missing = [(f, t) for f, is_f, t in customer_messages() if not is_f and not has_french(t)]
    assert not missing, missing


def test_messages_with_values_have_french():
    samples = [
        "Unknown item (123). Please ask for help.",
        "Voucher CL-AB12CD34 applied: €2.52.",
        "Unexpected €5 kept. Voucher CL-AB12CD34 issued.",
        "Card declined. Try again, or use another way to pay.",
        "Coin returned (validator code 17).",
        "Printer problem: please note your voucher code CL-AB12CD34.",
        "Not possible right now: a cash payment is in progress.",
        "Not possible right now: this sale is finished.",
        "Cannot cancel right now: change is being paid out.",
    ]
    for s in samples:
        assert has_french(s), s
    assert fr("Voucher CL-1 applied: €2.52.") == "Bon CL-1 appliqué : €2.52."


def test_staff_fault_alerts_have_french():
    from cashlane.i18n import fr_staff
    samples = [
        "Change payout: Hopper €2 stopped with 3 unpaid",
        "Change payout: Payout jammed at 200c",
        "Coin validator not answering (timeout from 2 for header 229)",
        "Note jammed: staff needed (note safe in the cashbox path)",
        "Receipt printer out of paper",
        "Power lost during a card payment on sale 20261202-1. Check the card terminal before the customer pays again.",
        "Power lost while paying change on sale 20261202-1. Count the hoppers and correct the levels.",
        "Sales log tampered or damaged at line 4: chain broken (record removed or reordered)",
    ]
    for s in samples:
        assert fr_staff(s) != s, s
    assert fr_staff("Change payout: Hopper €2 stopped with 3 unpaid").startswith("Rendu de monnaie : Le monnayeur €2")
    assert fr_staff("Hopper €2 stopped with 1 unpaid").endswith("avec 1 pièce non rendue")
    assert fr_staff("Hopper €2 stopped with 3 unpaid").endswith("avec 3 pièces non rendues")


def test_every_activity_line_has_french(tmp_path):
    """Run a busy day's worth of events and check each log line has French."""
    import asyncio
    import shutil

    from cashlane.devices import SimCardTerminal, SimCashAcceptor, SimDispenser
    from cashlane.lane import Lane
    from cashlane.profiles import PROFILES

    shutil.copy(Path(__file__).resolve().parent.parent / "data" / "catalog.json", tmp_path / "catalog.json")

    async def go():
        lane = Lane(tmp_path, SimCashAcceptor(speed=0), SimDispenser(speed=0), SimCardTerminal(speed=0),
                    profile=PROFILES["nv9_6_hoppers_roundup"])
        await lane.scan("nope")                       # unknown barcode
        await lane.scan("2000000000015")
        await lane.cancel()                           # basket cleared
        await lane.scan("2000000000091")
        await lane.pay_cash()
        await lane.acceptor.insert(20000)             # refused note
        await lane.acceptor.insert(1000)              # change, maybe rounded
        await lane.new_session()
        await lane.scan("2000000000015")
        lane.card.mode = "decline"
        await lane.pay_card()                         # declined
        lane.card.mode = "approve"
        await lane.pay_card()                         # approved
        await lane.new_session()
        await lane.scan("2000000000015")
        await lane.pay_cash()
        lane.dispenser.jam_next = True
        await lane.acceptor.insert(1000)              # jam, voucher
        await lane.new_session()
        await lane.scan("2000000000091")
        await lane.pay_cash()
        await lane.acceptor.insert(200)
        await lane.cancel()                           # refund (payout still faulted: voucher)
        await lane.clear_fault()
        await lane.refill(200, 10)
        await lane.load_float()
        await lane.empty_cashbox()
        return lane.events

    events = asyncio.run(go())
    assert len(events) > 15
    missing = [e["text"] for e in events if e["text_fr"] == e["text"]]
    assert not missing, missing


def test_jam_log_tells_the_whole_story(tmp_path):
    """The case a user found confusing: €10 for €5.40, payout jams."""
    import asyncio
    import shutil

    from cashlane.devices import SimCardTerminal, SimCashAcceptor, SimDispenser
    from cashlane.lane import Lane

    shutil.copy(Path(__file__).resolve().parent.parent / "data" / "catalog.json", tmp_path / "catalog.json")

    async def go():
        lane = Lane(tmp_path, SimCashAcceptor(speed=0), SimDispenser(speed=0), SimCardTerminal(speed=0))
        lane.session.items = [{"code": "T", "name": "Test", "name_fr": "Test", "price": 540, "qty": 1}]
        await lane.pay_cash()
        lane.dispenser.jam_next = True
        await lane.acceptor.insert(1000)
        await lane.acceptor.insert(1000)     # second note after the sale ended
        return [e["text"] for e in lane.events]

    lines = asyncio.run(go())
    text = "\n".join(lines)
    assert "€10 accepted" in text and "€4.60 change due" in text
    assert "Change paid out: €" in text                      # what really came out
    assert "Change stopped part way" in text and "not paid" in text
    assert "given to the customer" in text                   # the voucher
    assert "finished: total €5.40, paid €10.00 cash, change €" in text
    assert "no cash payment open" in lines[-1]               # the late note, explained


def test_found_the_messages():
    # Guard against the regex silently matching nothing.
    assert sum(1 for _ in customer_messages()) > 10
