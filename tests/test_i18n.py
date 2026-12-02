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


def test_found_the_messages():
    # Guard against the regex silently matching nothing.
    assert sum(1 for _ in customer_messages()) > 10
