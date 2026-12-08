# Stage 9: how the findings may feed Desk Context / QuantumFlow (design only)

Rule from the brief: *do not automatically translate every discovery into a trading rule.* Only VALIDATED findings may
reach the decision engine, and only in the role they were validated for.

## What is validated (FINDINGS_REPORT.md)
1. **Fast candles are followed by bigger moves (magnitude, not direction).** A bar in the top speed decile, measured
   against the same time slot, is followed by a larger 10-bar range than matched bars. This held in 15 of 15 years on
   spot gold 5m and 15m, in 4 of 4 years on GC with real volume, and in silver.
2. ~~Real swing lows break more cleanly than unmarked prices~~: downgraded in phase 2 to historical and decaying
   (REPRODUCTION_REPORT §2). Not used.

No directional finding is validated. The BUY/SELL engine therefore has **no validated directional input**.

## Proposed Desk Context v2 changes (context only, no signals)
| Change | Why | Source |
|---|---|---|
| (cost row) use per-instrument costs from COSTS.md, not a single 0.4 pt | Phase-2 cost audit | COSTS.md |
| Replace the ATR percentile with a **time-of-day-normalised speed percentile** (this bar's range against the same 5-minute slot over the last 20 days) | The current percentile mostly measures the clock (audit B3.4) | anatomy.seasonal_stats |
| Add an **"expected range, next 10 bars"** row (ratio to average) from the speed decile | The one validated, cross-market finding; it sizes stops and flags when costs dominate | E003 + M5 |
| Add a **cost-share row**: round-trip cost / expected 10-bar range | On 5m spot the cost is 0.19–0.59 ATR (median by period); directional ideas need to beat that | M5 |
| Change sweep alerts to say **"swept, unconfirmed"** at the attempt bar and **"failed break / accepted"** only when resolved | One-bar sweep test (audit B3.1) and the attempt/resolution grammar | events.level_attempts |
| Remove any implication that a sweep means reversal; optionally show the measured stats from the interpretation engine | E000b: real levels did not reverse more than unmarked prices | interpret.py |
| Add PWH/PWL to the sweep checks | Audit B3.2 | |

## What a future BUY/SELL engine must do before it can use anything here
1. A pre-registered spec with a directional hypothesis that is NOT one of the rejected ones (FINDINGS_REPORT section 3).
2. It must pass the same bar: discovery t ≥ 3 after BH, confirmation t ≥ 2, beats matched controls and placebo, net
   of doubled costs, and the adversarial checklist.
3. A forward paper period on GC/MGC after 2026-09-24, since no clean historical holdout is left.
4. The volatility finding may be used **only** for sizing and no-trade filters (for example, skip when cost /
   expected range > 0.3), never as a direction.

## Engine hook (already built)
`ci.interpret.interpret(dataset, time)` returns the A–J structure. `VALIDATED_DIRECTIONAL` is empty. A directional
reading can appear only after an entry is added there, with the validation evidence linked.
