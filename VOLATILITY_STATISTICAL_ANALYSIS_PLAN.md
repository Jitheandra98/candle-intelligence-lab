# Volatility study: statistical analysis plan (vol-spec-v2.4)

**Code of record:** `src/ci/volspec.py`; machine-readable: `experiments/vol_spec_v2.json`.

## 1. Tiers (a lower tier never rescues a higher one: `volspec.overall`)
| Tier | Tests | Role |
|---|---|---|
| 1. Primary | **VP-1** S1 vs B1, **VP-2** S2 vs B2; spot_xau_5m; H = 10 | Incremental information |
| 2. Practical | VP-3 | Assessed only for a tier-1 PASS |
| 3. Robustness / characterisation | VP-4 datasets, VP-5 subgroups, VP-6 years, VP-7 horizons, VP-8 dual control | Can block, never create |

**Overall labels:**
- NOT VALIDATED (primary FAIL / INCONCLUSIVE);
- PRIMARY PASS, ROBUSTNESS FAILED;
- PRIMARY PASS, ROBUSTNESS INCOMPLETE;
- VALIDATED (incremental vs B1, or vs B1 and B2).

## 2. Statistics (all computed on scoring-period eligible rows; models fitted on the fit period, never refit)
| Quantity | Formula | Improvement direction |
|---|---|---|
| MSE gain G | MSE_base − MSE_cand on y_H | G > 0 |
| Relative improvement RI | G / MSE_base | RI > 0 |
| Native prediction | R̂ = exp(ŷ) × H × seas_t | — |
| Normalised median-AE reduction NR | ( median\|R̂_base − range_H\| − median\|R̂_cand − range_H\| ) / D, where D = fit-period median range_H of that dataset and H | NR > 0 |
| Dependence / CI | Circular moving-block bootstrap over the **ordered scheduled sessions** of the scoring period. **Block lengths L = 1, 2, 5 sessions for H < 20; L = 1, 2, 5, 10 for H ≥ 20** (`volspec.block_lengths_for`; H = 10 unchanged). K = ceil(S/L) block starts uniform on 0..S−1; block = (start + j) mod S, j = 0..L−1 (circular wrap). Blocks are concatenated in draw order and the **first S indices kept** (last block truncated). Each sampled session contributes all its rows with their paired d_i (both models resampled together). Empty sessions contribute 0 rows. Models are not refit. 2,000 reps; seed 20261202 + L. **CI = basic (reverse-percentile) 95 % interval** [2Ĝ − q.975, 2Ĝ − q.025]; the percentile interval is reported for reference | — |
| Null test p | **Centred block bootstrap:** null distribution = G* − Ĝ; p_L = (1 + #{\|G* − Ĝ\| ≥ \|Ĝ\|}) / (1 + B_valid), capped at 1 (`volspec.centered_p`); **p_max = max over L**. The v2.1 sign-share statistic is withdrawn | — |
| Second (conservative) procedure, v2.3 | **Batch cluster-t:** for each L, sessions are grouped into non-overlapping batches of L consecutive scheduled sessions (empty sessions included, empty batches dropped). Linearised scores z_b = Σ_b d − G Σ_b n; var(G) = B/(B−1) Σ z_b² / (Σ n)² (CR1); t = G/se with Student t, B−1 df (`volspec.batch_cluster_t`). Per L: **reported p = max(centred-bootstrap p, cluster-t p)** and **CI = union** of the basic bootstrap CI and the cluster-t CI. These are **two separate conservative safeguards** (maximum of p-values; union of intervals), **not an exact test/CI inversion pair**. Both use the same paired d_i aggregated by session, so the observations and the estimand G are identical (test). Sessions are weighted by row count (ratio estimator). The decision uses the union's lower bound. Fewer than 3 non-empty batches → INVALID. Every result reports invalid bootstrap replicates and cluster batch counts | — |
| Invalid replicates | A replicate whose sampled sessions hold 0 eligible rows gives G* = NaN: excluded from quantiles and p, counted and reported. If > 1 % of replicates are invalid for any L (or < 2 valid), the result is **INVALID** and the test verdict is INVALID | — |

**Why these block lengths:**
- The longest target window is 60 rows (5 h on 5m, 15 h on 15m), shorter than a session, so a window overlaps at
  most into the next session.
- 2-session blocks contain that overlap; 5-session (one trading week) blocks are a conservative check.
- 1-session blocks are kept as the reported comparison and are **not assumed sufficient**: the decision uses the most
  conservative L.

## 3. Primary decision: exact mechanics (`volspec.paired_inference`, `volspec.primary_decision`)
1. **Paired comparison:** base and candidate predictions on **identical eligible rows** of the scoring period
   (`common_rows`).
2. Loss differential d_i = (y_i − ŷ_base,i)² − (y_i − ŷ_cand,i)².
3. **Effect:** G = mean d (absolute MSE gain, squared-log units); RI = G / mean (y − ŷ_base)².
4. **Bootstrap:** for each L, G* = Σ d / Σ n over the resampled sessions; basic 95 % CI; centred two-sided p.
   Decision CI lower bound = **min over L**; decision p = **max over L**; any INVALID status → verdict INVALID.
5. **BH:** q = 0.10 on the valid p_max of {VP-1, VP-2}, applied **separately within CONF and within ROB** (family size 2 each).
6. **PASS** iff in **every** scoring period: ≥ 2,000 rows and ≥ 100 sessions, ci_lower_min > 0, and BH-significant.
   **INCONCLUSIVE** if any period fails the n rule. **FAIL** otherwise.
7. CONF and ROB are never pooled.

## 4. Practical value VP-3 (provisional thresholds)
- **Useful** iff RI ≥ 0.02 in CONF and ROB **and** the NR CI lower bound ≥ 0.01 in CONF and ROB
  (`volspec.practical_useful`). No multiplicity adjustment: it is a gate on one already-passed comparison, not a
  discovery test.
- **Native units:** median AE in points/dollars is reported descriptively per dataset, with CIs.
- **Justification per dataset:**
  - The thresholds are normalised (dimensionless), so they mean the same on every instrument and timeframe.
  - For each dataset the native equivalent (1 % × D) is computed from the fit period at freeze time and stated next
    to the dataset's tick size and assumed round-trip cost:
    - spot_xau_5m: D ≈ 2.2 pt → ≈ 0.02 pt, far below the assumed 0.35 pt cost;
    - GC: compared with the 0.10 tick; below one tick → labelled "below tick resolution".
  - These are **research detectability thresholds, not evidence of profitability.**

## 5. Tier-3 rules
| Item | Exact list | Rule |
|---|---|---|
| VP-4 datasets | spot_xau_15m, gc_5m, gc_15m, spot_xag_5m (each fitted on its own fit period; GC scored on GCONF only) | Same sign of G in ≥ 3 of 4 **and** CI lower > 0 in ≥ 2 of 4 → PASS. Any dataset failing the n rule → that dataset INCONCLUSIVE; if fewer than 3 are evaluable → item INCONCLUSIVE |
| VP-5 subgroups | Session {asia, london, ny, other} × {CONF, ROB}: **k = 8**. B1-predicted y_10 terciles (cuts frozen on DISC) × {CONF, ROB}: **k = 6** | Each cell's CI is **individually Bonferroni-adjusted** to level 1 − 0.05/k (not simultaneous bands). Cell with < 2,000 rows or < 100 days → INCONCLUSIVE. Adjusted CI upper < 0 → HARM. Item: any HARM → FAIL; else any INCONCLUSIVE → INCONCLUSIVE; else PASS (`subgroup_cell`, `subgroup_item`) |
| VP-6 years | Calendar years of CONF + ROB (2020–2026) with ≥ 50 trading days | G > 0 in ≥ ceil(0.8 k) years; fewer than 3 eligible years → INCONCLUSIVE |
| VP-7 horizons | S1 vs B1 at H = 5, 20, 60, spot_xau_5m (3 tests) | Reported with CIs and BH across the 3; usefulness per VP-3; informational, cannot block |
| VP-8 dual control | E003 statistic, primary and ctrl10 (`run_dual_control`) | Primary governs; a sign difference → FAIL (blocks) |

All tier-3 CIs use the same circular moving-block bootstrap. Their decision bound is the most conservative over L = 1, 2, 5: minimum lower bound for "CI > 0" claims, maximum upper bound for HARM (so harm must hold under every block length). Bonferroni-adjusted levels apply per item as stated.

Every FAIL in VP-4, VP-5, VP-6 or VP-8 blocks the "VALIDATED" label. INCONCLUSIVE gives "ROBUSTNESS INCOMPLETE".

## 6. Records
- Every row carries: dataset, model pair, H, period, n rows, n days, G, RI, NR, CIs, CI method and level, bootstrap p,
  BH flag, verdict, spec version, and code / data / spec hashes.
- `check_result_table` runs before writing. Output goes to `experiments/results_vol_v2/`.

## 7. Validation of the inference procedure (synthetic data only)
- **Final (v2.4):** design `VOL_VALIDATION_DESIGN_v24.json`, frozen and hashed before running.
  - Report: `VOL_INFERENCE_VALIDATION_v24.md` / `.json`. Script: `scripts/vol_inference_validation_v24.py`.
  - 1,000 exact population-null datasets per scenario; 299 bootstrap replicates.
- **Tolerance (unchanged since v2.3):** FPR ≤ 0.064 and coverage ≥ 0.936 (point estimates; Clopper–Pearson CIs
  reported).

| Scenario | Procedure | Governs | Rejected / 1,000 | FPR [95 % CI] | Coverage [95 % CI] | Result |
|---|---|---|---|---|---|---|
| A 5m-like | L 1, 2, 5 | H = 5, 10 | 51 | 0.051 [0.038, 0.067] | 0.951 [0.936, 0.964] | PASS |
| C unequal + empty | L 1, 2, 5 | H = 5, 10 | 37 | 0.037 [0.026, 0.051] | 0.965 | PASS |
| D 60 sessions | L 1, 2, 5 | H = 5, 10 | 29 | 0.029 [0.020, 0.041] | 0.971 | PASS |
| E H = 20-like | L 1, 2, 5, 10 | H = 20 | 36 | 0.036 [0.025, 0.049] | 0.965 | PASS |
| B H = 60 heavy | L 1, 2, 5, 10 | H = 60 | 35 | 0.035 [0.024, 0.048] | 0.964 | PASS |
| B-C | L 1, 2, 5, 10 | H = 60 | 38 | 0.038 [0.027, 0.052] | 0.963 | PASS |
| B-D 60 sessions | L 1, 2, 5, 10 | H = 60 | 31 | 0.031 [0.021, 0.044] | 0.969 | PASS |

- **Consequences (pre-declared):** H = 5/10 validated; H = 20 and H = 60 remain inferential.
- **Monte-Carlo variation:** scenario A gave 0.040 with the v2.3 seeds and 0.051 with the frozen v2.4 seeds, under
  an identical procedure. That is Monte-Carlo variation; the CI contains 0.05.
- **Power** is lowest for H = 60 with 60 sessions (effect 0.5 → 0.57). The procedure is conservative.
- **Limit:** control of false positives is shown only for these simulated dependence structures.
- **History:**
  - v2.1 sign-share: 0.062–0.101.
  - v2.2 bootstrap only: A 0.049, B 0.079, C 0.054, D 0.060.
  - v2.3 bootstrap + cluster-t with L 1, 2, 5: A 0.040, B 0.066 (marginal fail), C 0.045, D 0.035.
  - The first v2.2 run was invalid (degenerate simulator) and was discarded.
