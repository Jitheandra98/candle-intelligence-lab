# Volatility study: data and leakage specification (vol-spec-v2.4)

**Code of record:** `src/ci/volspec.py`. Every formula below exists there and is unit-tested in
`tests/test_volspec.py`. Arrays are aligned to the dataset's **complete-bar series ("rows")** in time order. Decision
time = the close of row t.

## 0. Time and session policy (v2.1)
| Item | Rule |
|---|---|
| Canonical timezone | **America/New_York local wall time, every dataset.** The spot lake (UTC) and the GC / silver exports are converted at load (`ci.data`) |
| Trading day | tday = calendar date of (local time + 6 h): a trading day runs 18:00 local → 18:00 local the next day (`ci.data.tday_keys`) |
| mtd | Minutes since 18:00 local wall time of the bar's open |
| Sessions (New York local) | Asia 18:00–24:00 (mtd 0–360); London 02:00–05:00 (480–660); NY 08:00–11:00 (840–1020); everything else "other" |
| Opens for minutes-to-next-open | 18:00, 02:00, 08:00 New York local; bucket = minutes ÷ 30 |
| DST boundaries | Fixed in New York wall-clock time all year. In the ≈ 3 weeks a year when US and UK DST dates differ, the "London" window is 1 h off London local time. Accepted and documented, not adjusted |
| Spring forward | Local 02:00–03:00 does not exist: those slots have no row that day. Target continuity is checked in **real elapsed time**, so no false gap appears |
| Fall back | Local 01:00–02:00 occurs twice. The second occurrence is flagged `dst_dup` and set `complete = False`, so it is never eligible, never inside a valid target window, and excluded from seasonal medians (tests `test_fall_back_repeated_hour_is_flagged_and_incomplete`, `test_eligible_rows_excludes_repeated_dst_hour`) |

## 1. Target
- **Formula:**
  - range_H(t) = **max(high[t+1..t+H]) − min(low[t+1..t+H])**: the high–low envelope of the whole future window. It is
    not the largest single bar and not a sum of bar ranges (test `test_target_is_high_low_envelope_of_window`).
  - y_H = ln(max(range_H / (H × seas_t), 0.02)).
- **Valid only if** (`volspec.target`):
  1. rows t..t+H are all complete bars;
  2. row t+j opens **exactly** j × bar-minutes after row t, for j = 1..H. A single missing bar invalidates the window,
     which excludes windows crossing session breaks, the GC 17:00–18:00 maintenance halt, weekends and data holes;
  3. row t+H is in the same period as row t (**split purge** at the DISC/CONF/ROB and GDISC/GCONF boundaries);
  4. GC: no detected roll time (`gc_rolls.csv`) in (open_t, close_{t+H}];
  5. GC: no `unknown_calendar` trading day among rows t..t+H (all CME holiday-affected dates).
- **Horizons:** H ∈ {5, 10, 20, 60} rows; primary 10.

## 2. Seasonal normaliser and slots
- **Granularity:** one slot per bar. **slot** = mtd ÷ bar minutes (integer); 5m: 0–287, 15m: 0–95. The key is the
  slot in New York local wall time, so a slot means the same wall-clock time in standard and daylight time.
- **History:** only **completed prior trading days**. Every day used is strictly earlier than the current tday; the
  current day never contributes.
- **Floor:** applied **only** where written: ln(max(ratio, 0.02)) for the target and for f_spd, f_act_lag, f_atr_lag and
  f_har_a/b/c. f_slot and f_tod have no floor.
- **Floor reporting:** `volspec.floor_report` gives n, share below the floor, share actually clipped and share exactly
  zero, for the target and every floored predictor, per dataset and period, in the run output **before** any VP
  result. It is descriptive and cannot change the model or thresholds.
- **Absent slot** (spring forward, holes): the median uses only valid, completed earlier observations of **that exact
  local-clock slot**. No adjacent slot is substituted and nothing is interpolated. Fewer than 10 → seas_t NaN → row
  ineligible. Duplicate fall-back observations are excluded (test `test_seasonal_absent_slot_not_substituted`).
- **seas_t** = median range of the same slot over the previous 20 trading days present in the data, **strictly earlier
  days only**; NaN if fewer than 10 of those days have that slot finite. A DST-duplicated slot uses its first
  occurrence (`anatomy.seasonal_stats`; test `test_seasonal_uses_only_earlier_days`).
- **Missing slots** are NaN and simply do not enter the median.
- **f_slot** = mean of y_H by slot over **fit-period** eligible rows only (`volspec.slot_means`); a slot unseen there
  makes the row ineligible.

## 3. Predictors (R_t = high_t − low_t; floor 0.02 before every log)
| Name | Formula | Uses rows |
|---|---|---|
| **f_spd** | ln(R_t / seas_t) | t (the only current-bar term) |
| f_act_lag | ln( mean R[t−12..t−1] / mean seas[t−12..t−1] ), each mean needs ≥ 6 finite | t−12..t−1 |
| f_atr_lag | ln( ATR14_{t−1} / seas_t ). ATR14 = Wilder RMA of true range (TR_i = max(h−l, \|h−c_{i−1}\|, \|l−c_{i−1}\|)), seeded with the mean of the first 14 TR | ≤ t−1 (plus seas_t, earlier days) |
| f_har_a, f_har_b, f_har_c | ln( mean(R/seas)[t−k..t−1] ), k = 1, 12, 288 rows (5m) or 1, 4, 96 (15m), ≥ 50 % finite | ≤ t−1 |
| f_tod | One-hot session (Asia 0–360, London 480–660, NY 840–1020 minutes since 18:00; reference "other") + one-hot minutes-to-next-open bucket (opens at 0, 480, 840; bucket = minutes ÷ 30; reference 0) | clock of row t (known in advance) |
| f_rng (**excluded**) | ln(R_t / ATR14_{t−1}) = f_spd − f_atr_lag exactly; would duplicate speed | — |

- HAR windows are counted in **rows**, not clock time. 288 rows ≈ 24 h of 5m rows on spot (≈ 1.04 GC trading days).
  No session or calendar assumption is encoded.
- Predictor windows may span trading-day boundaries (past information only). Target windows may not span gaps.

## 4. Eligibility and warm-up
A row is eligible iff:
- the target is valid;
- every predictor of **all five models** is finite, so every model is scored on identical rows
  (`volspec.common_rows`);
- it is not in the first 20 trading days of the dataset.

The warm-up implied:
- ≥ 10 earlier days for seas_t;
- 14 TRs for ATR;
- ≥ 144 of 288 earlier rows for f_har_c;
- ≥ 6 of 12 for f_act_lag.

## 4b. Exclusion reporting (`volspec.exclusion_report`, before any VP result)

Reported by dataset and period. For each reason: the non-exclusive count and share, and the first-reason attribution.
Reasons, in order:
1. bar t incomplete;
2. dst_dup;
3. warm-up;
4. seasonal history insufficient;
5. target window invalid, also split into missing bar, incomplete bar, period purge, GC roll and unknown_calendar;
6. predictor not finite (other).

## 5. Leakage protections (tests)
| Protection | Test |
|---|---|
| Changing rows > t never changes any predictor at t | `test_predictors_do_not_change_when_future_changes` |
| Lagged predictors ignore row t | `test_lagged_predictors_exclude_current_bar` |
| Target excludes row t | `test_target_window_excludes_bar_t` |
| Seasonal uses only earlier days | `test_seasonal_uses_only_earlier_days` |
| f_slot and OLS use fit rows only | `test_slot_means_fit_only_on_fit_rows`, `test_model_fitting_uses_fit_rows_only` |
| Split purge, missing bar, incomplete bar, roll, unknown calendar, end of data | six target tests |
| Model membership in code = JSON; only S1/S2 contain f_spd; no f_rng | `test_model_membership_matches_json_and_only_candidates_have_speed` |

- **Overlapping targets:** consecutive y_10 share 9 of 10 rows, and the longest window (60 rows = 5 h on 5m, 15 h on
  15m) can reach into the next session.
  - All uncertainty comes from the **circular moving-block bootstrap over scheduled sessions** with blocks of 1, 2 and
    5 sessions (plus 10 for H ≥ 20). The decision uses the most conservative (statistical analysis plan §2).
  - No iid standard error is a decision statistic.
- **Forward holdout:** development loaders refuse its folder and truncate at 2026-12-03T00:00Z (`ci.holdout_guard`).
