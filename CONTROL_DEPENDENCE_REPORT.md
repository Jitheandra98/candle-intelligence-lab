# Control dependence report (v0.2 primary data, spot XAU/USD 5m)

- **Script:** `scripts/control_dependence.py`
- **Outputs:** `experiments/results_v02/control_diagnostics_v02.csv`, `control_dependence_inference_v02.csv`
- **Controls:** 5 per event, matched on (30-minute slot × activity tercile × 1H bias). An event bar and the 3 bars
  after it are excluded; bars **before** events stay eligible, as the A2 look-ahead fix requires.
- **Window:** 10 bars.

## Reuse and overlap
| Family | Period | Events | Draws | Unique controls | Reuse mean / p99 / max | Consecutive-gap overlap | …across day boundary | Control in an event window | Greedy non-overlap events* | Event days |
|---|---|---|---|---|---|---|---|---|---|---|
| E001 bull lower-wick | DISC | 38,377 | 191,875 | 166,650 | 1.15 / 3 / 7 | 54.2 % | 0.5 % | 19.8 % | 21,886 | 2,054 |
| E001 bull lower-wick | CONF | 15,981 | 79,790 | 75,640 | 1.05 / 2 / 4 | 55.4 % | 0.5 % | 7.1 % | 9,001 | 902 |
| E001 bear upper-wick | DISC | 37,700 | 188,495 | 164,167 | 1.15 / 3 / 7 | 53.5 % | 0.4 % | 19.7 % | 21,682 | 2,049 |
| E009 full-body expansion | DISC | 29,933 | 149,645 | 132,943 | 1.13 / 3 / 5 | 46.9 % | 0.5 % | 18.9 % | 18,576 | 2,052 |
| Fast candle (speed ≥ 0.9) | DISC | 76,520 | 382,585 | 249,073 | 1.54 / 4 / 10 | 79.3 % | 0.4 % | 23.7 % | 26,906 | 2,051 |
| Fast candle (speed ≥ 0.9) | CONF | 33,543 | 167,440 | 142,674 | 1.17 / 3 / 6 | 81.1 % | 0.5 % | 7.0 % | 11,222 | 903 |

\*The greedy non-overlap count is a diagnostic. It is **not** an effective independent sample size.

## Inference: day-clustered SE beside block bootstraps over scheduled sessions
The bootstraps use 1,000 replicates and are observation-weighted. Blocks run over consecutive **scheduled** sessions
(`fx_spot_xau_v2`), so data holes stay in place as empty days.

| Family | Period | Effect | SE, day-clustered | SE, 1-day bootstrap | SE, 2-session bootstrap | t (clustered) | 95 % CI (2-session) | Empty sessions |
|---|---|---|---|---|---|---|---|---|
| E001 bull lower-wick (fwd_10) | DISC | −0.020 | 0.0177 | 0.0176 | 0.0170 | −1.14 | [−0.051, +0.014] | 22 |
| E001 bull lower-wick | CONF | −0.024 | 0.0270 | 0.0262 | 0.0264 | −0.90 | [−0.077, +0.030] | 10 |
| E001 bear upper-wick | DISC | +0.028 | 0.0182 | 0.0184 | 0.0177 | +1.54 | [−0.007, +0.063] | 27 |
| E001 bear upper-wick | CONF | +0.001 | 0.0266 | 0.0263 | 0.0250 | +0.05 | [−0.045, +0.054] | 9 |
| Full-body expansion, all regimes (fwd_10) | DISC | −0.046 | 0.0174 | 0.0168 | 0.0177 | −2.65 | [−0.082, −0.012] | 24 |
| Full-body expansion, all regimes | CONF | −0.051 | 0.0235 | 0.0233 | 0.0232 | −2.19 | [−0.096, −0.006] | 13 |
| Fast candle (frange_10) | DISC | +0.107 | 0.0125 | 0.0123 | 0.0145 | +8.52 | [+0.082, +0.139] | 25 |
| Fast candle | CONF | +0.117 | 0.0190 | 0.0179 | 0.0207 | +6.18 | [+0.078, +0.160] | 9 |

## Reading
- **The three SEs agree closely.** The 2-session bootstrap is at most about 16 % wider than the day-clustered SE
  (fast candle, DISC: 0.0145 against 0.0125). No conclusion changes:
  - the fast-candle magnitude effect stays clearly non-zero;
  - the wick families stay null.
- **Overlap is high** (47–81 % of consecutive events fall within 10 bars), but it almost never crosses a trading-day
  boundary (about 0.5 %). That is why day clustering and day-block resampling give similar answers. The 2-session
  variant is the check for the cross-day part.
- **Control reuse is modest.** The highest is the fast candle in DISC: mean 1.54, at most 10 draws of one bar.
- **About 20 % of control draws sit inside an event window in DISC** (7 % in CONF). As the reviewer noted, this can
  distort estimates in either direction, not only dilute them. A causal sensitivity run that excludes the 10 bars
  after every event is listed as the next check. It was not run in this rebuild.
- **Exploratory observation, NOT a pre-registered test:** full-body expansion pooled across regimes shows a small
  mean reversion, −0.05 ATR (t −2.65 DISC, −2.19 CONF). The pre-registered tests were per-regime (E009), and none
  reached t ≥ 3. At 0.3–0.6 ATR round-trip cost on 5m it is far below costs. It is recorded only as a possible
  future hypothesis, on new data.
