# Multi-timeframe experiment catalogue (Phase 5, pre-registered design, 2026-12-02)

**Timeframes:** 1m, 5m, 15m, 1h and 4h. All are built from the same 1m bars on the 18:00 anchor
(`context.aggregate`).
- Higher-timeframe (HTF) values are always taken from **completed** HTF bars, read at the lower-timeframe (LTF) bar's
  close.
- Path features of LTF bars inside an HTF bar are computed only from LTF bars that have already closed.

**Main data:** spot 1m → all timeframes, 2012 → 2026-09. Replication on GC. Clean holdout after 2026-12-02.

| ID | Question | LTF event | HTF state | Outcome | Control |
|---|---|---|---|---|---|
| MTF-1 | Does the HTF trend change what an LTF breakout does next? | 5m close through a level / swing | 1h and 4h EMA50 bias and DMI trend: with / against / flat | fwd_10 in the break direction; frange | Matched LTF breakouts in flat HTF |
| MTF-2 | HTF balance against LTF expansion | 5m fast candle (top decile) | 1h balance (ADX < 20, low ER) against 1h trend | Future range at 5m and 1h | Same event, other HTF state |
| MTF-3 | Conflicting timeframes | 5m, 15m and 1h trend signs | All agree / 2 of 3 / conflict | Sign autocorrelation and range over the next hour | Unconditional |
| MTF-4 | Volatility agreement | 5m activity tercile against 1h activity tercile | Agree / disagree | 1h future range | HAR baseline from VOLATILITY_PLAN |
| MTF-5 | Is LTF path information incremental once HTF context is known? | 1m path features inside the forming 15m bar (completed minutes only) | 15m and 1h state | 15m future range and direction | Model with HTF context only; out-of-sample gain |
| MTF-6 | LTF sweep at an HTF level | 5m sweep of a 4h swing or the previous week's high/low | 4h trend | fwd_10 away from the level | Outward placebo levels (E000b method) |
| MTF-7 | Fractal similarity | The same event definitions on 5m, 15m and 1h | — | Effect size in ATR units by timeframe | Do effects scale or vanish with timeframe? |

**Pass bar:**
- DISC t ≥ 3 after BH across this catalogue;
- CONF same sign, t ≥ 2;
- an incremental out-of-sample gain against the HTF-only model (MTF-4 and MTF-5);
- directional tests net of COSTS.md base cost for the instrument;
- a final single opening of the clean holdout.

**Known risks:**
- HTF bars and the 18:00 anchor make 4h bars uneven around the 17:00 break. 4h results get a session-aligned
  variant as well.
- MTF-5 is the most leakage-prone experiment. It gets its own truncation test before it runs.
