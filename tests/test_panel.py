import pandas as pd

from dwk.panel import mos_pairs


def test_mos_pairs_picks_next_day_max_and_tonight_min():
    run = pd.Timestamp("2024-01-10 12:00")
    rows = [
        (run, pd.Timestamp("2024-01-11 00:00"), 30),  # today's max: not wanted
        (run, pd.Timestamp("2024-01-11 12:00"), 12),  # tonight's min (target d+1)
        (run, pd.Timestamp("2024-01-12 00:00"), 25),  # tomorrow's max (target d+1)
        (run, pd.Timestamp("2024-01-12 12:00"), 5),
    ]
    df = pd.DataFrame(rows, columns=["runtime", "ftime", "n_x"])
    out = mos_pairs(df, "n_x", "gfs")
    assert len(out) == 1
    r = out.iloc[0]
    assert r.date == pd.Timestamp("2024-01-10")
    assert (r.gfs_max, r.gfs_min) == (25, 12)
