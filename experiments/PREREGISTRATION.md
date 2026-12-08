# Pre-registration: experiments E000–E010 (written 2026-12-02, before any feature was related to any outcome)

The data-quality report (descriptive counts only) is the only look at the processed data before this file was
written. Nothing below may change after results are seen. Any later change becomes a new, separately labelled variant.

## Common rules (all experiments)
- **Main dataset:** spot XAU/USD 5m (`spot_xau_5m`).
- **Robustness (only if something passes discovery):** spot 15m, GC 5m (true volume and VWAP), silver 5m.
- **Periods (by trading day):**
  - DISCOVERY: 2012-01-01 → 2019-12-31.
  - CONFIRMATION: 2020-01-01 → 2023-06-30, opened once per test, only for tests that pass discovery.
  - ROBUSTNESS: 2023-07-01 → 2026-09-24 (seen by earlier studies, so not clean).
  - CLEAN FORWARD: GC after 2026-09-24 (6 weeks; informational).
- **Outcomes:** measured from the open of the bar after the decision bar, in units of ATR(14) of the decision bar's
  previous bar. Only windows with `valid_20` are used.
  - PRIMARY: the signed 10-bar forward return `fwd_10 × s`, where s is the hypothesis direction. For magnitude
    hypotheses it is `frange_10`.
  - SECONDARY (reported, never used to pass): fwd_1/3/5/20, first passage ±1 ATR (fp11, ties count as the stop),
    MFE_10, MAE_10.
- **Control:** for each event, 5 bars from the same cell (30-minute slot × activity tercile frozen on DISCOVERY × 1H
  bias), excluding bars within 3 bars of any event of the same family. Outcomes for the controls are signed with the
  same s.
- **Effect** = mean over events of (event outcome − mean of its controls).
- **Test:** t-statistic with standard errors clustered by trading day.
- **Multiple testing:** Benjamini–Hochberg at q = 0.10 across every primary test in the experiment.
- **Pass bar (directional):**
  1. DISCOVERY effect with t ≥ 3 and BH-significant;
  2. CONFIRMATION effect with the same sign and t ≥ 2;
  3. after a round-trip cost of 0.4 pt (MGC $4) the net signed event outcome is still > 0 in both periods, and still
     > 0 at doubled cost (0.8 pt) in CONFIRMATION;
  4. survives the adversarial checklist (M5).
- **Pass bar (magnitude / path):** items 1, 2 and 4. No cost test, because a magnitude result is not a trade.
- **Possible verdicts:**
  - VALIDATED: passes everything.
  - OBSERVED, NOT VALIDATED: passes discovery only.
  - NO EFFECT: fails discovery.
  - REJECTED: discovery and confirmation disagree in sign.

## E000 Foundation: are levels different from fake levels?
- **Real:** the 12 Desk Context level types (PDH/PDL, PWH/PWL, Asia/London/NY highs and lows, external swings, k = 5)
  run through `events.level_attempts` (W = 3, T = 3, acceptance 0.5 ATR).
- **Placebo:** every level instance shifted by δ = ±U(0.5, 1.5) × the 1H ATR at the instance's birth (random sign,
  seed 0), then run through the identical detector.
- **Tests, per side (up/down) and per level group (day/week, session, swing) = 6 cells × 3 tests:**
  - (a) P(wick sweep), real minus placebo;
  - (b) P(accepted), real minus placebo;
  - (c) after a wick sweep or failed break, signed fwd_10 *away* from the level (the reversal hypothesis), real
    minus placebo.
  - For (a) and (b) the hypothesis is two-sided. For (c) it is real > placebo.
- **Descriptive (no test):** base rates of fwd_10, fp11 and frange_10 by session.

## E001 Wick rejection by location
- **Event (bullish form):** lw ≥ 0.5, rr_pct ≥ 0.5, clv ≥ 0.5, not a flat bar. Hypothesis s = +1. The bearish mirror
  (uw ≥ 0.5, clv ≤ 0.5) has s = −1.
- **Location** (mutually exclusive, first match wins):
  - L1 SWEPT: the low went through a down-side level known before the bar, and the close is above it.
  - L2 BAND: low ≤ VWAP − 1 SD (after the 60-minute warm-up).
  - L3 NEAR SWING: the low is within 0.25 ATR of the last confirmed external swing low.
  - L4 NONE.
- **Tests:** 2 sides × 4 locations = 8 primary tests.
- **Key contrast (also pre-registered):** L1 minus L4 effect, per side.

## E009 Same patterns, different volatility regimes
- **Families:**
  - full-body expansion (br ≥ 0.8, rr_pct ≥ 0.8; s = direction; continuation);
  - engulfing body (s = direction);
  - wick rejection (E001 events, any location; s as in E001);
  - inside bar and NR7 (magnitude: frange_10).
- **Regime:** activity tercile (rel_activity cut points frozen on DISCOVERY).
- **Tests:**
  - the effect in each tercile (5 families × 3 = 15 tests);
  - the interaction, HIGH minus LOW tercile effect (5 tests).
  - BH runs across all 20.

## E002 Sweep × displacement (2×2)
- **Landmark bar L.**
  - SWEEP(L): a level attempt on a down-side level resolved as a wick sweep or failed break, confirmed at bar L−3.
  - DISP(L): a bar in L−2 … L with dir = +1, br ≥ 0.6, rr_atr ≥ 1.2 and clv ≥ 0.7.
  - s = +1. The bearish mirror uses up-side levels.
- **Cells:** SD, S¬D, ¬SD, ¬S¬D (all landmarks, ¬S¬D = baseline).
- **Tests:**
  - interaction (SD − S¬D) − (¬SD − ¬S¬D), per side (primary);
  - SD − S¬D (secondary, reported).
  - Day-clustered differences of cell means (no matched controls; the cells are the controls).

## E006 Acceptance versus a simple breakout
- **Break:** a level attempt whose attempt bar closes beyond the level (i.e. not a wick sweep). Landmark = attempt
  bar + 2.
- **Groups at the landmark:**
  - ACC: accepted at or before the landmark;
  - PEND: not resolved by the landmark;
  - FAIL: failed by the landmark.
- **Outcome:** fwd_10 from the landmark, signed in the break direction.
- **Tests:**
  - ACC − PEND (hypothesis > 0);
  - FAIL against matched controls with s = against the break (reversal hypothesis);
  - simple break (outcome from the attempt bar, s = break direction) against matched controls.
  - Each test is run per side, 6 tests in all.

## E005 Failed attempts before success (hazard)
- P(accepted | attempt number n) for n = 1, 2, 3, 4+, on real levels and on E000 placebo levels.
- **Test:** the slope of a logistic regression of accepted on min(n, 4), real minus placebo (day-clustered
  bootstrap, 500 resamples). Two-sided.
- **Descriptive:** the hazard table.

## E007 Retests of a broken level
- After an ACCEPTED attempt, scan 96 bars.
  - A retest begins when the low (for an up break) comes within 0.1 ATR of L after price has been ≥ 0.5 ATR beyond
    L since acceptance (or since the last retest).
  - A retest FAILS if any bar closes back below L before price again reaches L + 0.5 ATR.
- P(fail | retest n), n = 1, 2, 3+, real against placebo.
- **Test:** the slope of fail on n, real minus placebo, as in E005.

## E004 Large candle, then compression
- **Mother bar:** rr (range / seasonal median) ≥ 2.0 and dir ≠ 0.
- **Compression:** the next k bars, k = 2…5, all inside the mother's range. The first close outside the mother's range
  within 20 bars after the compression ends decides the break.
- **Tests:**
  - P(break in the mother's direction), compared with large mothers whose next bar is NOT inside (control group,
    same rule from bar 2);
  - signed fwd_10 (s = mother direction) from the last compression bar, against matched controls.
  - 2 primary tests.

## E003 Candle speed
- **Directional bars only (dir ≠ 0).** Deciles of rr_pct (speed) and deciles of p_eff (path efficiency, 1m), with
  decile cut points from DISCOVERY.
- **Tests:**
  - top-decile minus bottom-decile effect on signed fwd_10, s = candle direction (continuation > 0 / exhaustion < 0;
    two-sided);
  - the same on frange_10.
  - 2 measures × 2 outcomes = 4 primary tests.
  - A Spearman correlation across decile means is reported.

## E010 Do intrabar path features add information beyond geometry?
- **Model:** logistic regression for y = 1[fp11_up == 1] and linear regression for frange_10.
- **Geometry set:** br, uw, lw, clv, dir, rr_pct, rr_atr.
- **Path set:** p_hl_order, p_t_high, p_t_low, p_eff, p_early_share, p_n_rev, p_pullback_atr.
- **Procedure:** fit on DISCOVERY (300k-bar random subsample), evaluate on CONFIRMATION.
- **Test:**
  - out-of-sample log-loss gain (geometry + path versus geometry only);
  - R² gain for frange.
  - A day-clustered bootstrap gives the confidence interval of each gain.
  - PASS = CI excludes 0 in CONFIRMATION.

## E008 Sequence discovery
- **Bar symbol:** sign(dir) {−, +} × size {S, M, L} (rr_pct < 1/3, < 2/3, ≥ 2/3) × close location {lo, mid, hi}
  (clv < 1/3, < 2/3, ≥ 2/3) = 18 symbols. Flat or doji (dir = 0) bars get the symbol "0".
- **Enumeration:** every sequence of length 3 and 4 with ≥ 300 occurrences in DISCOVERY.
- **Outcome:** fwd_10 minus the mean fwd_10 of its (30-minute slot × activity tercile) cell in DISCOVERY.
- **Test:** two-sided, day-clustered t. BH q = 0.10 across all sequences.
- **Null:** symbols shuffled within each day, 5 times, to count the discoveries expected by chance.
- **Survivors:** tested once in CONFIRMATION, sign set by the discovery effect.
- **Directional pass:** also requires |effect| > cost.

## Amendment A1 (2026-12-02, written after E000 ran, BEFORE E000b ran): E000b, outward placebo
E000 found a design flaw in my own placebo. A random-sign shift moves half the placebo highs *down*, into prices the
session already traded through. Those levels are born already crossed (an immediate "accepted" or open-beyond
attempt), so P(wick) and P(accepted) are biased against the placebo. E000 stays reported as run.
E000b changes one thing: δ = +U(0.5, 1.5) × the 1H ATR for highs (always above) and −U(…) for lows (always below), so a
placebo is an unmarked price *beyond* the real level. Both real and placebo exclude attempts whose bar opened beyond
the level (`open_beyond`). Tests, cells, BH and the pass bar are identical to E000. This is a new variant and is
counted in the ledger.

## Amendment A2 (2026-12-02): control-sampler bug, re-run
The M5 adversarial pass showed controls with a mean signed fwd_10 of about −0.2 ATR for BOTH up and down events. That
is impossible for an unbiased control. Cause: `matched_controls` v0.1 excluded bars from −3 to +3 around every event.
Excluding the bars *before* an event uses the future: it removes the bars that were about to break out. Fix:
exclude only the event bar and the 3 bars after it (`test_controls_causal`). All experiments that use matched
controls are re-run with exactly the same definitions: E001, E009, E003, E004 (test 2), E006 (the FAIL and simple-break
tests) and M5. The superseded outputs are kept in `results/superseded_v0_biased_controls/` for the audit trail.
E000, E000b, E002, E005, E007, E008 and E010 do not use matched controls and are unaffected.
