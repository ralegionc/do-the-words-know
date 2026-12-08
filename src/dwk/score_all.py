"""Score every downloaded AFD (text only, no outcome data). Writes data/scores.parquet."""
from __future__ import annotations

import gzip
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from .common import DATA
from .textscore import score


def score_file(path: str) -> list[dict]:
    day = Path(path).name[:10]
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for office, v in json.load(f).items():
            r = score(v["text"])
            r.update(office=office, date=day, issued=v["issued"])
            rows.append(r)
    return rows


def main(workers: int = 3) -> None:
    files = sorted(str(p) for p in (DATA / "afd").glob("*/*.json.gz"))
    rows: list[dict] = []
    with ProcessPoolExecutor(workers) as ex:
        for i, part in enumerate(ex.map(score_file, files, chunksize=20)):
            rows.extend(part)
            if i % 500 == 0:
                print(i, len(files), flush=True)
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df.to_parquet(DATA / "scores.parquet")
    print("scored", len(df))


if __name__ == "__main__":
    main()
