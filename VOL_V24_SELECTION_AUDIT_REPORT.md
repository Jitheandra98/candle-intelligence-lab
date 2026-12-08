# Milestone 7F: population-selection audit (vol-spec-v2.4 FROZEN; VP-1..VP-8 NOT run; no gate file)

| Item | Detail |
|---|---|
| Script | `experiments/vol_selection_audit.py` (sha256 `836773a5…`), diagnostic only. Re-uses the runner's `load`/`prepare`; no new eligibility logic |
| Covariates | Only as-of covariates at bar t: f_spd, f_act_lag, f_atr_lag, f_har_b, f_har_c (model inputs), log seas_t (absolute slot volatility), session, New York hour, year, volatility tercile (f_har_c) / activity decile (f_act_lag) / speed decile (f_spd), with cuts from fit-period candidates. **No target values** (test) |
| Outputs | `experiments/results_vol_v24_audit/` (18 files, `SHA256SUMS.txt`) |
| Tests | `tests/test_vol_selection_audit.py` (6): SMD/overlap and standardisation correctness, no target use, refuses if a gate file exists, never calls VP, runner and frozen protocol hashes unchanged. Full suite **196 passed** |

**Method:**
- SMD = (mean eligible − mean excluded) / pooled SD.
- Overlap = shared area of the two normalised histograms.
- Composition test: the fit period's exclusion rate reweighted to the other period's cell mix (session; hour; session ×
  volatility tercile; hour × activity decile). The share of the gap this explains measures composition, and the rest
  is within-cell.
- These are associations, not proof of a missingness mechanism.

## 1. Gold (spot_xau_5m primary; gc_5m)
**Where the DISC excess sits** (incomplete bar inside the target window, DISC vs CONF):
- **By New York hour:** 18:00 37.8 % vs 3.2 %; 15:00 21.2 % vs 1.7 %; 19:00 14.9 % vs 1.2 %; 16:00 14.2 % vs 0.9 %;
  23:00 13.2 % vs 1.0 %; 08:00–10:00 0.2–0.6 % vs ≤ 0.1 %.
- **By session:** Asia 14.0 % vs 1.0 %; other 5.7 % vs 0.4 %; London 1.3 % vs 0.2 %; NY 0.4 % vs 0.1 %.
- **By activity decile** (low → high): DISC 13.2 % → 4.5 %; CONF 1.4 % → 0.5 %; ROB 1.6 % → 0.3 %.
- **Source coverage:** mean missing minutes per bar 2012–2015 0.03–0.04, 2016–2019 0.012–0.015, 2020+ 0.001. In
  2012–2015 the 17:00 New York bar is complete only 54 % of the time.

**Composition vs within-cell:**
- Reweighting DISC to the CONF or ROB mix (session, hour, session × volatility, hour × activity) explains about
  **0 %** of the gap (−3 % to +0.2 %).
- **The DISC excess is a period-wide coverage shift present in every cell**, not a different mix of conditions.
- GC GDISC vs GCONF (4.7 % vs 3.1 %): same; composition explains −12 % to +0.1 %, i.e. nothing.

**Within each period, exclusion is selective toward quiet conditions** (eligible vs incomplete-window-excluded SMD):
| Variable | Spot DISC | Spot CONF | Spot ROB | GC GDISC | GC GCONF |
|---|---|---|---|---|---|
| f_act_lag | 0.34 | 0.44 | 0.37 | 0.59 | 0.82 |
| f_spd | 0.28 | 0.37 | 0.35 | 0.50 | 0.67 |
| f_har_b | 0.32 | 0.43 | 0.36 | 0.58 | 0.82 |
| log seas | 0.80 | 0.67 | 1.29 | 1.17 | 0.08 |

Excluded rows sit in quieter slots and calmer recent activity. Missingness is therefore **not completely random**. It
is plausibly random *given* time of day and recent activity, but that cannot be proven.

**Is the fit population still comparable to the scoring populations?** (eligible DISC vs eligible CONF / ROB)
| Variable | SMD vs CONF | Overlap | SMD vs ROB | Overlap |
|---|---|---|---|---|
| f_spd | −0.002 | 0.97 | −0.034 | 0.97 |
| f_act_lag | 0.032 | 0.96 | 0.003 | 0.97 |
| f_atr_lag | 0.018 | 0.97 | −0.003 | 0.98 |
| f_har_b | 0.040 | 0.96 | 0.012 | 0.97 |
| f_har_c | 0.066 | 0.89 | 0.024 | 0.90 |
| Session / hour composition | — | 0.97 / 0.96 | — | 0.98 / 0.97 |
| log seas (absolute level, not a model input) | −1.07 | 0.59 | −1.79 | 0.37 |

- GC GDISC vs GCONF eligible: every model-input SMD |≤ 0.01|, overlap 0.87–0.96, composition 0.99.
- The absolute-level difference reflects gold's price rise (ranges in points grew). The models only use ratios to the
  seasonal median, which removes it.

**Recommendation for gold: acceptable limitation, documented.**
- **Confirmed:** older source data have more missing minutes, concentrated at the daily rollover (15:00–19:00 New York)
  and late Asia. Strict coverage removes those windows.
- **Potential bias:** within every period the removed rows are quieter than average, so the study speaks for bars
  with complete data and slightly under-represents the quietest conditions (most in DISC: about 6 % of rows).
- After exclusion, **the fit and scoring populations match closely on every model input** (|SMD| ≤ 0.07). So the
  model is not learning from a visibly different subset of conditions than it is scored on. Results must carry the
  sentence "valid for bars with complete minute data; the quietest conditions are under-represented".

## 2. Silver (spot_xag_5m, VP-4 robustness only)
- **Eligibility by year (DISC):** 2012 61 %, 2013 52 %, 2014 41 %, 2015 41 %, 2016 48 %, **2017 25 %**, 2018 70 %,
  2019 48 %; CONF 68–83 %, ROB 73–95 % (2026 95 %).
- **Exclusion by session (DISC / CONF / ROB):** Asia 73 / 27 / 15 %; London 36 / 4 / 1 %; NY 11 / 5 / 2 %;
  other 55 / 23 / 13 %. Even liquid London and NY hours lose a large share in DISC, which points to a source-coverage
  defect (probable; not verifiable without a second source) rather than genuine absence of trading.
- **Composition explains ≈ 0** of the DISC vs CONF/ROB gap. Within periods it is again selective toward quiet bars
  (activity decile 0 vs 9: DISC 74 % vs 40 % excluded).
- **Fit vs scoring eligible populations:**
  - model-input SMD 0.07–0.14 (overlap 0.93–0.95), worse than gold;
  - **session composition overlap 0.88–0.90; hour composition 0.83–0.86.** DISC-eligible silver is tilted toward
    London/NY hours because most Asia bars are gone.

**Recommendation for silver: material threat to the VP-4 robustness interpretation.** If run as frozen, the silver
result should be reported as **descriptive, with robustness INCONCLUSIVE**. That is the reviewer's stated path; I have
not changed silver's role.

## 3. H = 60 population (spot_xau_5m)
- **Eligibility by horizon:** DISC 89 → 83 → 65 % for H = 10 → 20 → 60; CONF 93 → 89 → 74 %; ROB 95 → 91 → 76 %.
- **Mechanism:** a target window may not cross a missing bar. The daily 17:00 New York break means **no H = 60 window
  can start between 12:00 and 16:55 New York** (CONF eligibility 0 % in those hours). For H = 20, 15:00 is 30 % and
  16:00 is 0 %.
  - The H = 60 population therefore excludes the **New York afternoon entirely**.
  - "Other" session eligibility: 52 % (vs 89 % at H = 10); London 89 % vs 99 %.
- **Model-input distributions barely move:** SMD H = 60 vs H = 10 ≤ 0.015, except f_atr_lag −0.09. Rows dropped by
  H = 60 have higher f_atr_lag (SMD +0.35 to +0.47 vs kept), i.e. ATR elevated relative to the slot, typical of the
  New York afternoon.
- **Recommendation: acceptable limitation, horizon-specific.**
  - H = 60 conclusions apply only to forecasts started 18:00–12:00 New York; nothing is learned about the NY
    afternoon at that horizon.
  - Results at H = 10 and H = 20 cover (almost) all hours.
  - Differences between H = 60 and H = 10 results may partly reflect this selection, not only horizon.

## 4. Summary for the reviewer
| Issue | Type | Recommendation |
|---|---|---|
| Gold DISC incomplete windows (6.6 % vs 0.5 %) | Confirmed coverage shift (older source data, rollover and late Asia); within-period selection toward quiet bars; fit and scoring populations comparable on all model inputs | **Acceptable limitation** (state the scope sentence) |
| GC GDISC vs GCONF | Same pattern, smaller; populations comparable | **Acceptable limitation** |
| Silver DISC 48.5 % eligible | Probable source-coverage defect + quiet-bar selection; time-of-day composition shifted (overlap 0.83–0.90) | **Material threat** to VP-4 silver robustness → descriptive / INCONCLUSIVE |
| H = 60 | Structural: excludes NY-afternoon starts | **Acceptable limitation, horizon-specific** |

**Nothing was changed:** v2.4 frozen files are verified unchanged (test), the runner is unchanged, there is no gate
file, VP-1..VP-8 were not run, and the holdout was not accessed.
