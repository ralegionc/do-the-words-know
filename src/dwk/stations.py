"""Pick one verification station per office without looking at any values (PREREGISTRATION.md).

Rank each office's CLI stations by how many of 48 sample dates they appear on (1st of each month in
2012, 2016, 2020, 2024), ties alphabetical, then take the first that has a GFS MOS 12Z run on both
2010-03-01 and 2024-03-01. Writes data/stations.csv.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict

import pandas as pd

from .common import DATA, IEM, WFOS, get


def cli_lists() -> list[dict]:
    cache = DATA / "cli_lists.json"
    if cache.exists():
        return json.loads(cache.read_text())
    rows = []
    for y in (2012, 2016, 2020, 2024):
        for m in range(1, 13):
            dt = f"{y}-{m:02d}-01"
            js = json.loads(get(f"{IEM}/geojson/cli.py", {"dt": dt}, min_bytes=100))
            for f in js["features"]:
                p = f["properties"]
                rows.append({"dt": dt, "station": p["station"], "wfo": p.get("wfo"),
                             "lat": p.get("lat"), "lon": p.get("lon"), "name": p.get("name")})
    cache.write_text(json.dumps(rows))
    return rows


def has_mos(station: str) -> bool:
    cache_path = DATA / "has_mos.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    if station in cache:
        return cache[station]
    ok = True
    for day in ("2010-03-01", "2024-03-01"):
        raw = get(f"{IEM}/cgi-bin/request/mos.py",
                  {"station": station, "model": "GFS", "sts": f"{day}T12:00Z", "ets": f"{day}T12:01Z",
                   "format": "csv"}, min_bytes=10)
        if raw.count(b"\n") < 5:
            ok = False
            break
    cache[station] = ok
    cache_path.write_text(json.dumps(cache))
    return ok


def rank_candidates(rows: list[dict]) -> dict[str, list[str]]:
    count = Counter((r["wfo"], r["station"]) for r in rows)
    by_wfo: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for (w, s), n in count.items():
        by_wfo[w].append((-n, s))
    return {w: [s for _, s in sorted(v)] for w, v in by_wfo.items()}


def main() -> None:
    rows = cli_lists()
    meta = {r["station"]: r for r in rows}
    ranked = rank_candidates(rows)
    out = []
    for w in WFOS:
        pick = None
        for s in ranked.get(w, []):
            if has_mos(s):
                pick = s
                break
        if pick:
            m = meta[pick]
            out.append({"wfo": w, "station": pick, "lat": m["lat"], "lon": m["lon"], "name": m["name"],
                        "candidates_tried": ranked[w].index(pick) + 1})
        print(w, pick, flush=True)
    pd.DataFrame(out).to_csv(DATA / "stations.csv", index=False)


if __name__ == "__main__":
    main()
