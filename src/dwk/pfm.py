"""Parse Point Forecast Matrices: next local day's min and max for each forecast point."""
from __future__ import annotations

import math
import re

_LATLON = re.compile(r"(\d+\.\d+)N\s+(\d+\.\d+)W", re.I)
_ROW = re.compile(r"^(Max/Min|Min/Max)\s+(.*)$", re.I | re.M)


def points(text: str) -> list[dict]:
    """One dict per point: lat, lon, label, next_min, next_max (first Max/Min row only)."""
    out = []
    for seg in text.split("$$"):
        ll = _LATLON.search(seg)
        row = _ROW.search(seg)
        if not ll or not row:
            continue
        vals = [int(v) for v in re.findall(r"-?\d+", row.group(2))]
        label = row.group(1).lower()
        if label.startswith("min"):
            if len(vals) < 2:
                continue
            nmin, nmax = vals[0], vals[1]
        else:
            if len(vals) < 3:
                continue
            nmin, nmax = vals[1], vals[2]
        out.append({"lat": float(ll.group(1)), "lon": -float(ll.group(2)), "label": label,
                    "next_min": nmin, "next_max": nmax})
    return out


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def nearest(pts: list[dict], lat: float, lon: float, max_km: float = 25) -> dict | None:
    best = min(pts, key=lambda p: km(lat, lon, p["lat"], p["lon"]), default=None)
    if best is None or km(lat, lon, best["lat"], best["lon"]) > max_km:
        return None
    return best
