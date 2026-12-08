# VOLATILITY_PLAN changelog

Source of each change: the reviewer's review ("R") or my own clarification ("C").

## v2.3 → v2.4 (after the 7D-R review, 2026-12-02)
| # | Change | Reason | Changes hypothesis? | Changes decision rule? |
|---|---|---|---|---|
| 47 | Reviewer option (b): L = 10 sessions added for H ≥ 20 (`block_lengths_for`); H = 10 unchanged | R | No | **Yes** (H ≥ 20 more conservative) |
| 48 | Max-p and union-CI documented as two separate conservative safeguards, not an exact inversion pair. Tests: same observations and estimand in both procedures; row-count weighting of unequal sessions; the union lower bound drives the decision | R | No | No |
| 49 | Validation design frozen and hashed before running (`VOL_VALIDATION_DESIGN_v24.json`). Seven scenarios, tolerance unchanged; Clopper–Pearson CIs, rejection counts, coverage CIs, invalid replicate / dataset / batch counts reported; power separate | R | No | No |
| 50 | Result: all seven scenarios pass. H = 20 and H = 60 remain inferential (pre-declared consequence) | — | No | No |

## v2.2 → v2.3 (synthetic validation, before review, 2026-12-02)
| # | Change | Reason | Changes hypothesis? | Changes decision rule? |
|---|---|---|---|---|
| 44 | Validation simulator bug found and fixed: it forced each sample mean to equal the effect, so the null was degenerate (p = 1 always, 0 % false positives). The null now holds in the population; a guard column (sd of Ĝ under the null) was added | C | No | No |
| 45 | **Batch cluster-t added** (CR1 over non-overlapping batches of L sessions, t with B−1 df). Per L: p = max(bootstrap, cluster-t); CI = union of the two | C: the valid simulation showed the bootstrap alone rejecting 7.9 % of nulls under heavy overlap (B) and 6.0 % with 60 sessions (D) | No | **Yes** (more conservative) |
| 46 | Residual: B (H = 60, strong persistence) still 6.6 % (coverage 0.936), marginally outside tolerance. Only VP-7 H = 60 (informational) is affected. Remedy left to the reviewer | C | No | Pending |

## v2.1 → v2.2 (after the 7D review, 2026-12-02)
| # | Change | Reason | Changes hypothesis? | Changes decision rule? |
|---|---|---|---|---|
| 35 | **p-value corrected:** the v2.1 sign-share of uncentred G* is withdrawn. Centred block bootstrap: null = G* − Ĝ; p = (1 + #\|G*−Ĝ\| ≥ \|Ĝ\|)/(1 + B_valid), capped at 1 | R (critical) | No | **Yes** |
| 36 | CI changed from percentile to **basic** (reverse-percentile), which inverts the same centred statistic; percentile reported for reference | C (coherence with 35) | No | Yes |
| 37 | Bootstrap mechanics frozen: K = ceil(S/L) starts, circular wrap, concatenation in draw order, first S kept; session-level resampling of paired d_i (same draws for both models); empty sessions contribute 0 rows | R | No | No (made exact) |
| 38 | Invalid replicates (0 rows) → NaN, excluded and counted; > 1 % for any L → INVALID verdict | R | No | **Yes** |
| 39 | Synthetic validation: 51 unit tests + VOL_INFERENCE_VALIDATION.md (false-positive rates under dependent overlapping nulls, power, coverage) | R | No | No |
| 40 | Absent-slot rule: exact slot only, no substitution or interpolation, ≥ 10 valid, fall-back duplicates excluded (test) | R | No | No |
| 41 | `floor_report` (below / clipped / zero) replaces floor_share; floor applied only to the listed ratios | R | No | No (reporting) |
| 42 | `exclusion_report`: per reason, non-exclusive and first-reason counts and shares, by dataset and period | R | No | No (reporting) |
| 43 | Superseded helpers removed from code (day_block_bootstrap, primary_verdict, bootstrap_p) so they cannot be used | C | No | No |

## v2 → v2.1 (after the 7C review, 2026-12-02)
| # | Change | Reason | Changes hypothesis? | Changes decision rule? |
|---|---|---|---|---|
| 27 | Lagged-baseline fix **approved** by the reviewer; scope statement added ("incremental forecasting value of current-candle speed, not speed in every condition") | R | No | No |
| 28 | Time policy: America/New_York local wall time for every dataset; trading day 18:00 → 18:00; sessions and opens in New York local; DST: spring-forward slots absent, fall-back second hour excluded (dst_dup); "London" window fixed in New York time (≈ 3 weeks a year 1 h off London local, accepted) | R(A) | No | Yes (dst_dup rows excluded explicitly) |
| 29 | Dependence: circular moving-block bootstrap over scheduled sessions, L = 1, 2, 5 sessions, seed 20261202 + L; decision uses the most conservative L (min CI lower, max p). Replaces "1-day primary, 2-session sensitivity" | R(B) | No | **Yes** (stricter) |
| 30 | VP-1/VP-2 inference written exactly: paired d_i, G, RI, per-L percentile CI, p_L, p_max, BH within CONF and within ROB, PASS conditions (`volspec.paired_inference`, `primary_decision`) | R(C) | No | Yes (made exact) |
| 31 | Seasonal slot: granularity = one per bar (mtd ÷ bar minutes) in New York wall time; only completed prior days; missing and duplicate rules restated | R(D) | No | No |
| 32 | Floor share (`floor_share`) reported for the target and every predictor before any VP result | R(D) | No | No (reporting) |
| 33 | Forward: G_dev = MSE_B1 − MSE_S1 from `paired_inference` (GCONF); forward half-width = halfwidth_max of the same estimator → identical units | R(E) | No | Yes (made exact) |
| 34 | 11 new software tests (blocks, paired inference, empty sessions, off-calendar rejection, BH within period, floor, DST, units) | R | No | No |

## v1 → v2 (after the 7B review, 2026-12-02)
| # | Change | Reason | Changes hypothesis? | Changes decision rule? |
|---|---|---|---|---|
| 16 | Target fixed as the high–low **envelope** of rows t+1..t+H; code `volspec.target` + tests | R1 (target ambiguity) | No | No (definition) |
| 17 | Validity: a single missing bar invalidates the window (was: span ≤ (H−1)·bar + 60 min); purge at period boundaries; GC rolls and unknown_calendar | R4 | No | **Yes** (stricter eligibility) |
| 18 | **Baselines lagged:** f_act_lag (t−12..t−1), f_atr_lag (ATR to t−1), HAR terms end at t−1; **f_rng removed from B1** | C, found while freezing formulas: f_spd = f_rng + f_atr_lag exactly, and HAR-1 = f_spd, so the v1 S1/S2 would add nothing by construction. **Needs reviewer approval** | It sharpens the question to "speed beyond information known one bar earlier"; the research question is unchanged | **Yes** (model membership) |
| 19 | Exact feature formulas, dummy coding (references), warm-up, eligibility; machine-readable `vol_spec_v2.json` generated from code | R2 | No | No |
| 20 | Design table: datasets, timeframes, horizons, periods; MGC noted as having no development dataset | R3 | No | No |
| 21 | Primary BH family = exactly {VP-1, VP-2} on spot_xau_5m, H = 10, applied within CONF and ROB; bootstrap p defined | R3 | No | **Yes** (made exact) |
| 22 | VP-3 formulas (G, RI, NR, R̂), improvement direction, CI construction, no multiplicity (gate) | R5 | No | No (formulas made exact) |
| 23 | VP-5 exact cells, k = 8 and k = 6, individually Bonferroni-adjusted; underpowered → INCONCLUSIVE; item rules | R6 | No | **Yes** |
| 24 | VP-4 rule restated for 4 robustness datasets (≥ 3 same sign, ≥ 2 CI > 0); VP-6 needs ≥ 3 eligible years; VP-7 informational | C | No | Yes (minor) |
| 25 | Forward: dev_gain = absolute G (B1 − S1), y_10, gc_5m, GDISC-fit, GCONF-scored; ≤ 0 → NOT_ELIGIBLE; half-width-only check at 60; at 120 → evaluate or INCONCLUSIVE; seed and reps fixed | R7 | No | **Yes** (made exact) |
| 26 | Bootstrap seed changed 0 → 20261202 (fixed before any run) | C | No | No |

## v0 → v1 (after the 7A review)
| # | Change | Reason | Changes hypothesis? | Changes decision rule? |
|---|---|---|---|---|
| 1 | Research question stated as primary (vs B1) and secondary (vs HAR, B2) | R: baseline hierarchy | No (same questions, ordered) | No |
| 2 | Explicit tiers; tier 3 cannot rescue tier 1; VP-3 only for a tier-1 pass | R | No | **Yes:** prevents subgroup rescue (stricter) |
| 3 | Target defined exactly: range over bars t+1..t+H, normalised by the 20-day same-slot median from earlier days only (≥ 10 days), log with 0.02 floor; windows in bars; validity rule; GC roll and unknown_calendar exclusions | R: target / leakage | No | No (definition, not rule) |
| 4 | HAR windows defined as bars (1, 12, 288 for 5m; 96 for 15m) | R: bars vs clock | No | No |
| 5 | The draft's f_bar renamed f_spd, defined as log(R/seas) (R1's variable); relation to E003's rr_pct stated | C | No | No |
| 6 | Overlapping targets handled by day-block bootstrap (1-day primary, 2-session sensitivity); no iid SE as the decision statistic | R | No | No (the draft already said day bootstrap; now exact) |
| 7 | Leakage tests required before reading results | R / C | No | **Yes:** INVALID if they fail |
| 8 | VP-3: the universal 0.10-pt threshold removed. Normalised median-AE reduction (÷ DISC median range) with a CI ≥ 1 % floor + relative MSE ≥ 2 %, both labelled provisional; per-dataset justification table; native units descriptive only | R | No | **Yes:** threshold replaced |
| 9 | Uncertainty intervals for MSE and median-AE improvements | R | No | Yes (CI lower bound used) |
| 10 | Subgroup minimum n (2,000 rows and 100 days), INCONCLUSIVE below; harm via Bonferroni CI | R: VP-5 sensitivity | No | **Yes** |
| 11 | VP-6 year minimum of 50 trading days | C | No | Yes (minor) |
| 12 | VP-9 removed from this plan (completed separately in 7B Part A) | R: keep questions separate | No | No |
| 13 | Forward: complete sessions under the frozen calendar only; coefficients frozen; no interim inspection; blind precision rule at 60 sessions with one pre-set extension to 120, α split 0.025 / 0.025 | R | No | **Yes:** adds precision / power rule |
| 14 | Forward datasets: GC 5m primary, MGC reported separately, never pooled | C (holdout holds GC/MGC, not spot) | No | Yes (dataset named) |
| 15 | Draft open questions removed (answered: B1 primary, B2 secondary; 60-day gate kept as a minimum) | R | No | No |
