# Log

## 2026-12-07

* Idea 1 of the NLP pitch. Checked IEM endpoints with format samples only (AFD, PFM, GFS/NAM/NBM MOS, CLI).
  Archive: AFD and PFM from about 2004 and 2008; GFS and NAM MOS 12Z runs available; NBS 4 runs a day with `xnd`.
  IEM returns empty bodies when hit quickly; the downloader paces requests and retries.
* One multi-PIL AFD request covers all offices for a day window (about 1.5 MB, 2 s). MOS needs one request per
  station-year (about 3.2 MB GFS, 5 MB NBS).
* Wrote PREREGISTRATION.md and config/lexicon.yaml before downloading outcome data.

### Pilot lexicon review (2008 text only, 35,513 AFDs, no errors joined)

* Most phrases read as forecast uncertainty. `uncertain*` dominates (3,436 hits), then `challenge*` (1,520),
  `difficult` (1,300), `tricky` (1,053).
* Changed for precision, as the registration allows for pilot text:
  * bare `difficult` dropped: often physical ("more difficult to generate showers"). Kept `difficult forecast/call`
    and `difficult to foresee/determine/forecast/know/discern/predict`.
  * bare `challenge/challenging` replaced by forecast-challenge phrasings.
  * bare `run-to-run` dropped: also appears in confident text ("better run-to-run consistency"). Added
    `run-to-run inconsistency/variability/changes` and `poor/little/lack of/low consistency`.
  * "models are NOT in good agreement" was counted as confidence. `good agreement` now has negation lookbehinds,
    and `not/little/poor/lack of (good) agreement` and `do not agree` were added to `low`.
* Analysis code tested on synthetic data (planted effect recovered, null not rejected, FE regression recovers
  slope, H4 permutation detects planted heterogeneity only).

### 2026-12-08 station picker

* First run was cut by my own 25-minute shell timeout (not an error in the rule). Added a cache of MOS checks and
  reran without a limit; MOS and CLI downloads chain after it.
* Most CLI stations appear on all 48 sample dates, so the registered alphabetical tie-break decides. It often picks
  a smaller station than the office's main city (DMX -> KALO Waterloo, BOX -> KBDL Hartford, BTV -> K1V4
  St. Johnsbury). That is the registered, outcome-blind rule, so it stays; noted as a limit.
* 115 of 116 offices got a station. MQT dropped by rule: its only CLI station KMQT has no GFS MOS on the check dates.
* CLI "M" missing values broke the parquet write; CLI values now stored as text and converted in panel.py.
* NAM MOS uses 999 for missing (spread hit 456 at KABQ). Temperatures outside -80..140 F now set missing. Test added.
* KABQ check (errors only, no text): GFS MAE 2.41 F, NBM 1.84 F, no missing years.

### K5 lexicon precision (read 2026-12-08, no error data)

* 250 hits from 400 random confirmatory days (seed 20261207); judged "expresses confidence about this office's
  forecast". low 150/150 = 1.00, high 94/100 = 0.94. K5 passes.
* All six high misses are negations the lookbehinds miss: "least confident", "not 100 percent confident",
  "not to confident", "not as confident", "too far out to have high confidence", "without higher confidence".
  Lexicon stays frozen; this noise works against finding an effect.
* Note on validity, not precision: many low hits concern precipitation, convection or later days, not
  tomorrow's temperature. That also dilutes the score against a temperature target.
* MOS CSV sometimes prints midnight as a bare date; parsing now uses format='mixed' (earlier files would have errored, not mis-parsed). Resumed.

## 2026-12-08 confirmatory run (results/confirmatory.json)

* Panel: 738,779 office-days with GFS error (412 > 20 F, 84 > 30 F; kept as registered). 657,195 confirmatory
  office-days with text and error, 115 offices.
* H1 R = 1.019 (1.013-1.026), fails 1.10. H2 implied 1.005, fails 1.05. H2b 1.004, fails. H4 passes (p 0.001).
  H5 1.07, fails 1.5. K1 passes by a hair (placebo 1.0065 vs bar 1.0065). K2 passes (rho 0.018). K3 fails
  (1.14, bar 1.5). K4 passes.
* Registered verdict: H1-H5 void because K3 failed. Without the void, only H4 would pass.
* Robustness: confidence-only score R 1.00 (no signal); max errors 1.036, min errors 1.003; both halves ~1.02.
* Next (exploratory, labelled): lag profile to test alignment, hindsight by day, temperature-sentence score.

## 2026-12-08 exploratory (results/exploratory.json, labelled exploratory)

* Lag profile: R about 1.02 for discussions written 1 to 3 days before the forecast day, 1.00 for those written on
  or after it. The signal sits where the text covers the target day, so dates are aligned; K3 failed because
  hindsight phrases are rare (2.4%) and nearly as common after calm days (2.1%) and before busts.
* Temperature-sentence score: R 1.011; flagged days (about 10%) errors 3.8% larger.
* Spread fifths for contrast: 1.40 (1.37 to 1.42) vs words 1.02.
* Office rho median 0.013, max 0.059 (RAH, SJT, LUB, DDC); 26 offices > 2 SE, 5 < -2 SE; desert Southwest negative.
* Figures: numbers_vs_words.png (hero), honesty_map.png, lag_profile.png. Cartopy data cached on D:.

## 2026-12-08 H3 (results/h3.json)

* PFM every third day 2016-2025, matched within 25 km: 137,384 office-days, 115 offices (98.5% afternoon Min/Max rows).
* Known answer passes: official error 2.62 F vs GFS MOS 2.89 F on the same days.
* H3 R_official 1.027 (1.014 to 1.040), fails 1.10 (and void with the rest by K3). MOS on the same days 1.030.
* Exploratory: forecaster gain over MOS 0.275 F in the least uncertain fifth, 0.295 F in the most.
