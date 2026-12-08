# Milestone 5: research integrity report and decision summary

The scope stayed as instructed: no new features or hypotheses, no change to the pre-registration or the primary
control rule, no holdout export or inspection, no VOLATILITY_PLAN work, no signals or execution.

## Status of every finding (after the control sensitivity and the central decide() audit)
| Finding | Status | Evidence |
|---|---|---|
| **E003 fast candle → bigger next-10-bar range** | **VALIDATED (magnitude only)** | Central decide PASS (supplementary conf n 57,410). DISC +0.132 [0.108, 0.157] t 10.5; CONF +0.159 t 8.3; ROB t 8.6. ctrl10: DISC +0.111 t 8.8, CONF t 8.3. Holds at 80 % coverage, in independent R1, and on other markets (M5). Practical value modest: +2.2–2.6 % MSE |
| E000b swing-low break vs outward placebo | **INCONCLUSIVE, decaying** | CONF passes (\|t\| ≈ 3.4); adversarial checklist never run; R2 ROB t 1.26 |
| E000b swing highs | NOT VALIDATED (FAIL) | CONF \|t\| 1.07 |
| E003 speed → direction | NOT VALIDATED (FAIL) | CONF \|t\| 0.43 |
| E003 path efficiency → range | NOT VALIDATED | CONF t 0.84; under ctrl10, DISC also fails |
| E001 wick rejection (all 8) | REJECTED / no effect | FAIL under both control rules |
| E002, E005, E006, E007, E008 (506 sequences) | REJECTED / no effect | FAIL |
| E004 compression | NOT VALIDATED (control artifact) | Compression arm 50.1 % |
| E009 candle cells (15) | NOT VALIDATED | FAIL under the primary rule. NR7 low activity **flips sign** under ctrl10, a control-construction artifact |
| E010 path information | as pre-registered (outside decide()'s design) | Unchanged |
| GC volume V2–V4 | REJECTED | FAIL |
| GC volume V5, V6 | **INCONCLUSIVE** | Statistically pass but no adversarial record; post-hoc stress tests show the effect is bar size |
| Full-body expansion mean reversion | **EXPLORATORY only** (not tested as a hypothesis) | Weakens under ctrl10 (CONF t −2.19 → −1.08) |

**No directional (buy/sell) finding exists at any status.**

## Integrity issues found in this milestone
1. **Missing stored field:** the e000, e000b and m4 scripts never saved the confirmation n. That made 25 central
   verdicts INVALID until it was recomputed. The fix would be a versioned code change (not done; recorded).
2. **Control-rule dependence:** small-bar (NR7/inside-bar) magnitude effects depend on the control rule. Any future
   finding must report both control rules before promotion.
3. **Governance gap:** V5/V6 were labelled "PASSES (provisional)" by the script, but the central rule says
   INCONCLUSIVE without a pre-registered adversarial run. The central label governs.
4. **No discrepancy** between any manifest hash and the disk. The primary rerun is deterministic. 107 tests pass.

## Decision summary
- **Survived:** one finding. A fast candle is followed by a larger 10-bar range. It is a volatility/magnitude
  effect, robust to the control rule, coverage, independent reproduction and other markets. Its practical value is
  small.
- **Changed:** the E009 small-bar cells and E003 path efficiency changed labels under ctrl10 (the NR7 low-activity
  sign flipped). The full-body observation weakened. The central audit turned 25 script verdicts INVALID (plus 4 E010 rows outside its design) because of
  a missing field, not because of the statistics. No FAIL became PASS.
- **Inconclusive:** E000b swing-low breaks (decaying, no adversarial run); GC V5/V6 (no adversarial run; bar-size
  explanation).
- **Ready to proceed?** Yes, to the **next protective step only**: seal the clean forward holdout (export after the
  2026-12-02 cutoff, hash, define the first eligible bar) before VOLATILITY_PLAN. Two pre-conditions are recommended:
  (a) a versioned fix so the experiment scripts store the confirmation n; (b) a rule that every new test reports
  both the primary and ctrl10 control results. The project is **not** ready for any directional or trading use.
