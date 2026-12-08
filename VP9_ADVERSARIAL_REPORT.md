# VP-9: completing E003's adversarial checklist (Milestone 7B Part A), 2026-12-02

- **Spec:** `experiments/VP9_SPEC.md`, frozen and hashed before the run.
- **Code:** `experiments/vp9_e003_adversarial.py`.
- **Data:** `data/processed_v02` spot_xau_5m, E003's primary control rule.
- **Outputs:** `experiments/results_vp9/` and `VP9_RESULT_TABLE.csv` (52 rows).
- **Reproduction first:** inside VP-9, the original E003 statistic came out exactly as stored: DISC +0.1321
  [0.1075, 0.1567] t 10.52 (n 127,097); CONF +0.1586 t 8.34 (n 56,268); ROB +0.1746 t 8.64 (n 55,452).
- CIs are effect ± 1.96 × day-clustered SE (not bootstrap intervals).

## Item results
| # | Item | Result | Rule | Verdict |
|---|---|---|---|---|
| 1 | Month (12 cells, periods pooled) | All 12 positive; smallest May +0.074 t 7.7, largest April +0.230 t 3.7; every cell n ≥ 18,006 | ≥ 10/12 positive | **PASS** |
| 2 | Session | Asia +0.175 t 10.6; London +0.096 t 9.5; NY +0.119 t 15.0; other +0.157 t 16.9 | 4/4 positive | **PASS** |
| 3 | Regime (activity tercile frozen on DISC) | Low +0.086 t 28.3; mid +0.071 t 32.6; high +0.285 t 21.6 | 3/3 positive | **PASS** |
| 4 | GC contract month | **Not run: STOP** (ambiguity A1: E003 is a spot test; the GC data has no contract identifiers) | — | **awaiting reviewer** |
| 5 | One-bar delay (window t+2..t+11) | DISC +0.108 t 8.55; CONF +0.144 t 7.55; ROB +0.159 t 7.75 (82–91 % of the original) | > 0 and t ≥ 2 in each period | **PASS** |
| 6 | Drop best year (2026, largest per-year effect +0.295) | DISC and CONF unchanged (2026 is outside them); ROB +0.140 t 10.31 | same | **PASS** (weak test, see limitation 2) |
| 7 | Drop best 5 % of events (top-decile residuals, deterministic order) | DISC +0.052 t 17.7; CONF +0.068 t 10.2; ROB +0.091 t 13.3 | same | **PASS** |
| — | Cost (2×, one-tick worse fill) | — | — | **Not applicable, not passed**: magnitude outcome; the pre-registered magnitude pass bar has no cost item |
| — | Drift removed | — | — | **Not applicable, not passed**: a high–low range is invariant to a constant drift |

- **Supplementary (non-deciding):** a two-sided 5 % trim, also dropping the bottom arm's lowest residuals, gives DISC
  +0.031 t 10.5, CONF +0.048 t 7.3, ROB +0.072 t 10.6.

## Limitations
1. **The effect is concentrated in extreme outcomes.** Dropping the top 5 % of fast-candle residuals removes about
   60 % of the effect (DISC 0.132 → 0.052; ROB 0.175 → 0.091). The direction survives everywhere with large t.
   - Most of the average "bigger range after a fast candle" comes from a minority of very large follow-on ranges.
   - This matters for any practical use (VOLATILITY_PLAN VP-3) and must be stated with the finding.
2. **Drop-best-year removed 2026**, a partial ROB-only year. The rule (largest pooled per-year effect) was frozen in
   advance and is applied as written, but it leaves DISC and CONF untouched.
   - For information only (not run as a test): the second-largest year is 2020 (+0.291) and the smallest is 2017
     (+0.048). Every one of the 15 years is positive.
3. **Year, other markets and the parameter grid** (from M5/R1) used related statistics, not the exact decile
   difference (ambiguity A4). They were not re-run, by instruction.
4. **Regime cells are unbalanced by construction:** fast bars are mostly high-activity bars (high-activity top arm
   102,760 vs bottom 5,108). All cells are far above the n ≥ 30 floor.

## No rule was changed
- E003's definition, outcome, deciles, controls, seeds, thresholds, BH rule and decide() rules version are unchanged.
- No result from VP-9 was inspected before the spec was hashed. The frozen files were verified unchanged immediately
  before the run.

## Addendum after the 7B review (2026-12-02)
**Reviewer ruling A1 = option (c):**
- GC contract month stays **NOT RUN / NOT VERIFIED**.
- Detected roll segments are not verified contract months.
- **E003 remains officially INCONCLUSIVE.** No retrospective change to the decision rule.

**Per-period subgroup tables** (requested). Script `experiments/vp9_period_cells.py`, same residuals and test.
Outputs:
- `experiments/results_vp9/VP9_PERIOD_CELLS.csv`: every month, session and regime cell in each of DISC, CONF and ROB,
  with n, effect, CI, t and p;
- `VP9_PERIOD_CELLS_SUMMARY.csv`.

The frozen VP9_SPEC pooled the cells across periods. This table is **additional** evidence. It is shown under the
strict per-period reading the reviewer asked for:

| Item | DISC | CONF | ROB |
|---|---|---|---|
| Month (need ≥ 10/12 positive) | 12/12 positive, all t ≥ 2.26 | 12/12 positive; **10/12 with t ≥ 2**: April +0.009 [−0.011, 0.028] t 0.88; October +0.017 [−0.010, 0.044] t 1.22 | 12/12 positive, all t ≥ 2.02 |
| Session (need 4/4) | 4/4, min t 5.70 | 4/4, min t 4.20 | 4/4, min t 4.99 |
| Regime (need 3/3) | 3/3, min t 14.8 | 3/3, min t 11.2 | 3/3, min t 11.3 |

- **The frozen cell rule (sign) is met in every period.**
- If a cell were additionally required to reach t ≥ 2, CONF month would still meet the ≥ 10/12 rule (10/12).
- The smallest cells:
  - month CONF: top arm 1,685 / bottom arm 1,276;
  - month ROB: bottom arm 875;
  - regime ROB: bottom arm 834.

**Labels the reviewer required:**
- **Drop best year is a LIMITED test.** The selected year 2026 lies only in ROB, so DISC and CONF are unchanged. It
  is not equivalent to removing a dominant year from each period.
- **Removing the top 5 % of events reduces the DISC effect from +0.132 to +0.052** (CONF 0.159 → 0.068,
  ROB 0.175 → 0.091).
  - The relationship survives, but much of its average size comes from unusually large follow-on ranges.
  - It must not be described as a uniform effect in ordinary conditions.

**Status:** INCONCLUSIVE. This is a promising volatility-magnitude relationship with incomplete adversarial
validation. No directional edge.
