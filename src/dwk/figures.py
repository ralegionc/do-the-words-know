"""Figures (dark theme). Writes figures/*.png.

1. numbers_vs_words.png  error by fifth of model spread vs fifth of uncertainty words
2. honesty_map.png        per-office Spearman rho (words vs error) across CONUS
3. lag_profile.png        R using words written on days around the forecast day
"""
from __future__ import annotations

import json

import cartopy
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

from .analyze import fifths, load, prepare
from .common import DATA, ROOT

cartopy.config["data_dir"] = "D:/Useful/.cache/cartopy"
import cartopy.crs as ccrs  # noqa: E402
import cartopy.feature as cfeature  # noqa: E402

SURF, PAGE, INK, INK2, GRID, AXIS = "#191919", "#0b0b0b", "#efefef", "#9c9c9c", "#303030", "#474747"
BLUE, ORANGE, RED, MID = "#338ced", "#e76624", "#eb6263", "#383838"
FIG = ROOT / "figures"


def style(ax):
    ax.set_facecolor(SURF)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=10)
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def fifth_curve(d: pd.DataFrame, fcol: str, n: int = 300, seed: int = 1):
    """Mean normE per fifth with office-bootstrap 95% CI."""
    s = d.groupby(["office", fcol]).normE.agg(["sum", "count"]).unstack(fcol).fillna(0)
    sums, cnts = s["sum"].values, s["count"].values
    est = sums.sum(0) / cnts.sum(0)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(len(s), np.ones(len(s)) / len(s), size=n)
    boots = (w @ sums) / (w @ cnts)
    return est, np.percentile(boots, 2.5, 0), np.percentile(boots, 97.5, 0)


def fig_numbers_vs_words(d: pd.DataFrame) -> None:
    x = d[d.S.notna()].copy()
    x["fs"] = fifths(x, "S")
    fig, ax = plt.subplots(figsize=(8, 5.2), facecolor=PAGE)
    style(ax)
    q = np.arange(1, 6)
    for col, color, label in (("fs", BLUE, "Sorted by model spread (GFS vs NAM)"),
                              ("fifth", ORANGE, "Sorted by forecasters' uncertainty words")):
        est, lo, hi = fifth_curve(x, col)
        ax.fill_between(q, lo, hi, color=color, alpha=0.25, lw=0)
        ax.plot(q, est, color=color, lw=2, marker="o", ms=8, mec=SURF, mew=2)
        ax.annotate(label, (5, est[-1]), xytext=(10, 0), textcoords="offset points", va="center",
                    color=INK, fontsize=10)
        ax.annotate(f"{est[-1] / est[0]:.2f}x", (5, est[-1]), xytext=(0, 12), textcoords="offset points",
                    ha="center", color=INK2, fontsize=9)
    ax.axhline(1, color=AXIS, lw=1)
    ax.set_xticks(q, ["1\nleast", "2", "3", "4", "5\nmost"])
    ax.set_xlim(0.7, 5.3)
    ax.set_xlabel("Fifth of office-days (within office and month)", color=INK2)
    ax.set_ylabel("Next-day MOS temperature error\n(1 = office-month average)", color=INK2)
    fig.suptitle("The numbers know when tomorrow's forecast will miss. The words barely do.",
                 color=INK, fontsize=13, x=0.03, ha="left", y=0.97)
    ax.set_title("115 NWS offices, 657,195 office-days, 2010-2025. Bands: 95% office bootstrap.",
                 color=INK2, fontsize=9.5, loc="left")
    fig.subplots_adjust(left=0.12, right=0.62, top=0.86, bottom=0.16)
    fig.savefig(FIG / "numbers_vs_words.png", dpi=200, facecolor=PAGE)
    plt.close(fig)


def fig_honesty_map(d: pd.DataFrame) -> None:
    rho = pd.read_csv(ROOT / "results" / "office_rho.csv", index_col=0).rho
    st = pd.read_csv(DATA / "stations.csv").set_index("wfo")
    n = d.groupby("office").size()
    df = st.join(rho).join(n.rename("n")).dropna(subset=["rho"])
    df["sig"] = df.rho.abs() > 2 / np.sqrt(df.n - 3)
    cmap = LinearSegmentedColormap.from_list("div", [RED, MID, BLUE])
    lim = float(np.ceil(df.rho.abs().max() * 100) / 100)
    norm = TwoSlopeNorm(0, -lim, lim)
    proj = ccrs.AlbersEqualArea(central_longitude=-96, standard_parallels=(29.5, 45.5))
    fig = plt.figure(figsize=(11, 7), facecolor=PAGE)
    ax = fig.add_axes([0.02, 0.08, 0.96, 0.8], projection=proj)
    ax.set_facecolor(PAGE)
    ax.set_extent([-121, -72, 23.5, 50], ccrs.PlateCarree())
    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor=SURF, edgecolor="none")
    ax.add_feature(cfeature.STATES.with_scale("50m"), edgecolor=GRID, lw=0.6, facecolor="none")
    ax.add_feature(cfeature.COASTLINE.with_scale("50m"), edgecolor=AXIS, lw=0.6)
    ax.spines["geo"].set_visible(False)
    tr = ccrs.PlateCarree()
    ax.scatter(df.lon, df.lat, c=df.rho, cmap=cmap, norm=norm, s=90, transform=tr,
               edgecolor=np.where(df.sig, INK, SURF), linewidth=np.where(df.sig, 1.4, 1.0), zorder=3)
    for o in list(df.rho.nlargest(4).index) + list(df.rho.nsmallest(4).index):
        r = df.loc[o]
        ax.annotate(f"{o} {r.rho:+.3f}", (r.lon, r.lat), xycoords=tr._as_mpl_transform(ax), xytext=(7, 5),
                    textcoords="offset points", color=INK, fontsize=8.5)
    cax = fig.add_axes([0.30, 0.06, 0.40, 0.02])
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cb.ax.tick_params(colors=INK2, labelsize=9)
    cb.set_label("Spearman rho, uncertainty words vs next-day error (white ring: |rho| > 2 SE)", color=INK2,
                 fontsize=9)
    fig.text(0.03, 0.95, "Whose words know? A sliver of signal in most offices; the desert Southwest runs backwards.", color=INK,
             fontsize=14)
    fig.text(0.03, 0.915, "Each dot is a forecast office's verification station. Median rho 0.013, best 0.06. Exploratory: "
             "H4 passed but all verdicts are void (K3).", color=INK2, fontsize=10)
    fig.savefig(FIG / "honesty_map.png", dpi=200, facecolor=PAGE)
    plt.close(fig)


def fig_lag() -> None:
    ex = json.loads((ROOT / "results" / "exploratory.json").read_text())["lag_profile_R"]
    k = np.array(sorted(int(i) for i in ex))
    rel = k - 1  # AFD date d+k vs target day d+1
    est = np.array([ex[str(i)][0] for i in k])
    lo = np.array([ex[str(i)][1] for i in k])
    hi = np.array([ex[str(i)][2] for i in k])
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=PAGE)
    style(ax)
    ax.axhline(1, color=AXIS, lw=1)
    ax.vlines(rel, lo, hi, color=ORANGE, lw=2)
    ax.plot(rel, est, "o", color=ORANGE, ms=9, mec=SURF, mew=2)
    ax.axvspan(-0.5, 2.5, color=GRID, alpha=0.5, lw=0)
    i = list(rel).index(-1)
    ax.text(-1, lo[i] - 0.0012, "registered\ntiming", ha="center", va="top", color=INK2, fontsize=9)
    ax.text(1, 1.0305, "written after the\nforecast day began", ha="center", color=INK2, fontsize=9)
    ax.set_xticks(rel, [f"{r:+d}" if r else "0" for r in rel])
    ax.set_ylim(0.99, 1.035)
    ax.set_xlabel("Day the discussion was written, relative to the forecast day", color=INK2)
    ax.set_ylabel("Error ratio, most vs least\nuncertain fifth", color=INK2)
    fig.suptitle("The weak signal sits where the words talk about the forecast day, and vanishes after it",
                 color=INK, fontsize=12, x=0.03, ha="left", y=0.97)
    ax.set_title("Exploratory. Bars: 95% office bootstrap.", color=INK2, fontsize=9.5, loc="left")
    fig.subplots_adjust(left=0.14, right=0.97, top=0.85, bottom=0.15)
    fig.savefig(FIG / "lag_profile.png", dpi=200, facecolor=PAGE)
    plt.close(fig)


def main() -> None:
    FIG.mkdir(exist_ok=True)
    d = prepare(load("U"))
    fig_numbers_vs_words(d)
    fig_honesty_map(d)
    fig_lag()
    print("figures written")


if __name__ == "__main__":
    main()
