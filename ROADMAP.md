# Research roadmap (updated 2026-12-02 after phase 2)

## Where we stand
| Capability | Status |
|---|---|
| Directional information from candles, levels, sweeps, sequences, volume | **None found** (24 rejected or unestablished hypotheses, REJECTED_HYPOTHESES.md) |
| Magnitude: fast candle → bigger range | **Validated**, reproduced by independent code, all markets and years; modest practical gain (+2–3 % beyond recent volatility) |
| Volume (GC) beyond price | No incremental information found |
| Clean holdout | Does not exist yet: starts with bars after 2026-12-02 |

## Next phases, in order (each pre-registered and added to the ledger before it runs)
1. **Collect the clean holdout.** Weekly export of GC1! and MGC1! 1m bars from TradingView into `data/holdout/`
   (logged in DATA_AUDIT §2, never read outside a pre-registered test). This needs the owner's TradingView export,
   or the CDP bridge with the owner's approval.
2. **Volatility intelligence** (VOLATILITY_PLAN.md). It has the most promise: it builds directly on the one
   validated finding. The goal is a calibrated expected-range and P(range > k ATR) model that beats R² 0.37 out of
   sample.
3. **Regime intelligence** (REGIME_PLAN.md). Does prior state change what an event means? Includes the one
   replay-watch thread (sweeps in TRANSITION).
4. **Multi-timeframe** (MTF_CATALOGUE.md), after the volatility model exists, because it is the baseline for
   MTF-4 and MTF-5.
5. **Order flow** (needs a decision and a budget): GC/MGC tick data with aggressor side, either historical from a
   paid vendor or recorded going forward free from a demo feed. Until then, no absorption, delta or stop-cascade
   claims.
6. **Pre-registered holdout tests, run once when 3+ months of new data exist:**
   - fast candle → range on new GC data;
   - **H-V1 "effort without result"**: among level-break bars with matched size, penetration and approach, relative
     volume ≥ 0.8 against ≤ 0.2 has a lower P(accepted). One-sided, day-clustered t ≥ 2 to pass.

## What QuantumFlow / Desk Context may use now
Only the volatility finding, and only as context: an expected-range row, a cost-share row and a time-of-day-
normalised speed measure (INTEGRATION_PLAN.md). The BUY/SELL engine stays paused.
