# VP-9 dependency and hash report

## Frozen before execution (`experiments/results_vp9/VP9_MANIFEST.json`, status at freeze: FROZEN, NOT RUN)
- **Hashed (SHA-256):** VP9_SPEC.md, vp9_e003_adversarial.py, m4_experiments.py (the E003 source),
  PREREGISTRATION.md, PREREGISTRATION_VOL_DRAFT.md, M7A_ADVERSARIAL_MAP.md, ci/stats.py, ci/controls.py, ci/decide.py,
  and data/processed_v02/spot_xau_5m/meta.json.
- **Check immediately before the run:** all 10 files unchanged ("frozen files changed: none").
- **Code version:** v0.3.3 (`data/metadata/code_v0.3.3_m6_SHA256SUMS.txt`); no source file changed in 7B.
- **Data:** `data/processed_v02` (verified in 7A against the v0.2 manifest), spot_xau_5m.
  - Deciles are frozen on DISC directional bars; the cut points are stored in `vp9_meta.json`.

## Execution
```
CI_DATA_ROOT=data/processed_v02 CI_RESULTS_DIR=experiments/results_vp9 python experiments/vp9_e003_adversarial.py
```
- The script asserts the primary control rule (CI_CONTROL_EXCLUDE_AFTER unset or 3).
- The forward holdout was not accessed (holdout guard active; 0 rows after the cutoff).

## Outputs (first 16 hex of SHA-256)
| File | Hash |
|---|---|
| experiments/results_vp9/VP9_RESULT_TABLE_raw.csv | 83efa1c676e51513 |
| experiments/results_vp9/VP9_ITEM_VERDICTS.csv | 642fe19d64ed7d4f |
| experiments/results_vp9/vp9_meta.json | db79600813769ef0 |
| experiments/results_vp9/E003_decision.json | e53083c354d38dcc |
| VP9_RESULT_TABLE.csv (raw + comparison to the original) | e36c70e907376a91 |

## Dependencies
| Output | Depends on |
|---|---|
| VP-9 results | processed_v02 bars/features/outcomes/keys → ci.stats.Ctx → E003 residuals (m4 logic, seeds q = 0/9) → item subsets/transforms |
| E003 decision | records_v033.csv (DISC/CONF fields) + VP9_ITEM_VERDICTS.csv → ci.decide (prereg v1) |

**No earlier output was modified** (v0.1, v0.2, ctrl10, M5, v0.3.3 untouched; new folder only).
