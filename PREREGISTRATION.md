# Do the Words Know? Pre-registration

Author: Anas Farooqui. Registered 2026-12-07, before any forecast-error data was downloaded or joined to text.

## Question

Every National Weather Service forecast office writes an Area Forecast Discussion (AFD) several times a day.
It explains the reasoning behind the forecast in plain English. Forecasters often say how sure they are
("confidence is low", "tricky forecast", "models in good agreement").

Do those words carry real information? When a forecaster writes that they are unsure, does the forecast
guidance actually go wrong more often the next day? And do the words know anything the numbers did not
already show, such as model disagreement and yesterday's error?

## What was seen before registering

Format samples only: a few AFDs (2008, 2009, 2015, 2024), one PFM, one month of GFS and NBM MOS for KBOS,
and one CLI report list. No text was joined to any error, and no error statistic was computed.

## Data (all public, Iowa Environmental Mesonet)

* **Text.** AFDs for the 116 CONUS forecast offices (AK, HI, PR and Guam offices excluded because the
  afternoon window below does not fit their time zones). Fetched with one request per UTC day for the
  window 17:00 to 23:59 UTC.
* **Guidance.** GFS MOS (MAV, 12Z run) and NAM MOS (MET, 12Z run), 2008 to 2025. NBM text (NBS, 13Z run),
  2021 to 2025, including its max/min standard deviation (`xnd`).
* **Truth.** Official daily high and low from the NWS climate reports (CLI) for the verification station.
* **Official forecast (H3 only).** Point Forecast Matrices (PFM) from the same afternoon window, on every
  third day (date ordinal mod 3 = 0), 2016 to 2025.

## Units and definitions

* **Office-day.** Office *o*, date *d*. The AFD is the last AFD from *o* issued in 17:00 to 23:59 UTC on *d*.
  This is early to late afternoon local time in every CONUS zone, after the 12Z MOS is available.
* **Verification station.** One per office, chosen without looking at any values: among the office's CLI
  stations that also have GFS MOS, the station present in the CLI station list on the most of 48 sample
  dates (1st of each month in 2012, 2016, 2020, 2024). Ties broken alphabetically.
* **Target.** Local date *d*+1. Max = CLI high of *d*+1. Min = CLI low of *d*+1.
  MOS max = the `n_x` value valid 00Z *d*+2 from the 12Z run on *d*; MOS min = the `n_x` value valid 12Z *d*+1.
* **Error E.** E = (|MOS max - CLI high| + |MOS min - CLI low|) / 2, in deg F, for GFS MOS (primary) and NBM.
* **Spread S.** S = (|MAV max - MET max| + |MAV min - MET min|) / 2 (GFS vs NAM disagreement).
  NBM era: S_nbm = mean of the two `xnd` values.
* **Lagged error.** E_lag = E for target date *d*-1 (forecast from the 12Z run of *d*-2). Fully observed
  when the AFD on *d* is written.
* **Normalised error.** normE = E / mean(E over the same office and calendar month, all confirmatory years).

## Text score

* **Near-term text.** The AFD is split into sections at lines starting with "." followed by a capital
  letter. Sections whose header starts with LONG TERM, EXTENDED, AVIATION, MARINE, FIRE WEATHER, HYDROLOGY,
  CLIMATE, PRELIMINARY POINT, TIDES, BEACH, RIP CURRENT, EQUIPMENT, or contains WATCHES/WARNINGS are
  dropped. Everything else is kept (SYNOPSIS, NEAR TERM, SHORT TERM, DISCUSSION, UPDATE, KEY MESSAGES,
  PREV DISCUSSION and so on). An AFD with no headers is used whole.
* **Lexicon.** `config/lexicon.yaml`, committed with this file. Three lists: `low` (uncertainty phrases),
  `high` (confidence phrases), `hindsight` (used only for K3).
* **Score.** U = 1000 x (hits_low - hits_high) / words in near-term text. U_z = U standardised within
  office (mean and SD over the office's confirmatory days).
* **Quintiles.** Within each office x calendar-month cell, days are ranked by U_z (ties broken by a seeded
  random draw, seed 20261207) and split into fifths. "Top" = most uncertain fifth, "bottom" = least.

Pilot years 2008 and 2009 may be used to fix parsing and to add or remove lexicon phrases for precision
(text only, never joined to errors). The lexicon and code freeze before any confirmatory join, and the
freeze is recorded in LOG.md with a commit hash. Confirmatory years: 2010 to 2025.

## Hypotheses

**H1 (the words know).** Mean normE on top-fifth days divided by mean normE on bottom-fifth days,
R = mean(normE | top) / mean(normE | bottom), GFS MOS, is at least 1.10, and its 95% office-cluster
bootstrap CI (2,000 draws) excludes 1.

**H2 (beyond the numbers).** In OLS
log(E + 1) ~ U_z + log(S + 1) + log(E_lag + 1) + office x month fixed effects + year fixed effects,
with office-clustered standard errors, the U_z coefficient is positive with a 95% CI above 0, and the implied
top-vs-bottom-fifth ratio exp(beta x (median U_z of top - median U_z of bottom)) is at least 1.05.
**H2b.** The same holds in the NBM era (2021 to 2025) with NBM error and S_nbm in place of GFS error and S.

**H3 (the official forecast too).** R computed with the official PFM forecast error in place of MOS error,
on the PFM sample days, is at least 1.10 with CI excluding 1.

**H4 (offices differ).** Per-office Spearman rho between U_z and normE varies across offices more than
chance: the observed variance of rho exceeds the 95th percentile of its variance over 1,000 permutations
that shuffle U_z within office x month cells.

**H5 (busts).** A bust is a day with normE in the office's top 5%. P(bust | top fifth) / P(bust | bottom
fifth) is at least 1.5, with CI excluding 1.

## Checks that can void verdicts

* **K1 placebo date.** Recompute R using the office's U_z from *d*-365 in place of *d*. Fails if
  R_placebo - 1 > (R - 1) / 3 and its CI excludes 1. Failure voids H1 and H5.
* **K2 spread control.** Spearman rho(U_z, S) after removing office x month means is positive with CI
  excluding 0. Failure means the score does not even track model disagreement and voids H1 to H5.
* **K3 hindsight alignment.** Share of office-days whose AFD on *d*+1 or *d*+2 contains a hindsight phrase,
  when the GFS error for target *d* is in the office's top 5%, divided by the same share when it is below the
  office median, is at least 1.5 with CI excluding 1. Failure means dates or stations are misaligned and voids
  H1 to H5.
* **K4 coverage.** At least 90 offices with at least 2,000 complete office-days in 2010 to 2025. Failure is
  reported as underpowered; verdicts stand but are labelled.
* **K5 lexicon precision.** 150 random `low` hits and 100 random `high` hits from confirmatory text, read
  without error data, judged as "expresses confidence about this office's weather forecast" or not.
  Precision at least 0.80 for each list. Failure voids H1 to H5 (results become exploratory).

## Fixed robustness checks (reported, do not change verdicts)

* Explicit-confidence-only score (only phrases containing "confiden").
* Max and min errors separately.
* First half (2010 to 2017) vs second half (2018 to 2025).

## Exploratory (labelled as such)

* Honesty map: per-office rho on a CONUS map.
* Which topics carry the signal (clouds, fog, precipitation type, timing, convection, fronts).
* Text model: TF-IDF ridge trained on 2010 to 2017, tested on 2018 to 2025.
* Change after the 2023 Key Messages format.

## Known limits

* One verification station per office, so office-day errors are noisy.
* The CLI low is the calendar-day low, which can differ from the overnight MOS min period.
* Forecasters see the MOS before writing. H2 is the test of whether the words add anything to it.
