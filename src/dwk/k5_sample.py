"""K5: draw 150 random `low` hits and 100 random `high` hits from confirmatory AFD text (2010-2025).

No error data is read. Writes results/k5_sample.csv with a blank `ok` column to fill by reading.
Sampling: pick random office-day files, take all hits there, until enough hits are pooled, then sample.
"""
from __future__ import annotations

import gzip
import json
import random

import pandas as pd

from .common import DATA, ROOT
from .textscore import lexicon, near_term

SEED = 20261207


def main() -> None:
    rng = random.Random(SEED)
    files = sorted(p for p in (DATA / "afd").glob("*/*.json.gz") if "2010" <= p.name[:4] <= "2025")
    pool = {"low": [], "high": []}
    for path in rng.sample(files, 400):
        day = json.load(gzip.open(path, "rt", encoding="utf-8"))
        for office, v in day.items():
            nt = near_term(v["text"])
            for kind in pool:
                for pat in lexicon()[kind]:
                    for m in pat.finditer(nt):
                        pool[kind].append({"kind": kind, "date": path.name[:10], "office": office,
                                           "hit": m.group(0),
                                           "context": nt[max(0, m.start() - 160): m.end() + 120]})
    rows = rng.sample(pool["low"], 150) + rng.sample(pool["high"], 100)
    df = pd.DataFrame(rows)
    df["ok"] = ""
    (ROOT / "results").mkdir(exist_ok=True)
    df.to_csv(ROOT / "results" / "k5_sample.csv", index=False)
    print(len(pool["low"]), len(pool["high"]), "hits pooled;", len(df), "sampled")


if __name__ == "__main__":
    main()
