# Log

## 2026-12-07

* Idea 1 of the NLP pitch. Checked IEM endpoints with format samples only (AFD, PFM, GFS/NAM/NBM MOS, CLI).
  Archive: AFD and PFM from about 2004 and 2008; GFS and NAM MOS 12Z runs available; NBS 4 runs a day with `xnd`.
  IEM returns empty bodies when hit quickly; the downloader paces requests and retries.
* One multi-PIL AFD request covers all offices for a day window (about 1.5 MB, 2 s). MOS needs one request per
  station-year (about 3.2 MB GFS, 5 MB NBS).
* Wrote PREREGISTRATION.md and config/lexicon.yaml before downloading outcome data.
