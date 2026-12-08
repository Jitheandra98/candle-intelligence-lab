# Priority-0 fixes (code v0.2, 2026-12-02)

**Full suite:** `~/anaconda3/bin/python -m pytest tests -q` → **44 passed** (21.5 s).

| File | Tests |
|---|---|
| test_m2.py | 10 |
| test_dst_resampling.py | 9 |
| test_htf_completeness.py | 4 |
| test_instrument_costs.py | 9 |
| test_event_gaps.py | 5 |
| test_interpret_causality.py | 8 |

Old code is archived in `archive/code_v0.1_pre_priority0/`. Old experiment outputs are untouched in
`experiments/results/`. The three legacy scripts that used costs now name the old assumption explicitly
(`MGC/legacy_study013`, `XAGUSD_CFD/legacy_m5`), so they reproduce their v0.1 numbers. They have not been re-run.

---
## A. Interpretation engine: as-of event state (`src/ci/interpret.py`)
- **Original behaviour.** Events were selected by `pos_attempt == i` or `pos_confirm == i`, but the eventual
  `resolution` was read for every selected row. Participant hypotheses, expectations and text could reveal an outcome
  that only happened after bar i. Expectation tables used history up to 2023-06 regardless of the bar's date.
- **Corrected behaviour.**
  - `event_state_asof(ev, i)` returns attempts with `pos_attempt ≤ i ≤ pos_confirm`. It carries only attempt-time
    facts, plus `status` (the resolution only if `pos_confirm ≤ i`, otherwise "unconfirmed"), `pos_confirm_known`
    and `bars_open`. Window quantities are never exposed.
  - Participant hypotheses (D), contrary evidence (F) and expectations (I) are produced **only for events confirmed
    at bar i**.
  - Censored and unresolved events produce no reading.
  - Expectation tables use only history whose 10-bar outcome window **closed** before the interpreted bar (and before
    2023-07-01). Censored events are excluded.
  - Every section is tagged observation / hypothesis / rule / historical statistic / validated evidence.
  - The function accepts injected data so the causality tests can mutate the future.
- **Affected:** only the interpretation demo readings. No experiment.
- **Rebuild:** none. Old demo readings are superseded.
- **Test:** `pytest tests/test_interpret_causality.py -q` → **8 passed**. It covers:
  - a future-mutation test: future bars, features, every unfinished outcome window, and every event resolution and
    confirmation time after T are all scrambled; the interpretation at T is byte-identical;
  - one test per resolution type (wick sweep, failed break, accepted, late failure, unresolved, censored), checking
    it is hidden on every bar before confirmation and shown correctly at confirmation;
  - a check that the history cutoff is no later than the bar's close.

## B. DST-safe resampling (`src/ci/data.py`, `paths.py`, `anatomy.py`, `context.py`)
- **Original behaviour.** Bins were grouped by local (trading day, bin), and every bin start was localised with
  `ambiguous=np.zeros(...)`, i.e. as standard time. The docstring wrongly said it used the first sub-bar's offset.
  On a fall-back night the repeated hour would be merged (10 sub-bars per 5m bar) and mislabelled. Path features
  and seasonal statistics used the same keys. The archived v0.1 code was run on synthetic data and does merge,
  which proves the bug (`test_v01_behaviour_documented`).
- **Underlying issue.** A local wall-clock time is not an instant. On the fall-back night, the same local time
  occurs twice, under offsets −240 and −300 minutes.
- **Corrected behaviour.**
  - `bin_start_utc()` finds the bin on the local clock (so the 18:00 trading day is kept), then converts the bin
    start to a true UTC instant using **each 1m bar's own offset**.
  - `resample()` groups by that instant. `paths.py` uses the same key.
  - A repeated hour yields two separate bars with the same (trading day, slot). The second is flagged `dst_dup` and
    marked incomplete.
  - Seasonal statistics never let a duplicate overwrite the first occurrence, and compare each bar with its own value.
  - HTF aggregation groups by (trading day, k, offset).
  - Spring-forward: no bin straddles the skipped hour; the local slot jumps 13 bins; `gap_before` = 0, because real
    elapsed time is continuous.
- **Real data.** Both DST instants fall in the weekend closure; there are 0 repeated local minutes. Rebuilt spot 5m
  and GC 5m bars are **identical** to v0.1 (same index, OHLC difference 0). No timestamps were changed.
- **Affected experiments:** none in practice.
- **Rebuild:** not needed for bars.
- **Test:** `pytest tests/test_dst_resampling.py -q` → **9 passed**. It covers fall-back (24 real bars kept with the
  correct offsets, no merge), spring-forward, exact 5m aggregation, no duplicate UTC stamps, trading day and slot at
  5/15/60 min, real-data absence of transition-hour bars, alignment with the vendor 5m file across both 2024 DST
  weeks, and the v0.1 behaviour.

## C. Event gap censoring (`src/ci/events.py`, EVENTS_VERSION 0.2.0)
- **Original behaviour.** The scan only set `crosses_gap = True` and continued through missing time.
- **Corrected behaviour (documented policy).**
  - A gap is any bar whose `gap_before` exceeds `max_gap_bars` (default 0). That covers any missing bar, the daily
    17:00–18:00 break, weekends, holidays and holes.
  - If a gap comes before resolution, the event ends as **`censored_gap`** at the last bar before the gap.
  - The attempt bar and timestamp are unchanged.
  - `censor_gap_bars` records the gap size.
  - The level stays live after the gap.
  - `events.analysable(ev)` excludes censored events. Censored events must be analysed separately, never pooled.
- **Affected:** every experiment reading level-attempt events: E000/E000b, E002, E005, E006, E007, M5, phase-2 V6,
  interpretation tables. 0.33 % (spot 5m) and 0.24 % (GC 5m) of v0.1 events change from failed break / accepted to
  censored.
- **Rebuild:** event tables must be regenerated as v0.2.0, and those experiments re-run into new files.
- **Test:** `pytest tests/test_event_gaps.py -q` → **5 passed**. It covers a weekend gap, a missing intraday bar, the
  tolerance parameter, resolution before a gap (not censored), the `analysable` filter, and real GC data against the
  archived v0.1 detector: unaffected events are identical, and over 95 % of v0.1 gap-crossers are now censored at the
  same attempt bar.

## D1. Instrument-specific costs (`src/ci/costs.py`, `stats.py`)
- **Original behaviour.** `stats.COST_PT = 0.4` for every instrument and dataset.
- **Corrected behaviour.**
  - `CostConfig(instrument, scenario, dataset, proxy)`, with scenarios from COSTS.md: GC, MGC, XAU/USD CFD, plus
    legacy entries.
  - Applying another instrument's cost to a dataset requires `proxy=True` and an allowed pairing.
  - `Ctx.effect(cost=True)` raises unless a `CostConfig` is given, and records the label used.
  - The global constant is gone.
- **Affected:** net-of-cost columns in E001/E009, E008 and M5. No verdict, since nothing directional passed even
  before costs.
- **Rebuild:** none required. Any future cost-relevant claim must use COSTS.md scenarios.
- **Test:** `pytest tests/test_instrument_costs.py -q` → **9 passed**.

## D2. Complete higher-timeframe bars only (`src/ci/context.py`)
- **Original behaviour.** Every (trading day, HTF bin) group became a finished 15m or 1h bar, including groups with
  missing base bars.
- **Corrected behaviour.**
  - `aggregate()` reports `n_base` and `complete`. Complete means every base bar of the window exists and is itself
    complete.
  - `close_time` is the true window end (DST-safe).
  - `compute_context` drops incomplete HTF bars before computing the 15m DMI and the 1H EMA/ATR/bias.
  - The share of incomplete bars is reported in `features.attrs["htf_incomplete_share"]`.
- **Affected:** all HTF features (adx15, DI, h1_*). The 1H bias sign changes on 0.88 % (spot) and 0.40 % (GC) of
  bars. It is a matched-control key, so every matched-control experiment is touched slightly.
- **Rebuild:** features must be regenerated as v0.2. Re-run matched-control experiments into new files and compare.
- **Test:** `pytest tests/test_htf_completeness.py -q` → **4 passed**. It covers a missing base bar (the 1h bar is
  incomplete, not exposed, and the previous complete 1h close is used), exact alignment (an HTF value appears on the
  base bar that closes with it, not earlier), future mutation of base bars, and the reported incomplete share.
