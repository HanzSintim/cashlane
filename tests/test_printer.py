import asyncio
import shutil
from pathlib import Path

from cashlane.devices import SimCardTerminal, SimCashAcceptor, SimDispenser
from cashlane.emulators.escpos import PrinterEmu
from cashlane.lane import Lane
from cashlane.printer import EscPosPrinter, Receipt

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


async def rig(tmp_path):
    shutil.copy(CATALOG, tmp_path / "catalog.json")
    emu = PrinterEmu()
    emu.start()
    lane = Lane(tmp_path, SimCashAcceptor(speed=0), SimDispenser(speed=0), SimCardTerminal(speed=0),
                printer=EscPosPrinter(emu.host_end))
    return emu, lane


async def settle():
    await asyncio.sleep(0.05)


def test_euro_sign_and_cut_round_trip():
    async def go():
        emu = PrinterEmu()
        emu.start()
        await EscPosPrinter(emu.host_end).print(Receipt().line("Prix 3,50 €").cut())
        await settle()
        assert emu.receipts == ["Prix 3,50 €"]
        await emu.stop()
    asyncio.run(go())


def test_sale_receipt_lists_items_payments_and_change(tmp_path):
    async def go():
        emu, lane = await rig(tmp_path)
        await lane.set_lang("en")
        await lane.scan("2000000000091")
        await lane.pay_cash()
        await lane.acceptor.insert(1000)
        await settle()
        text = emu.receipts[-1]
        assert "1 x Olive oil 75 cl" in text and "€7.99" in text
        assert "Cash" in text and "€10" in text and "Change" in text and "€2.01" in text
        assert all(len(line) <= 42 for line in text.splitlines())
        await emu.stop()
    asyncio.run(go())


def test_receipt_is_french_by_default(tmp_path):
    async def go():
        emu, lane = await rig(tmp_path)
        await lane.scan("2000000000091")
        await lane.pay_cash()
        await lane.acceptor.insert(1000)
        await settle()
        text = emu.receipts[-1]
        assert "1 x Huile d'olive 75 cl" in text and "7,99 €" in text
        assert "Espèces" in text and "Monnaie rendue" in text and "2,01 €" in text
        assert "Merci de votre visite !" in text
        await emu.stop()
    asyncio.run(go())


def test_voucher_gets_a_scannable_qr_code(tmp_path):
    async def go():
        emu, lane = await rig(tmp_path)
        await lane.scan("2000000000015")
        await lane.pay_cash()
        lane.dispenser.jam_next = True
        await lane.acceptor.insert(1000)
        await settle()
        code = lane.session.voucher_out["code"]
        assert emu.qr_codes == [code] and code in emu.receipts[-1]
        await emu.stop()
    asyncio.run(go())


def test_each_receipt_keeps_its_own_qr_codes(tmp_path):
    async def go():
        emu, lane = await rig(tmp_path)
        await lane.scan("2000000000015")
        await lane.pay_card()                        # no voucher
        await lane.new_session()
        await lane.scan("2000000000015")
        await lane.pay_cash()
        lane.dispenser.jam_next = True
        await lane.acceptor.insert(1000)             # voucher
        await settle()
        assert emu.receipt_qr[0] == [] and emu.receipt_qr[1] == [lane.session.voucher_out["code"]]
        await emu.stop()
    asyncio.run(go())


def test_qr_endpoint_draws_a_voucher_code(tmp_path, monkeypatch):
    import importlib
    import sys

    from fastapi.testclient import TestClient
    shutil.copy(CATALOG, tmp_path / "catalog.json")
    monkeypatch.setenv("CASHLANE_DATA", str(tmp_path))       # never the real data folder
    monkeypatch.setenv("CASHLANE_DEVICES", "simulated")
    monkeypatch.setenv("CASHLANE_STAFF_PIN", "135790")
    sys.modules.pop("cashlane.server", None)
    server = importlib.import_module("cashlane.server")
    with TestClient(server.app) as c:
        r = c.get("/api/qr.svg", params={"code": "CL-1A2B3C4D"})
        assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg") and b"<svg" in r.content
        assert c.get("/api/qr.svg", params={"code": "https://evil"}).status_code == 400
    sys.modules.pop("cashlane.server", None)


def test_paper_out_raises_an_alert_and_shows_the_voucher_code(tmp_path):
    async def go():
        emu, lane = await rig(tmp_path)
        emu.paper = False
        await lane.scan("2000000000015")
        await lane.pay_cash()
        lane.dispenser.jam_next = True
        await lane.acceptor.insert(1000)
        await settle()
        assert emu.receipts == []
        assert any("out of paper" in a.get("text", "") for a in lane.snapshot()["alerts"])
        assert lane.session.voucher_out["code"] in lane.message["text"]
        await emu.stop()
    asyncio.run(go())
