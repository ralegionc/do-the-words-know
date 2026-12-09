# Do the Words Know?

**When a National Weather Service forecaster writes "confidence is low", does tomorrow's forecast actually go wrong more often?**

Every NWS forecast office publishes an Area Forecast Discussion several times a day: a plain-English note on
the reasoning behind the forecast. Forecasters often say how sure they are ("tricky forecast", "models in good
agreement", "lots of uncertainty"). This project joins 16 years of those notes from 115 offices to what
actually happened the next day, and asks whether the words carry information.

![Numbers vs words](figures/numbers_vs_words.png)

## Answer

**Barely.** Days whose discussions use the most uncertainty language have next-day temperature guidance errors
only **2% larger** than days with the least. Sorting the same days by plain model disagreement (GFS vs NAM)
separates them by **40%**. Phrases built on the word "confidence" carry no signal at all. The pre-registered
hypotheses all fall short of their bars, and by the registered rules they are void anyway, because one
alignment check (K3) failed.

## What was tested

Everything below was [pre-registered](PREREGISTRATION.md) before any text was joined to any error. The
lexicon was tuned only on 2008 text and frozen before the confirmatory run; every step is in [LOG.md](LOG.md).

* **Text.** The last AFD each office issued between 17:00 and 23:59 UTC each day, 2008 to 2025 (761,632
  discussions). Only near-term sections are scored (aviation, marine, fire, long-term and similar sections are
  dropped). Score U = uncertainty phrases minus confidence phrases per 1,000 words
  ([lexicon](config/lexicon.yaml)).
* **Target.** Tomorrow's official high and low (NWS climate reports) at one station per office, against the
  12Z GFS MOS forecast. NBM (2021 to 2025) as a second guidance.
* **Comparison.** Within each office and calendar month, days are split into fifths by U. Main statistic: mean
  error in the most uncertain fifth divided by the least uncertain fifth.
* **Confirmatory period** 2010 to 2025: 657,195 office-days, 115 offices.

| | Result | Bar | Verdict |
|---|---|---|---|
| H1 the words know | ratio 1.019 (95% CI 1.013 to 1.026) | 1.10 | fail |
| H2 beyond model spread and yesterday's miss | implied ratio 1.005 | 1.05 | fail |
| H2b same, NBM era | implied ratio 1.004 | 1.05 | fail |
| H3 official forecast too (137,384 sampled days) | ratio 1.027 (1.014 to 1.040) | 1.10 | fail |
| H4 offices differ | permutation p = 0.001 | p < 0.05 | pass |
| H5 busts flagged in advance | ratio 1.07 | 1.5 | fail |
| K1 placebo (last year's words) | 1.0065 | under a third of H1's excess | pass, barely |
| K2 words track model spread | rho 0.018 | above 0 | pass, but tiny |
| K3 hindsight words after busts | 1.14 (1.06 to 1.21) | 1.5 | **fail, voids H1 to H5** |
| K4 coverage | 115 of 115 offices | 90 | pass |
| K5 lexicon precision (250 hits read) | uncertainty 1.00, confidence 0.94 | 0.80 | pass |

## Why K3 failed (exploratory)

K3 asked whether "warmer than forecast"-type phrases appear more after big misses, as a check that dates are
lined up. They do (ratio 1.14), but not enough to reach 1.5. Two diagnostics say the alignment is fine and the
instrument was weak:

* Hindsight phrases are rare (about 2.4% of discussions) and almost as common after calm days (2.1%). They are
  as common the day *before* a bust as after it, so they track unsettled spells, not admissions.
* The lag profile below puts the weak word signal exactly on the days whose discussions cover the forecast day,
  and it vanishes for discussions written after that day began.

![Lag profile](figures/lag_profile.png)

## Whose words know? (exploratory)

H4 passed: offices do differ more than chance. But the differences are small. The median office correlation is
0.013 and the best is 0.06 (Raleigh, San Angelo, Lubbock). Desert Southwest offices (Las Vegas, Phoenix, Reno,
Flagstaff) run slightly backwards.

![Honesty map](figures/honesty_map.png)

## Other exploratory findings

* Restricting the score to sentences about temperature does not help (ratio 1.01). Only about 10% of
  discussions use uncertainty language in a temperature sentence; those days have errors 3.8% larger.
* Forecasters beat raw GFS MOS by 0.27 F on average (2.62 vs 2.89 F, the H3 known-answer check), and by
  slightly more on the most uncertain days (0.30 vs 0.28 F).
* The signal is in tomorrow's high (ratio 1.036), not the low (1.003).
* The relation between U fifth and error is flat or slightly U-shaped: confident-sounding days are not calmer.

## Limits

* One verification station per office, chosen by an outcome-blind rule that often picked a smaller town than
  the office's main city. Office-day errors are therefore noisy.
* Much of the uncertainty language is about rain, storms or later days, not tomorrow's temperature. A
  precipitation target might tell a different story; that was not tested.
* A lexicon is a blunt instrument. The six confidence-phrase misses in K5 were all negations it does not catch.

## Run it

```
pip install pandas pyarrow numpy scipy requests pyyaml matplotlib cartopy pytest
set PYTHONPATH=src
python -m dwk.fetch_text AFD 2008-01-01 2026-01-02
python -m dwk.stations
python -m dwk.fetch_numbers
python -m dwk.fetch_text PFM 2016-01-01 2025-12-31 --every 3
python -m dwk.score_all
python -m dwk.k5_sample
python -m dwk.panel
python -m dwk.analyze
python -m dwk.explore
python -m dwk.h3
python -m dwk.figures
pytest
```

All data comes from the Iowa Environmental Mesonet's public archive of NWS text products, MOS and climate
reports. The downloaders pace themselves and resume where they stopped. The tests include known-answer checks
on synthetic data (a planted effect is recovered, a null is not rejected, fixed-effects regression recovers a
slope, the permutation test finds planted heterogeneity only).
