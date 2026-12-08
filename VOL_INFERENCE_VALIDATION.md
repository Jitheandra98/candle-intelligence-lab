# Volatility study: inference validation (vol-spec-v2.3, synthetic data only)

`scripts/vol_inference_validation.py`. Bootstrap replicates per test: 299; null datasets per scenario: 1000; power datasets: 300. The null is exactly true (mean d = 0 by construction).

## False-positive rate at alpha = 0.05 (and 0.10)

| Scenario | L=1 | L=2 | L=5 | **decision p_max (v2.3: max of bootstrap and cluster-t)** | p_max at 0.10 | bootstrap-only p_max (v2.2) | old sign-share p (v2.1, L=2) | joint CI coverage of 0 | sd of G_hat under null (must be > 0) |
|---|---|---|---|---|---|---|---|---|---|
| A 5m-like H=10 | 0.061 | 0.051 | 0.045 | **0.040** | 0.082 | 0.049 | 0.062 | 0.962 | 0.0671 |
| B heavy overlap H=60, strong AR | 0.135 | 0.089 | 0.067 | **0.066** | 0.119 | 0.079 | 0.101 | 0.936 | 0.1428 |
| C unequal rows + 10 empty sessions | 0.062 | 0.059 | 0.056 | **0.045** | 0.081 | 0.054 | 0.067 | 0.955 | 0.0691 |
| D few sessions (60) | 0.059 | 0.053 | 0.053 | **0.035** | 0.086 | 0.060 | 0.082 | 0.965 | 0.0935 |

## Power (share with p_max <= 0.05 and ci_lower_min > 0)

| Scenario | effect | power | mean G |
|---|---|---|---|
| A 5m-like H=10 | 0.1 | 0.287 | 0.1 |
| A 5m-like H=10 | 0.25 | 0.967 | 0.25 |
| A 5m-like H=10 | 0.5 | 1.000 | 0.5 |
| B heavy overlap H=60, strong AR | 0.1 | 0.107 | 0.1 |
| B heavy overlap H=60, strong AR | 0.25 | 0.410 | 0.25 |
| B heavy overlap H=60, strong AR | 0.5 | 0.930 | 0.5 |
| C unequal rows + 10 empty sessions | 0.1 | 0.233 | 0.1 |
| C unequal rows + 10 empty sessions | 0.25 | 0.937 | 0.25 |
| C unequal rows + 10 empty sessions | 0.5 | 1.000 | 0.5 |
| D few sessions (60) | 0.1 | 0.123 | 0.1 |
| D few sessions (60) | 0.25 | 0.680 | 0.25 |
| D few sessions (60) | 0.5 | 0.997 | 0.5 |

## History
- v2.2 used the centred block bootstrap alone. Its decision p_max rejected 7.9 % of exact nulls in scenario B (heavy overlap, strong persistence; joint CI coverage 92.3 %) and 6.0 % in D (60 sessions). v2.3 adds the batch cluster-t (CR1 over non-overlapping batches of L sessions, Student t with B−1 df) and takes the more conservative p and CI. The bootstrap-only column reproduces the v2.2 behaviour.

## Reading
- An earlier run of this script forced each simulated sample mean to equal the effect, which made the null degenerate (p = 1 always, 0 % false positives by construction). It was caught, fixed (the null now holds in the population, not the sample) and re-run; the sd column guards against it.
- The decision rule uses p_max (largest p over block lengths 1, 2, 5) and the smallest CI lower bound, so its false-positive rate is at or below the most conservative single L.
- 'joint CI coverage of 0' = share of null datasets where 0 lies between ci_lower_min and the largest upper bound (should be >= 0.95). Requirement before freezing: decision false-positive rate <= 0.05 within Monte-Carlo error (1000 sims: se about 0.007, so <= 0.064) in every scenario, coverage >= 0.95 within error (>= 0.936).
- The old v2.1 sign-share statistic is shown only to document why it was replaced.
- Runtime 81 s. Simulation code and seeds are in the script; results are deterministic.
