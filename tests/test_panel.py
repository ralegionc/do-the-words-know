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


def test_sentinels_become_missing(tmp_path, monkeypatch):
    import dwk.panel as P
    num = tmp_path / "numbers"
    num.mkdir()
    run = pd.Timestamp("2024-01-10 12:00")
    mos = pd.DataFrame({"runtime": [run, run], "ftime": [pd.Timestamp("2024-01-11 12:00"), pd.Timestamp("2024-01-12 00:00")],
                        "n_x": [12, 25]})
    mos.to_parquet(num / "mos_GFS_KXXX.parquet")
    mos.assign(n_x=[12, 999]).to_parquet(num / "mos_NAM_KXXX.parquet")
    pd.DataFrame().to_parquet(num / "mos_NBS_KXXX.parquet")
    pd.DataFrame({"valid": ["2024-01-11"], "high": ["24"], "low": ["M"]}).to_parquet(num / "cli_KXXX.parquet")
    monkeypatch.setattr(P, "DATA", tmp_path)
    r = P.station_panel("KXXX").iloc[0]
    assert pd.isna(r.nam_max) and pd.isna(r.lo_obs)
    assert r.E_gfs_max == 1 and pd.isna(r.E_gfs)
