import asyncio

from cashlane.drivers.cctalk import CcTalkCoinAcceptor, CcTalkHopperBank, CcTalkHost
from cashlane.emulators.cctalk_devices import CcTalkBus, CoinAcceptorEmu, HopperEmu
from cashlane.protocols import cctalk as cc


async def rig(**hopper_kw):
    bus = CcTalkBus(echo=True, reply_delay=0)
    coin = bus.attach(CoinAcceptorEmu())
    hoppers = {c: bus.attach(HopperEmu(cc.HOPPER_BASE + i, c, seconds_per_coin=0.001, **hopper_kw))
               for i, c in enumerate((200, 100, 50, 20, 10, 5, 2, 1))}
    bus.start()
    host = CcTalkHost(bus.host_end)
    acceptor = CcTalkCoinAcceptor(host, poll_interval=0.01)
    bank = CcTalkHopperBank(host, {c: h.address for c, h in hoppers.items()}, stall_timeout=0.1, poll_interval=0.002)
    credits, rejects = [], []

    async def on_credit(c):
        credits.append(c)

    async def on_reject(c, why):
        rejects.append((c, why))

    acceptor.on_credit, acceptor.on_reject = on_credit, on_reject
    await acceptor.start()
    await bank.start()
    return bus, coin, hoppers, acceptor, bank, credits, rejects


async def settle():
    await asyncio.sleep(0.08)


def test_driver_reads_coin_table_and_starts_inhibited():
    async def go():
        bus, coin, _, acc, *_ = await rig()
        assert acc.accepted == {200, 100, 50, 20, 10, 5, 2, 1}
        assert coin.master_enabled is False and coin.inhibit_mask == 0
        await acc.stop(); await bus.stop()
    asyncio.run(go())


def test_credit_only_for_allowed_coins():
    async def go():
        bus, coin, _, acc, _, credits, rejects = await rig()
        await acc.set_allowed({200, 50})
        await acc.enable()
        assert coin.master_enabled and coin.inhibit_mask == 0b101  # positions 1 and 3
        coin.insert(200)
        coin.insert(100)               # inhibited
        coin.insert(50, fake=True)     # slug
        coin.insert(50)
        await settle()
        assert credits == [200, 50]
        assert rejects[0] == (100, "Not enough change in the machine for this one.")
        assert rejects[1][0] is None and "not recognised" in rejects[1][1]
        await acc.stop(); await bus.stop()
    asyncio.run(go())


def test_events_in_order_even_when_several_arrive_between_polls():
    async def go():
        bus, coin, _, acc, _, credits, _ = await rig()
        await acc.stop()                # stop the background poll
        await acc.set_allowed(set(acc.accepted))
        await acc.enable()
        for c in (1, 2, 5, 10):
            coin.insert(c)
        await acc.poll_once()
        assert credits == [1, 2, 5, 10]
        for c in (20, 50, 100, 200, 200, 200, 200):   # 7 > the 5 event buffer
            coin.insert(c)
        await acc.poll_once()
        assert acc.lost_events == 2
        await bus.stop()
    asyncio.run(go())


def test_counter_wraps_from_255_to_1():
    async def go():
        bus, coin, _, acc, _, credits, _ = await rig()
        await acc.stop()
        await acc.set_allowed({10})
        await acc.enable()
        coin.counter = acc._counter = 254
        coin.insert(10); coin.insert(10)   # counter 255, then 1
        await acc.poll_once()
        assert coin.counter == 1 and credits == [10, 10]
        await bus.stop()
    asyncio.run(go())


def test_device_reset_is_detected_and_reconfigured():
    async def go():
        bus, coin, _, acc, *_ = await rig()
        await acc.stop()
        await acc.set_allowed({200})
        await acc.enable()
        coin.insert(200)
        await acc.poll_once()
        coin.reset()                       # power blip: back to all inhibited
        await acc.poll_once()
        assert coin.master_enabled and coin.inhibit_mask == 1
        await bus.stop()
    asyncio.run(go())


def test_hoppers_pay_exactly_the_plan():
    async def go():
        bus, _, hoppers, acc, bank, *_ = await rig()
        out = await bank.dispense({200: 3, 50: 1, 2: 2})
        assert out == {200: 3, 50: 1, 2: 2}
        assert hoppers[200].coins == 497 and not hoppers[200].enabled
        assert bank.fault is None
        await acc.stop(); await bus.stop()
    asyncio.run(go())


def test_jammed_hopper_reports_what_really_came_out():
    async def go():
        bus, _, hoppers, acc, bank, *_ = await rig()
        hoppers[100].jam_after = 2
        out = await bank.dispense({200: 1, 100: 5, 10: 3})
        assert out == {200: 1, 100: 2}       # stops after the fault
        assert "unpaid" in bank.fault
        await bank.clear_fault()
        assert await bank.dispense({10: 3}) == {10: 3}
        await acc.stop(); await bus.stop()
    asyncio.run(go())


def test_empty_hopper_pays_what_it_has():
    async def go():
        bus, _, hoppers, acc, bank, *_ = await rig()
        hoppers[5].coins = 2
        out = await bank.dispense({5: 4})
        assert out == {5: 2} and bank.fault
        await acc.stop(); await bus.stop()
    asyncio.run(go())


def test_low_level_sensor():
    async def go():
        bus, _, hoppers, acc, bank, *_ = await rig()
        hoppers[200].coins = 10
        low = await bank.low_levels()
        assert low[200] is True and low[100] is False
        await acc.stop(); await bus.stop()
    asyncio.run(go())
