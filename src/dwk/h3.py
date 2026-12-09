"""H3: does the official forecast (PFM) also miss more on high-uncertainty-word days?

Known-answer check first: the official forecast should beat raw GFS MOS on average.
Fifths are the registered ones (assigned on all confirmatory days), restricted to PFM sample days.
Writes results/h3.json.
"""
from __future__ import annotations

import gzip
import json

import numpy as np
import pandas as pd

from .analyze import fast_ratio_boot, load, prepare
from .common import DATA, ROOT
from .pfm import nearest, points


def official() -> pd.DataFrame:
    st = pd.read_csv(DATA / "stations.csv").set_index("wfo")
    rows = []
    for path in sorted((DATA / "pfm").glob("*/*.json.gz")):
        day = pd.Timestamp(path.name[:10])
        for office, v in json.load(gzip.open(path, "rt", encoding="utf-8")).items():
            if office not in st.index:
                continue
            p = nearest(points(v["text"]), st.at[office, "lat"], st.at[office, "lon"])
            if p:
                rows.append({"office": office, "date": day, "off_max": p["next_max"], "off_min": p["next_min"],
                             "label": p["label"]})
    return pd.DataFrame(rows)


def main() -> None:
    off = official()
    d = prepare(load("U"))
    x = d.merge(off, on=["office", "date"], how="inner")
    x["E_off"] = ((x.off_max - x.hi_obs).abs() + (x.off_min - x.lo_obs).abs()) / 2
    x = x[x.E_off.notna()].copy()
    out = {"n_days": int(len(x)), "n_offices": int(x.office.nunique()),
           "labels": x.label.value_counts().to_dict(),
           "mean_E_official": float(x.E_off.mean()), "mean_E_gfs_same_days": float(x.E_gfs.mean())}
    out["known_answer_official_beats_mos"] = bool(out["mean_E_official"] < out["mean_E_gfs_same_days"])

    x["normE_mos"] = x.normE
    x["normE"] = x.E_off / x.groupby("cell").E_off.transform("mean")
    R = fast_ratio_boot(x)
    out["H3"] = {"R_official": R, "pass": bool(R[0] >= 1.10 and R[1] > 1)}
    out["R_mos_same_days"] = fast_ratio_boot(x.assign(normE=x.normE_mos))
    # exploratory: does the forecaster add more over MOS on uncertain days?
    x["gain"] = x.E_gfs - x.E_off
    out["mean_gain_by_fifth"] = x.groupby("fifth").gain.mean().round(3).to_dict()
    (ROOT / "results" / "h3.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps(out, indent=2, default=float))


if __name__ == "__main__":
    main()
