# Milestone 7E gate report: freeze verification + development diagnostics (VP-1..VP-8 NOT run)

## Phase 1: freeze
- **Hashes:** all 19 manifest files match their full SHA-256.
  - Validation design full sha256: `917cf800ffa7c0905748d239cef29200e06a229398338dfe69a99c2a0d41b337`; it matches, and
    so does the hash recorded inside the results JSON.
  - volspec, report, results JSON, script, pre-registration, data spec, analysis plan, changelog and spec JSON all carry
    v2.4.
- **Post-run edits, disclosed:** five files were edited about 35 s after the validation finished, to **record its
  results**. That was before the 19-file manifest was built and before the 7D-S report:
  - analysis plan §7;
  - changelog rows 47–50;
  - the validation string in the spec writer and JSON;
  - the manifest file list.
  - The rule-defining files (volspec.py, tests, design, pre-registration, data spec) were not modified after the run.
- **Frozen:** `experiments/VOL_V24_FREEZE.json`, status FROZEN, 2026-12-03T05:28:35Z; record sha256 `00363b92…`.
  - Frozen files set read-only. The draft manifest is preserved.
  - Ledger row added to `research/IDEA_LEDGER.md`.

## Phase 2: runner
- **Code:** `experiments/vol_runner.py` (sha256 `e1a1071f…`), orchestration only. The record
  `experiments/VOL_V24_RUNNER_RECORD.json` is kept separate from the frozen protocol.
- **Tests (`tests/test_vol_runner.py`, 6):**
  - the runner's outputs equal direct calls to the frozen functions (target, features, eligibility; spot and GC);
  - the exclusion reasons reproduce eligibility exactly;
  - the target sub-reasons detect a hole, a roll and the period purge;
  - floor diagnostics restore FLOOR = 0.02 and match `floor_report`;
  - VP mode is gated (PermissionError without `VOL_V24_GATE_APPROVED`);
  - a static check finds no formulas in the runner.
- Full suite: **190 passed**.
- **Wiring choices** (stated in the runner):
  - seas_t = the stored `features.seas_r`;
  - GC periods: GDISC ≤ 2025-06-30, GCONF ≤ 2026-09-24, GSEEN descriptive;
  - silver uses the spot calendar for bootstrap sessions (no silver calendar exists);
  - f_slot is fitted on fit-period rows passing reasons 1–5;
  - floor ratios are obtained by re-evaluating the frozen functions with FLOOR = 0.

## Phase 3: diagnostics (development data only; `experiments/results_vol_v24_diag/`, 26 files hashed in `SHA256SUMS.txt`)

### A. Eligibility at H = 10 (share of candidate rows)
| Dataset | DISC / GDISC | CONF / GCONF | ROB | Main first reason |
|---|---|---|---|---|
| spot_xau_5m | 88.8 % of 567,810 | 93.4 % of 240,415 | 95.0 % of 227,761 | Target window invalid (DISC 8.5 %: incomplete bar in window 6.6 %, missing bar 3.7 %) |
| spot_xau_15m | 77.4 % | 85.0 % | 87.0 % | Target window (missing bar ≈ 11–14 %; incomplete 10.9 % in DISC) |
| gc_5m | 84.9 % of 116,509 | 90.4 % of 87,782 | — (GSEEN 94.1 %) | Target window (incomplete 4.7 %, missing 3.7 %, unknown_calendar 3.3 %, roll 0.05 %); warm-up 4.6 % |
| gc_15m | 76.0 % | 81.7 % | — | Target window (missing 11 %) |
| **spot_xag_5m** | **48.5 % of 566,558** | 80.7 % | 89.6 % | **Bar t incomplete 15.3 %; incomplete bar in window 45.9 %** |

- dst_dup: **0 rows in every dataset**. US DST changes happen at 02:00 on Sundays, while these markets are closed, so a repeated local hour never holds data. The rule stays in force.
- Seasonal history insufficient: ≤ 2.4 % (GC warm-up years).
- **Period purge: 0** beyond other reasons, because every period boundary falls on a holiday, weekend or maintenance gap
  that the missing-bar rule already catches. The sub-reasons are counted conditionally on the windows that pass the
  missing-bar check.
- Eligible days off the scheduled calendar: 0 everywhere.

### B. Floor (0.02) on eligible rows
- Target: **0 clipped** at H = 5, 10, 20; at H = 60 ≤ 0.005 %.
- Predictors: f_act_lag, f_atr_lag, f_har_b, f_har_c 0 %. f_spd and f_har_a ≤ 0.022 %, **all of them zero-range
  (flat) bars**: clipped = below = zero share.

### C. Sample adequacy at H = 10
| Dataset | Period | Eligible rows | Scheduled sessions | Non-empty sessions | Batches L1 / L2 / L5 | n rule |
|---|---|---|---|---|---|---|
| spot_xau_5m | DISC / CONF / ROB | 504,360 / 224,647 / 216,261 | 2,086 / 912 / 845 | 2,043 / 903 / 836 | 2,043/1,033/414 · 903/456/183 · 836/423/169 | met |
| gc_5m | GDISC / GCONF | 98,934 / 79,344 | 430 / 323 | 390 / 308 | 390/204/82 · 308/161/65 | met |
| GSEEN (gc) | — | 8,075 | 32 | 32 | — | not met (descriptive only, as frozen) |

- VP-5 session cells: all spot and GC cells in DISC/CONF/ROB and GDISC/GCONF have ≥ 2,000 rows and ≥ 100 days. Only
  GSEEN cells are underpowered.
- **Not yet available:** VP-5 volatility-tercile cell counts. Their cuts come from the B1 model fitted on DISC, which
  is part of VP execution.

### Horizon effect (spot_xau_5m eligible share)
| H | DISC | CONF | ROB |
|---|---|---|---|
| 5 | 92.2 % | 96.0 % | 97.1 % |
| 10 | 88.8 % | 93.4 % | 95.0 % |
| 20 | 83.4 % | 89.2 % | 91.0 % |
| 60 | 65.1 % | 73.5 % | 75.7 % |

## Findings flagged for review (STOP before VP execution, as instructed)
1. **Silver population shift (spot_xag_5m DISC).**
   - Only 48.5 % of DISC rows are eligible (yearly exclusion 2012–2019: 30–75 %, peak 2017 75 %), against 80.7 % in
     CONF and 89.6 % in ROB.
   - The DISC Asia session is thinned (40,003 eligible rows over 8 years against 46,819 over 3.5 years in CONF).
   - Strict coverage removes the quiet, thinly traded hours, so silver's DISC fit population differs from its scoring
     population.
   - Silver is a VP-4 robustness dataset only.
2. **Gold data-quality shift between periods.**
   - Windows with an incomplete bar: DISC 6.6 % vs CONF 0.5 % and ROB 0.6 % (spot 5m); excluded share by year
     2012–2015: 12–18 % vs about 4 % from 2020.
   - The fit period therefore under-represents quiet conditions relative to the scoring periods, which could bias
     slot means and coefficients.
3. **GC development sample is short:** GDISC 390 and GCONF 308 non-empty sessions; GC's 2023 start year is 56 %
   excluded (warm-up). The n rules are met.
4. **H = 60 retains 65–76 %** of rows, because a 5-hour window often meets a gap. Its population leans toward
   continuous trading hours.
5. **No floor issue, no dst_dup, no off-calendar days.**

Under the frozen rules none of these changes any definition. I have **not** altered exclusions, floors, samples or
datasets.

Question for the reviewer: proceed with VP-1..VP-8 exactly as frozen, reporting these population differences next to
the results, or stop on finding 1 or 2?
