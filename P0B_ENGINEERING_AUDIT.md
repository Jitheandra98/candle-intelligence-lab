# P0b engineering audit: the five open items (2026-12-02). Measured; corrections PROPOSED, not implemented

Measurement script (read-only): `scripts/p0b_audit_measure.py` → `experiments/results/p0b_audit_measure.txt`.
Code state: v0.2 (`data/metadata/code_v0.2_SHA256SUMS.txt`). Nothing below has been changed yet, as the review asked
("report proposed corrections before implementing them").

## 1. `stats.logit_cluster`: no convergence or singularity safeguards. **CONFIRMED DEFECT**
| Hard case (n = 2,000) | v0.2 behaviour |
|---|---|
| Well-posed | Correct (slope 0.59, SE 0.05) |
| Perfect separation | Returns slope 52,867, SE 1,123, t ≈ 47: a confident nonsense answer, **no warning** |
| Collinear columns | Crashes with `LinAlgError: Singular matrix` |
| Outcome all zeros | Returns intercept −51.2 with SE 0.07, **no warning** |

**Where it was used:** E005, E007, phase-2 V6 and the V6 stress test. In those runs the data were well-posed (~15k–130k
rows, both outcomes common), so the reported numbers are not suspected to be wrong. Re-running under the fixed
function will confirm.

**Proposed fix:**
- Newton steps with step-halving.
- Return a status: converged / iterations / max |step|.
- A rank check before fitting: raise a clear error naming the collinear columns.
- Separation and quasi-separation detection: fitted probabilities within 1e-8 of 0/1 for any group, or |coef| growing
  without the log-likelihood improving. In that case return NaN with `status = "separation"`, never a number.
- An outcome with one class only → raise.
- New tests: these four cases, plus a comparison with an independent fit (sklearn, no penalty) on well-posed data.

## 2. Verdict logic: not centralised, not fully matching the pre-registration. **CONFIRMED INCONSISTENCY**
- `stats.verdict()` exists but **no experiment calls it**. Each script has its own pass logic:
  - `e000_levels.py`, `e000b_levels.py`, `m3_e001_e009_e002.py`, `m4_experiments.py`: DISC t ≥ 3 (or |t| ≥ 3) and
    BH; CONF |t| ≥ 2 with the same sign.
  - m3 adds a cost check; **m4 has no cost check** (its directional tests E006/E004/E003 never reached a cost-gated
    verdict, so no published verdict depends on this).
  - `e008_sequences.py`: \|t\| ≥ 3 and BH.
  - `p2_volume.py`: \|t\| ≥ 3 and BH, then GCONF \|t\| ≥ 2.
- **Missing everywhere:** the pre-registration's item 4 (the adversarial checklist) is applied by hand in M5 and the
  phase-2 stress tests, not by code. "Beats matched control **and** placebo" is only automated for E000/E000b.

**Proposed fix:**
- One `decide(test_record, rules)` function that encodes PREREGISTRATION §Common rules: sidedness, BH family, DISC
  t threshold, CONF sign and t, a cost gate with a required `CostConfig` for directional tests, a placebo flag, and
  adversarial status.
- Verdicts become one of the pre-registered labels only. Every experiment calls it; any rule deviation must be passed
  explicitly and is written into the result file.
- Tests: a truth table over all branches.

## 3. Wilder ATR seeding: **MINOR, CONFIRMED**
- `anatomy.wilder_atr` seeds the recursion with the first bar's range. Wilder (and Pine's `ta.rma`) seed it with the
  simple mean of the first 14 true ranges.
- **Measured:** spot 5m differs by up to 18.7 % on bars 14–50, but by less than 0.1 % after bar 85. GC 5m differs
  by less than 0.1 % after bar 53. Only the first ~100 bars of each dataset (2012-01-02 / 2023-11-06) are affected.
- **Proposed fix:** use the SMA seed in anatomy and in `context.dmi`/1H ATR. Add a test against a hand-computed Wilder
  series and Pine `ta.atr` values on a short sample. Expected impact on results: none beyond the first day of data.

## 4. Incomplete 1m sub-bar groups in path features: **CONFIRMED DEFECT (small)**
| Dataset | Bars missing ≥ 1 one-minute sub-bar | Flagged `complete = False` (< 80 %) | Path features still computed on partial bars |
|---|---|---|---|
| spot 5m | 0.96 % (9,957) | 0.23 % | 94 % of them |
| GC 5m | 0.76 % (1,616) | 0.12 % | 98 % |
| spot 15m | 2.41 % (8,320) | 0.33 % | 95 % |

Two problems:
1. Path features are computed even when sub-bars are missing.
2. `paths.py` places sub-bars by **arrival order** (`cumcount`), not by **minute offset**. With a missing minute,
   time-of-high, time-of-low and the early-share split use a compressed clock.

**Proposed fix:**
- Position = minute offset inside the bar.
- Add a `p_coverage` column (n_sub / minutes).
- Set path features to NaN when coverage < 1 (the strict default), or keep them with a coverage flag; I propose
  strict.
- Affected: E010 (path information), E003 (the p_eff decile tests), phase-2 V5 stress test (`p_early_share`).

## 5. Control reuse and overlap: **NOT A DEFECT, BUT UNDER-REPORTED**
Example: E001 bullish lower-wick events, DISC, spot 5m.

| Measure | Value |
|---|---|
| Events / control draws / distinct control bars | 38,651 / 193,245 / 167,733 |
| Reuse of a control bar | mean 1.15, p99 3, max 6 |
| Events within 10 bars of the previous event (overlapping outcome windows) | **54 %** |
| Control draws whose own 10-bar window overlaps an event's window | **19.8 %** |
| Events whose control cell has fewer than 50 eligible bars | 0.01 % |

- Overlapping windows are why every test uses standard errors clustered by trading day, which absorbs within-day
  dependence.
- The 19.8 % control–event overlap dilutes effects toward zero. It cannot create false positives.
- **Important:** removing controls that sit *before* an event would reintroduce the A2 look-ahead bug. Only controls
  in the 10 bars *after* an event may be excluded, which is causal.

**Proposed fix:**
- `matched_controls` returns a diagnostics dict (reuse distribution, overlap share, thin cells), and every experiment
  report prints it.
- Optional sensitivity: exclude controls in the 10 bars after any event (causal), reported next to the main result.
- Effective sample sizes reported as distinct days and non-overlapping events (as REPRODUCTION_REPORT already does).

## Also checked, as the review asked
- **Fallback to the legacy 0.4 cost:** none. A static scan finds the value only as the named scenario
  `MGC/legacy_study013`, used explicitly in three legacy scripts. `Ctx.effect(cost=True)` raises without a
  `CostConfig`.
- **dst_dup bars and seasonal statistics:** the seasonal matrix is written only from first occurrences, so a
  duplicate never enters future same-slot windows. Duplicates are marked `complete = False`. There are 0 duplicates
  in real data.
- **HTF completeness and calendar.**
  - v0.2 completeness comes from actual observations: every base bar present and itself ≥ 80 % covered. It does not
    depend on the timestamp arriving.
  - **Gap:** there is no exchange trading calendar yet. A window cut short by a scheduled early close is marked
    incomplete, which is safe, but it is not *distinguished* from a data hole.
  - Proposal: add a CME metals calendar table (holidays and early closes, built from CME's published holiday
    schedule) and label incomplete HTF bars as `holiday_short` or `data_hole`.
  - The 80 % base-bar threshold should also become 100 % for HTF completeness (strict), with the 80 % variant kept as
    a sensitivity check.
