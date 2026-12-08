# Forward holdout integrity report (Milestone 6), 2026-12-02

| Question | Answer |
|---|---|
| Was the holdout actually exported? | **No.** This was done at about 18:10 UTC on 2026-12-02, before the `2026-12-03T00:00:00Z` cutoff. No eligible bar exists yet. Status `NOT_YET_AVAILABLE`. No earlier data was substituted |
| Was it technically access-restricted? | **No.** In place: a code guard (development loaders refuse the folder and truncate at the cutoff), read-only permissions, a separate folder and an access log. A real read restriction (encrypted disk image whose password only the owner holds) is proposed, not done |
| Was every raw file hash verified? | There are no raw files yet (manifest `files: []`). The seal tool verifies the copy's hash on every seal and `verify` recomputes all of them |
| Was the cutoff applied correctly? | The rule is implemented twice (dev guard and holdout validator) and tested at the boundary. The bar opening 23:59 UTC is excluded from the holdout and kept in development; the 00:00 UTC bar is the first eligible. On a synthetic file, 3 pre-cutoff bars were excluded and 5 kept. Development data today: **0 rows** at or after the cutoff in spot XAU 1m (5,165,642 rows), spot XAG 1m (5,073,855), GC 1m (1,062,379) and GC 5m (283,871). The dev GC export ends 2026-11-08 |
| Validation failures or missing data | None. There is nothing to validate yet. Known future issues are recorded: a partial first trading day, limited TradingView 1m history (export weekly), and overlap between exports (dedupe rule to pre-register) |
| Was any market-performance analysis run on the holdout? | **No.** No holdout data exists. The validator computes integrity counts only (tested: none of its outputs is a market statistic). Development outputs are unchanged: the primary control-dependence rerun under v0.3.3 matched the stored v0.2 results exactly (max abs diff 0.0) |

## Files
- Holdout folder (outside dev and result paths): `hey hey/forward_holdout/`
  - `FORWARD_HOLDOUT_MANIFEST.json` (read-only): cutoff, eligibility rule, instruments, planned source, timestamp
    conventions, validation code version and hashes, access restrictions, status.
  - `FORWARD_HOLDOUT_ACCESS_LOG.md`: one entry (folder creation).
  - `raw/`: empty, read-only.
- Spec: `FORWARD_HOLDOUT_SPEC.md`.
- Tool: `holdout_tools/holdout_seal.py` (`seal`, `verify`, `status`); the seal refuses before the cutoff (checked).
- Code version: v0.3.3 (`data/metadata/code_v0.3.3_m6_SHA256SUMS.txt`).

## What the owner needs to do (cannot be done by Claude)
1. Once a week starting after 2026-12-03, export GC and MGC 1m chart data per contract from TradingView. Then run the
   seal command, or ask Claude to run it on the downloaded file.
2. Optional but recommended: create the encrypted disk image and keep its password private. Approve the Claude Code
   deny rule for `forward_holdout/raw/**`.
