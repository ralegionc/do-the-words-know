"""Download the afternoon AFD (or PFM) of every CONUS office, one request per UTC day.

Usage: python -m dwk.fetch_text AFD 2008-01-01 2026-01-02
       python -m dwk.fetch_text PFM 2016-01-01 2025-12-31 --every 3
Writes data/<kind>/<YYYY>/<YYYY-MM-DD>.json.gz with {office: {issued, text}}. Resumable.
"""
from __future__ import annotations

import argparse
import gzip
import json
from datetime import datetime, timedelta, timezone

from .common import DATA, IEM, WFOS, get
from .products import last_per_office


def fetch_day(kind: str, day: datetime) -> dict:
    pils = ",".join(kind + w for w in WFOS)
    params = {
        "pil": pils,
        "sdate": day.strftime("%Y-%m-%dT17:00Z"),
        "edate": (day + timedelta(days=1)).strftime("%Y-%m-%dT00:00Z"),
        "fmt": "text",
        "limit": "9999",
    }
    raw = get(f"{IEM}/cgi-bin/afos/retrieve.py", params, min_bytes=1)
    picked = last_per_office(raw, kind, day)
    return {o: {"issued": v["issued"].isoformat(), "text": v["text"]} for o, v in picked.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["AFD", "PFM"])
    ap.add_argument("start")
    ap.add_argument("end")
    ap.add_argument("--every", type=int, default=1, help="keep days with date ordinal mod N == 0")
    a = ap.parse_args()
    d = datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(a.end).replace(tzinfo=timezone.utc)
    n = 0
    while d <= end:
        if d.toordinal() % a.every == 0:
            path = DATA / a.kind.lower() / f"{d.year}" / f"{d:%Y-%m-%d}.json.gz"
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                res = fetch_day(a.kind, d)
                tmp = path.with_suffix(".tmp")
                with gzip.open(tmp, "wt", encoding="utf-8") as f:
                    json.dump(res, f)
                tmp.replace(path)
                n += 1
                if n % 50 == 0:
                    print(f"{datetime.now():%H:%M:%S} {a.kind} {d:%Y-%m-%d} offices={len(res)}", flush=True)
        d += timedelta(days=1)
    print("done", a.kind, flush=True)


if __name__ == "__main__":
    main()
