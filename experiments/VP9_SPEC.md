# VP-9 specification: completing E003's adversarial checklist

- **Frozen:** 2026-12-02, before any VP-9 code ran. SHA-256 recorded in `experiments/results_vp9/VP9_MANIFEST.json`.
- **Approval:** reviewer, Milestone 7B Part A.
- **Scope:** only the never-run items listed in M7A_ADVERSARIAL_MAP.md.
- **Unchanged:** E003's event definition, outcome, controls, eligibility, thresholds and multiple-testing rule.

## The frozen E003 statistic (`experiments/m4_experiments.py`, lines 195–225; reused, not re-implemented)
1. **Directional bars:** `dirbar = (dir != 0) & ~flat`.
2. **Speed deciles:** `rr_pct` deciles with cut points from DISC directional bars (`np.nanquantile(..., 0.1..0.9)`).
3. **Arms:** top decile q = 9 and bottom decile q = 0, in a period p, with `C.valid` (valid_20 & complete bar).
4. **Per-bar residual:** frange_10(bar) − mean frange_10 of its 5 matched controls.
   - Controls: `matched_controls(C.keys, pos, C.valid, seed=q)`, primary rule (exclude event + 3 after).
   - Keys: slot30 × activity tercile frozen on DISC × 1H bias.
5. **Test:** `stats.diff_t(top residuals, bottom residuals)`, standard errors clustered by trading day. The original:
   DISC +0.1321, t 10.52; CONF +0.1586, t 8.34; ROB +0.1746, t 8.64; sign **positive**.
6. **Dataset:** spot_xau_5m, `data/processed_v02`.
   - Residuals are computed once per period with exactly these seeds.
   - Every item below is a **subset or transformation of these residuals**, except the one-bar delay, where the outcome
     is shifted for **both** arms and their controls.

## Items, operational definitions and pass rules
- **Source of the pass thresholds:** PREREGISTRATION_VOL_DRAFT VP-9, reviewed:
  - single items: same sign and \|t\| ≥ 2;
  - cell items: sign holds in ≥ 80 % of cells.
- **Where the scope was not pinned down, the STRICTER reading is used** (ambiguity register below).

| # | Item | Definition | Pass rule |
|---|---|---|---|
| 1 | Month | Calendar month of the bar's trading day (`tday`), 12 cells, all three periods pooled | ≥ ceil(0.8 × 12) = **10 of 12** cells with a positive effect. Each cell needs n ≥ 30 in both arms, otherwise the item is unavailable (→ INCONCLUSIVE) |
| 2 | Session | `features.session` ∈ {asia, london, ny, other (empty)}, 4 cells, periods pooled | ≥ ceil(0.8 × 4) = **4 of 4** positive; same n rule |
| 3 | Regime | The pre-registered regime variable of E009: activity tercile (rel_activity terciles frozen on DISC, the matching key `vol_terc`) ∈ {0, 1, 2}, periods pooled | **3 of 3** positive; same n rule |
| 4 | GC contract month | — | **STOP: ambiguous, not run** (see register A1) |
| 5 | One-bar delay | Outcome window t+2..t+11: frange_10 as computed by the pipeline for bar t+1 (normalised by bar t+1's slot seasonal). Used for events and controls alike. A bar is eligible only if bar t+1 exists in the same trading day and is valid | In **each** of DISC, CONF, ROB: effect > 0 and t ≥ 2 |
| 6 | Drop best year | Per-year effect of the statistic (periods pooled, by calendar year of `tday`); "best" = the largest effect; ties → earliest year. Remove that year's bars from both arms; recompute per period | In **each** period that still has data: effect > 0 and t ≥ 2 |
| 7 | Drop best 5 % of events | Within each period, drop the top-decile events with the largest residuals: ceil(0.05 × n_top) events, ordered by residual descending, ties by bar position ascending. The bottom arm is unchanged | In **each** of DISC, CONF, ROB: effect > 0 and t ≥ 2 |
| — | Cost (2× cost, one-tick worse fill) | **Not applicable.** frange_10 is a range magnitude, not a trade P&L; the pre-registration's magnitude pass bar has no cost item ("No cost test, because a magnitude result is not a trade") | Recorded as N/A, **not passed** |
| — | Drift removed | **Not applicable.** Drift is a signed mean return; a high–low range is invariant to adding a constant drift within the window | Recorded as N/A, **not passed** |

- **Already run in M5/R1** and not re-run (by instruction: only missing tests): year, other markets, parameter grid.
  - Their statistic is the pooled fast-candle (rr_pct ≥ 0.9) vs control effect, or the R1 FE regression, **not** the
    decile difference. This is recorded as ambiguity A4.
- **Multiple testing:** the adversarial items are conditions, not discovery tests. No BH adjustment is applied to them,
  consistent with the pre-registration, where the checklist is a gate. Raw two-sided p is reported for every result.
- **CI:** effect ± 1.96 × SE (the day-clustered SE of `diff_t`). It is labelled as the clustered-SE interval, not a
  bootstrap interval.

## Decision rule (frozen decide(), rules prereg-2026-12-02-v1, unchanged)
- E003 already meets DISC, CONF and n (7A). The adversarial record is:
  - `passed = False` if **any** run item fails → **FAIL**;
  - `passed = True` only if **every applicable** item (1, 2, 3, 4, 5, 6, 7) passes;
  - **absent** if all run items pass but an applicable item (4) was not run → **INCONCLUSIVE**.
- A failed item cannot be waived.

## Ambiguity register
| ID | Ambiguity | Resolution |
|---|---|---|
| A1 | "Contract month" for E003. E003's dataset is spot gold, which has no contract months. The GC data is a back-adjusted continuous TradingView export with **no contract identifiers**, only detected roll times (`gc_rolls.csv`). Any contract-month assignment would be inferred, and E003 was not pre-registered on GC | **STOP for review.** Options for the reviewer: (a) declare N/A for a spot-defined test; (b) run E003's statistic on gc_5m by roll segment (inferred contract), labelled as inferred; (c) require real contract-level data |
| A2 | Period scope of the single items (5, 6, 7) | Strictest: must hold in each of DISC, CONF and ROB separately. Pooled values are also reported (facts only; the decision uses the strict rule) |
| A3 | "Best 5 % of events": events = top-decile bars only, or both arms | Literal: events = top-decile (fast) bars, the bottom decile being the comparator. A two-sided trim (also dropping the bottom arm's lowest 5 %) is reported as a supplementary, non-deciding sensitivity |
| A4 | The year / other-market / parameter evidence was produced with related but different statistics | Not re-run (instruction). Flagged for the reviewer |
| A5 | Regime definition | Activity tercile, the only regime variable pre-registered in this lab (E009). The 1H-bias cell variable is a matching key, not a regime |
| A6 | Delay normalisation | The pipeline's frange_10 for bar t+1 (its own slot seasonal) rather than re-normalising by bar t's seasonal. It is a pre-existing pipeline quantity, so nothing new is computed |
