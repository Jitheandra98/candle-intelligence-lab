# V0.3.3 research integrity report (Milestone 7A)

**Headline:** the records are now complete. **0 INVALID** (was 29 in the M5 audit) and **0 PASS**.
- The one finding the lab calls validated, **E003 fast candle → larger 10-bar range, is officially INCONCLUSIVE**.
  Its statistics pass every frozen requirement, but the pre-registered adversarial checklist was never fully run.
- This was fixed in writing before the rerun (`experiments/M7A_ADVERSARIAL_MAP.md`). The Milestone 5 supplementary
  "PASS" was based on a partial checklist and is **withdrawn**.

## 1. What the rebuild changed (all 597 primary records compared with the M5 audit of the v0.2 records)
| Change | Count | Cause | Statistics changed? |
|---|---|---|---|
| INVALID → FAIL | 13 | conf n now stored; confirmation \|t\| < 2 or sign flipped (E000 1, E000b 9 incl. swing highs, E003 2, E005 1) | no: effects, t, p, BH p identical |
| INVALID → INCONCLUSIVE | 12 (E000 8, E000b 2, E003 1, E004 1) | conf n now stored; DISC + CONF pass; adversarial record absent | no |
| INVALID → E010 own rule | 4 | E010 is an out-of-sample model comparison. It is **not forced through decide()**; its own pre-registered rule (CI of the gain > 0) is reported, labelled as an exception | no |
| Effect, CI, t, raw p, BH p | 0 changed | — | identical to v0.2 for every test |
| Sample sizes | added, not changed | DISC n as before; conf n, rob n now stored | — |

- **conf n stored vs the M5 supplementary recomputation:**
  - E003 frange_10: **56,268** stored vs 57,410 recomputed. M5 counted decile bars without requiring a valid outcome,
    an overstatement of 2.0 %.
  - E000b swing lows: real 13,744 + placebo 2,595 = 16,339 stored vs 16,257 recomputed.
  - Not decision-relevant (all ≫ 30), but the stored values are the correct ones and the M5 figures are superseded.

## 2. Official central verdicts (rules prereg-2026-12-02-v1, unchanged)
| Experiment | FAIL | INCONCLUSIVE | Own rule | INVALID |
|---|---|---|---|---|
| E000 (placebo design superseded by E000b, amendment A1) | 10 | 8 | — | 0 |
| E000b | 16 | 2 | — | 0 |
| E001 | 8 | 0 | — | 0 |
| E002 | 2 | 0 | — | 0 |
| E003 | 3 | **1** | — | 0 |
| E004 | 1 | 1 | — | 0 |
| E005, E006, E007 | 1, 6, 1 | 0 | — | 0 |
| E008 (506 sequences) | 506 | 0 | — | 0 |
| E009 | 15 | 0 | — | 0 |
| E010 | — | — | 2 "PATH ADDS INFORMATION" (frange_10, CONF and ROB), 2 "NO GAIN" (fp11) | 0 |
| GC volume V2–V6 | 10 | 2 | — | 0 |

**The 14 INCONCLUSIVE records**, all with DISC + CONF passing and the adversarial record absent:
| Test | disc n / conf n / rob n | Effect [95 % CI], t | CONF t, ROB t | Reading |
|---|---|---|---|---|
| **E003 rr_pct top − bottom decile → frange_10** | 127,097 / 56,268 / 55,452 | +0.132 [0.108, 0.157], t 10.52, BH p ≈ 0 | 8.34, 8.64; ctrl10 DISC t 8.80 | The one candidate; needs the adversarial items never run |
| E000b swing lows (wick, accepted) | 31,065 / 13,744 / 12,773 | −0.058 / +0.044, t −8.5 / 7.1 | −3.44 / 3.48; ROB −2.55 / 1.41 | Decaying; independent R2 ROB t ≈ 1.3 |
| E000 (8 cells) | — | — | — | **E000's placebo is biased by design** (A1: random-sign shift). Superseded by E000b; not evidence |
| E004 compression vs no-compression | 8,870 / 2,749 / 2,486 | −0.211, t −35 | −17.3 | Documented comparison-group **artifact**; the compression arm itself is a coin flip (50.1 %) |
| GC V5 late volume → range | 73,754 / 55,445 / (GSEEN n not stored) | +0.018, t 7.2 | 6.46; GSEEN t 2.39 | Post-hoc stress test: explained by bar size |
| GC V6 volume → acceptance | 19,635 / 14,859 / (not stored) | +1.07, t 16.5 | 14.4; GSEEN t 3.98 | Same; bar size |

## 3. Primary vs ctrl10 (47 control-based records under each rule)
- **Only one central verdict differs:** E009 NR7 | LOW activity is FAIL (primary) → INCONCLUSIVE (ctrl10).
  - Its discovery effect **changes sign** (+0.009 t +4.68 → −0.007 t −3.42).
  - This is a control-construction warning. The primary verdict (FAIL) governs.
- **E003 under ctrl10:** DISC t 8.80, CONF t 8.28 → INCONCLUSIVE for the same adversarial reason.
- **Pools and reuse** (control_diagnostics, both rules, spot 5m):
  - **E001 bull DISC:** eligible pool 417,228 → 272,407 (144,821 excluded); unique controls 166,650 → 160,477;
    reuse mean 1.15 → 1.20, max 7 → 7; controls inside an event window 19.8 % → 0 %.
  - **Fast candle DISC:** pool 352,008 → 212,134; unique 249,073 → 222,346; reuse mean 1.54 → 1.72, max 10 → 24;
    in-window 23.7 % → 0 %.
  - Full table: `experiments/results_v033{,/ctrl10}/control_diagnostics_v02.csv`.
- **Limitation:** pool, reuse and exclusion diagnostics exist for the four families in `control_dependence.py` (E001
  bull/bear, E009 full-body, fast candle). E003-decile, E004, E006, E009 cells and GC volume report n, effect, t and
  verdict under both rules, but not their own reuse statistics.

## 4. Remaining record gaps (none changes a verdict)
| Field | Where | Why it does not matter |
|---|---|---|
| cost.config / net figures | E002 (2), E003 fwd_10, one E009 cell | Directional tests that already FAIL at discovery or confirmation; the cost gate is never reached |
| rob n (GSEEN) | GC V5, V6 | Robustness is not a gate in the pre-registration; `p2_volume.py` stores GSEEN effect and t but not n. Not patched in this milestone (no code changes during a rebuild) |
| Adversarial records | every test | Per M7A_ADVERSARIAL_MAP.md: never fully run for any test → absent → at most INCONCLUSIVE |

## 5. Decision summary
- **Official PASS:** none.
- **Strongest candidate:** E003, statistically overwhelming and unchanged under ctrl10, coverage, reproduction and
  other markets. Officially INCONCLUSIVE until these checklist items are run:
  - by month, by session, by regime;
  - GC contract month;
  - one-bar delay;
  - drop the best year;
  - drop the best 5 % of events.
  - They are proposed as VP-9 in `experiments/PREREGISTRATION_VOL_DRAFT.md` and need reviewer approval.
- **No directional finding at any status.**
- **Holdout:** untouched (NOT_YET_AVAILABLE). Pre-registration unchanged; primary control unchanged; no signals.
