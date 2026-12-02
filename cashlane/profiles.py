"""Hardware profiles: which pieces a build can pay back out as change.

The choice of hardware decides which notes and coins are "recyclable",
meaning they go into something that can pay them out again. Everything
else the validators accept still goes into the locked cashbox.

Capacities are typical figures for the device class, not a quote for a
specific model. Change them once real parts are chosen.
"""

from dataclasses import dataclass, field

from .money import COINS

ALL_COINS = COINS                    # 200 100 50 20 10 5 2 1
NOTES_TAKEN = (10000, 5000, 2000, 1000, 500)


@dataclass(frozen=True)
class Profile:
    name: str
    title: str
    recyclable: tuple[int, ...]
    capacity: dict[int, int]
    float: dict[int, int]
    low: dict[int, int]
    # Policy: if exact change is impossible, the machine may pay up to this
    # many cents MORE than owed (in the customer's favour) instead of
    # refusing the money. 0 = exact change only.
    round_up_max: int = 0
    notes_taken: tuple[int, ...] = NOTES_TAKEN
    parts: tuple[str, ...] = field(default_factory=tuple)


def _hoppers(coins, cap=500, fill=200, low=40):
    return ({c: cap for c in coins}, {c: fill for c in coins}, {c: low for c in coins})


def _build():
    out = {}

    # The design the first prototype screens assumed: a note recycler for
    # small notes and a hopper for every coin.
    cap, flt, low = _hoppers(ALL_COINS, cap=200, fill=60, low=15)
    for n, f in ((2000, 10), (1000, 15), (500, 20)):
        cap[n], flt[n], low[n] = 60, f, 5
    flt.update({200: 40, 100: 50, 50: 50})
    out["full_recycler"] = Profile(
        "full_recycler", "Note recycler + 8 coin hoppers",
        (2000, 1000, 500) + ALL_COINS, cap, flt, low,
        parts=("Note validator with recycler (NV200 + Smart Payout class)",
               "Coin validator (ccTalk)", "8 coin hoppers (ccTalk)"),
    )

    cap, flt, low = _hoppers(ALL_COINS)
    out["nv9_8_hoppers"] = Profile(
        "nv9_8_hoppers", "Note validator + 8 coin hoppers",
        ALL_COINS, cap, flt, low,
        parts=("Note validator, no payout (NV9 class)", "Coin validator (ccTalk)", "8 coin hoppers (ccTalk)"),
    )

    six = (200, 100, 50, 20, 10, 5)
    cap, flt, low = _hoppers(six)
    out["nv9_6_hoppers"] = Profile(
        "nv9_6_hoppers", "Note validator + 6 coin hoppers (no 1c, 2c)",
        six, cap, flt, low,
        parts=("Note validator, no payout (NV9 class)", "Coin validator (ccTalk)", "6 coin hoppers (ccTalk)"),
    )
    out["nv9_6_hoppers_roundup"] = Profile(
        "nv9_6_hoppers_roundup", "6 coin hoppers, change rounded up to 5c",
        six, cap, flt, low, round_up_max=4,
        parts=out["nv9_6_hoppers"].parts,
    )

    four = (200, 100, 50, 10)
    cap, flt, low = _hoppers(four, fill=250)
    out["nv9_4_hoppers_roundup"] = Profile(
        "nv9_4_hoppers_roundup", "4 coin hoppers, change rounded up to 10c",
        four, cap, flt, low, round_up_max=9,
        parts=("Note validator, no payout (NV9 class)", "Coin validator (ccTalk)", "4 coin hoppers (ccTalk)"),
    )
    return out


PROFILES: dict[str, Profile] = _build()
DEFAULT_PROFILE = "full_recycler"
