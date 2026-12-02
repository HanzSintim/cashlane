"""A whole cash machine made of emulators, driven by the real drivers.

    lane -> CombinedAcceptor -> SspNoteValidator  ==bytes==> NoteValidatorEmu
                             -> CcTalkCoinAcceptor ==bytes==> CoinAcceptorEmu  \
         -> CcTalkHopperBank ==================bytes==>  HopperEmu x N        -- one ccTalk bus

Swapping to hardware means replacing the two emulator links with
SerialLink("COMx") and nothing else.
"""

from .devices.combined import CombinedAcceptor
from .drivers.cctalk import CcTalkCoinAcceptor, CcTalkHopperBank, CcTalkHost
from .drivers.ssp import SspNoteValidator
from .emulators.cctalk_devices import CcTalkBus, CoinAcceptorEmu, HopperEmu
from .emulators.nv9 import NoteValidatorEmu
from .inventory import Inventory
from .money import COINS, is_note
from .protocols import cctalk as cc


class EmulatedMachine:
    def __init__(self, inventory: Inventory, speed: float = 1.0, poll: float = 0.1) -> None:
        self.speed = speed
        self.nv9 = NoteValidatorEmu(speed=speed)
        self.bus = CcTalkBus(echo=True)
        self.coin = self.bus.attach(CoinAcceptorEmu())
        hopper_coins = [c for c in inventory.recyclable if c in COINS]
        self.capacity = inventory.capacity
        self.hoppers = {
            c: self.bus.attach(HopperEmu(cc.HOPPER_BASE + i, c, coins=inventory.stock[c],
                                         seconds_per_coin=0.15 * speed))
            for i, c in enumerate(hopper_coins)
        }
        host = CcTalkHost(self.bus.host_end)
        self.notes_driver = SspNoteValidator(self.nv9.host_end, poll_interval=2 * poll)
        self.coins_driver = CcTalkCoinAcceptor(host, poll_interval=poll)
        self.acceptor = CombinedAcceptor(self.notes_driver, self.coins_driver)
        self.dispenser = CcTalkHopperBank(host, {c: h.address for c, h in self.hoppers.items()},
                                          stall_timeout=max(0.2, 10 * 0.15 * speed),
                                          poll_interval=poll / 2)

    async def start(self) -> None:
        self.nv9.start()
        self.bus.start()
        await self.notes_driver.start()
        await self.coins_driver.start()
        await self.dispenser.start()

    async def stop(self) -> None:
        for x in (self.notes_driver, self.coins_driver, self.nv9, self.bus):
            await x.stop()

    def insert(self, denom: int, fake: bool = False) -> bool:
        """A customer puts money in. False if the slot did not take it in."""
        if is_note(denom):
            return self.nv9.insert(denom // 100, fake)
        result = self.coin.insert(denom, fake)
        if result == "accepted" and denom in self.hoppers and self.hoppers[denom].coins < self.capacity[denom]:
            self.hoppers[denom].coins += 1   # the sorter routes it to its hopper; else cashbox
        return True

    def sync_hoppers(self, inventory: Inventory) -> None:
        """Staff refilled: the hoppers physically hold what the books say."""
        for c, h in self.hoppers.items():
            h.coins = inventory.stock[c]

    def jam_next_payout(self) -> None:
        for h in self.hoppers.values():
            h.jam_after = 1
