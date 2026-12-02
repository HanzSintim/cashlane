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
        "Not possible while card",
        "Cannot cancel while dispensing",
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


def test_found_the_messages():
    # Guard against the regex silently matching nothing.
    assert sum(1 for _ in customer_messages()) > 10
