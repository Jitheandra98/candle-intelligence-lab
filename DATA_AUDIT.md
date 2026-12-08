# Data integrity and holdout audit, with data-access record (2026-12-02)

## 1. The review's holdout question: answered
The review is right. The phase-1 report called GC data after 2026-09-24 the "clean forward" window, but it had
already been read, both before this lab and inside it.

| Who read GC/MGC data after 2026-09-24 | What was looked at | Source |
|---|---|---|
| Replay watch (2026-11-07) | The owner's MGC 30m replay, Sep 8 → Nov 6 2026, narrated bar by bar with Desk Context | research/replay_watch_2026-11-07 |
| QF PRO v2 (2026-11-11) | The last 10k GC bars, Sep 17 → Nov 8 2026, traded | research/qf_institutional_pro_2026-11-11 |
| Structure exits (2026-11-09) | "Unseen" GC, trades Sep 25 → Nov 8 2026 | research/structure_exits_2026-11-09/RESULTS.md:91 |
| Fixed-exit search / paper account (2026-11-09) | MGC Sep 25 → Nov 6 2026 | research/fixed_exit_search_2026-11-09, paper_account_2026-11-09 |
| **This lab, phase 1 (M5)** | Break continuation and the size findings on GC including Sep 25 → Nov 8 2026; interpretation demo bars 2026-10-01 and 2026-10-02 | experiments/m5_adversarial.py, FINDINGS_REPORT |
| **This lab, phase 2** | The GSEEN window (2026-09-25 → 11-08), reported next to every GC test | experiments/p2_volume.py |

**Conclusion.** No historical gold data in our files is untouched. Every bar up to 2026-11-08 (GC/MGC) and
2026-09-24 (spot) has influenced research decisions somewhere. From now on:
- **The clean holdout begins with bars after 2026-12-02.** They are not in our files yet. They must be exported
  (TradingView GC1!/MGC1! 1m), stored under `data/holdout/`, logged below, and opened only by a pre-registered test.
- Every result in this lab is therefore in-sample in the strict sense, including the "confirmation" and
  "robustness" periods. Their value is that they were *used once, after the design was frozen*. They are not unseen.
- The FINDINGS_REPORT label "CLEAN FORWARD" is withdrawn and replaced by "GSEEN (previously inspected)".

## 2. Data-access record (each period, when, by which experiment)
| Date | Experiment | Data and period opened | Opened for |
|---|---|---|---|
| 2026-12-02 | Stage 1 data check | Spot 2012 → 2026-09; GC 1m/5m; MGC 5m (ranges, volume, basis) | Integrity only |
| 2026-12-02 | M2 build, sanity report | All processed datasets (descriptive counts only) | Integrity only |
| 2026-12-02 | E000, E000b | spot 5m DISC; CONF and ROB for discovery passers | Tests |
| 2026-12-02 | E001, E009, E002 | spot 5m DISC; CONF/ROB for passers (E002 all periods by design: 2×2 table) | Tests |
| 2026-12-02 | E003–E010 | spot 5m DISC; CONF/ROB for passers; E010 CONF and ROB (evaluation) | Tests |
| 2026-12-02 | M5 (twice: biased, then fixed controls) | spot 5m/15m all periods; GC 5m all incl. Sep 25 → Nov 8; silver 5m all | Stress tests |
| 2026-12-02 | Interpretation demo | GC bars 2026-10-01 21:05 and 2026-10-02 08:35 | Demonstration |
| 2026-12-02 | Phase 2 reproduction | spot 5m all periods | Reproduction |
| 2026-12-02 | Phase 2 GC volume | gc_5m GDISC; GCONF and GSEEN for passers; V7/V8 GCONF and GSEEN | Tests |
| 2026-12-02 | Phase 2 V5/V6 checks | gc_5m all three windows | Stress tests (post hoc) |

## 3. Integrity checks and their status
| Check | Status |
|---|---|
| GC roll steps (20 rolls, +15 to +59 pt) | Fixed: back-adjusted, `test_rolls_found_and_removed` |
| 1m → 5m rebuild against the vendor 5m file | 99.96 % identical (mismatch only on roll bars) |
| Feature look-ahead | Truncation + future-mutation tests pass |
| Event look-ahead | Event truncation test passes; the store refuses events that decide before they happen |
| Control-sampler look-ahead | Found in phase 1 M5, fixed, `test_controls_causal` |
| Placebo design bias | Found in E000, corrected in E000b |
| Independent reproduction | Speed → range: new code gives identical values on 1,029,628 bars. Swing levels: an implementation difference changed the swing-high verdict (REPRODUCTION_REPORT §2) |
| DST fall-back hour | Merged into one bar; flagged `complete = False` |
| Spot data = one vendor's quotes, no volume | Labelled everywhere (TWAP, not VWAP) |
| Spot/futures basis instability (Dec 2024 – Feb 2025, Aug 2025) | Documented; spot levels and GC levels can differ in those weeks |
| Costs | Previous single 0.4 pt figure replaced by per-instrument scenarios (COSTS.md) |
