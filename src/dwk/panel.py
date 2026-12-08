"""Office-day panel of guidance errors (no text). Keyed by AFD issue date d; target is local date d+1.

Columns: office, date (d), E_gfs, E_gfs_max, E_gfs_min, S, E_nbm, S_nbm, hi_obs, lo_obs.
Rules from PREREGISTRATION.md: 12Z GFS/NAM run on d, max valid 00Z d+2, min valid 12Z d+1; NBS 13Z run.
"""
from __future__ import annotations

import pandas as pd

from .common import DATA

DAY = pd.Timedelta(days=1)


def mos_pairs(df: pd.DataFrame, col: str, model: str) -> pd.DataFrame:
    """Next-day max and min forecast per run date."""
    if df.empty:
        return pd.DataFrame(columns=["date", f"{model}_max", f"{model}_min"])
    df = df.copy()
    df["date"] = df.runtime.dt.normalize()
    mx = df[df.ftime == df.date + 2 * DAY][["date", col]].rename(columns={col: f"{model}_max"})
    mn = df[df.ftime == df.date + DAY + pd.Timedelta(hours=12)][["date", col]].rename(columns={col: f"{model}_min"})
    out = mx.drop_duplicates("date").merge(mn.drop_duplicates("date"), on="date", how="outer")
    return out


def station_panel(station: str) -> pd.DataFrame:
    num = DATA / "numbers"
    gfs = mos_pairs(pd.read_parquet(num / f"mos_GFS_{station}.parquet"), "n_x", "gfs")
    nam = mos_pairs(pd.read_parquet(num / f"mos_NAM_{station}.parquet"), "n_x", "nam")
    nbs_raw = pd.read_parquet(num / f"mos_NBS_{station}.parquet")
    nbs = mos_pairs(nbs_raw, "txn", "nbm")
    if not nbs_raw.empty and "xnd" in nbs_raw:
        sd = mos_pairs(nbs_raw, "xnd", "nbmsd")
        nbs = nbs.merge(sd, on="date", how="left")
    cli = pd.read_parquet(num / f"cli_{station}.parquet")
    cli["obs_date"] = pd.to_datetime(cli["valid"])
    cli["hi_obs"] = pd.to_numeric(cli["high"], errors="coerce")
    cli["lo_obs"] = pd.to_numeric(cli["low"], errors="coerce")
    cli = cli.drop_duplicates("obs_date")[["obs_date", "hi_obs", "lo_obs"]]
    cli["date"] = cli.obs_date - DAY  # AFD issue date whose target is this observation

    p = gfs.merge(nam, on="date", how="outer").merge(nbs, on="date", how="outer").merge(
        cli[["date", "hi_obs", "lo_obs"]], on="date", how="left")
    for c in p.columns:
        if c != "date":
            p[c] = pd.to_numeric(p[c], errors="coerce")
    # MOS and CLI use 999-style sentinels for missing; no CONUS temperature is outside -80..140 F
    temps = [c for c in p.columns if c.endswith(("_max", "_min")) and not c.startswith("nbmsd")] + ["hi_obs", "lo_obs"]
    for c in temps:
        p.loc[(p[c] < -80) | (p[c] > 140), c] = float("nan")
    p["E_gfs_max"] = (p.gfs_max - p.hi_obs).abs()
    p["E_gfs_min"] = (p.gfs_min - p.lo_obs).abs()
    p["E_gfs"] = (p.E_gfs_max + p.E_gfs_min) / 2
    p["S"] = ((p.gfs_max - p.nam_max).abs() + (p.gfs_min - p.nam_min).abs()) / 2
    if "nbm_max" in p:
        p["E_nbm"] = ((p.nbm_max - p.hi_obs).abs() + (p.nbm_min - p.lo_obs).abs()) / 2
    if "nbmsd_max" in p:
        p["S_nbm"] = (p.nbmsd_max + p.nbmsd_min) / 2
    p["station"] = station
    return p.sort_values("date")


def main() -> None:
    st = pd.read_csv(DATA / "stations.csv")
    parts = []
    for w, s in zip(st.wfo, st.station):
        p = station_panel(s)
        p["office"] = w
        parts.append(p)
    df = pd.concat(parts, ignore_index=True)
    df.to_parquet(DATA / "panel.parquet")
    print(len(df), df[["E_gfs", "S", "E_nbm", "S_nbm"]].describe().round(2).to_string())


if __name__ == "__main__":
    main()
