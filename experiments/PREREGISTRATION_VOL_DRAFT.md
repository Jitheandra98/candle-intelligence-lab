# VOLATILITY_PLAN pre-registration: **DRAFT v0 (not frozen, nothing run)**, 2026-12-02

- **Status:** draft for review. No test in this document has been run. It is frozen only after reviewer approval and
  after the v0.3.3 official-record rebuild is reviewed. Freezing = SHA-256 recorded in the manifest and the ledger.
- **Data:** development data only (`data/processed_v02`; spot XAU 5m/15m, GC 5m/15m, silver 5m; periods DISC
  2012–2019, CONF 2020 → 2023-06, ROB 2023-07 → 2026-09-24).
- **Forward holdout:** evaluated **once**, at the end, under §6.
- **No direction anywhere:** every target is unsigned (range or volatility).

## 1. The question
- E003 established one fact: **a fast bar** (bar range relative to its slot's seasonal range, top decile) **is
  followed by a larger 10-bar range** than slow bars.
- The plan asks whether that fact is **incremental, stable and useful**. It does not assume the answer is yes.

## 2. Definitions (all causal: known at the close of the decision bar t)
| Name | Definition |
|---|---|
| Target `y_H` | log( range of bars t+1..t+H / (H × seasonal_t) ), H ∈ {5, 10, 20, 60}. **Primary H = 10.** seasonal_t = median bar range of the same 30-min slot over the previous 20 trading days (`anatomy.seasonal_stats`, as in E003) |
| `f_slot` | Slot mean of y_H, fitted on DISC only |
| `f_bar` | log(R_t / seasonal_t), this bar's speed (the E003 variable) |
| `f_rng` | log(R_t / ATR14_{t−1}), this bar's range relative to recent ATR |
| `f_act` | log(mean R over the last 12 bars / mean seasonal over the same bars) |
| `f_atr` | log(ATR14_t / seasonal_t), Wilder RMA |
| `f_har` | HAR terms: log mean R/seasonal over the last 1, 12 (1 h) and 288 (1 day, 5m) bars |
| `f_tod` | Session dummies (Asia / London / NY / other) + minutes to the next session open (bucketed by 30 min) |

## 3. Baselines and models (fitted on DISC only; evaluated on CONF and ROB)
| Model | Features | Role |
|---|---|---|
| B0 | f_slot | time-of-day baseline |
| **B1 (primary baseline)** | f_slot + f_act + f_atr + f_rng + f_tod | "everything known except speed": recent volatility, ATR, candle range, time of day |
| B2 | f_slot + f_har + f_tod | simple historical-volatility (HAR) baseline |
| S1 | B1 + f_bar | adds speed |
| S2 | B2 + f_bar | adds speed to HAR |

OLS on log targets; no tuning on CONF/ROB. Errors are scored on `y_H`; absolute scores are also converted to points
(§4 VP-3).

## 4. Tests (one family; BH q = 0.10 across the primary tests marked P)
| ID | Question (reviewer's list) | Statistic | Pass rule (fixed now) |
|---|---|---|---|
| VP-1 (P) | Does speed add beyond recent volatility, ATR, candle range and time of day? | MSE gain S1 vs B1 at H = 10, day-block bootstrap (1-day and 2-session blocks) | Gain > 0 with the 95 % CI excluding 0 in **CONF and ROB** |
| VP-2 (P) | Beyond a simple historical-volatility baseline? | MSE gain S2 vs B2, H = 10 | Same |
| VP-3 | How much, in absolute terms? | Relative MSE gain (%), and median absolute error of the predicted 10-bar range in **price points** for B1 vs S1 | Reported. "Practically useful" only if the median absolute error falls by ≥ 0.10 pt on spot 5m **and** the relative gain is ≥ 2 % in CONF and ROB (thresholds fixed now) |
| VP-4 | Stable across instruments and timeframes? | VP-1 repeated on spot 15m, GC 5m/15m, silver 5m (models refit on each market's DISC) | Same sign of the gain in ≥ 4 of 5; CI > 0 in ≥ 3 of 5 |
| VP-5 | Stable across sessions and volatility regimes? | VP-1 gain within session (4) and within B1-predicted volatility tercile (3) on CONF+ROB | No cell with a negative gain whose CI excludes 0; descriptive otherwise |
| VP-6 | Stable over time? | Yearly VP-1 gain, 2012–2026 (DISC years in-sample, flagged) | Gain > 0 in ≥ 80 % of out-of-sample years |
| VP-7 | Useful horizon? | VP-1 at H ∈ {5, 10, 20, 60} | Reported. A horizon is "useful" only under the VP-3 rule |
| VP-8 | Primary controls vs ctrl10 | The E003 event-vs-control effect (top − bottom decile, frange_10) under both control rules, side by side (`run_dual_control`) | Both reported. The primary rule governs; any sign difference is a warning that blocks promotion |
| VP-9 | Completing the E003 adversarial checklist (M7A_ADVERSARIAL_MAP.md items never run) | E003 by month, session, regime, GC contract month; one-bar delay (outcome window t+2..t+11); drop best year; drop best 5 % of events | Effect keeps its sign with \|t\| ≥ 2 in every item; by-month/session/regime: sign holds in ≥ 80 % of cells. **Runs only with reviewer approval** |

**Not in scope:** direction, entries, stops, sizing, strategy economics beyond VP-3's descriptive error in points.
GARCH, HMM and boosting from the old VOLATILITY_PLAN (VI-8, VI-9) are deferred until VP-1/VP-2 are known.

## 5. Integrity rules
- Every test is entered in research/IDEA_LEDGER.md before it runs.
- Code version is recorded, results go to a new folder, and `check_result_table` + `check_dual_control` run before
  any write.
- Missing fields → INVALID. Thresholds are never changed after results are seen.
- Both control rules are reported for VP-8. The primary rule stays primary.

## 6. Forward-holdout evaluation (to be frozen together with this plan; reviewer recommendations 2026-12-02)
- **Primary forward sample:** the first **complete** lab trading day, 2026-12-04 (session from 18:00 New York time on
  2026-12-03). The partial trading day 2026-12-03 is excluded from the primary evaluation.
- **Raw data:** each weekly export is immutable and hashed separately.
- **Overlaps:** **first export wins** for the primary frozen dataset. Later vendor corrections are stored separately
  and reported as revisions, never silent replacements.
- **DST:** ambiguous local timestamps are rejected unless the source resolves them unambiguously.
- **Access:** an owner-controlled encrypted APFS image (credentials never exposed to Claude); every authorised access
  logged.
- **Evaluated once:** B1, S1, B2, S2 with coefficients frozen from DISC, plus the E003 effect.
  - Pass on forward data = the VP-1 gain > 0 with a day-bootstrap CI excluding 0.
  - **Minimum sample before opening:** 60 complete trading days (≈ 13 weeks, about mid-March 2027).
  - No tuning or rule change after seeing the forward result.

## 7. Open questions for the reviewer
1. Is B1 the right "everything except speed" baseline, or should HAR (B2) be primary?
2. Are the VP-3 usefulness thresholds (≥ 0.10 pt median-error reduction and ≥ 2 % relative) acceptable?
3. Is 60 complete trading days the right minimum forward sample?
4. Approve VP-9 (completing E003's never-run adversarial items) as a pre-registered check rather than a new
   experiment?
