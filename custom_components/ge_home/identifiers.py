"""Selection of the identifier used in entity unique_ids.

Kept free of Home Assistant imports so it can be tested on its own.
"""

from collections import Counter
from typing import Iterable, Optional

_PREFIX = "ge_home_"


def is_valid_serial(serial: Optional[str]) -> bool:
    """Whether a serial number is usable as an identifier."""
    if not serial or serial.isspace() or not serial.isprintable():
        return False
    return bool(serial.strip("0"))


def choose_identifier(
    mac_addr: str, serial: Optional[str], unique_ids: Iterable[str]
) -> str:
    """Choose the identifier for an appliance that has none stored yet.

    SmartHQ can report a blank serial at startup, so the identifier that the
    appliance's registered entities already use wins over the reported value.

    If entities exist under both the serial and the MAC, the serial is the
    original and the MAC entities are duplicates from a start with a blank
    serial. The exception is when fewer than half as many serial entities
    remain: those are leftovers of a manual cleanup, so the MAC is kept.
    """
    # unique_ids are "<identifier>" or "<identifier>_<suffix>", most of them
    # prefixed with the domain.
    registered = Counter(
        uid.removeprefix(_PREFIX).partition("_")[0] for uid in unique_ids
    )
    mac_count = registered.pop(mac_addr, 0)
    serials = {s: n for s, n in registered.items() if is_valid_serial(s)}

    if serials:
        best = serial if serial in serials else max(serials, key=lambda s: serials[s])
        if serials[best] * 2 >= mac_count:
            return best
    if mac_count:
        return mac_addr
    return serial if is_valid_serial(serial) else mac_addr
