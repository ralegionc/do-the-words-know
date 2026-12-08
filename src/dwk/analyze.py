"""Confirmatory analysis: H1-H5, K1-K4 and fixed robustness checks (PREREGISTRATION.md).

Writes results/confirmatory.json and results/office_rho.csv.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats

from .common import DATA, ROOT

SEED = 20261207
CONF = (pd.Timestamp("2010-01-01"), pd.Timestamp("2025-12-31"))
NBOOT = 2000


# ---------------------------------------------------------------- data

def load(score_col: str = "U") -> pd.DataFrame:
    sc = pd.read_parquet(DATA / "scores.parquet")
    pn = pd.read_parquet(DATA / "panel.parquet")
    sc = sc[sc.words > 0]
    df = pn.merge(sc[["office", "date", score_col, "n_hind", "words"]].rename(columns={score_col: "U"}),
                  on=["office", "date"], how="left")
    df = df.sort_values(["office", "date"]).reset_index(drop=True)

    # lagged error: target d-1 is the row with issue date d-2
    lag = df[["office", "date", "E_gfs", "E_nbm"]].copy()
    lag["date"] = lag["date"] + pd.Timedelta(days=2)
    df = df.merge(lag.rename(columns={"E_gfs": "E_lag", "E_nbm": "E_lag_nbm"}), on=["office", "date"], how="left")

    # placebo score: same office, d-365
    pl = df[["office", "date", "U"]].copy()
    pl["date"] = pl["date"] + pd.Timedelta(days=365)
    df = df.merge(pl.rename(columns={"U": "U_placebo"}), on=["office", "date"], how="left")

    # hindsight for K3, in target-date terms: target T = d+1; AFDs on T+1 and T+2 are issue dates d+2, d+3
    h = sc[["office", "date", "n_hind"]].copy()
    h2 = h.assign(date=h.date - pd.Timedelta(days=2)).rename(columns={"n_hind": "h_t1"})
    h3 = h.assign(date=h.date - pd.Timedelta(days=3)).rename(columns={"n_hind": "h_t2"})
    df = df.merge(h2, on=["office", "date"], how="left").merge(h3, on=["office", "date"], how="left")

    df = df[(df.date >= CONF[0]) & (df.date <= CONF[1])].copy()
    df["month"] = df.date.dt.month
    df["year"] = df.date.dt.year
    df["cell"] = df.office + "-" + df.month.astype(str)
    return df


def prepare(df: pd.DataFrame, err: str = "E_gfs", ucol: str = "U") -> pd.DataFrame:
    d = df[df[ucol].notna() & df[err].notna()].copy()
    g = d.groupby("office")[ucol]
    d["U_z"] = (d[ucol] - g.transform("mean")) / g.transform("std")
    d["normE"] = d[err] / d.groupby("cell")[err].transform("mean")
    d["fifth"] = fifths(d, "U_z")
    return d


def fifths(d: pd.DataFrame, col: str) -> pd.Series:
    """Fifths of col within office x month cells; ties broken by a seeded random draw."""
    rng = np.random.default_rng(SEED)
    tmp = pd.DataFrame({"cell": d.cell.values, "v": d[col].values, "r": rng.random(len(d))}, index=d.index)
    tmp = tmp.sort_values(["cell", "v", "r"])
    pos = tmp.groupby("cell").cumcount()
    n = tmp.groupby("cell")["v"].transform("size")
    q = np.floor(5 * pos / n).astype(int) + 1
    return q.reindex(d.index)


# ---------------------------------------------------------------- statistics

def office_boot(d: pd.DataFrame, stat_fn, n: int = NBOOT) -> tuple[float, float, float]:
    """Point estimate and 95% percentile CI, resampling offices with replacement."""
    offices = d.office.unique()
    groups = {o: g for o, g in d.groupby("office")}
    rng = np.random.default_rng(SEED)
    est = stat_fn(d)
    draws = []
    for _ in range(n):
        pick = rng.choice(offices, len(offices), replace=True)
        draws.append(stat_fn(pd.concat([groups[o] for o in pick], ignore_index=True)))
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return float(est), float(lo), float(hi)


def ratio_fn(col: str = "normE", fcol: str = "fifth"):
    def f(d):
        return d.loc[d[fcol] == 5, col].mean() / d.loc[d[fcol] == 1, col].mean()
    return f


def fast_ratio_boot(d: pd.DataFrame, col: str = "normE", fcol: str = "fifth", n: int = NBOOT):
    """Same as office_boot(ratio_fn) but via per-office sums and multinomial weights (exact, faster)."""
    agg = d.assign(top=(d[fcol] == 5), bot=(d[fcol] == 1))
    s = agg.groupby("office").apply(lambda g: pd.Series({
        "st": g.loc[g.top, col].sum(), "nt": g.top.sum(), "sb": g.loc[g.bot, col].sum(), "nb": g.bot.sum()}),
        include_groups=False)
    est = (s.st.sum() / s.nt.sum()) / (s.sb.sum() / s.nb.sum())
    rng = np.random.default_rng(SEED)
    w = rng.multinomial(len(s), np.ones(len(s)) / len(s), size=n)
    r = (w @ s.st.values / (w @ s.nt.values)) / (w @ s.sb.values / (w @ s.nb.values))
    lo, hi = np.percentile(r, [2.5, 97.5])
    return float(est), float(lo), float(hi)


def demean_2way(X: np.ndarray, a: np.ndarray, b: np.ndarray, tol: float = 1e-10, it: int = 200) -> np.ndarray:
    """Residualise columns of X on two sets of fixed effects by alternating projections."""
    X = X.astype(float).copy()
    ai = pd.factorize(a)[0]
    bi = pd.factorize(b)[0]
    na, nb = ai.max() + 1, bi.max() + 1
    ca, cb = np.bincount(ai, minlength=na), np.bincount(bi, minlength=nb)
    for _ in range(it):
        prev = X.copy()
        for k in range(X.shape[1]):
            X[:, k] -= (np.bincount(ai, X[:, k], na) / ca)[ai]
            X[:, k] -= (np.bincount(bi, X[:, k], nb) / cb)[bi]
        if np.max(np.abs(X - prev)) < tol:
            break
    return X


def fe_ols(d: pd.DataFrame, y: str, xs: list[str]) -> dict:
    """OLS with office x month and year fixed effects, office-clustered SEs."""
    M = demean_2way(d[[y, *xs]].values, d.cell.values, d.year.values)
    Y, X = M[:, 0], M[:, 1:]
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ X.T @ Y
    u = Y - X @ beta
    cl = pd.factorize(d.office.values)[0]
    G = cl.max() + 1
    meat = np.zeros((X.shape[1], X.shape[1]))
    scores = np.zeros((G, X.shape[1]))
    np.add.at(scores, cl, X * u[:, None])
    meat = scores.T @ scores
    n, k = X.shape
    k_fe = d.cell.nunique() + d.year.nunique() - 1
    adj = G / (G - 1) * (n - 1) / (n - k - k_fe)
    V = adj * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.diag(V))
    tcrit = stats.t.ppf(0.975, G - 1)
    return {x: {"beta": float(beta[i]), "se": float(se[i]), "lo": float(beta[i] - tcrit * se[i]),
                "hi": float(beta[i] + tcrit * se[i])} for i, x in enumerate(xs)} | {"n": int(n), "clusters": int(G)}


def h2(d: pd.DataFrame, err: str, spread: str, lag: str = "E_lag") -> dict:
    x = d[d[spread].notna() & d[lag].notna()].copy()
    x["y"] = np.log(x[err] + 1)
    x["ls"] = np.log(x[spread] + 1)
    x["ll"] = np.log(x[lag] + 1)
    res = fe_ols(x, "y", ["U_z", "ls", "ll"])
    gap = x.loc[x.fifth == 5, "U_z"].median() - x.loc[x.fifth == 1, "U_z"].median()
    b = res["U_z"]
    res["implied_ratio"] = float(np.exp(b["beta"] * gap))
    res["implied_ratio_lo"] = float(np.exp(b["lo"] * gap))
    res["pass"] = bool(b["lo"] > 0 and res["implied_ratio"] >= 1.05)
    return res


def office_rho(d: pd.DataFrame, ucol: str = "U_z") -> pd.Series:
    def f(g):
        return stats.spearmanr(g[ucol], g.normE).statistic if len(g) > 50 else np.nan
    return d.groupby("office").apply(f, include_groups=False)


def h4(d: pd.DataFrame, nperm: int = 1000) -> dict:
    d = d.sort_values(["office", "cell"]).reset_index(drop=True)
    rE = d.groupby("office").normE.rank().values
    rU = d.groupby("office").U_z.rank().values
    off = pd.factorize(d.office)[0]
    no = off.max() + 1
    cnt = np.bincount(off)

    def rho_all(ru):
        mu_u = np.bincount(off, ru) / cnt
        mu_e = np.bincount(off, rE) / cnt
        cu, ce = ru - mu_u[off], rE - mu_e[off]
        return np.bincount(off, cu * ce) / np.sqrt(np.bincount(off, cu * cu) * np.bincount(off, ce * ce))

    obs = rho_all(rU)
    rng = np.random.default_rng(SEED)
    cellcode = pd.factorize(d.cell)[0]
    perm_var = []
    for _ in range(nperm):
        order = np.lexsort((rng.random(len(d)), cellcode))  # random order within each cell
        # d is sorted by cell within office, so positions of each cell are contiguous: shuffle within
        shuffled = np.empty_like(rU)
        idx_sorted = np.lexsort((np.arange(len(d)), cellcode))
        shuffled[idx_sorted] = rU[order]
        perm_var.append(np.var(rho_all(shuffled)))
    q95 = float(np.percentile(perm_var, 95))
    return {"var_obs": float(np.var(obs)), "var_perm_q95": q95, "var_perm_mean": float(np.mean(perm_var)),
            "p": float((np.sum(np.array(perm_var) >= np.var(obs)) + 1) / (nperm + 1)),
            "pass": bool(np.var(obs) > q95), "n_offices": int(no)}


def h5(d: pd.DataFrame) -> tuple:
    d = d.copy()
    thr = d.groupby("office").normE.transform(lambda s: s.quantile(0.95))
    d["bust"] = (d.normE >= thr).astype(float)
    return fast_ratio_boot(d, "bust")


def k2(d: pd.DataFrame) -> tuple:
    x = d[d.S.notna()].copy()
    x["u_r"] = x.U_z - x.groupby("cell").U_z.transform("mean")
    x["s_r"] = x.S - x.groupby("cell").S.transform("mean")
    return office_boot(x, lambda g: stats.spearmanr(g.u_r, g.s_r).statistic, n=500)


def k3(d: pd.DataFrame) -> tuple:
    x = d[d.h_t1.notna() | d.h_t2.notna()].copy()
    x["any"] = ((x.h_t1.fillna(0) + x.h_t2.fillna(0)) > 0).astype(float)
    top = x.groupby("office").normE.transform(lambda s: s.quantile(0.95))
    med = x.groupby("office").normE.transform("median")
    x["fifth"] = np.where(x.normE >= top, 5, np.where(x.normE < med, 1, 0))
    return fast_ratio_boot(x, "any")


# ---------------------------------------------------------------- main

def main() -> None:
    out: dict = {}
    raw = load("U")
    d = prepare(raw)
    out["n_office_days"] = int(len(d))
    per_office = d.groupby("office").size()
    out["K4"] = {"offices_ge_2000": int((per_office >= 2000).sum()), "n_offices": int(len(per_office)),
                 "pass": bool((per_office >= 2000).sum() >= 90)}

    R = fast_ratio_boot(d)
    out["H1"] = {"R": R, "pass": bool(R[0] >= 1.10 and R[1] > 1)}

    # K1 placebo: fifths from U at d-365 within the same rows
    p = d[d.U_placebo.notna()].copy()
    g = p.groupby("office").U_placebo
    p["Up_z"] = (p.U_placebo - g.transform("mean")) / g.transform("std")
    p["fifth_p"] = fifths(p, "Up_z")
    Rp = fast_ratio_boot(p, "normE", "fifth_p")
    k1_fail = (Rp[0] - 1 > (R[0] - 1) / 3) and (Rp[1] > 1 or Rp[2] < 1)
    out["K1"] = {"R_placebo": Rp, "pass": not k1_fail}

    out["K2"] = {"rho": k2(d)}
    out["K2"]["pass"] = out["K2"]["rho"][1] > 0
    out["K3"] = {"rate_ratio": k3(d)}
    out["K3"]["pass"] = bool(out["K3"]["rate_ratio"][0] >= 1.5 and out["K3"]["rate_ratio"][1] > 1)

    out["H2"] = h2(d, "E_gfs", "S")
    nb = prepare(raw[raw.year >= 2021], "E_nbm")
    out["H2b"] = h2(nb, "E_nbm", "S_nbm", "E_lag_nbm") if len(nb) else None

    out["H4"] = h4(d)
    rho = office_rho(d)
    rho.rename("rho").to_csv(ROOT / "results" / "office_rho.csv")

    B = h5(d)
    out["H5"] = {"bust_ratio": B, "pass": bool(B[0] >= 1.5 and B[1] > 1)}

    # fixed robustness checks
    rob = {}
    dc = prepare(load("U_conf"))
    rob["confidence_only_R"] = fast_ratio_boot(dc)
    for part in ("max", "min"):
        x = prepare(raw, f"E_gfs_{part}")
        rob[f"R_{part}"] = fast_ratio_boot(x)
    rob["R_2010_2017"] = fast_ratio_boot(d[d.year <= 2017])
    rob["R_2018_2025"] = fast_ratio_boot(d[d.year >= 2018])
    out["robustness"] = rob

    voids = []
    if not out["K2"]["pass"] or not out["K3"]["pass"]:
        voids.append("H1-H5 void (K2 or K3 failed)")
    if not out["K1"]["pass"]:
        voids.append("H1 and H5 void (K1 failed)")
    out["voids"] = voids
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "confirmatory.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps(out, indent=2, default=float))


if __name__ == "__main__":
    main()
