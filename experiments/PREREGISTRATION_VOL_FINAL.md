# VOLATILITY_PLAN pre-registration: v2.4 for review (vol-spec-v2.4), 2026-12-02

- **Status:** revised after the reviewer's 7B and 7C reviews.
  - The lagged-baseline fix (§0) was **approved** in the 7C review.
  - **Not frozen; nothing run** (software tests only).
- **Scope statement:** this experiment tests the **incremental forecasting value of current-candle speed** over
  information available one bar earlier plus time of day. It does **not** test whether speed independently predicts
  volatility in every market condition.
- **Single source of truth:**
  - `src/ci/volspec.py` (formulas and rules as code);
  - `experiments/vol_spec_v2.json` (machine-readable, generated from the code);
  - `tests/test_volspec.py` (30 tests).
- **Companions:** VOLATILITY_DATA_AND_LEAKAGE_SPEC.md, VOLATILITY_STATISTICAL_ANALYSIS_PLAN.md,
  VOLATILITY_PLAN_CHANGELOG.md.

## 0. A change that needs reviewer approval (found while freezing the formulas)
- **As approved, B1 contained "current bar range / ATR" (f_rng) and ATR / seasonal.** Speed is f_spd = ln(R_t/seas_t).
  - With ATR through t−1: f_rng = ln(R_t/ATR_{t−1}) and f_atr_lag = ln(ATR_{t−1}/seas_t), so
    **f_spd = f_rng + f_atr_lag exactly** (when no 0.02 floor binds).
  - A B1 containing both already contains speed, and S1 − B1 would be zero by construction. The test
    `test_v1_b1_with_f_rng_would_make_s1_identical` shows a gain of 0 to 1e−10.
  - With ATR through t (as approved), the identity is only approximate, so VP-1 would test a small nonlinearity, not
    the research question.
  - **Likewise the draft's HAR "1-bar" term equalled speed exactly.**
- **Proposed v2 fix (no feature added, none tuned):**
  - all baseline terms are **lagged** to end at t−1;
  - **current-bar information enters only through f_spd**;
  - f_rng is excluded from every model.
  - The question becomes exactly: does the current bar's speed add information beyond what was known one bar earlier
    (recent activity, ATR, HAR) plus time of day?
- If the reviewer prefers another resolution, nothing has been run, so it can be changed before freezing.

## 1. Questions (future high–low range magnitude only; never direction)
- **Primary:** does candle speed add incremental information about future range beyond lagged recent activity, lagged
  ATR and time-of-day context (B1)?
- **Secondary:** does it add information beyond a lagged HAR baseline (B2)?

## 2. Frozen design table
| Item | Value |
|---|---|
| Datasets | Primary **spot_xau_5m**; robustness spot_xau_15m, gc_5m, gc_15m, spot_xag_5m (`data/processed_v02`, strict coverage, complete bars). **MGC: no development dataset exists** → forward holdout only, reported separately |
| Timeframes | 5-minute and 15-minute bars |
| Horizons H (rows) | 5, 10, **20**, 60; **primary H = 10** |
| Target | range_H(t) = max(high[t+1..t+H]) − min(low[t+1..t+H]) (**high–low envelope of the window**); y_H = ln(max(range_H / (H·seas_t), 0.02)) |
| Periods | Spot: fit DISC (< 2020), score CONF (2020 → 2023-06) and ROB (2023-07 → 2026-09-24). GC: fit GDISC (≤ 2025-06-30), score GCONF (→ 2026-09-24); GSEEN descriptive only |
| Models | B0 = slot; **B1** = slot + f_act_lag + f_atr_lag + f_tod; **S1** = B1 + f_spd; **B2** = slot + f_har_a/b/c (lagged; 1/12/288 rows for 5m, 1/4/96 for 15m) + f_tod; **S2** = B2 + f_spd |
| Fitting | OLS with intercept on fit-period eligible rows; no regularisation, hyperparameters or selection; every model scored on identical rows |
| Primary family | {VP-1: S1 vs B1, VP-2: S2 vs B2} × spot_xau_5m × H = 10 = **2 tests**, BH q = 0.10 within CONF and within ROB |
| Time | All datasets in **America/New_York local wall time**. Trading day = 18:00 → 18:00 local. Sessions fixed in New York local time. Fall-back repeated hour excluded (dst_dup). Spring-forward hour simply absent (data spec §0) |
| Inference | **Paired** loss differential on identical rows. G = mean[(y−ŷ_B)² − (y−ŷ_S)²]. Circular moving-block bootstrap over scheduled sessions with block lengths **1, 2 and 5 sessions (H < 20; plus 10 for H ≥ 20)** (2,000 reps, seed 20261202 + L). **Per L: p = max(centred-bootstrap p, batch cluster-t p); CI = union of the basic bootstrap CI and the cluster-t CI** (null = G* − Ĝ; CR1 over batches of L sessions; capped at 1). These are separate conservative safeguards, not an exact inversion pair. Invalid replicates over 1 % → INVALID. Decision uses the most conservative L (minimum CI lower bound, maximum p). Validated on dependent synthetic nulls (VOL_INFERENCE_VALIDATION.md) |
| Decision | PASS iff, in **both** CONF and ROB: min-over-L 95 % CI lower bound of G > 0, **and** BH-significant on max-over-L p, and n rules met (`volspec.primary_decision`) |
| Secondary families | VP-4 (4 datasets), VP-5 (session k = 8, volatility-tercile k = 6), VP-6 (years), VP-7 (3 horizons), VP-8 (dual control); see the analysis plan |
| Practical (VP-3) | Only after a tier-1 PASS: RI ≥ 2 % **and** normalised median-AE reduction CI lower ≥ 1 %, in CONF and ROB (provisional) |
| Overall | `volspec.overall`: tier 3 can block, never rescue |

## 3. Integrity
- **Before any VP-1–VP-8 run:**
  - reviewer approval;
  - a freeze manifest with hashes of this file, the companions, volspec.py, the JSON and the tests;
  - a ledger entry;
  - all tests passing;
  - an independent check that the experiment script imports volspec and contains no formula of its own.
- New results folder `experiments/results_vol_v2/`. `check_result_table` before writes.
- **Forbidden after results are visible:** feature selection, tuning, model membership, thresholds, horizons,
  datasets.

## 4. Forward evaluation (single; sealed holdout)
- **First session:** lab trading day 2026-12-04. Only complete sessions under the frozen calendar count (no partial or
  unknown_calendar sessions).
- **Datasets:** GC 5m primary; MGC 5m separately, never pooled.
- **Frozen before opening:** coefficients, f_slot and code (all from GDISC).
- **dev_gain** G_dev = MSE_B1 − MSE_S1 on y_10, gc_5m, GDISC-fitted, scored on GCONF, computed by
  `volspec.paired_inference`. If ≤ 0 → NOT_ELIGIBLE (no forward evaluation).
  - The forward half-width is `halfwidth_max` of the **same estimator** on the forward sample, so both are absolute MSE
    gains in squared-log units.
- **Precision rule:**
  - At 60 complete sessions the script outputs **only** the forward `halfwidth_max` (maximum over block lengths 1, 2
    and 5; 2,000 reps; seed 20261202 + L).
  - If the half-width ≤ dev_gain → evaluate once at α = 0.025 two-sided. Otherwise wait to 120 sessions and repeat:
    evaluate at α = 0.025 if precise enough, else **INCONCLUSIVE**.
  - Only these two looks exist; no discretionary extension (`volspec.forward_precision_rule`).
- No interim outcome inspection. No early stopping on performance.
