"""Euro amounts are always whole cents (int). Never floats."""

NOTES = (50000, 20000, 10000, 5000, 2000, 1000, 500)
COINS = (200, 100, 50, 20, 10, 5, 2, 1)
ALL_DENOMS = NOTES + COINS


def is_note(denom: int) -> bool:
    return denom >= 500


def fmt(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}€{cents // 100}.{cents % 100:02d}"


def fmt_fr(cents: int) -> str:
    """French style: '7,99 €'."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100},{cents % 100:02d} €"


def label(denom: int) -> str:
    """Short name for a note or coin: '€20', '€2', '50c'."""
    if denom >= 100 and denom % 100 == 0:
        return f"€{denom // 100}"
    return f"{denom}c"


def value(pieces: dict[int, int]) -> int:
    return sum(d * n for d, n in pieces.items())
