# Independent reproduction of the two surviving findings (2026-12-02)

Code: `experiments/p2_reproduce.py`. Written from scratch: it does not use the `ci` package. Bars, seasonal scales,
outcomes, pivots, attempts, placebo and statistics are all re-implemented from the raw lake 1m file. It also uses a
**different control method**: slot × year fixed effects instead of matched sampling. Output:
`experiments/results/p2_reproduction.txt`, `p2_r1_sensitivity.csv`, `p2_r1_forecast.csv`.

## 1. Fast candle → larger future range: REPRODUCED, robust, modest practical value
- **Dataset:** spot XAU/USD 5m, 2012-01-02 → 2026-09-24 (1,035,986 bars, rebuilt independently).
- **Event:** the bar's range ranks in the top 10 % of the same 5-minute slot over the previous 20 trading days; not a
  doji.
- **Outcome:** range of the next 10 bars ÷ (10 × the slot's seasonal median range).
- **Agreement with phase 1:** speed percentile, seasonal scale and outcome are **identical on 1,029,628 of 1,029,628
  shared bars**.

| Period | Events | Non-overlapping events | Distinct days | Effect (ratio) | 95 % CI (day bootstrap) | t | p | Median 10-bar range, all bars → fast bars (pt) | Effect in pt |
|---|---|---|---|---|---|---|---|---|---|
| DISC 2012–19 | 77,410 | 27,194 | 2,052 | +0.188 | [+0.167, +0.213] | 15.4 | 2e-53 | 2.22 → 2.82 | +1.17 |
| CONF 2020 → 2023-06 | 34,037 | 11,372 | 903 | +0.234 | [+0.200, +0.272] | 12.4 | 3e-35 | 3.63 → 4.71 | +2.50 |
| ROB 2023-07 → 2026-09 | 34,441 | 10,793 | 833 | +0.244 | [+0.209, +0.288] | 12.0 | 3e-33 | 6.90 → 9.09 | +4.68 |

Distribution of the outcome ratio (p10 / p25 / p50 / p75 / p90), DISC:
- all bars: 0.19 / 0.25 / 0.35 / 0.50 / 0.72
- fast bars: 0.25 / 0.33 / 0.46 / 0.67 / 1.02

The whole distribution shifts up, not just the tail.

**Sensitivity.** Speed cut-off 0.8 / 0.9 / 0.95 × horizon 5 / 10 / 20 bars × seasonal window 10 / 20 / 40 days.
**27 of 27 cells** are positive with t ≥ 3 in all three periods. The effect is larger at shorter horizons (5 bars:
+0.23 to +0.57) and fades with time (20 bars: +0.09 to +0.25), as volatility clustering predicts.

**Other markets** (phase-1 M5, same definition, matched controls): spot 15m t 13.6, GC 5m t 12.4 (4/4 years),
silver 5m t 18.8 (15/15 years).

**Practical value, out of sample** (fit 2012–19, tested on later data; target = log of the 10-bar range ratio):

| Model | R² CONF | R² ROB |
|---|---|---|
| M0 time-slot average only | 0.105 | 0.085 |
| M1 + recent activity (last 12 bars) | 0.357 | 0.360 |
| M1b + ATR / seasonal | 0.358 | 0.362 |
| **M2 + this bar's speed** | **0.373** | **0.376** |
| M3 + top-decile dummy | 0.373 | 0.376 |

- Adding the bar's speed to "what you already know about recent volatility" cuts forecast error by **2.2–2.6 %**
  (95 % CI excludes 0 in both periods).
- Most of the forecasting power comes from recent activity (R² 0.10 → 0.36). Speed adds a small but reliable extra
  piece.
- A top-decile flag adds nothing once speed is in the model: the relationship is continuous, not a threshold.

**Verdict: VALIDATED as a magnitude finding, with modest practical size.** Use it to scale expected range and stops,
inside a volatility model. It says nothing about direction.

## 2. Swing-level breaks cleaner than outward placebo: DOWNGRADED
Independent pivots (k = 5), attempt coding and placebo. Attempts that open beyond the level are skipped without
using up the level.

| | DISC P(accepted) real − placebo | CONF | ROB | Years positive |
|---|---|---|---|---|
| Swing lows | +4.1 pp (t 6.9) | +2.1 pp (t 2.2) | +1.2 pp (t 1.3) | 15/15 |
| Swing highs | +3.2 pp (t 5.1) | +2.4 pp (t 2.7) | +0.6 pp (t 0.6) | 12/15 |

**What changed against phase 1.** Phase 1 found swing **highs** not confirmed (CONF t 1.3). The independent code
confirms them (t 2.7). The difference comes from coding choices: phase 1 counted an attempt that opened beyond the
level and let it use up the level. The verdict depends on that detail, which is a warning sign in itself.

**Sensitivity** (one factor at a time; P(accepted), CONF t):
- lows: k = 3: 4.9; k = 8: 2.7; band 0.25–0.75: 2.7; band 1.5–3.0: −0.6; W = 2: 3.1; W = 5: 1.75
- highs: 2.1 / 1.4 / 2.2 / −0.7 / 1.0 / 1.3

**ROB 2023–26 is not significant in most cells.** Yearly differences fall from about +4–7 pp (2012–2019) to about
0–2 pp (2022–2026).

**Verdict: HISTORICAL, DECAYING, IMPLEMENTATION-SENSITIVE.** Breaks of confirmed swing points were slightly more
likely to be accepted than breaks of unmarked prices in 2012–2021. The effect has faded to around zero in recent
years. It is not established for today's market. It is a statement about breaks *holding*, not about direction, and
it does not support a general liquidity theory.
