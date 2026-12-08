# Milestone 6: development patch v0.3.3 (separate from holdout handling)

**Scope:** fixes for the Milestone 5 reporting defects, plus the development-side holdout guard.
- No old result record was rewritten. No experiment was re-run into a stored results folder.
- The pre-registration is unchanged.
- The sealed-holdout manifest is not touched by this patch.

## Changes (code v0.3.2 → v0.3.3, hashes in `data/metadata/code_v0.3.3_m6_SHA256SUMS.txt`)
| File | Change |
|---|---|
| `src/ci/records.py` (new) | `check_result_table`: a table with confirmation or robustness statistics but no valid `conf_n` / `rob_n` is rejected before writing. `record_from_row`: builds decide() records and leaves out a missing n, so decide() returns INVALID, never PASS. `CONTROL_RULES` {primary: 3, ctrl10: 10}, `control_rule()`, `run_dual_control()`: run a control-based experiment under both rules, primary first, labelled "primary analysis" / "sensitivity". `check_dual_control()`: rejects a table missing either rule, or one that labels ctrl10 as primary |
| `experiments/e000_levels.py`, `e000b_levels.py` | Store `conf_n`, `conf_n_plac`, `rob_n`, `rob_n_plac`; call `check_result_table` before writing |
| `experiments/m4_experiments.py` (E003–E007 finalize) | Store `conf_n`, `rob_n`; check before writing |
| `experiments/m3_e001_e009_e002.py` | Store `rob_n` (conf_n was already stored); check before writing |
| `experiments/p2_volume.py` | Check before writing (conf_n was already stored) |
| `src/ci/holdout_guard.py` (new), `src/ci/data.py`, `src/ci/stats.py` | Dev loaders refuse `forward_holdout/` paths and truncate at the cutoff (bar-open UTC). The processed-data root is checked too |
| `holdout_tools/holdout_seal.py` (new) | Holdout-only seal and integrity validator (see FORWARD_HOLDOUT_SPEC.md) |

## Tests: `pytest tests proposals/p0b -q` → **128 passed** (was 107; +21 in `tests/test_records_and_holdout_guard.py`)
- **Confirmation n:**
  - a complete record PASSes;
  - missing conf n as None, NaN or a dropped column gives INVALID at the confirmation stage;
  - a conf dict without n is INVALID;
  - result tables with conf or rob statistics but a missing, NaN or fractional n are rejected;
  - rows that were not run are accepted.
- **Dual control:**
  - both rules are run in order (exclusion 3 then 10) and the env var is restored;
  - under each rule, matched controls never fall in [event, event + k];
  - a missing rule or a swapped role is rejected.
- **Holdout guard:**
  - the cutoff value is frozen;
  - the 23:59 UTC bar is kept in development and the 00:00 bar dropped;
  - a tz-naive index is refused;
  - holdout paths are refused, including through the real CSV loader;
  - the loader truncation is tested on the 19:00 New York time (EST) boundary;
  - the validator's integrity counts are checked on a synthetic file, and it refuses to guess an ambiguous DST time.

## Reproducibility
- Development loaders drop **0** rows today (all sources end before the cutoff).
- The primary control-dependence analysis re-run under v0.3.3 (scratch output) is **identical** to the stored v0.2
  results: n, effect, SEs, t and bootstraps, max abs diff 0.0.

## Not done (by instruction)
- The Milestone-5 records were not regenerated. The E003 supplementary PASS stays separate from the official audit
  (0 PASS on stored records) until a full versioned re-run is authorised. That re-run would write to a **new** results
  folder (e.g. `results_v033`), never over `results_v02`.
- Existing experiments were not converted to `run_dual_control`. The helper is for new control-based experiments;
  ctrl10 results for the old ones already exist in `results_v02_ctrl10`.
