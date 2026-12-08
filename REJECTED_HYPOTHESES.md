# Hypotheses rejected or not established, and why (updated 2026-12-02 after phase 2)

| # | Hypothesis | Why it is rejected or not established | Source |
|---|---|---|---|
| 1 | A sweep of a Desk Context level leads to a reversal | Real levels reverse no more than unmarked prices just beyond them (−0.22 to +0.20 ATR, no cell t ≥ 3) | E000b |
| 2 | Session, day and week levels "reject" price more than ordinary prices | Discovery showed the opposite (more acceptance); none confirmed | E000b |
| 3 | Long wicks predict reversal, especially at a swept level or the VWAP band | 8 location cells, all \|t\| < 1.5 | E001 |
| 4 | Candle patterns mean different things in high and low volatility (direction) | No directional effect in any regime | E009 |
| 5 | NR7 / inside bars predict smaller (or larger) future range | Sign flipped between periods | E009 |
| 6 | Sweep + displacement beats sweep alone | Interaction t +0.48 / −0.36 | E002 |
| 7 | Acceptance beats a simple breakout close | t −0.97 / +1.37 | E006 |
| 8 | A close through a level continues | +0.02 ATR, t 0.7 once controls were fixed. The earlier "pass" came from my control-sampler bug | E006, M5 |
| 9 | A failed breakout reverses (trap payoff) | t 0.6 / −0.7 | E006 |
| 10 | Levels weaken with each failed attempt | Discovery only; not confirmed (t −0.75) | E005 |
| 11 | Retests weaken broken levels | t 0.6 | E007 |
| 12 | A big candle followed by compression breaks in its direction | 50.1 %: a coin flip. The comparison group's 71 % came from how that group was defined | E004 |
| 13 | Fast candles predict continuation or exhaustion | Sign flipped between periods | E003 |
| 14 | 3–4 bar sequences predict direction | 0 of 512 survive multiple-testing correction; best result about chance | E008 |
| 15 | Intrabar 1m path predicts direction | Zero out-of-sample gain | E010 |
| 16 | Intrabar path materially improves range forecasts | Real but 0.1 % of variance | E010 |
| 17 | Swing-point breaks are cleaner than unmarked prices (as a current-market fact) | True in 2012–21. It has decayed to about 0 since 2023 and depends on implementation details. Kept only as a historical observation | E000b, REPRODUCTION §2 |
| 18 | Volume per unit of range predicts range or direction | t 0.1 / 0.9 | V2 |
| 19 | High-volume, low-range bars ("absorption signature") predict anything | t −2.3 (failed BH), direction t < 1.5 | V3 |
| 20 | Low-volume, high-range bars predict anything | All \|t\| < 1 | V4 |
| 21 | Late-in-bar volume predicts bigger ranges | Disappears once bar speed and activity are controlled (t −0.5) | V5 + stress test |
| 22 | High volume makes a level break more likely to hold | Bar size and depth explain it; controlled, the sign reverses | V6 + stress test |
| 23 | Volume adds out-of-sample information beyond price (range or direction) | Both gains slightly negative, CI below 0 | V7, V8 |
| 24 | Higher-timeframe 1H bias makes sweeps work | Earlier studies: no improvement | asia_sweep_theorem, tokyo_obfvg |

**Still standing:**
- **Fast candles → bigger future range.** Validated and reproduced by independent code; a modest 2–3 % forecast
  gain beyond known volatility.
- **New hypotheses, to be tested only on data after 2026-12-02:** H-V1 "effort without result" and the
  VOLATILITY / REGIME / MTF programmes.
