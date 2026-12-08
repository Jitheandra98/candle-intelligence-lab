# Execution costs per instrument (2026-12-02)

## Where the old "0.4 pt" came from
Phase 1 used 0.4 pt per round trip, everywhere. That number is Study 013's assumption for **MGC**: $4 per round
trip at $10 per point. Phase 1 applied it to **spot XAU/USD** bars as a stand-in for MGC. That mixed two different
instruments. It is replaced below.

## Model
Round-trip cost (points) = commission and fees ÷ point value + spread crossed + slippage.

These are **assumptions**, to be replaced by the owner's broker statement (the owner chose "not now" on 2026-11-09).

| Instrument | Point value | Tick | Fees + commission round trip | Spread crossed | Slippage per round trip | Total low / base / high (pt) |
|---|---|---|---|---|---|---|
| GC | $100 | 0.10 = $10 | $4 / $6 / $8 | 0.10 | 0 / 0.10 / 0.20 | **0.14 / 0.26 / 0.38** |
| MGC | $10 | 0.10 = $1 | $1.5 / $2.5 / $3.5 | 0.10 | 0 / 0.10 / 0.20 | **0.25 / 0.45 / 0.65** |
| XAU/USD CFD | broker | 0.01 | usually 0 (in the spread) | 0.15 / 0.30 / 0.45 | 0 / 0.05 / 0.10 | **0.15 / 0.35 / 0.55** |

## Cost as a share of a bar's ATR, on each instrument's own bars (`experiments/results/p2_costs.csv`)
| Bars | Instrument | Years | Median ATR (pt) | Base cost / ATR (low – high) |
|---|---|---|---|---|
| GC 5m | GC | 2023–24 | 1.47 | 0.18 (0.10–0.26) |
| GC 5m | GC | 2025–26 | 3.96 | 0.07 (0.04–0.10) |
| GC 5m | MGC | 2023–24 | 1.47 | 0.31 (0.17–0.44) |
| GC 5m | MGC | 2025–26 | 3.96 | 0.11 (0.06–0.16) |
| Spot 5m | CFD | 2012–19 | 0.71 | 0.49 (0.21–0.77) |
| Spot 5m | CFD | 2020–22 | 1.19 | 0.29 (0.13–0.46) |
| Spot 5m | CFD | 2025–26 | 3.85 | 0.09 (0.04–0.14) |
| GC 15m | MGC | 2025–26 | 7.27 | 0.06 (0.03–0.09) |

**What this changes.** Costs were a heavy burden on 5m gold before 2023: half an ATR on a spot CFD in 2012–19. With
2025–26 volatility they are about a tenth of an ATR, even for MGC. Today a directional effect of around +0.15 ATR
per trade would be economically interesting. **No directional effect of any size passed.** So costs are not why the
answer is "no edge". There is no direction to pay costs on.
