# Candle behaviour taxonomy (definitions only; outcomes will be filled in by the experiments)

## Primitives (bar t, all computed causally)
Notation for bar t:
- R = H − L
- B = |C − O|
- UW = H − max(O, C)
- LW = min(O, C) − L
- If R = 0, the bar is classed **flat** and every ratio is undefined.

| Symbol | Definition |
|---|---|
| br | B / R (body ratio) |
| uw, lw | UW / R, LW / R |
| clv | (C − L) / R. Bearish tests use 1 − clv. |
| dir | sign(C − O) |
| A | ATR(14) **of bar t−1**, so the bar does not scale itself |
| S | median range of the same 5-minute time slot over the previous 20 trading days (seasonal scale) |
| rr | R / S. q_x means the x-th percentile of rr in the trailing same-slot history. |
| inside | H ≤ H[1] and L ≥ L[1] |
| outside | H > H[1] and L < L[1] |
| ER_n | \|C_t − C_{t−n}\| / Σ\|ΔC\| over n bars (Kaufman efficiency) |
| CR_n | mean(R, last n) / mean(R, the 20 bars before those) |
| NR_k | R_t is the smallest range of the last k bars |
| PE | path efficiency from 1m sub-bars: \|C − O\| / Σ\|ΔC_1m\| (5m bars and above only) |
| rv | volume / median volume of the same slot over 20 days (**GC only**) |
| Level set 𝓛 | Asia, London and NY high/low, PDH/PDL, PWH/PWL, EQH/EQL, confirmed swings, round numbers, VWAP and its bands |

Thresholds marked † are the default starting points. They are frozen on discovery data before any outcome is looked
at.

## Family A: directional expansion
| # | Behaviour | Definition (bull form; bear is the mirror) |
|---|---|---|
| 1–2 | Full-body expansion | dir = +1, br ≥ 0.8†, rr ≥ q80† |
| 3–4 | Partial-body expansion | dir = +1, 0.5 ≤ br < 0.8, rr ≥ q80 |
| 5 | High-efficiency directional | PE ≥ 0.7† (OHLC proxy: br ≥ 0.7 and clv ≥ 0.85) |
| 6 | Low-efficiency directional | rr ≥ q60 and PE ≤ 0.3 |
| 7 | Multi-range expansion | R ≥ 2.5 A, or rr ≥ q98 |
| 8 | Sudden impulse | rr ≥ q95 while the previous 3 bars are all ≤ q50 |
| 9 | Opening displacement | #1–4 on the first bar of a session open (18:00, 02:00/03:00, 08:20, 09:30) |
| 10 | Closing displacement | #1–4 in the last 2 bars before 13:30 or 16:55 New York time |
| 11 | Consecutive expansion | 2 or more bars of #1–4 in a row, same direction |
| 12 | Expansion after compression | #1–4 at t, and NR7 or CR_5 ≤ 0.6 at t−1 |
| 13 | Expansion into opposing liquidity | H reaches within 0.25 A of, or beyond, the nearest unswept level above |
| 14 | Expansion away from liquidity | Bar opens within 0.25 A of a level touched in the last 3 bars and closes away from it |
| 15 | Failed expansion (outcome label) | A close back beyond the expansion bar's open within 3 bars. Confirmed at that close. |

## Family B: rejection
| # | Behaviour | Definition |
|---|---|---|
| 16 / 17 | Upper / lower wick rejection | uw ≥ 0.5, rr ≥ q50, clv ≤ 0.5 (lower: mirror) |
| 18 | Double-sided rejection | uw ≥ 0.3, lw ≥ 0.3, br ≤ 0.3, rr ≥ q50 |
| 19 / 20 | Repeated rejection | 2 or more #16 bars within 5 bars, with highs within 0.2 A of each other |
| 21 | Rejection after a sweep | #16 where H > level ∈ 𝓛 and C < level |
| 22 | Rejection with no sweep | #16 with no level within [L − 0.1A, H + 0.1A] |
| 23 / 24 | Rejection at VWAP / at a band | H ≥ VWAP (or band) > C, with O below it |
| 25 / 26 | Rejection at a previous high / low | The wick crosses a confirmed swing |
| 27 | Rejection after an extended move | #16, with ER_10 ≥ 0.5 and a net move of ≥ 3 A into it over 10 bars |
| 28 | → then acceptance (label) | Accepted beyond the wick extreme within W bars (acceptance model, trap taxonomy §0) |
| 29 | → then continuation (label) | +1 A in the rejection's direction before any close beyond the wick extreme |
| 30 | → then immediate reversal (label) | The next 1–2 bars close beyond the rejection bar's opposite extreme, against it |

## Family C: compression and balance
| # | Behaviour | Definition |
|---|---|---|
| 31 | Inside bar | inside |
| 32 | Multiple inside bars | 2 or more consecutive bars, all inside the same mother bar |
| 33 | Narrow-range bar | rr ≤ q20 |
| 34 | NR compression | 3 or more bars in a row with rr ≤ q30, or NR7 |
| 35 | Symmetrical compression | Over n bars the regression slope of H is negative, the slope of L is positive, and the magnitudes are within 2× of each other |
| 36 | Biased compression | CR_n ≤ 0.6 and mean clv ≥ 0.65 (bull bias). Or: flat highs and rising lows. |
| 37 | Volatility contraction | Realised volatility over 10 bars / over 50 bars ≤ 0.5, seasonally adjusted |
| 38 / 39 | Contraction near resistance / support | #34 or #37 with the box edge within 0.5 A of a level |
| 40 | Compression after displacement | #1–4, then 2 or more bars inside that bar |
| 41 | Compression after a sweep | A sweep, then 2 or more NR bars |
| 42 | Compression inside a larger candle | Lower-timeframe #34 inside a higher-timeframe bar with rr ≥ q80 |
| 43 | → false breakout (label) | The box is breached, then a close back inside within W |
| 44 | → genuine expansion (label) | Box break, 2 or more closes beyond, and a move of at least one box height |

## Family D: two-sided exploration
| # | Behaviour | Definition |
|---|---|---|
| 45 | Outside bar | outside |
| 46 | Full-range expansion | outside and rr ≥ q80 |
| 47 | Two-sided liquidity exploration | Levels on both sides traded through within one bar or one session |
| 48 | Wide-range indecision | rr ≥ q80, br ≤ 0.2 |
| 49 / 50 | High- / low-volume two-sided bar | #48 with rv ≥ q80 or rv ≤ q30 (GC only) |
| 51 | Repeated high-low extensions | 3 or more of the last 5 bars make both a higher high and a lower low |
| 52 | Expansion that fails on both sides | Outside bar with 0.35 ≤ clv ≤ 0.65, then an inside bar |

## Family E: transitions
| # | Behaviour | Definition |
|---|---|---|
| 53 / 54 | Bull→bear / bear→bull transition | ER_5 ≥ 0.6 upward, then a bear bar closing below the low of the last bull bar |
| 55 | Momentum deterioration | Higher highs continue while the 3-bar mean of rr·br falls 3 bars in a row |
| 56 | Momentum recovery | #55, then a new #1–4 in the trend's direction |
| 57 | Exhaustion candidate | A move of ≥ 4 A over 10 bars, then a climax bar (rr ≥ q95) closing against the move, or followed by NR |
| 58 | **Possible** absorption signature | rv ≥ q90 with rr ≤ q40, at a level (GC only). Never called "absorption" without order-flow data. |
| 59 | Failed continuation (label) | A trend-direction break of a swing, then a close back inside within W |
| 60 | Failed reversal (label) | A CHoCH, then a close back beyond its origin within W |
| 61 | Reversal after an extended trend | #57, then a CHoCH within W |
| 62 | Trend resumption after rejection | A counter-trend #16/#17, then a new extreme in the trend's direction within W |
| 63 | Change in efficiency | ER_10 crosses from ≤ 0.2 to ≥ 0.5, or the reverse |
| 64 | Change in persistence | The 20-bar sign autocorrelation, or variance ratio VR(2), changes sign |

## Families I added (each has a stated mechanism, not just a shape)
| Family | Why it might matter | Example definitions |
|---|---|---|
| F. Real auctions and fixed flows | The LBMA gold price is set by actual auctions at 10:30 and 15:00 London time (05:30/10:00 New York). There is published work on price behaviour around the fix (e.g. Caminschi & Heaney, *J. Futures Markets* 2014). COMEX also opens at 08:20 and closes at 13:30. | Bars within ±15 minutes of each scheduled time against matched non-event bars |
| G. Round numbers | Osler (2003, *J. Finance*) found that take-profit orders cluster at round numbers and stop orders cluster just beyond them. That predicts reversals at round numbers and acceleration once price crosses them. | Touches of $10/$50/$100 levels versus placebo prices |
| H. The 18:00 reopen gap | [PRIOR] the only real pattern in the edge search: an MGC reopen gap of +0.42 pt per day, smaller than costs | Gap fill versus continuation, by gap size |
| I. Volatility clustering | Large ranges are followed by large ranges (well documented) | Magnitude outcomes after rr deciles |
| J. Scheduled releases | 08:30 CPI/NFP/PCE, 10:00, 14:00 FOMC | Needs a calendar first (blocked) |
