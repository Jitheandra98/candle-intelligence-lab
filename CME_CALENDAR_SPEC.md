# Trading calendar specification (`src/ci/calendar.py`, 2026-12-02)

| Instrument | Version | SHA-256 of the rule table (`calendar_hash`) | Time zone |
|---|---|---|---|
| GC, MGC | `cme_metals_rules_v1` | `3004392d352fde136d72a52ba0762a0507c61e29d6291e08c70df15bfe6006ed` | America/New_York (DST-aware via tz database) |
| XAU/USD CFD (HistData spot) | `fx_spot_xau_v2` | `4cd6735e2ae5bba260346694c7163ddd5478969dddaf7beb0b2c204c3ff600e2` | America/New_York |

**Clock:** the trading day runs 18:00 → next day on the New York clock. "Minutes since 18:00" is the unit for
session open and close. Bars are bar-open times.

## GC / MGC (CME Globex metals): rules v1, UNVERIFIED
- **Regular:** previous day 18:00 → 17:00, Monday–Friday trading days; daily maintenance 17:00–18:00; weekend
  closed.
- **Closed trading days:** New Year's Day, Good Friday (Easter − 2), Christmas. Weekend holidays move to the
  observed weekday (Sunday → Monday, Saturday → Friday).
- **Early halt 13:30 ET:** MLK Day (3rd Monday of January), Presidents Day (3rd Monday of February), Memorial Day
  (last Monday of May), Juneteenth (observed, from 2022), Independence Day (observed), Labor Day (1st Monday of
  September), Thanksgiving (4th Thursday of November).
- **Early close 13:45 ET:** the day after Thanksgiving, Dec 24, Dec 31 (weekdays only).
- **Source:** Claude's statement of CME's usual holiday pattern. **Not checked against CME's published per-year
  holiday notices.**
- **Known contradiction with data:** GC prints trades after 13:30 ET on all 22 holiday trading days in the file, so
  the early-halt time is likely wrong. It is not changed by guess; affected hours are `unknown_calendar` until the
  official notices are used.

## XAU/USD spot (HistData): v2
- **Regular:** continuous weekday session 18:00 → 18:00. The feed trades through CME's 17:00–18:00 break.
- **v1 history:** v1 assumed the CME break and mislabelled ordinary hours on 877 days. v2 was set by validating
  against data, and only the session hours changed.
- **Holidays:** broker-specific, so every US-holiday date is `unknown_calendar` (never holiday_short).

## HTF status rules (`classify_htf`)
For each (trading day, HTF bin, UTC offset) group:
- the expected slots are the base slots of the window that lie inside the scheduled session;
- the present-complete slots are the base bars present that meet the coverage policy (strict 100 % by default).

The status is decided in this order:
1. **unknown_calendar:** a weekend or closed day, a spot holiday, or bars present outside the scheduled session
   (the data contradicts the calendar).
2. **maintenance_short:** fewer expected slots than a full window, because the window crosses the 17:00 close on a
   regular day (only HTF sizes that don't divide 23 h, e.g. 4h).
3. **holiday_short:** fewer expected slots because of an early halt or early close.
4. **complete:** every expected slot is present and complete, with no others.
5. **data_hole:** otherwise.

Only `complete` HTF bars feed HTF indicators. The calendar therefore changes **labels**, never which bars are used.
Slots are unique per group, because `data.finish` flags any duplicated (trading day, slot) as `dst_dup` and
incomplete. That makes the set comparison exact.

## Validation on stored data (`experiments/results/calendar_validation.txt`)
| Data | 1h complete (strict) | 1h complete (80 %) | data_hole (strict) | unknown_calendar |
|---|---|---|---|---|
| GC 5m 2023-11 → 2026-11 | 94.9 % | 98.9 % | 4.8 % | 0.27 % (22 holiday days) |
| Spot 5m 2012 → 2026-09 | 90.6 % | 95.0 % | 6.4 % | 3.0 % (131 holiday days) |

## FROZEN for the v0.2 rebuild (reviewer ruling, 2026-12-02)
| Instrument | Version | SHA-256 | Holiday policy |
|---|---|---|---|
| GC / MGC | `cme_metals_rules_v2` | `603bf32ede031977226bdd05facda57f487a24f8303c5188f811a3543cfaebb6` | **unknown**: every date the v1 rules mark as closed / early halt / early close is `unknown_calendar` until verified against CME's product-specific COMEX Gold holiday notices (URL, publication date, effective date, timezone, SHA-256). Times are not inferred from settlement notices, floor hours or time-zone conversions. |
| XAU/USD spot (HistData) | `fx_spot_xau_v2` | `c16ed57064ad2599fdc463d89404b008d204412dec12b27ca8a6813ebf763417` | Continuous weekday session 18:00→18:00; holidays `unknown_calendar`. Separate from CME. |

- **Data source identity:** GC = TradingView export of the continuous GC contract (1m, New York time), roll-adjusted
  by `data/metadata/gc_rolls.csv`. Spot = HistData XAU/USD 1m via the trading-video-intel lake (clock-corrected,
  F19).
- **Validation under v2:** see `experiments/results_v02/EXCLUSION_STATS.md`. GC 1h: complete 92.2 %, data_hole
  4.6 %, unknown_calendar 3.2 % (strict). Spot 1h: 90.6 %, 6.4 %, 3.0 %.
- **The v1 sections above are kept as history.** v1's holiday times are not used.
