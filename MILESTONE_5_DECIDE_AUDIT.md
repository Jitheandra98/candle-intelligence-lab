# Milestone 5: retroactive central-verdict audit (`decide()`, rules `prereg-2026-12-02-v1`)

**Script:** `scripts/decide_audit.py`. **Output:** `MILESTONE_5_VERDICT_COMPARISON.csv`, one row per test (597 rows,
506 of them E008 sequences).

**Frozen rules, checked against `experiments/PREREGISTRATION.md` "Common rules" (unchanged):**

| Rule | Value |
|---|---|
| DISC | t ≥ 3 in the hypothesis direction (one-sided) or \|t\| ≥ 3 (two-sided), AND BH-adjusted p ≤ 0.10 within the pre-registered family |
| CONF | same sign and \|t\| ≥ 2 |
| Minimum n | 30 |
| Directional tests | cost gate (net DISC, net CONF and net CONF at doubled cost all > 0, from an explicit CostConfig) |
| Adversarial checklist | required |
| Robustness period | reported, not gated |
| Placebo | inside the test where pre-registered (E000/E000b); no separate placebo gate |

**Families for the BH adjustment** (as pre-registered):

| Family | Tests |
|---|---|
| E000 / E000b | 18 tests each |
| E001 | 8 |
| E009 | 15 cells + 5 interactions = 20 |
| E002 | 2 (one-sided) |
| E003 | 4 |
| E004 | 2 |
| E005 | 1 |
| E006 | 6 |
| E007 | 1 |
| E008 | all 506 sequences in the v0.2 run |
| GC V2–V6 | 12 |

The adjusted p-values are recomputed by step-up BH from each table's raw p. Original tables stored only a pass flag.

**Inputs supplied by the audit:**
- **Adversarial record for E003 (speed → range): passed.** Evidence: M5, 15/15 years on spot 5m and 15m and silver,
  4/4 on GC; the independent R1 reproduction; 27/27 sensitivity cells; robust to block bootstraps and the ctrl10
  rule.
- **No other test has an adversarial record.** Phase-2's V5/V6 stress tests were post hoc, not the pre-registered
  checklist, so they are not used as one.
- **Cost:** directional tests carry the phase-1 cost only where the table stored it (`MGC/legacy_study013`, proxy).
  `net2_conf` was never stored.

## Result counts (central verdict on the stored records)
| Experiment | FAIL | INCONCLUSIVE | INVALID | PASS |
|---|---|---|---|---|
| E000 (flawed placebo) | 9 | 0 | 9 | 0 |
| E000b | 7 | 0 | 11 | 0 |
| E001 | 8 | 0 | 0 | 0 |
| E002 | 2 | 0 | 0 | 0 |
| E003 | 1 | 0 | 3 | 0 |
| E004 | 1 | 0 | 1 | 0 |
| E005 | 0 | 0 | 1 | 0 |
| E006 | 6 | 0 | 0 | 0 |
| E007 | 1 | 0 | 0 | 0 |
| E008 | 506 | 0 | 0 | 0 |
| E009 | 15 | 0 | 0 | 0 |
| E010 | 0 | 0 | 4 | 0 |
| GC V2–V6 | 10 | 2 | 0 | 0 |

**No test is PASS on its stored record.** Every INVALID comes from a **missing required field** (below), not from the
statistics.

## Disagreements: rule, field, threshold, observed value, cause
| Experiment / test | Original | Central | Rule and field | Threshold → observed | Cause |
|---|---|---|---|---|---|
| E000: 8 "CONFIRMED" cells + 1 "SIGN FLIPPED" | CONFIRMED / SIGN FLIPPED | INVALID | conf requires `n` | n present → **absent** (`e000_levels.py` never stored the confirmation n) | **Script inconsistency (missing data field).** The design flaw of E000 is separate and already documented |
| E000b: 10 cells with a confirmation run | 2 CONFIRMED, 8 NOT CONFIRMED | INVALID | same | same | Script inconsistency. **Supplementary** (conf n recomputed from v0.2 events + placebo): swing lows a/b → **INCONCLUSIVE** (CONF t −3.44 / +3.48 pass; adversarial checklist not run); swing highs a/b → **FAIL** (CONF \|t\| 1.07 < 2) |
| E003 speed → range | PASSES DISC+CONF (adversarial pending) | INVALID | conf `n` missing in the m4 table | — | Script inconsistency. **Supplementary** (conf n = 57,410 recomputed): **PASS**. DISC t 10.52, BH p ≈ 0; CONF t 8.34 ≥ 2, same sign; magnitude test (no cost gate); adversarial passed |
| E003 speed → direction | OBSERVED, NOT VALIDATED | INVALID | conf `n` missing; directional cost fields missing | conf \|t\| 0.43 (would FAIL anyway) | Missing fields. Statistically a FAIL at confirmation |
| E003 path efficiency → range | OBSERVED, NOT VALIDATED | INVALID | conf `n` missing | conf t 0.84 (would FAIL) | Missing field. Statistically a FAIL |
| E004 compression vs no-compression | PASSES DISC+CONF | INVALID | conf `n` missing | — | Missing field. Also the documented comparison-group **artifact**; the compression arm itself is a coin flip (50.1 %) |
| E005 attempt hazard | OBSERVED, NOT VALIDATED | INVALID | conf `n` missing | conf t −0.75 (would FAIL) | Missing field |
| E010 (4 rows) | NO GAIN / PATH ADDS INFORMATION | INVALID | discovery statistics absent | — | **Design not covered by `decide()`**: an out-of-sample model comparison, not a discovery/confirmation test. Its own pre-registered rule (CI of the gain > 0) is reported as before |
| GC V5 (late volume → range), V6 (volume → acceptance) | PASSES GDISC+GCONF (provisional) | INCONCLUSIVE | adversarial record required | none supplied | **Actual governance result.** Both passed DISC+CONF statistically but have no pre-registered adversarial run. The post-hoc stress tests attribute both to bar size; they are not promoted |
| E001, E002, E006, E007, E008, E009, other V-tests | NO EFFECT / REJECTED / OBSERVED | FAIL | discovery or confirmation thresholds | e.g. E009 engulfing mid: DISC t −3.28 passes, CONF \|t\| 1.95 < 2 → FAIL | Agree: statistical failures |

**Control sensitivity (ctrl10) central verdicts:** E009 NR7 low activity becomes INCONCLUSIVE (DISC and CONF pass,
adversarial not run). The sign of its discovery effect flips relative to the primary rule. Everything else is the
same or FAIL.

## Conclusions of the audit
1. The **only** test whose complete record satisfies every pre-registered condition is **E003 speed → future range**,
   once its unstored confirmation n is recomputed. It is a magnitude finding.
2. The swing-low E000b cells stay **INCONCLUSIVE**: confirmation passes, the adversarial checklist was never run, and
   the independent R2 shows decay (ROB t 1.26).
3. **Script inconsistency found:** four experiment scripts (e000, e000b, m4 finalize for E003/E004/E005) did not
   store the confirmation sample size. Fixing them is a new versioned code change and was not done in this audit.
   The supplementary verdicts were computed outside the stored records and are labelled as such.
4. **No historical verdict file was modified.** The original and central verdicts sit side by side in the CSV with
   the rules version.
