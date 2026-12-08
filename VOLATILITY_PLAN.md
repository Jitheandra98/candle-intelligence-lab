# Volatility intelligence: research plan (Phase 3, pre-registered design, 2026-12-02)

**Why this is the priority.** It is the only area where the lab found validated, cross-market, every-year
information. Current baselines on spot 5m, out of sample (R², log 10-bar range ratio):
- time-slot average: 0.10
- plus recent activity: 0.36
- plus bar speed: 0.37

Any new model must beat **0.37** out of sample to count. A model that merely matches it adds nothing.

**Targets** (all known only after the decision bar; stored in L5):
- the 10-bar and 20-bar range ratio;
- realised volatility over the next N bars;
- P(future range > 1 / 2 / 3 ATR within 10 / 20 bars);
- bars until the first bar with range above the slot's 90th percentile (time to expansion);
- next-hour regime (activity tercile).

**Data:**
- spot 5m and 15m, 2012 → 2026-09 (DISC / CONF / ROB as before);
- GC 5m for replication;
- **clean holdout = bars after 2026-12-02**, to be exported and logged.

| ID | Question | Design | Baseline to beat | Pass |
|---|---|---|---|---|
| VI-1 | How strong is clustering at each horizon? | Autocorrelation of log range ratio, lags 1–288 bars; HAR-style regression (last bar, last hour, last day) | Slot average | Reported (descriptive) |
| VI-2 | Is the seasonal profile stable? | Slot median range by year, and in event weeks against normal weeks | 20-day slot median | Profile drift reported; choose the seasonal window by out-of-sample error (10/20/40/60 days) |
| VI-3 | Does a large candle raise range more than the HAR model already knows? | M2 above + large-candle dummies (top 1 %, 5 %) | M2 R² 0.37 | MSE gain CI > 0 in CONF and ROB |
| VI-4 | Range after failed expansion (expansion bar fully retraced within 3 bars) | Event against matched controls, and as a feature in M2 | M2 | Same |
| VI-5 | Range after compression (NR7, inside, CR5 ≤ 0.6) | Re-test the E009 sign flip with HAR controls; split by time to session open | M2 | Same |
| VI-6 | P(range > k ATR) | Logistic and isotonic calibration; reliability curves, Brier score | Slot-conditional frequency | Brier gain CI > 0; calibration slope 0.9–1.1 |
| VI-7 | Time to expansion | Discrete-time hazard by slot; covariates: activity, compression length | Slot-only hazard | Log-likelihood gain out of sample |
| VI-8 | Regime persistence | Activity-tercile transition matrix by hour; Markov against HMM (2–3 states) | Unconditional matrix | Out-of-sample log-likelihood; HMM accepted only if it beats Markov |
| VI-9 | Simple against advanced | HAR → + GARCH-type persistence → gradient boosting on the same causal features | Best simple model | Advanced kept only if CI-significant gain in CONF *and* ROB |
| VI-10 | Is it useful? | Cost share of expected range; a "no-trade when expected range < k × cost" flag; stop width at a fixed hit-rate | — | Descriptive economics only; no strategy optimisation |

**Rules.**
- No direction anywhere in this programme.
- Each test is added to the ledger before it runs.
- Thresholds are frozen on DISC.
- Bootstrap by day.
- The clean holdout is opened once, at the end, for the best simple model and the best advanced model only.
