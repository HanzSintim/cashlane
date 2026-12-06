import importlib
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from cashlane.staff import StaffAuth

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"
TEST_PIN = "135790"  # test value for this app only


def test_pin_is_stored_hashed_and_checked(tmp_path, monkeypatch):
    monkeypatch.setenv("CASHLANE_STAFF_PIN", TEST_PIN)
    auth = StaffAuth(tmp_path / "staff.json")
    assert TEST_PIN not in (tmp_path / "staff.json").read_text()
    assert auth.login("000000") is None
    token = auth.login(TEST_PIN)
    assert token and auth.check(token)
    # Survives a restart (same file), old tokens do not.
    again = StaffAuth(tmp_path / "staff.json")
    assert again.login(TEST_PIN) and not again.check(token)


def test_a_pin_set_at_start_replaces_the_stored_one(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CASHLANE_STAFF_PIN", TEST_PIN)
    StaffAuth(tmp_path / "staff.json")
    monkeypatch.setenv("CASHLANE_STAFF_PIN", "246810")
    auth = StaffAuth(tmp_path / "staff.json")
    assert auth.login("246810") and auth.login(TEST_PIN) is None
    assert "CASHLANE_STAFF_PIN" in capsys.readouterr().out


def test_console_always_says_where_the_pin_comes_from(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CASHLANE_STAFF_PIN", raising=False)
    StaffAuth(tmp_path / "staff.json")
    first = capsys.readouterr().out
    assert "new staff PIN: " in first
    pin = first.split("new staff PIN: ")[1][:6]
    auth = StaffAuth(tmp_path / "staff.json")      # restart, nothing set
    again = capsys.readouterr().out
    assert "unchanged" in again and pin not in again
    assert auth.login(pin)


def test_lockout_after_five_wrong_tries(tmp_path, monkeypatch):
    monkeypatch.setenv("CASHLANE_STAFF_PIN", TEST_PIN)
    auth = StaffAuth(tmp_path / "staff.json")
    for _ in range(5):
        assert auth.login("111111") is None
    assert auth.login(TEST_PIN) is None and auth.locked_seconds > 0
    auth.locked_until = time.time() - 1
    assert auth.login(TEST_PIN)


def test_tokens_expire(tmp_path, monkeypatch):
    monkeypatch.setenv("CASHLANE_STAFF_PIN", TEST_PIN)
    auth = StaffAuth(tmp_path / "staff.json")
    token = auth.login(TEST_PIN)
    auth.tokens[token] = time.time() - 1
    assert not auth.check(token)


def test_pin_rules(tmp_path, monkeypatch):
    monkeypatch.setenv("CASHLANE_STAFF_PIN", TEST_PIN)
    auth = StaffAuth(tmp_path / "staff.json")
    for bad in ("12", "abcd", "123456789"):
        try:
            auth.set_pin(bad)
            raise AssertionError(bad)
        except ValueError:
            pass


def test_staff_endpoints_need_a_token(monkeypatch):
    from fastapi.testclient import TestClient

    tmp = Path(tempfile.mkdtemp())
    shutil.copy(CATALOG, tmp / "catalog.json")
    monkeypatch.setenv("CASHLANE_DATA", str(tmp))
    monkeypatch.setenv("CASHLANE_DEVICES", "simulated")
    monkeypatch.setenv("CASHLANE_STAFF_PIN", TEST_PIN)
    sys.modules.pop("cashlane.server", None)
    server = importlib.import_module("cashlane.server")
    with TestClient(server.app) as c:
        assert c.post("/api/op/float").status_code == 401
        assert c.post("/api/op/float", headers={"X-Staff-Token": "nope"}).status_code == 401
        assert c.post("/api/staff/login", json={"pin": "000000"}).status_code == 401
        token = c.post("/api/staff/login", json={"pin": TEST_PIN}).json()["token"]
        assert c.post("/api/op/float", headers={"X-Staff-Token": token}).status_code == 200
        # The customer side stays open, but shows only the sale.
        r = c.post("/api/scan", json={"code": "B01"})
        assert r.status_code == 200 and "inventory" not in r.json() and "events" not in r.json()
        assert "inventory" not in c.get("/api/state").json()
        assert "inventory" in c.get("/api/op/state", headers={"X-Staff-Token": token}).json()
        # Live feeds: the customer one has no stock or takings ...
        with c.websocket_connect("/ws") as ws:
            assert set(ws.receive_json()) == {"lane", "session", "accepted_now", "message", "devices"}
        # ... and the staff one refuses a bad token and accepts a good one.
        with c.websocket_connect("/ws/staff") as ws:
            ws.send_json({"token": "nope"})
            assert ws.receive_json() == {"error": "unauthorised"}
        with c.websocket_connect("/ws/staff") as ws:
            ws.send_json({"token": token})
            first = ws.receive_json()
            assert "inventory" in first and "events" in first
    sys.modules.pop("cashlane.server", None)
    shutil.rmtree(tmp, ignore_errors=True)
