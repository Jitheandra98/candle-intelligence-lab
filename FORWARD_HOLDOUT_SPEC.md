# Forward holdout specification: GC/MGC 1-minute (Milestone 6)

**Status: `NOT_YET_AVAILABLE`.**
- This spec was written on 2026-12-02 at about 18:10 UTC, about 6 hours **before** the cutoff, so no eligible bar can
  exist yet.
- Nothing was exported, nothing was substituted, and no earlier data is treated as holdout.

## 1. Boundary (frozen before any export; never moved after seeing data)
- **Cutoff:** `2026-12-03T00:00:00Z`, exclusive of everything earlier.
  - Same instant: 2026-12-02 19:00 New York time (EST, UTC−5).
- **Eligibility:**
  1. Normalise each source timestamp to UTC.
  2. Include a 1-minute bar only if its **opening** timestamp ≥ the cutoff.
  3. Exclude a bar that opened before the cutoff (e.g. 23:59 UTC) even though it closes at or after it.
  - `ci.holdout_guard.truncate_dev` (development side) and `holdout_tools/holdout_seal.py validate` (holdout side)
    implement the same rule, and both are tested at the boundary minute.
- **First eligible bar:** the 1m bar opening 2026-12-03 00:00:00 UTC (CME gold trades then: the Globex session opened
  18:00 New York time on Dec 2).
- **Partial first trading day (recorded, rule unchanged):**
  - The lab's trading day `2026-12-03` (18:00 New York time Dec 2 → 17:00 Dec 3) has its first 60 minutes before the
    cutoff.
  - The holdout therefore begins with a partial trading day. The first complete trading day is `2026-12-04`
    (from 18:00 New York time on Dec 3).
  - Whether the evaluation drops the partial day must be fixed in the evaluation pre-registration **before** the
    holdout is opened.

- **Reviewer decisions (2026-12-02), to be frozen in the forward-evaluation pre-registration**
  (`experiments/PREREGISTRATION_VOL_DRAFT.md` §6):
  - the primary sample starts with the first complete trading day, 2026-12-04, and the partial 2026-12-03 is excluded;
  - **first export wins** on overlaps, and vendor corrections are kept separately as revisions;
  - ambiguous DST timestamps are rejected;
  - access goes through an owner-controlled encrypted image.

## 2. What is exported
| Item | Rule |
|---|---|
| Instruments | GC (COMEX Gold) and MGC (COMEX Micro Gold), **separate files, never merged or treated as interchangeable** |
| Contracts | Individual contract symbols, e.g. `COMEX:GCG2027`, `COMEX:MGCG2027`, plus the next active month around each roll. A continuous `GC1!` export may be added as a separate file labelled continuous. No back-adjustment, stitching, interpolation, forward-fill, resampling or repair |
| Source | TradingView chart-data export, the same tool as the development file `research/gold101/data/gc1m.csv`. The vendor and export time are recorded per file |
| Fields | The raw file byte-for-byte: original timestamps, OHLC, volume in the vendor's units (contracts) |
| Timestamps | Recorded per file at seal time: `unix_s`, `iso_offset`, or `naive_local` + IANA zone. Converted to UTC by `holdout_seal.py`. Ambiguous or non-existent local times (DST changes) **raise**; they are never guessed. TradingView exports carry the bar **opening** time |
| Revisions | If the vendor revises data, the new export is sealed as a new file. **Old files are never overwritten** (the tool refuses) |
| Cadence | TradingView keeps limited 1m history, so export at least weekly. Each export is sealed as its own file. Overlaps between files are expected; the dedupe rule (latest export wins vs first export wins) must be pre-registered before evaluation |

## 3. Integrity validation (allowed) vs market statistics (forbidden)
- **Allowed** (implemented in `holdout_tools/holdout_seal.py validate`):
  - file readability and schema;
  - timestamp parsing and UTC normalisation;
  - rows before the cutoff (excluded) and eligible rows;
  - duplicates, non-monotonic steps, and timestamps off the minute grid;
  - NaN or non-numeric OHLC;
  - invalid OHLC relationships (high < max(o,c,l), low > min(o,c,h), price ≤ 0);
  - NaN and negative volume;
  - first and last eligible open times;
  - absent minutes within the span (*absent ≠ no-trade*: it includes scheduled closes and is never classified as
    no_trade_verified);
  - file size, row count, SHA-256.
- **Never computed:** returns, ranges, volatility, candle anatomy or features, event or pattern counts, any
  experiment, model or strategy statistic.
- A validation failure that needs a look at market values beyond these checks is documented, and the work **stops for
  approval**.

## 4. Seal procedure (to run after the cutoff, once data exists)
1. Export from TradingView to a normal download folder, outside `forward_holdout/`.
2. Run:
   ```
   python holdout_tools/holdout_seal.py seal --file <export> --instrument GC|MGC --contract <symbol>
          --source "TradingView chart export" --ts-col <col> --ts-kind <kind> [--tz <zone>] [--export-time <UTC>]
   ```
   The tool:
   - refuses before the cutoff;
   - copies byte-for-byte into `forward_holdout/raw/` and checks the copy's hash;
   - makes the file read-only and runs the integrity validation;
   - appends the entry to `FORWARD_HOLDOUT_MANIFEST.json` (status becomes `SEALED_NOT_ANALYZED` once any eligible row
     exists, else `EXPORTED_NO_ELIGIBLE_DATA`);
   - logs the action in `FORWARD_HOLDOUT_ACCESS_LOG.md`.
3. `holdout_seal.py verify` recomputes every hash; `status` prints the state.

## 5. Access restriction: what is real and what is not
| Control | In place | Strength |
|---|---|---|
| Code guard (`ci.holdout_guard`): every development loader refuses paths in `forward_holdout/`; development data is truncated at the cutoff (bar-open time) | **yes**, tested | Stops research code. Does not stop a person or a shell command |
| Read-only files and folder (chmod 444/555) | **yes** | Stops accidental edits, **not reading**. The same OS user can read or chmod back |
| Separate folder outside the dev and result paths (`hey hey/forward_holdout/`) | **yes** | Organisational only |
| **Encrypted APFS disk image**: the owner creates it, keeps the password (Claude never sees it), moves `raw/` into it, and mounts it only for the single pre-registered evaluation | **proposed** | Real technical restriction against reading |
| Claude Code deny rule for `forward_holdout/raw/**` in the project settings | **proposed** (needs the owner's OK: it changes their settings) | Stops Claude's file tools. Shell access must still respect the log |

**The holdout is therefore not technically access-restricted today.** It is protected by code guards, read-only
permissions and the access log. Calling it "securely sealed" would be false until the encrypted image exists.

## 6. Use
- **One** evaluation, pre-registered on development data first (VOLATILITY_PLAN's E003 confirmation). It is logged in
  the access log with the owner's approval.
- No notebooks, feature pipelines, backtests or exploration on the holdout.
