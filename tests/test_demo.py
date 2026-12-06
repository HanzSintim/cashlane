"""The 3D demonstration's server side, and the switch that turns the
simulator off for a lane in a real shop."""

import importlib
import shutil
import sys
from pathlib import Path

from fastapi.testclient import TestClient

CATALOG = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


def server(tmp_path, monkeypatch, simulator="on"):
    shutil.copy(CATALOG, tmp_path / "catalog.json")
    monkeypatch.setenv("CASHLANE_DATA", str(tmp_path))
    monkeypatch.setenv("CASHLANE_DEVICES", "simulated")
    monkeypatch.setenv("CASHLANE_STAFF_PIN", "135790")
    monkeypatch.setenv("CASHLANE_SIMULATOR", simulator)
    sys.modules.pop("cashlane.server", None)
    return importlib.import_module("cashlane.server")


def test_demo_page_and_inside_view(tmp_path, monkeypatch):
    s = server(tmp_path, monkeypatch)
    with TestClient(s.app) as c:
        assert c.get("/demo").status_code == 200
        inside = c.get("/api/sim/inside").json()
        assert inside["recyclers"] and {"denom", "count", "capacity", "low"} <= set(inside["recyclers"][0])
        assert "events" in inside and "cashbox_value" in inside
        # The demo's stand in for staff clearing a jam.
        c.post("/api/sim/jam", json={"on": True})
        c.post("/api/scan", json={"code": "2000000000015"})
        c.post("/api/pay/cash")
        s.lane.dispenser._fault = "Hopper €2 jammed"
        assert c.get("/api/sim/inside").json()["fault"]
        assert c.post("/api/sim/clear-fault").status_code == 200
        assert c.get("/api/sim/inside").json()["fault"] is None
    sys.modules.pop("cashlane.server", None)


def test_simulator_can_be_switched_off_for_a_real_shop(tmp_path, monkeypatch):
    s = server(tmp_path, monkeypatch, simulator="off")
    with TestClient(s.app) as c:
        assert c.get("/demo").status_code == 404
        assert c.get("/api/sim/inside").status_code == 404
        assert c.post("/api/sim/insert", json={"denom": 500}).status_code == 404
        assert c.get("/").status_code == 200              # the real screens stay
        assert c.get("/api/state").status_code == 200
    sys.modules.pop("cashlane.server", None)
