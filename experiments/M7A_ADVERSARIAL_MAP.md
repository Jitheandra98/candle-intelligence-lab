# M7A adversarial-record rule (written 2026-12-02 BEFORE the v0.3.3 rerun; not changed after seeing results)

- **Pre-registered requirement:** PREREGISTRATION.md "Common rules" item 4 says a finding must survive "the
  adversarial checklist (M5)". The checklist is defined in STAGE1_RESEARCH_PLAN.md §I:
  - by month, year, session, regime and contract month;
  - doubled cost, a one-bar delay and a one-tick worse fill;
  - parameter changes of ±20 %;
  - dropping the best year and the best 5 % of events;
  - drift removed;
  - other markets.
- **Rule for an official v0.3.3 adversarial record:** `adversarial.passed = True` only if **every applicable** item was
  run and passed. If an applicable item was never run, the record is **absent** (→ INCONCLUSIVE under decide()), not
  passed. Nothing is filled in by hand.
- **Correction of Milestone 5:** the M5 audit supplied `adversarial = passed` for E003 from partial evidence. That
  overstated it. The supplementary M5 PASS is therefore superseded by this rule.

## E003 rr_pct top − bottom decile → frange_10 (magnitude test)
| Checklist item | Applicable? | Evidence (re-run in v0.3.3) | Status |
|---|---|---|---|
| By year | yes | m5_adversarial: years with the pre-registered sign (15/15 spot 5m, 15m, silver; 4/4 GC) | run; pass = sign holds in ≥ 80 % of years |
| By month | yes | — | **never run** |
| By session | yes | — (session splits were run only for break continuation) | **never run** |
| By regime | yes | — | **never run** |
| By contract month | GC only | — | **never run** (spot has no contract months) |
| Doubled cost, one-tick worse fill | **no**: magnitude test; the pre-registration says there is no cost test for magnitude results | — | n/a |
| One-bar delay | yes (the outcome window could start one bar later) | — | **never run** |
| Parameter changes ±20 % | yes | p2_reproduce R1 sensitivity grid: W ∈ {10, 20, 40}, H ∈ {5, 10, 20}, cut ∈ {0.8, 0.9, 0.95}; pass = all cells same sign with \|t\| ≥ 2 in DISC, CONF and ROB | run |
| Drop best year | yes | — | **never run** |
| Drop best 5 % of events | yes | — | **never run** |
| Drift removed | **no**: drift is a directional quantity; range is unsigned | — | n/a |
| Other markets | yes | m5_adversarial: spot 15m, GC 5m, silver 5m; pass = same sign, \|t\| ≥ 2 | run |

**Consequence fixed in advance:**
- E003's official v0.3.3 adversarial record is **absent**, so its central verdict can be at most **INCONCLUSIVE**,
  whatever the rerun shows.
- Completing the never-run items is pre-registered checking of an existing finding, not a new hypothesis. It still
  needs reviewer approval, because M7A forbids adding experiments.

## Other tests
No other test has any adversarial evidence, so their adversarial records are absent. Any test that passes DISC and
CONF is therefore at most INCONCLUSIVE. That is the same treatment as GC V5/V6 in Milestone 5.
