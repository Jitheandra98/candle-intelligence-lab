# QuantumFlow Research Initiative 001: Candle Intelligence & Market Behaviour Lab

Research only. Nothing here is a trading signal. **Results: `FINDINGS_REPORT.md`** (M1–M6 done 2026-12-02);
integration design: `INTEGRATION_PLAN.md`; phase 2: `REPRODUCTION_REPORT.md`, `GC_VOLUME_REPORT.md`, `DATA_AUDIT.md`,
`COSTS.md`, `REJECTED_HYPOTHESES.md`, `ROADMAP.md`, plans `VOLATILITY_PLAN.md`, `REGIME_PLAN.md`, `MTF_CATALOGUE.md`; experiments: `experiments/`; bar reader: `scripts/interpret_bar.py`.
 Plan: `STAGE1_RESEARCH_PLAN.md`; definitions: `TAXONOMY_CANDLES.md`,
`TAXONOMY_TRAPS.md`.

## M2 data layer (built 2026-12-02)
```
src/ci/data.py      loaders (lake spot 1m, GC 1m/5m), GC roll detection + back-adjustment, 18:00-anchored bar builder
src/ci/anatomy.py   L2 geometry: body/wick ratios, CLV, ATR(prev bar), seasonal range by time slot, NR/inside/outside,
                    engulfing, efficiency, run length, relative volume (GC only)
src/ci/paths.py     L2 path signature from 1m sub-bars (resolution label "1m", never tick)
src/ci/context.py   L3 Desk Context rebuilt causally: sessions, PDH/PDL, PWH/PWL, session H/L, swings k=2/5,
                    structure state, VWAP/TWAP +-SD, 15m DMI (fixed TF), 1H EMA50 bias, distances, round numbers
src/ci/outcomes.py  L5 outcome battery (stored apart from features): forward returns, MFE/MAE, first passage,
                    future range, validity flags
src/ci/controls.py  matched-control sampler (slot x activity tercile x 1H bias; terciles frozen on discovery)
src/ci/events.py    L4 event store (attempt / confirm / decision times enforced) + level attempt-resolution detector
src/ci/build.py     dataset builder;  scripts/build_datasets.py, scripts/sanity_report.py
tests/test_m2.py    roll removal, vendor-5m parity, truncation + future-mutation leakage tests, synthetic checks
```
Run: `~/anaconda3/bin/python -m pytest tests -q` and `~/anaconda3/bin/python scripts/build_datasets.py all`.

Outputs (`data/processed/<dataset>/`): `bars.parquet`, `features.parquet`, `outcomes.parquet`, `meta.json`, and
`data/processed/events/<dataset>/level_attempts.parquet` (+ `.json` definition). Roll table:
`data/metadata/gc_rolls.csv`.

### Timing rules (enforced by tests)
- Bar index = bar start (New York time); a bar is known at its close.
- `lvl_*` columns = levels known before the bar opens; all other features = known at the bar's close.
- Scales exclude the bar they scale (ATR of the previous bar; seasonal range from previous days only).
- Higher-timeframe values come from completed 15m / 1H bars only.
- Outcomes start at the next bar's open, live in a separate file and are joined only inside an analysis.
- Events carry attempt, confirm and decision times; the store refuses events that decide before they happen.

### Known limits of M2
- The DST fall-back night merges two 01:00 hours into one bar; those bars are marked `complete = False`.
- 1m bars have no path features; path features are 1m resolution inside 5m and 15m bars.
- Spot volume does not exist: on spot, `vwap` is an equal-weight TWAP and `rv` is empty.
- EQH/EQL pools, round-number attempts and the news calendar are not built yet (they come with the experiments
  that need them).
