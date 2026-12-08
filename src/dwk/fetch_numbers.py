"""Download MOS (GFS, NAM, NBS) and CLI highs/lows for the chosen stations, one request per station-year.

Only the rows needed are kept: GFS/NAM 12Z runs with n_x; NBS 13Z runs with txn/xnd.
Usage: python -m dwk.fetch_numbers
"""
from __future__ import annotations

import io
import json

import pandas as pd

from .common import DATA, IEM, get

JOBS = [("GFS", range(2008, 2026)), ("NAM", range(2008, 2026)), ("NBS", range(2021, 2026))]


def mos_year(station: str, model: str, year: int) -> pd.DataFrame:
    raw = get(f"{IEM}/cgi-bin/request/mos.py",
              {"station": station, "model": model, "sts": f"{year}-01-01T00:00Z",
               "ets": f"{year + 1}-01-01T00:00Z", "format": "csv"}, min_bytes=10)
    df = pd.read_csv(io.BytesIO(raw))
    if df.empty:
        return df
    df["runtime"] = pd.to_datetime(df["runtime"], format="mixed")
    df["ftime"] = pd.to_datetime(df["ftime"], format="mixed")
    if model in ("GFS", "NAM"):
        df = df[(df.runtime.dt.hour == 12) & df["n_x"].notna()][["runtime", "ftime", "n_x"]]
    else:
        keep = [c for c in ("txn", "xnd") if c in df.columns]
        df = df[(df.runtime.dt.hour == 13) & df["txn"].notna()][["runtime", "ftime", *keep]]
    df["station"] = station
    df["model"] = model
    return df


def cli_year(station: str, year: int) -> pd.DataFrame:
    js = json.loads(get(f"{IEM}/json/cli.py", {"station": station, "year": year}, min_bytes=10))
    # CLI uses "M" for missing, so keep values as text; panel.py converts to numbers
    rows = [{"station": station, "valid": r["valid"], "high": str(r.get("high")), "low": str(r.get("low")),
             "product": r.get("product")} for r in js.get("results", [])]
    return pd.DataFrame(rows)


def main() -> None:
    st = pd.read_csv(DATA / "stations.csv")
    out = DATA / "numbers"
    out.mkdir(parents=True, exist_ok=True)
    for s in st.station:
        for model, years in JOBS:
            path = out / f"mos_{model}_{s}.parquet"
            if path.exists():
                continue
            parts = [mos_year(s, model, y) for y in years]
            df = pd.concat([p for p in parts if not p.empty], ignore_index=True) if any(
                not p.empty for p in parts) else pd.DataFrame()
            df.to_parquet(path)
            print(s, model, len(df), flush=True)
        path = out / f"cli_{s}.parquet"
        if not path.exists():
            df = pd.concat([cli_year(s, y) for y in range(2008, 2027)], ignore_index=True)
            df.to_parquet(path)
            print(s, "CLI", len(df), flush=True)


if __name__ == "__main__":
    main()
