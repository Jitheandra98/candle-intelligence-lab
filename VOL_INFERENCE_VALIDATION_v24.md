# Volatility study: inference validation v2.4 (synthetic data only)

- Design: `VOL_VALIDATION_DESIGN_v24.json`, frozen and hashed **before** this run (sha256 `917cf800ffa7c090…`; hash re-checked at start).
- Script: `scripts/vol_inference_validation_v24.py`. Spec vol-spec-v2.4.
- Null datasets per scenario: 1000; bootstrap replicates 299; α = 0.05.
- **Tolerance (unchanged):** FPR ≤ 0.064 and coverage ≥ 0.936, point estimates. CIs are Clopper–Pearson 95 %.

## False-positive validation (exact population nulls)

| ID | Scenario | Procedure (block lengths) | Governs | Rejected / valid | FPR [95 % CI] | Coverage of 0 [95 % CI] | sd Ĝ (null) | Invalid boot reps | INVALID datasets | Batches min–max | Empty batches dropped | Pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 5m-like H=10 | H10 [1, 2, 5] | H=5, H=10 | 51 / 1000 | 0.051 [0.038, 0.067] | 0.951 [0.936, 0.964] | 0.0657 | 0 | 0 | 24–120 | 0 | **PASS** |
| C | H=10, unequal rows + 10 empty sessions | H10 [1, 2, 5] | H=5, H=10 | 37 / 1000 | 0.037 [0.026, 0.051] | 0.965 [0.952, 0.976] | 0.0686 | 0 | 0 | 24–110 | 10368 | **PASS** |
| D | H=10, 60 sessions | H10 [1, 2, 5] | H=5, H=10 | 29 / 1000 | 0.029 [0.020, 0.041] | 0.971 [0.959, 0.980] | 0.0915 | 0 | 0 | 12–60 | 0 | **PASS** |
| E | H=20-like, overlap 20, AR .8 | Hge20 [1, 2, 5, 10] | H=20 | 36 / 1000 | 0.036 [0.025, 0.049] | 0.965 [0.952, 0.976] | 0.0839 | 0 | 0 | 12–120 | 0 | **PASS** |
| B | H=60 heavy overlap, AR .9 | Hge20 [1, 2, 5, 10] | H=60 | 35 / 1000 | 0.035 [0.024, 0.048] | 0.964 [0.951, 0.975] | 0.1367 | 0 | 0 | 12–120 | 0 | **PASS** |
| B-C | H=60 heavy + unequal rows + 10 empty sessions | Hge20 [1, 2, 5, 10] | H=60 | 38 / 1000 | 0.038 [0.027, 0.052] | 0.963 [0.949, 0.974] | 0.1328 | 0 | 0 | 12–110 | 10392 | **PASS** |
| B-D | H=60 heavy, 60 sessions | Hge20 [1, 2, 5, 10] | H=60 | 31 / 1000 | 0.031 [0.021, 0.044] | 0.969 [0.956, 0.979] | 0.1978 | 0 | 0 | 6–60 | 0 | **PASS** |

## Consequences (pre-declared in the design)

- **H=5,H=10:** PASS - primary procedure validated
- **H=20:** inferential
- **H=60:** inferential

## Power (reported separately; share with p_max ≤ 0.05 and CI lower > 0)

| ID | effect 0.1 | effect 0.25 | effect 0.5 |
|---|---|---|---|
| A | 0.287 | 0.950 | 1.000 |
| C | 0.227 | 0.917 | 1.000 |
| D | 0.127 | 0.673 | 0.997 |
| E | 0.153 | 0.780 | 1.000 |
| B | 0.117 | 0.343 | 0.913 |
| B-C | 0.073 | 0.337 | 0.940 |
| B-D | 0.033 | 0.163 | 0.573 |

## Limits
- A passing simulation shows control of false positives for these simulated dependence structures only. It is not proof for every market dependence structure.
- Runtime 126 s; deterministic under the frozen seeds.
