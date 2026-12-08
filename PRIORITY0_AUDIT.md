# Priority-0 code audit (2026-12-02)

Scope: the four issues raised in review (interpreter leak, DST, event gaps, costs and HTF bars). No indicators,
signals, models or experiments were added.
- Code before the fixes: `archive/code_v0.1_pre_priority0/` (with SHA256SUMS.txt).
- Code after: v0.2, fingerprint in `data/metadata/code_v0.2_SHA256SUMS.txt`.
- Impact measurement (read-only): `scripts/priority0_impact.py` → `experiments/results/priority0_impact.txt`.

| Issue | Confirmed? | What was wrong in v0.1 | Did it change real results? |
|---|---|---|---|
| A. Interpreter future leak | **Yes** | `interpret()` picked attempts at bar i, then read each event's EVENTUAL `resolution`. That leaked into participant hypotheses (D), historical expectations (I), the E000b note (F) and the "needs N more bars" text, even when the event resolved after bar i. Window quantities were readable too. The expectation tables used all of 2012 → 2023-06, so a bar in 2015 saw later history | No experiment used the interpreter. Only the two demo readings (2026-10-01 21:05 and 2026-10-02 08:35) were affected |
| B. DST timestamps | **Yes, latent** | `resample()` grouped by local wall-clock (trading day, bin) and localised every bin start with `ambiguous=False`. On a fall-back night the two real 01:00 hours would be merged into one bar labelled EST; the docstring claimed otherwise. `paths.py` and `seasonal_stats` were keyed the same way | **No.** Gold (spot and GC) is closed at both DST instants (Sunday 02:00, weekend). There are 0 repeated local minutes in either 1m file, and the v0.2 rebuild of spot 5m and GC 5m is bar-for-bar identical. The README's "DST fall-back night merges two 01:00 hours" note described a theoretical case, not real data |
| C. Event gaps | **Yes** | `level_attempts` set `crosses_gap` but kept scanning through weekends, the daily 17:00–18:00 break, holidays and holes, as if the market were continuous | **Small.** 603 of 180,451 spot 5m events (0.33 %) and 91 of 38,120 GC 5m events (0.24 %) scanned through a gap. In v0.1 they were counted as failed breaks or accepted |
| D1. One global cost | **Yes** | `stats.COST_PT = 0.4` was applied to every dataset (an MGC assumption, used on spot quotes and silver) | Affects only net-of-cost columns (E001/E009 net columns, E008 cost check, M5). No directional effect passed even before costs, so no verdict depends on it |
| D2. Incomplete HTF bars | **Yes** | `context.aggregate` exposed every 15m and 1h group as a finished bar, even when base bars were missing (holes, early holiday closes) | **Small.** Incomplete groups: spot 15m 0.60 %, 1h 2.22 %; GC 15m 0.29 %, 1h 0.98 %. Excluding them changes ADX/EMA values slightly on many bars (median ADX change 0.04 spot / 0.002 GC), because indicator paths shift. The 1H bias sign (a matched-control key) changes on **0.88 %** of spot bars and **0.40 %** of GC bars |

## Do historical results have to be rebuilt?
- **Processed bars:** no. They are identical under v0.2.
- **Events and features:** yes, before any new research. Events v0.2.0 add censoring; features v0.2 use complete HTF
  bars only. The expected effect on published verdicts is small: under 0.4 % of events, under 1 % of control-key
  values. That expectation has not been verified.
- **Experiments that read events or HTF features** (E000/E000b, E001, E002, E003, E004, E005, E006, E007, E009,
  M5, phase-2 V6, interpretation tables) should be re-run on v0.2 data into **new** result files and compared with
  v0.1. The v0.1 outputs stay where they are.
- **Not done in this step**, as instructed ("stop after these corrections"). Recommended as the first step after
  review.
