# Candle Intelligence Lab

A pre-registered research lab that asks one question about gold price candles: **does a candle's shape, speed,
location or sequence tell you anything about what happens next, after costs?**

Research only. Nothing here is a trading signal.

## Result in one paragraph
Across 14 years of spot gold (XAU/USD 5m, 2012–2026), with gold futures (GC, real volume), 15-minute bars and
silver as robustness checks, **no candle shape, sweep, breakout, retest or 3–4 bar sequence predicted direction**
once it had to pass discovery, a sealed confirmation period and trading costs (0 of 512 sequences survived
Benjamini–Hochberg control). **What survived is magnitude:** fast candles are followed by bigger ranges in every
year, every market and both data sources (t 8–19), and an independent re-implementation reproduced it exactly
on 1,029,628 bars. Full tables: [FINDINGS_REPORT.md](FINDINGS_REPORT.md); everything rejected:
[REJECTED_HYPOTHESES.md](REJECTED_HYPOTHESES.md).

## How it is built
| Layer | Module | What it does |
|---|---|---|
| Data | `src/ci/data.py`, `calendar.py` | Spot and GC loaders, futures roll detection and back-adjustment, CME calendar, 18:00-anchored bars, DST-safe resampling |
| Candle anatomy | `anatomy.py`, `paths.py` | Body/wick ratios, close location, ATR-normalised geometry, NR/inside/outside/engulfing, 1-minute intrabar path signatures |
| Context | `context.py` | Session and prior-day/week levels, swings, structure state, VWAP ± SD bands, built strictly causally |
| Events | `events.py` | Attempt / confirm / decision times enforced so no feature can see the future |
| Outcomes | `outcomes.py` | Forward returns, MFE/MAE, first passage and future range, stored apart from features |
| Controls | `controls.py` | Matched placebo sampler (time slot × activity tercile × trend bias), terciles frozen on discovery data |
| Statistics | `stats.py`, `logit.py`, `decide.py` | Day-clustered t-statistics, clustered logit, multiple-testing control, pre-registered pass/fail gates |
| Costs | `costs.py` | Per-instrument round-trip costs measured in ATR units |
| Holdout | `holdout_guard.py`, `holdout_tools/` | A forward holdout sealed by hash on 2026-12-03 that the code refuses to open early |

Experiments `E000`–`E010` live in `experiments/`, each run from a spec written before its result
(`experiments/PREREGISTRATION.md` plus dated amendments).

## Research integrity
- Every audit round, fix and version is documented: `PRIORITY0_AUDIT.md`, `P0B_ENGINEERING_AUDIT.md`,
  `V033_RESEARCH_INTEGRITY_REPORT.md`, `VP9_ADVERSARIAL_REPORT.md`, `VERSIONS.md`.
- Claims were withdrawn in writing when they failed. A "clean forward" result was retracted after an audit found that
  the period had already been inspected (`DATA_AUDIT.md`).

## Tests
`pytest tests` runs the suite: **145 tests pass with the data lake present**. The market data is not included
(several GB, vendor licences), so on a fresh clone **122 pass and 23 are reported as skipped** ("market data not
present"); `tests/conftest.py` only skips for a missing file under `data/`, so any other error still fails.
GitHub Actions runs this on every push.

## Stack
Python 3.11 · pandas · NumPy · SciPy · scikit-learn · PyArrow · pytest

---
© 2026 Jitheandra Subramaniam. All rights reserved. Shared for viewing as part of a portfolio; no licence is granted
for reuse.
