# GC volume research (phase 2, 2026-12-02)

Data: GC futures 5m from 1m, roll back-adjusted, real exchange volume.
- GDISC: 2023-11-06 → 2025-06-30 (116,509 bars).
- GCONF: 2025-07-01 → 2026-09-24 (87,782 bars).
- GSEEN: 2026-09-25 → 2026-11-08 (8,578 bars), previously inspected, **not a holdout**.

Spec: `experiments/PREREGISTRATION_P2.md`. Code: `experiments/p2_volume.py`, plus the post-hoc stress tests
`p2_volume_v5_check.py` and `p2_volume_v6_check.py`. Outputs: `experiments/results/p2_volume*`.

All GC data lies in periods that earlier studies had already read (DATA_AUDIT.md), so even a pass here is
provisional until it repeats on bars after 2026-12-02.

## Results
| # | Question | GDISC | GCONF | Verdict |
|---|---|---|---|---|
| V1 | Volume by time of day | The median 5m volume varies 10.9× across the day (16:00–19:00 ET lowest, 08:00–11:00 highest) | — | Raw volume is mostly a clock. `rv` (against the same slot) is the right measure |
| V2 | Volume per unit of range (deciles) | Range t 0.11, direction t 0.90 | — | NO EFFECT |
| V3 | High volume, low range ("possible absorption signature") | Range t −2.3 (failed BH), direction t 0.7 / 1.5 | — | NO EFFECT |
| V4 | Low volume, high range | t 0.5 / 0.7 / 0.9 | — | NO EFFECT |
| V5 | More volume late in the bar → bigger future range | +0.016, t 6.9 | +0.026, t 6.7 | Passed the pre-registered test, **then failed the stress test**: with bar speed and recent activity held fixed, t −1.7 (GDISC), −0.5 (GCONF). It was bar size, not volume |
| V5 | Late volume → direction | t −0.9 | — | NO EFFECT |
| V6 | Higher volume on the attempt bar → break accepted | slope +1.07, t 16.6 | +1.14, t 14.4 | Passed the pre-registered test, **then failed the stress test**: with bar speed held fixed the slope falls to +0.26; adding penetration and approach it **reverses** to −0.38 (t −4.4) / −0.47 (t −4.7). It was bar size and depth |
| V6 | Wick sweep reversal, high minus low volume | t −1.1 | — | NO EFFECT |
| V7 | Volume adds directional information beyond geometry (out of sample) | — | Log-loss gain −0.00008, CI below 0 | NO GAIN (slightly worse) |
| V8 | Volume improves range forecasts (out of sample) | — | MSE gain −0.00028, CI [−0.00057, −0.00004]; R² 0.442 → 0.441 | NO GAIN (slightly worse) |
| V9 | Splits by session / activity | No split shows a volume gain in the range forecast; high-volume-low-range bars in the top activity tercile have smaller future range (t −4.8, GDISC only) | — | Reported only |

## What this means
- **On GC 5m, OHLC bars already carry everything volume knows** about future range and direction. Every raw volume
  effect we found was bar size in disguise.
- **The "absorption signature" (high volume, little range) predicts nothing.** That matches the rule in the brief:
  without aggressor-side or order-book data, absorption cannot be claimed, and the OHLCV proxy has no value.
- **One new hypothesis came from the stress test, so it is NOT a finding.**
  - *H-V1 "effort without result":* among level breaks of the same bar size, penetration and approach, a higher
    relative volume makes acceptance LESS likely. It appeared in both GDISC and GCONF (t −4.4 / −4.7).
  - It was found after looking at all GC data, so it can only be tested on bars after 2026-12-02. It is
    pre-registered in ROADMAP.md.

## Limits
- Only 3 years of GC, all in the period earlier studies already read.
- 5m resolution: `vol2_share` splits a 5m bar into minutes 0–1 and 3–4.
- No bid/ask or aggressor data, so delta, footprint and absorption remain unobservable.
