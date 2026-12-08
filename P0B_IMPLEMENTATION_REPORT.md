# P0b implementation report (code v0.3, 2026-12-02)

**Scope:** the reviewer's conditional approval covers wiring the P0b components into `src/ci` and finishing the
outstanding P0 items. **Not done:** no data rebuild and no experiment re-run. Old results are untouched.

**Code versions:**
- v0.1: `archive/code_v0.1_pre_priority0/`
- v0.2: `archive/code_v0.2_pre_p0b/` (Priority-0 fixes)
- v0.3: this code; fingerprint in `data/metadata/code_v0.3_SHA256SUMS.txt`
- The reviewed standalone revision-2 module is preserved as `proposals/p0b/p0b_rev2_standalone.py`.
  `proposals/p0b/p0b.py` now re-exports the **integrated** code, so its tests run against what is actually used.

**Tests (software evidence, not research evidence):**
- `python -m pytest tests -q` → **54 passed**
- `python -m pytest proposals/p0b -q` → **51 passed**
- Total **105**.

## What was integrated
| Component | Where | Notes |
|---|---|---|
| Safeguarded logistic MLE | `ci/logit.py` | Explicit statuses (ok / separation_detected / rank_deficient / single_class / not_converged / line_search_failed / singular_hessian / invalid_covariance / insufficient_clusters / invalid_input). **Missing cluster ids rejected.** `detail` flags G < 30. `stats.logit_cluster` is now a wrapper that **raises** on any non-ok status, so no experiment can use a non-existent MLE |
| CR1 convention (documented) | `ci/logit.py` docstring | Logit: V = G/(G−1) · B⁻¹MB⁻¹, with B = X′WX and M = Σ_g s_g s_g′. Linear `ols_cluster` uses the Stata convention G/(G−1)·(n−1)/(n−k) |
| Verdict engine | `ci/decide.py` | Statistics separate from verdict (PASS / FAIL / INCONCLUSIVE / INVALID); `rules_version` on every verdict. Robustness is reported, not gated (as pre-registered). **Not yet applied to any historical result**: re-deciding old results will be a separately versioned step in the rebuild |
| Wilder ATR / RMA | `ci/anatomy.py` (`wilder_rma`, `true_range`, `wilder_atr`), `ci/context.py` (`dmi`, 1H ATR) | SMA seed of the first n values, then Wilder recursion (Pine `ta.rma` / `ta.atr` / `ta.dmi`) |
| Intrabar paths | `ci/paths.py` (`path_table`, `path_features`) | Minute offsets from the true UTC parent start; many parents per call (one key per 1m row); stable sort by (parent, offset) before anything order-dependent; coverage diagnostics; strict validity; nothing filled |
| Control diagnostics | `ci/controls.py` (`control_diagnostics`) | Precise labels (`consecutive_gap_overlap_rate`, `greedy_nonoverlap_events` "not an effective sample size"); edge cases handled |
| Block bootstrap | `ci/stats.py` (`block_bootstrap`) | 1-day and 2-day blocks. With `sessions=` (from `ci.calendar.scheduled_sessions`) blocks run over **consecutive scheduled exchange sessions**: a data-hole session stays in the sequence as an empty day, and days outside the calendar return `data_outside_calendar`. Without `sessions=` the result is flagged `calendar_supplied=False` |
| Strict base-bar coverage | `ci/data.py` (`COVERAGE_POLICY = 1.0`, `finish(..., coverage_policy=)`) | `complete` = every 1m sub-bar present; 0.8 / 0.9 only as labelled sensitivity builds; the policy is stored in `attrs` |
| Calendar and HTF status | `ci/calendar.py`, `ci/context.aggregate` | Timestamp-**set** comparison of present complete base slots against the slots the instrument calendar expects. Statuses: complete / holiday_short / maintenance_short / data_hole / unknown_calendar. Only `complete` HTF bars feed indicators. See CME_CALENDAR_SPEC.md |
| Three event views | `ci/interpret.py` | `active_events(i)` (attempted, unresolved at i), `resolutions_at(i)` (resolves exactly at i), `resolved_history(i)` (resolved before i). None expose window quantities. `event_state_asof = active + resolutions_at` |
| History cutoff | `interpret.history_done_mask` | Outcome window closing exactly AT the cutoff is included; one bar later is excluded (tested) |

## New tests (beyond the reviewed 46)
- **Logistic edge cases:**
  - missing cluster ids (None and NaN) → invalid_input;
  - ~1 % outcome rate → matches the unpenalised reference;
  - near-collinear columns → never a crash or a non-finite SE;
  - 3 clusters → ok, flagged;
  - predictor scaled by 1e6 under `np.errstate(all="raise")` → no floating-point error.
- **`test_event_views_and_lifecycle.py`:**
  - the three views partition correctly with no window quantities;
  - a resolution is never visible early;
  - the exact cutoff boundary;
  - the censored lifecycle: censored at the last pre-gap bar and never a sweep / failure / acceptance; re-attempt
    after the gap with `attempt_no` + 1, a fresh `closes_beyond` (3, its own bars only) and its own
    `max_ext_atr`; no resolution window spans a gap.
- **`test_calendar_coverage.py`:**
  - 2024 holiday rules and the observed-date shifts (2023-01-02, 2022-06-20, none before 2022);
  - versioned sessions and hashes;
  - every HTF status: complete; data_hole from a missing bar or an 80 %-covered base bar; holiday_short;
    unknown_calendar on Good Friday and when bars contradict the calendar; maintenance_short for a 4h window across
    17:00; spot holidays;
  - context uses complete bars only;
  - strict versus 0.8 coverage policy;
  - bootstrap over scheduled sessions keeps holes and rejects out-of-calendar days.
- **Changed v0.2 test (not forced):** `test_real_incomplete_share_reported` asserted that under 5 % of HTF bars
  are incomplete, which was a property of the 80 % rule. Under the strict rule the share is a reported fact (GC
  sample: about 3 % of 15m and 8 % of 1h bars). The test now checks the status accounting instead.

## Findings during integration (for the reviewer)
1. **Strict 100 % coverage mostly removes quiet periods, not bad data.**
   - On GC 5m, bars missing a minute cluster at 16:00 (2.8 %), 18:00–19:00 (3.6–4.4 %) and 23:00–00:00.
   - Their median volume is **40**, against **387** for full bars.
   - The vendor's 1m bars omit minutes with no trades, so most "missing minutes" are minutes with no trades.
   - Under the strict rule, GC 1h complete = 94.9 % (98.9 % at 80 %); spot 1h complete = 90.6 % (95.0 %).
   - **Excluding these hours biases every later sample toward active market periods.**
   - Proposal for a ruling: keep strict as primary for *path* features, where a no-trade minute really is unknown
     path. For *HTF completeness*, a primary rule of "no unexplained run of ≥ k consecutive missing minutes" would
     separate feed holes from inactivity. That is the reviewer's decision.
2. **Calendar contradictions found by validating against real data**
   (`scripts/calendar_validation.py` → `experiments/results/calendar_validation.txt`):
   - **GC:** on all 22 US-holiday trading days in the file, trades print **after** the assumed 13:30 ET early halt.
     The v1 halt time is probably wrong (13:30 Central?). It is **not** changed by guess; those hours are labelled
     `unknown_calendar` until CME's published holiday notices are checked.
   - **Spot:** the feed trades through 17:00–18:00 on ordinary weekdays. The calendar was corrected from v1 (CME-like
     break) to **v2** (continuous 18:00→18:00). Spot unknown_calendar then falls from 877 days to the 131 holiday
     days.
   - Neither changes which bars are used, only the labels of incomplete bars.
3. The verdict engine, bootstrap and diagnostics exist, but **no historical result has been re-decided or re-run**.
   That waits for the reviewer and is part of the rebuild.

## Ready for the pre-rebuild review
Open for a ruling:
- the HTF completeness rule (finding 1);
- the source for CME holiday hours (finding 2).

Everything else listed in the approval is implemented and tested.
