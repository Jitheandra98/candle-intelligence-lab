# v0.2 research integrity report (rebuild on code v0.3.1, 2026-12-02)

**Process:** every data and experiment artifact was rebuilt under the reviewed corrections into **new** folders. v0.1
is untouched.

| | Location |
|---|---|
| Primary data | `data/processed_v02` (strict 100 % coverage) |
| Primary results | `experiments/results_v02` |
| 80 % sensitivity data | `data/processed_v02_cov080` |
| 80 % sensitivity results | `experiments/results_v02_cov080` (E000b, E001–E010 re-run) |
| Freeze record | `V02_REBUILD_MANIFEST.md` + `data/metadata/v02_manifest.json` (code, input, specification and calendar hashes; policies; assumed costs) |
| Dependency map | `V02_DEPENDENCY_MAP.csv` |
| Table-by-table comparison | `experiments/results_v02/COMPARISON_v01_v02.md`, `experiments/results_v02_cov080/COMPARISON_v02_vs_cov080.md` |
| Selection bias | `experiments/results_v02/EXCLUSION_STATS.md` |
| Dependence | `CONTROL_DEPENDENCE_REPORT.md` |
| Integration | `P0B_IMPLEMENTATION_REPORT.md` |
| Calendar | `CME_CALENDAR_SPEC.md` (v2 freeze section below) |

**Kinds of evidence.** Kept separate throughout:
- **Software tests:** 107 pass (`pytest tests proposals/p0b`).
- **Research evidence:** the re-run experiments below.
- **Assumed costs:** all costs are COSTS.md assumptions, not measured.
- **Verified no-trade minutes:** none exist. There is no independent trade source, so every missing minute is
  `missing_unknown`.

## 1. Software defects corrected (v0.1 → v0.3.1)
| # | Defect | Fix |
|---|---|---|
| 1 | GC roll steps | Back-adjusted (M2) |
| 2 | Interpreter future leak | As-of event views |
| 3 | DST repeated-hour merge (latent) | Grouping by UTC bin |
| 4 | Event scans through gaps | `censored_gap` |
| 5 | Single global cost | `CostConfig`, per instrument |
| 6 | HTF bars from incomplete windows; count-based completeness | Timestamp-set check with the calendar |
| 7 | Logistic MLE without safeguards (separation produced finite nonsense) | Safeguarded `logit_fit` |
| 8 | Verdict logic scattered and partly inconsistent | `decide()` exists (not yet applied retroactively) |
| 9 | Wilder ATR/DMI seeded with the first value | SMA seed, as Pine |
| 10 | Path features computed on partial bars, by arrival order | Minute offsets, strict |
| 11 | Control-sampler look-ahead (found and fixed in phase 1, A2) | Kept fixed; guarded by a test |
| 12 | Calendar v1 | Spot break wrong → v2 continuous; GC holiday hours unverified → v2 `unknown_calendar` |

## 2. Data populations: what the policies exclude (selection bias, measured)
| Data | Policy | Base 5m bars excluded | 1h HTF complete | data_hole | unknown_calendar |
|---|---|---|---|---|---|
| GC 5m | strict 1.0 (primary) | 0.76 % | 92.2 % | 4.6 % | 3.2 % |
| GC 5m | 0.8 | 0.12 % | 96.0 % | 0.8 % | 3.2 % |
| GC 5m | run3 | 0.02 % | 96.6 % | 0.2 % | 3.2 % |
| Spot 5m | strict 1.0 (primary) | 0.96 % | 90.6 % | 6.4 % | 3.0 % |
| Spot 5m | 0.8 | 0.23 % | 95.0 % | 2.0 % | 3.0 % |
| Spot 5m | run3 | 0.10 % | 95.9 % | 1.1 % | 3.0 % |

- **The 0.9 policy is identical to strict on 5m bars**, because 0.9 × 5 = 4.5 still requires all 5 minutes. It
  matters only for 15m bars.
- **The strict policy removes quiet market.** On GC it excludes **3.7 % of the lowest-volume quintile** of 5m bars
  and about 0 % of the other quintiles; **1.7 % of Asia-session bars** against 0.01 % of NY bars. Strict and 80 %
  are therefore **different populations**, and both are reported.
- **unknown_calendar** for GC is now every holiday-affected date (v2 ruling: hours unverified).

## 3. Results: v0.1 against v0.2 (primary) against v0.2 at 80 % coverage
**No result moved from "fail" or "not validated" to "pass". No passing result failed.**

| Experiment | v0.1 | v0.2 strict | v0.2 80 % | What changed and why |
|---|---|---|---|---|
| **Fast candle → bigger 10-bar range** (E003, speed top − bottom decile) | DISC +0.131 (t 10.4), CONF +0.163 (t 8.4), ROB t 8.6: PASS | +0.132 (t 10.5), +0.159 (t 8.3), ROB t 8.6: **PASS** | +0.131 (t 10.4), +0.162 (t 8.4): **PASS** | Essentially identical. Its inputs (speed percentile, seasonal scale, 10-bar range) are not touched by the corrections |
| Fast candle: independent reproduction (R1) | DISC +0.188 (t 15.4) … 27/27 cells | **identical** (independent code; agreement with v0.2 features 100 % on 1,029,628 bars) | n/a | Unchanged |
| Fast candle in M5 (other markets) | spot 5m t 17.3, 15m t 13.8, GC t 12.3, silver t 18.8 | spot 5m t 17.3, 15m 13.8, GC 12.3, silver 18.8 | n/a | Unchanged |
| Practical value (M2 over M1) | +2.2–2.6 % MSE | identical | n/a | Unchanged |
| Swing-level breaks vs outward placebo (E000b, swing lows) | P(acc) DISC t 6.7, CONF t 3.3: confirmed | DISC t 7.1, CONF t 3.5: confirmed | similar | Slightly stronger with censoring. Still historical and decaying (independent R2: ROB t 1.3) |
| Swing highs (E000b) | not confirmed (CONF t 1.3) | not confirmed (CONF t 1.1) | similar | Unchanged |
| Liquidity reversal vs placebo (E000b c) | no cell t ≥ 3 | no cell t ≥ 3 (swing highs t 2.98) | similar | Unchanged |
| E000 (flawed pre-registered placebo) | swing cells t 55–68 | t 59–73, same verdicts | n/a | Bigger t from censoring plus re-attempts. The design flaw is unchanged (documented) |
| E001 wicks by location | all NO EFFECT | all NO EFFECT (max change in t 0.98) | all NO EFFECT | None |
| E002 sweep × displacement | interaction t +0.48 / −0.36 | no interaction (t < 1) | no interaction | None |
| E004, E005, E006, E007 | NO EFFECT / not validated / artifact | same verdicts (max change in t ≤ 1.0) | same | None |
| E003 speed → **direction** | REJECTED (sign flipped: CONF +0.005) | **OBSERVED, NOT VALIDATED** (CONF −0.011, t −0.43) | REJECTED (CONF +0.011) | ⚠ Label change only. The confirmation effect is about 0 either way (\|t\| < 0.5) and its sign flips with tiny data differences. Not a finding |
| E003 path efficiency → range | OBSERVED (CONF t 1.4) | OBSERVED (CONF t 0.8) | **NO EFFECT** (DISC t 1.8) | ⚠ Weakens with strict paths and drops out at 80 %. Not a finding |
| E009 NR7 cells | LOW rejected; MID no effect; HIGH observed | LOW rejected; **MID rejected** (DISC t 3.18, CONF −6.64); **HIGH no effect** (t −2.79) | same as v0.2 strict | ⚠ Discovery t crossed the threshold of 3 in each direction (2.94 → 3.18; −3.03 → −2.79). All are non-passes |
| E009 engulfing, mid-activity cell | OBSERVED (DISC t −3.40) | OBSERVED (t −3.28) | **NO EFFECT** (t −2.82) | ⚠ Sensitive to the coverage policy. Never validated |
| E008 sequences | 0 of 512 survive | 0 survive | n/a | Unchanged (reviewed as presentation-only) |
| E010 path vs geometry | no direction gain; range gain 0.1 % | same | same | None |
| GC volume V2–V9 | V5 and V6 pass, both then explained by bar size | same (V5 t 7.2 / 6.5; V6 t 16.5 / 14.4); stress tests same (V6 controlled slope −0.39 / −0.46) | n/a | None |
| Costs | as before | same to rounding | n/a | ATR seed only |

## 4. What is established, what remains open
- **Still the only validated finding:** fast candles are followed by bigger moves. It survives v0.2, the 80 %
  population, the independent re-implementation, the day/session block bootstraps (CONTROL_DEPENDENCE_REPORT) and
  four markets. It is magnitude, not direction, and its practical value is +2–3 % forecast accuracy beyond recent
  volatility.
- **Historical only:** swing-low breaks are cleaner than outward placebo, decaying to about 0 in 2023–26.
- **Inconclusive or label-unstable:** E003 speed → direction, path efficiency → range, the NR7 cells and engulfing
  mid-activity. All sit near the t = 3 discovery threshold, and their labels move with small data changes. None
  validated.
- **New exploratory notes (not findings, test only on data after 2026-12-02):**
  - H-V1 "effort without result" (phase 2);
  - pooled full-body-expansion mean reversion of −0.05 ATR (CONTROL_DEPENDENCE_REPORT), far below costs.

## 5. Unresolved issues
1. **No independent no-trade source.** Strict coverage keeps excluding quiet market (section 2). A provider with
   explicit zero-trade minutes, or tick data, would let `no_trade_verified` be used.
2. **GC holiday hours are unverified.** They need CME's product-specific holiday notices (URL, publication date,
   effective date, timezone, SHA-256).
3. **Causal after-event control-exclusion sensitivity** (CONTROL_DEPENDENCE_REPORT) has not been run yet.
4. **`decide()` has not been applied retroactively.** Historical verdicts above come from each script's original
   rules, so v0.1 and v0.2 are comparable like for like. A re-decision pass under `prereg-2026-12-02-v1` would be a
   separate, versioned step.
5. **No clean historical holdout.** The first truly unseen data is GC after 2026-12-02 (not yet exported).
6. **Sensitivity coverage:** 0.9 is identical to strict at 5m; run3 was measured for exclusions only, not re-run
   through the experiments.

## 6. Reproduce
```
python -m pytest tests proposals/p0b -q                                        # 107 passed
CI_DATA_ROOT=$PWD/data/processed_v02 CI_COVERAGE_POLICY=1.0 python scripts/build_datasets.py all
scripts/rerun_v02.sh $PWD/data/processed_v02 $PWD/experiments/results_v02 full
CI_DATA_ROOT=$PWD/data/processed_v02_cov080 CI_COVERAGE_POLICY=0.8 python scripts/build_datasets.py gc   # then: spot
scripts/rerun_v02.sh $PWD/data/processed_v02_cov080 $PWD/experiments/results_v02_cov080 sensitivity
python scripts/compare_v01_v02.py experiments/results experiments/results_v02 experiments/results_v02/COMPARISON_v01_v02.md
CI_DATA_ROOT=$PWD/data/processed_v02 CI_RESULTS_DIR=$PWD/experiments/results_v02 python scripts/exclusion_stats.py
CI_DATA_ROOT=$PWD/data/processed_v02 CI_RESULTS_DIR=$PWD/experiments/results_v02 python scripts/control_dependence.py
python scripts/freeze_manifest.py
```
