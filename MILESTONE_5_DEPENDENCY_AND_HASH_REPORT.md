# Milestone 5: dependency and hash report

## 1. v0.2 manifest verification (before any Milestone-5 change)
`scripts/verify_manifest.py` recomputed every SHA-256 in `data/metadata/v02_manifest.json`: code (13 files), inputs (5), pre-registration specs, calendars (2), and the 10 output datasets (bar and event counts, calendar hash, events version).

**Result: 0 mismatches.** Full table: `experiments/results_v02/manifest_verification.md`.

## 2. Code changes in Milestone 5
Only one source file changed (v0.3.1 → v0.3.2):
```
< 0845b5176bfb9cc33f7817b9e5c9fe660969ec894c3607a9773497821f4ef4eb ci/controls.py
> 7f6ab1167474964366b5f74eda0353e0e8481a8066a1ab4fab13d9502acc7aa7 ci/controls.py
```
- `matched_controls(exclude=None)` reads `CI_CONTROL_EXCLUDE_AFTER` (default 3).
- With the variable unset, the behaviour is identical: re-running the primary control analysis reproduced the stored numbers exactly, and 107 tests pass.
- New scripts (read-only analyses): `scripts/verify_manifest.py`, `scripts/decide_audit.py`. `scripts/control_dependence.py` gained pool counts.

## 3. decide() against the frozen pre-registration
`ci/decide.py` Rules defaults are `version=prereg-2026-12-02-v1`, disc_t 3.0, conf_t 2.0, bh_q 0.10, min_n 30, adversarial required, robustness not gated. They match PREREGISTRATION.md "Common rules".

## 4. Dependencies of the Milestone-5 outputs
| Output | Depends on |
|---|---|
| experiments/results_v02_ctrl10/* | data/processed_v02 (verified), code v0.3.2 with CI_CONTROL_EXCLUDE_AFTER=10, experiment scripts (hashes in the manifest) |
| experiments/results_v02_ctrl03/* | the same, primary rule (determinism check) |
| MILESTONE_5_VERDICT_COMPARISON.csv | experiments/results_v02/*.csv, experiments/results_v02_ctrl10/*.csv, data/processed_v02 events/features (supplementary conf n), ci/decide.py |

## 5. Not touched
- v0.1: `data/processed`, `experiments/results`.
- v0.2 primary and sensitivity: `data/processed_v02*`, `experiments/results_v02`, `experiments/results_v02_cov080`.
- Pre-registration files.
- The forward holdout: not exported, not inspected.
