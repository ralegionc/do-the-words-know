"""Known-answer checks: the analysis must recover a planted effect and find none in a null."""
import numpy as np
import pandas as pd

from dwk.analyze import fast_ratio_boot, fe_ols, fifths, h4, office_boot, ratio_fn


def synth(effect: float, n_off: int = 40, days: int = 900, hetero: bool = False, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for o in range(n_off):
        dates = pd.date_range("2012-01-01", periods=days)
        u = rng.normal(size=days)
        eff = effect * (o % 2) * 2 if hetero else effect
        season = 1 + 0.5 * np.cos(2 * np.pi * dates.day_of_year / 365)
        e = season * np.exp(eff * u + rng.normal(0, 0.4, days))
        rows.append(pd.DataFrame({"office": f"O{o:02d}", "date": dates, "U_z": u, "E": e}))
    d = pd.concat(rows, ignore_index=True)
    d["month"] = d.date.dt.month
    d["year"] = d.date.dt.year
    d["cell"] = d.office + "-" + d.month.astype(str)
    d["normE"] = d.E / d.groupby("cell").E.transform("mean")
    d["fifth"] = fifths(d, "U_z")
    return d


def test_fifths_are_balanced_within_cells():
    d = synth(0.0)
    share = d.groupby("cell").fifth.value_counts(normalize=True)
    assert share.between(0.18, 0.22).all()


def test_ratio_recovers_effect_and_null():
    eff = fast_ratio_boot(synth(0.15))
    null = fast_ratio_boot(synth(0.0, seed=1))
    assert eff[1] > 1.2
    assert null[1] < 1 < null[2]


def test_fast_boot_matches_slow_point_estimate():
    d = synth(0.1)
    assert abs(fast_ratio_boot(d)[0] - office_boot(d, ratio_fn(), n=5)[0]) < 1e-9


def test_fe_ols_recovers_beta_with_confounded_fixed_effects():
    d = synth(0.0)
    rng = np.random.default_rng(3)
    cell_fx = d.groupby("cell").cell.transform(lambda s: rng.normal(0, 2))
    d["x"] = rng.normal(size=len(d)) + 0.5 * cell_fx  # x correlated with cell effects
    d["y"] = 0.3 * d.x + cell_fx + 0.1 * (d.year - 2012) + rng.normal(0, 1, len(d))
    res = fe_ols(d, "y", ["x"])
    assert res["x"]["lo"] < 0.3 < res["x"]["hi"]
    assert abs(res["x"]["beta"] - 0.3) < 0.02


def test_h4_detects_heterogeneity_and_not_homogeneity():
    assert h4(synth(0.15, hetero=True), nperm=100)["pass"]
    assert not h4(synth(0.15, hetero=False, seed=2), nperm=100)["pass"]
