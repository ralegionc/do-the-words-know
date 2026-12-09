"""Exploratory diagnostics (not registered). Writes results/exploratory.json.

1. Lag profile: R using the score from AFD date d+k (k = -3..3) against the error for target d+1.
   If dates are aligned, the effect should peak at k = 0 or k = 1 (the AFD written on the target day).
2. Hindsight on the target day itself and on later days, as rate ratios (K3 used only d+1 and d+2 after target).
3. Temperature-specific score: low/high hits inside sentences that mention temperatures.
"""
from __future__ import annotations

import gzip
import json
import re
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from .analyze import fast_ratio_boot, fifths, load, prepare
from .common import DATA, ROOT
from .textscore import hits, near_term, n_words

TEMP = re.compile(r"\b(temp|temps|temperature|temperatures|highs?|lows?|maxes|mins|max|min|maxt|mint|"
                  r"warm\w*|cool\w*|cold\w*|freez\w*|frost)\b", re.I)


def temp_score_file(path: str) -> list[dict]:
    day = path.replace("\\", "/").split("/")[-1][:10]
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for office, v in json.load(f).items():
            nt = near_term(v["text"])
            sents = [s for s in re.split(r"(?<=[.!?])\s+|\.\.\.", nt) if TEMP.search(s)]
            joined = " ".join(sents)
            w = n_words(nt)
            lo, hi = len(hits(joined, "low")), len(hits(joined, "high"))
            rows.append({"office": office, "date": day, "U_temp": 1000 * (lo - hi) / w if w else np.nan,
                         "n_temp_low": lo})
    return rows


def temp_scores() -> pd.DataFrame:
    path = DATA / "scores_temp.parquet"
    if path.exists():
        return pd.read_parquet(path)
    files = sorted(str(p) for p in (DATA / "afd").glob("*/*.json.gz"))
    rows = []
    with ProcessPoolExecutor(3) as ex:
        for part in ex.map(temp_score_file, files, chunksize=20):
            rows.extend(part)
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df.to_parquet(path)
    return df


def main() -> None:
    out: dict = {}
    sc = pd.read_parquet(DATA / "scores.parquet")[["office", "date", "U", "n_hind"]]
    base = load("U")

    # 1. lag profile
    lag = {}
    for k in range(-3, 4):
        s = sc.assign(date=sc.date - pd.Timedelta(days=k)).rename(columns={"U": "U_k"})[["office", "date", "U_k"]]
        x = base.drop(columns=["U"]).merge(s, on=["office", "date"], how="left").rename(columns={"U_k": "U"})
        lag[k] = fast_ratio_boot(prepare(x), n=500)
    out["lag_profile_R"] = {str(k): v for k, v in lag.items()}

    # 2. hindsight by day relative to the target date T = d+1
    d = prepare(base)
    top = d.groupby("office").normE.transform(lambda s: s.quantile(0.95))
    med = d.groupby("office").normE.transform("median")
    d["grp"] = np.where(d.normE >= top, 5, np.where(d.normE < med, 1, 0))
    hind = {}
    for k in range(-1, 4):  # AFD issued on T+k = d+1+k
        h = sc.assign(date=sc.date - pd.Timedelta(days=1 + k))[["office", "date", "n_hind"]].rename(
            columns={"n_hind": "h"})
        x = d.merge(h, on=["office", "date"], how="left")
        x = x[x.h.notna()].assign(any=lambda z: (z.h > 0).astype(float))
        hind[k] = {"rate_top": float(x.loc[x.grp == 5, "any"].mean()),
                   "rate_below_median": float(x.loc[x.grp == 1, "any"].mean()),
                   "ratio": fast_ratio_boot(x, "any", "grp", n=500)}
    out["hindsight_by_day_after_target"] = {str(k): v for k, v in hind.items()}

    # 3. temperature-sentence score
    ts = temp_scores()
    x = base.drop(columns=["U"]).merge(ts[["office", "date", "U_temp"]], on=["office", "date"], how="left")
    x = x.rename(columns={"U_temp": "U"})
    dt = prepare(x)
    out["temp_sentence_R"] = fast_ratio_boot(dt)
    out["temp_sentence_R_max"] = fast_ratio_boot(prepare(x, "E_gfs_max"))
    out["share_with_temp_low_hit"] = float((ts.n_temp_low > 0).mean())
    # among days that actually flag temperature uncertainty vs the rest
    dt["flag"] = dt.U > 0
    out["temp_flag_days_vs_rest"] = float(dt.loc[dt.flag, "normE"].mean() / dt.loc[~dt.flag, "normE"].mean())

    (ROOT / "results" / "exploratory.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps(out, indent=2, default=float))


if __name__ == "__main__":
    main()
