"""HTTP + WebSocket front for the lane.

Run:  .venv\\Scripts\\python -m cashlane.server   then open
  http://localhost:8400/          customer screen (with hardware simulator)
  http://localhost:8400/operator  staff screen
"""

import asyncio
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .devices import SimCardTerminal, SimCashAcceptor, SimDispenser
from .lane import Lane, LaneError
from .profiles import DEFAULT_PROFILE, PROFILES

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"


def build_lane(data_dir: Path) -> Lane:
    profile = PROFILES[os.environ.get("CASHLANE_PROFILE", DEFAULT_PROFILE)]
    return Lane(data_dir, SimCashAcceptor(), SimDispenser(), SimCardTerminal(), profile=profile)


lane: Lane = build_lane(Path(os.environ.get("CASHLANE_DATA", ROOT / "data")))


app = FastAPI(title="CashLane")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Code(BaseModel):
    code: str


class Qty(BaseModel):
    code: str
    qty: int


class Piece(BaseModel):
    denom: int
    fake: bool = False


class Refill(BaseModel):
    denom: int
    count: int


class Flag(BaseModel):
    on: bool


async def run(coro):
    try:
        await coro
    except LaneError as e:
        raise HTTPException(409, str(e))
    return lane.snapshot()


@app.get("/")
async def kiosk():
    return FileResponse(STATIC / "kiosk.html")


@app.get("/operator")
async def operator():
    return FileResponse(STATIC / "operator.html")


@app.get("/api/state")
async def state():
    return lane.snapshot()


@app.get("/api/catalog")
async def catalog():
    return lane.catalog


# customer --------------------------------------------------------------
@app.post("/api/scan")
async def scan(body: Code):
    return await run(lane.scan(body.code))


@app.post("/api/qty")
async def qty(body: Qty):
    return await run(lane.set_qty(body.code, body.qty))


@app.post("/api/pay/cash")
async def pay_cash():
    return await run(lane.pay_cash())


@app.post("/api/pay/card")
async def pay_card():
    # Card authorisation takes a few seconds; answer now, updates follow on the socket.
    async def go():
        try:
            await lane.pay_card()
        except LaneError:
            pass
    if lane.session.state not in ("scanning", "cash") or lane.session.remaining == 0:
        raise HTTPException(409, "Nothing to pay by card")
    asyncio.create_task(go())
    return lane.snapshot()


@app.post("/api/pay/finish")
async def finish():
    return await run(lane.finish_without_payment())


@app.post("/api/back")
async def back():
    return await run(lane.back_to_cart())


@app.post("/api/cancel")
async def cancel():
    return await run(lane.cancel())


@app.post("/api/new")
async def new():
    return await run(lane.new_session())


# simulated hardware ----------------------------------------------------
@app.post("/api/sim/insert")
async def sim_insert(body: Piece):
    asyncio.create_task(lane.acceptor.insert(body.denom, body.fake))
    return {"ok": True}


@app.post("/api/sim/jam")
async def sim_jam(body: Flag):
    lane.dispenser.jam_next = body.on
    await lane.broadcast()
    return lane.snapshot()


@app.post("/api/sim/card")
async def sim_card(body: Flag):
    lane.card.mode = "approve" if body.on else "decline"
    await lane.broadcast()
    return lane.snapshot()


# staff -----------------------------------------------------------------
@app.post("/api/op/refill")
async def op_refill(body: Refill):
    return await run(lane.refill(body.denom, body.count))


@app.post("/api/op/float")
async def op_float():
    return await run(lane.load_float())


@app.post("/api/op/empty-cashbox")
async def op_empty():
    return await run(lane.empty_cashbox())


@app.post("/api/op/clear-fault")
async def op_clear():
    return await run(lane.clear_fault())


@app.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    q = lane.subscribe()
    try:
        await socket.send_json(lane.snapshot())
        while True:
            await socket.send_json(await q.get())
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        lane.unsubscribe(q)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", 8400)))
