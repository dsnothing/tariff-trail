"""Shared contracts package. See models.py (data shapes) and pack_api.py (pack interface)."""

import re

_DIGITS = re.compile(r"\D")


def normalize_hts(code: str) -> str:
    """Return the canonical form used everywhere in Tariff Trail.

    Canonical form is the CBP ruling style: "XXXX.XX.XXXX" for 10 digits,
    "XXXX.XX.XX" for 8 digits, "XXXX.XX" for 6 digits, "XXXX" for 4.
    The USITC export writes 10-digit lines as "6109.10.00.12"; CBP rulings
    write "6109.10.0012". Both normalize to "6109.10.0012".
    """
    d = _DIGITS.sub("", code)
    if len(d) == 10:
        return f"{d[:4]}.{d[4:6]}.{d[6:]}"
    if len(d) == 8:
        return f"{d[:4]}.{d[4:6]}.{d[6:]}"
    if len(d) == 6:
        return f"{d[:4]}.{d[4:6]}"
    if len(d) == 4:
        return d
    raise ValueError(f"Not an HTS code: {code!r}")


def hts_prefix_match(a: str, b: str, digits: int) -> bool:
    """True when two codes agree on their first `digits` digits (4, 6, 8 or 10)."""
    da, db = _DIGITS.sub("", a), _DIGITS.sub("", b)
    return len(da) >= digits and len(db) >= digits and da[:digits] == db[:digits]
