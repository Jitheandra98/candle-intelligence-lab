# V0.3.3 official-record rebuild: manifest (Milestone 7A, 2026-12-02)

**Machine-readable record:** `V033_REBUILD_MANIFEST.json`, written by `scripts/freeze_v033.py pre` and then `post`.

## Frozen inputs, verified before execution: 20 checks, 0 mismatches
| Group | Checked against `data/metadata/v02_manifest.json` |
|---|---|
| Input data | lake XAUUSD 1m, lake XAGUSD 1m, GC 1m TradingView export, GC 5m vendor file, GC roll table |
| Specifications | PREREGISTRATION.md (+ A1, A2), PREREGISTRATION_P2.md, i.e. `prereg-2026-12-02-v1` |
| Calendars | cme_metals_rules_v2, fx_spot_xau_v2 (SHA-256) |
| Features / events | events version 0.2.0; 10 processed datasets (bars, level attempts, calendar hash, events version) + per-file SHA-256 of `data/processed_v02` |
| Costs | SCENARIOS identical (ASSUMED, not measured) |

- **Code:** v0.3.3, per-file SHA-256 in the JSON.
  - Changed against the v0.3.1 manifest, as expected: controls.py (M5 env switch), data.py and stats.py (holdout
    guard), and the new records.py and holdout_guard.py.
  - Experiment scripts and rule documents (M5_CONTROL_RULE.md, M7A_ADVERSARIAL_MAP.md) are hashed.
- **Original outputs hashed before the run:** results_v02, results_v02_ctrl10 and the MILESTONE_5_* files.
  - After the run: **unchanged** (`post`: "original outputs changed: none").

## Execution (`scripts/rerun_v033.sh`, data root `data/processed_v02`)
- **Primary** (pre-registered controls, exclude event + 3 after) → `experiments/results_v033/`:
  - E000, E000b, E001/E002/E009, E003–E007/E010, E008;
  - M5 adversarial, R1/R2 reproduction, costs;
  - GC volume V1–V9 + V5/V6 stress tests;
  - control dependence.
- **ctrl10** (sensitivity, exclude event + 10 after) → `experiments/results_v033/ctrl10/`: E001/E002/E009,
  E003–E007/E010, GC volume, control dependence.
- **One failure, fixed and logged:**
  - ctrl10 m4 first stopped with `FileNotFoundError`, because m4 reads the E000b placebo-attempts file from its own
    output folder.
  - That file uses no controls and a fixed seed. Its SHA-256 `aaf5af73…` is identical in v0.2, v0.2_ctrl10 and v0.3.3
    primary.
  - It was copied into `ctrl10/` and ctrl10 m4 was re-run alone. The copy step is now part of the script.
- **Run scripts:** `rerun_v033.sh` and `assemble_v033.py` were written after the `pre` freeze. They orchestrate and
  read; their hashes are in `post`.
- **Forward holdout:** not accessed. Development loaders dropped 0 rows at the 2026-12-03 cutoff.

## Reproduction against v0.2 / M5
- In every v0.3.3 output, every field that also exists in v0.2 (primary) or v0.2_ctrl10 (sensitivity) is
  **identical** (max abs numeric difference 0.0; text equal).
- The m5 adversarial, R1/R2, V5/V6 and GC-volume text reports are byte-identical.
- The only differences are **added fields**:
  - `conf_n`, `rob_n` (E000/E000b also `conf_n_plac`, `rob_n_plac`);
  - pool counts in `control_diagnostics`.

## Outputs
- `experiments/results_v033/` (72 files incl. ctrl10/):
  - `records_v033.csv`: 644 records = 550 without matched controls + 47 primary + 47 ctrl10;
  - `dual_control_<exp>.csv`: E001, E003, E004, E006, E009, GC volume; validated by `check_dual_control` before
    writing.
- `V033_VERDICT_COMPARISON.csv`: 597 primary rows with M5 and ctrl10 columns.
- `V033_DEPENDENCY_MAP.csv`.
- `V033_RESEARCH_INTEGRITY_REPORT.md`.
