import asyncio

from cashlane.drivers.ssp import SspNoteValidator
from cashlane.emulators.nv9 import NoteValidatorEmu
from cashlane.protocols import ssp

SPEED = 0.02  # emulator runs 50x faster than a real validator


async def rig(escrow_ok=lambda d: True):
    emu = NoteValidatorEmu(speed=SPEED)
    emu.start()
    drv = SspNoteValidator(emu.host_end, poll_interval=0.005)
    credits, rejects = [], []

    async def on_credit(d):
        credits.append(d)

    async def on_reject(d, why):
        rejects.append((d, why))

    drv.on_credit, drv.on_reject, drv.escrow_check = on_credit, on_reject, escrow_ok
    await drv.start()
    return emu, drv, credits, rejects


async def wait_for(cond, timeout=2.0):
    end = asyncio.get_running_loop().time() + timeout
    while not cond():
        if asyncio.get_running_loop().time() > end:
            raise AssertionError("timed out")
        await asyncio.sleep(0.005)


def test_startup_reads_channels_and_leaves_unit_safe():
    async def go():
        emu, drv, *_ = await rig()
        assert drv.accepted == {500, 1000, 2000, 5000, 10000}
        assert drv.serial == 2722470
        assert emu.enabled is False and emu.inhibits == 0
        assert emu.protocol == 7
        await drv.stop(); await emu.stop()
    asyncio.run(go())


def test_note_accepted_through_escrow():
    async def go():
        emu, drv, credits, _ = await rig()
        await drv.set_allowed({2000, 1000})
        await drv.enable()
        assert emu.inhibits == 0b0110
        assert emu.insert(20)
        await wait_for(lambda: credits)
        assert credits == [2000] and emu.stacked == [20]
        await drv.stop(); await emu.stop()
    asyncio.run(go())


def test_lane_can_refuse_a_note_in_escrow():
    async def go():
        emu, drv, credits, rejects = await rig(escrow_ok=lambda d: d < 5000)
        await drv.set_allowed({5000, 1000})
        await drv.enable()
        emu.insert(50)
        await wait_for(lambda: rejects)
        assert credits == [] and emu.stacked == []
        assert rejects[0] == (5000, "Not enough change in the machine for this one.")
        await drv.stop(); await emu.stop()
    asyncio.run(go())


def test_inhibited_and_fake_notes_are_returned_by_the_unit():
    async def go():
        emu, drv, credits, rejects = await rig()
        await drv.set_allowed({500})
        await drv.enable()
        emu.insert(10)                 # inhibited channel
        await wait_for(lambda: len(rejects) == 1)
        emu.insert(5, fake=True)
        await wait_for(lambda: len(rejects) == 2)
        assert credits == [] and all(d is None for d, _ in rejects)
        await drv.stop(); await emu.stop()
    asyncio.run(go())


def test_escrow_times_out_if_host_goes_quiet():
    async def go():
        emu, drv, credits, _ = await rig()
        await drv.set_allowed({500})
        await drv.enable()
        await drv.stop()               # host stops polling
        emu.insert(5)
        await asyncio.sleep(0.6 * SPEED + 0.02)
        await drv.poll_once()          # sees the escrow report, then goes quiet
        assert emu.phase == "escrow"
        await asyncio.sleep(5.0 * SPEED + 0.1)
        assert emu.phase is None and emu.stacked == []
        await emu.stop()
    asyncio.run(go())


def test_retransmission_does_not_repeat_the_action():
    async def go():
        emu, drv, *_ = await rig()
        await drv.stop()
        # Send the same sequence bit twice: the unit must answer the same
        # way without acting twice.
        pkt = ssp.packet(not drv._seq, 0, bytes([ssp.GET_SERIAL]))
        r = ssp.Reader()
        for _ in range(2):
            await emu.host_end.write(pkt)
            await asyncio.sleep(0.01)
        got = r.feed(await emu.host_end.read(0.05))
        assert len(got) == 2 and got[0].data == got[1].data
        await emu.stop()
    asyncio.run(go())


def test_safe_jam_raises_fault_and_gives_no_credit():
    async def go():
        emu, drv, credits, _ = await rig()
        await drv.set_allowed({1000})
        await drv.enable()
        emu.jam_next = True
        emu.insert(10)
        await wait_for(lambda: drv.fault is not None)
        assert "jammed" in drv.fault and credits == []
        await drv.stop(); await emu.stop()
    asyncio.run(go())


def test_unit_reset_is_reconfigured():
    async def go():
        emu, drv, credits, _ = await rig()
        await drv.set_allowed({500})
        await drv.enable()
        emu.reset()                    # power blip
        await wait_for(lambda: emu.enabled)
        assert emu.inhibits == 1
        await drv.stop(); await emu.stop()
    asyncio.run(go())
