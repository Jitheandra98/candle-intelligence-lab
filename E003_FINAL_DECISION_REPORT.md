# E003 fast candle → larger 10-bar range: decision report (Milestone 7B), 2026-12-02

**Official central verdict (decide(), rules `prereg-2026-12-02-v1`, unchanged): INCONCLUSIVE.** Reviewer ruling 2026-12-02: A1 = option (c), GC contract month NOT RUN / NOT VERIFIED; E003 stays INCONCLUSIVE until contract-labelled data exists. Options (a) and (b) below were rejected.

| Requirement | Evidence | Status |
|---|---|---|
| Discovery: \|t\| ≥ 3, BH p ≤ 0.10, n ≥ 30 | +0.1321 [0.1075, 0.1567], t 10.52, BH p ≈ 0, n 127,097 | met |
| Confirmation: same sign, \|t\| ≥ 2, n ≥ 30 | +0.1586, t 8.34, n 56,268 | met |
| Cost gate | Magnitude test: not required by the pre-registration | n/a |
| Adversarial checklist | 9 items run, all pass:<br>• VP-9: month, session, regime, one-bar delay, drop best year, drop best 5 %;<br>• M5/R1: year, other markets, parameter grid.<br>Cost and drift items are not applicable.<br>**GC contract month not run: STOP on ambiguity A1** | **incomplete → record absent** |
| Robustness (reported, not a gate) | ROB t 8.64; ctrl10 DISC t 8.80, CONF t 8.28 | reported |

**What decides the final verdict (the reviewer's call on A1):**
- **(a) Contract month is not applicable to a spot-defined test.** Every applicable item has then been run and
  passed, and the frozen rule gives **PASS**. Computed and recorded in `experiments/results_vp9/E003_decision.json`;
  not adopted as official.
- **(b) Run E003's statistic on gc_5m by detected roll segment.** The contract identity is inferred and the result is
  labelled as inferred. The verdict becomes PASS or FAIL from that run.
- **(c) Require contract-labelled data.** E003 stays INCONCLUSIVE until such data exists.

**What a PASS would and would not mean:**
- It **would** mean a statistical relationship: on gold 5m, bars in the top speed decile are followed by a larger
  normalised 10-bar range than bottom-decile bars.
- It holds across every month, session, activity regime and year, survives a one-bar delay, and is robust to the
  control rule.
- It would **not** mean direction, a trade, or practical value.
  - About 60 % of the average effect comes from the top 5 % of outcomes (VP9_ADVERSARIAL_REPORT, limitation 1).
  - Its forecasting value beyond known volatility is the separate question of VOLATILITY_PLAN VP-1/VP-2.
