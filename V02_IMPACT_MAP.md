# v0.2 impact map (2026-12-02): which experiments each correction touches

Legend:
- **N** = numerical outcome may change → must be re-run on v0.2 data.
- **P** = presentation or interpretation only.
- **–** = not affected.
- Proposed P0b fixes are marked "(P0b)". They are not implemented yet.

| Experiment | A interpreter as-of | B DST grouping | C gap censoring | D1 costs | D2 complete HTF | P0b logit | P0b paths | P0b ATR seed |
|---|---|---|---|---|---|---|---|---|
| Data build (bars) | – | – (identical, verified) | – | – | – | – | – | – |
| Features (anatomy/context) | – | – | – | – | **N** (adx15, DI, h1_*; bias sign 0.88 % spot / 0.40 % GC) | – | **N** (p_* on 1–2 % of bars) | N (first ~100 bars only) |
| Level-attempt events | – | – | **N** (0.33 % spot, 0.24 % GC → censored) | – | – | – | – | N (first ~100 bars) |
| E000 / E000b level placebo | – | – | **N** (censored excluded, real and placebo) | – | N (placebo shift uses 1H ATR) | – | – | – |
| E001 wicks by location | – | – | – | P (net column relabelled) | **N** (control key h1_bias) | – | – | – |
| E002 sweep × displacement | – | – | **N** (sweep cells) | – | – | – | – | – |
| E003 speed / path deciles | – | – | – | – | N (controls) | – | **N** (p_eff) | – |
| E004 compression | – | – | – | – | N (controls) | – | – | – |
| E005 attempt hazard | – | – | **N** | – | – | **N** (refit) | – | – |
| E006 acceptance / breaks | – | – | **N** (FAIL / ACC groups) | – | N (controls) | – | – | – |
| E007 retests | – | – | **N** (accepted set) | – | – | **N** (refit) | – | – |
| E008 sequences | – | – | – | P | N (cell means use activity, not bias: likely unchanged) | – | – | – |
| E009 regimes | – | – | – | P | **N** (controls) | – | – | – |
| E010 path vs geometry | – | – | – | – | – | – | **N** | – |
| M5 adversarial | – | – | **N** | P | **N** | – | – | – |
| Phase-2 R1 reproduction (independent code) | – | – | – | – | – | – | – | Its own ATR; only M1b input |
| Phase-2 R2 swing reproduction (independent code) | – | – | Own detector: **gap policy not applied → must adopt C** | – | – | – | – | – |
| Phase-2 V2–V9 GC volume | – | – | **N** (V6) | – | **N** (controls) | **N** (V6 logit) | **N** (V5 check uses p_early_share) | – |
| Interpretation demo readings | **P** (2 demo bars; superseded) | – | P | – | P | – | – | – |

## Expected size, before re-running (stated so it can be checked)
- **Fast candle → range:** inputs (speed percentile, seasonal scale, 10-bar range) are untouched by A–D, and the
  independent reproduction uses none of the changed code. The finding is **not expected to change**; it will be
  re-run anyway.
- **Level-event experiments:**
  - Up to 0.33 % of events move to "censored".
  - They are concentrated at **16:00–17:59 New York time** (spot: 490 of 603; GC: 87 of 91), almost all in the
    "other" session, mostly failed breaks and accepted breaks.
  - So censoring mainly removes pre-maintenance-break events. Effects in that window will be reported separately
    (censored set), not dropped silently.
- **Matched-control experiments:** about 1 % of control-cell assignments change. Small numerical shifts are
  expected. A verdict change would be surprising, and would be reported and explained.

## Rebuild procedure (after review approval)
1. Freeze v0.2 + P0b code; hash the code and data.
2. Build `data/processed_v02/` (new folder; v0.1 data untouched).
3. Re-run every **N** experiment into `experiments/results_v02/`.
4. Produce a v0.1 ↔ v0.2 comparison table: n, events, effect, CI, t, verdict.
5. Write V02_RESEARCH_INTEGRITY_REPORT.md.
