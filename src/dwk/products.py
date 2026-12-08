"""Split IEM bulk text responses into products and pick the last one per office."""
from __future__ import annotations

import re
from datetime import datetime, timezone

_WMO = re.compile(r"^([A-Z]{4}\d{2}) ([A-Z]{4}) (\d{6})", re.M)
_AWIPS = re.compile(r"^([A-Z]{3})([A-Z0-9]{3})\s*$", re.M)


def split_products(raw: bytes) -> list[str]:
    """IEM wraps each product in SOH (0x01) ... ETX (0x03)."""
    text = raw.decode("latin-1")
    parts = []
    for chunk in text.split("\x01"):
        chunk = chunk.split("\x03")[0].strip("\r\n ")
        if chunk:
            parts.append(chunk.replace("\r", ""))
    return parts


def product_header(prod: str, year: int, month: int) -> dict | None:
    """Return awips id, office and UTC issue time from the WMO header (DDHHMM).

    The WMO header gives only day, hour and minute. year/month come from the request window; a day
    greater than the window day by more than 20 means the product belongs to the previous month.
    """
    head = prod[:400]
    m = _WMO.search(head)
    a = _AWIPS.search(head)
    if not m or not a:
        return None
    dd, hh, mi = int(m.group(3)[:2]), int(m.group(3)[2:4]), int(m.group(3)[4:6])
    try:
        t = datetime(year, month, dd, hh, mi, tzinfo=timezone.utc)
    except ValueError:
        return None
    return {"pil": a.group(1) + a.group(2), "kind": a.group(1), "office": a.group(2), "issued": t}


def last_per_office(raw: bytes, kind: str, day: datetime, lo_hour: int = 17) -> dict[str, dict]:
    """Keep the last product of `kind` per office issued on UTC date `day` at or after lo_hour."""
    out: dict[str, dict] = {}
    for prod in split_products(raw):
        h = product_header(prod, day.year, day.month)
        if not h or h["kind"] != kind:
            continue
        t = h["issued"]
        if t.date() != day.date() or t.hour < lo_hour:
            continue
        prev = out.get(h["office"])
        if prev is None or t >= prev["issued"]:
            out[h["office"]] = {"issued": t, "text": prod}
    return out
