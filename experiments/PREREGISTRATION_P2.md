# Pre-registration, research phase 2 (written 2026-12-02, before any phase-2 calculation)

Scope: the review's Phases 1–2 (independent reproduction, GC volume) are run now. Phases 3–5 are written as plans
(VOLATILITY_PLAN.md, REGIME_PLAN.md, MTF_CATALOGUE.md). No BUY/SELL rules and no strategy optimisation.

## Data windows (see DATA_AUDIT.md: no untouched historical data remains)
- **Spot XAU/USD 5m:** DISC 2012–2019, CONF 2020-01 → 2023-06, ROB 2023-07 → 2026-09-24, as in phase 1.
- **GC 5m (from 1m, roll-adjusted, real volume):**
  - GDISC: 2023-11-06 → 2025-06-30.
  - GCONF: 2025-07-01 → 2026-09-24.
  - GSEEN: 2026-09-25 → 2026-11-08, reported separately and labelled "previously inspected". It is **not** a holdout.
- **Clean holdout:** bars after 2026-12-02, which do not exist in our files yet. The first truly out-of-sample check
  will run on new GC exports. Nothing in this phase may claim a clean out-of-sample result.

## Phase 1: independent reproduction
Written as **new code** (`experiments/p2_reproduce.py`). It does not import `ci.anatomy`, `ci.outcomes`, `ci.controls`
or `ci.events`. It re-derives everything from the raw 1m lake file, using a different control method (regression
with time-slot fixed effects instead of matched sampling).

**R1: fast candle → future range.**
- Event: speed percentile ≥ 0.9, where speed = this bar's range ranked against the same 5-minute slot over the
  previous 20 trading days, and the bar is not a doji.
- Outcome: range of bars t+1 … t+10 divided by (10 × the slot's seasonal median range).
- Report:
  - n;
  - effective n (non-overlapping events at least 10 bars apart; distinct days);
  - baseline and conditional distributions (p10/p25/p50/p75/p90);
  - absolute effect in ratio units and in price points;
  - day-block bootstrap 95 % CI (1,000 resamples);
  - day-clustered t and p, per period;
  - agreement with the phase-1 values on identical bars.
- Sensitivity grid: speed cut-off 0.8 / 0.9 / 0.95 × horizon 5 / 10 / 20 × seasonal window 10 / 20 / 40 days.
- **Practical value (out-of-sample, fit on DISC only), target y = log(10-bar range / seasonal):**

  | Model | Inputs |
  |---|---|
  | M0 | slot mean |
  | M1 | M0 + log(recent activity: mean range of the last 12 bars / seasonal) |
  | M1b | M0 + log(ATR14 / seasonal) |
  | M2 | M1 + log(this bar's range / seasonal) |
  | M3 | M2 + top-decile dummy |

  - Report R² and MSE on CONF and ROB, and the MSE gain of M2 over M1 with a day-block bootstrap CI.
  - Speed has **practical** value only if M2 beats M1 out of sample (CI excludes 0), i.e. it adds information
    beyond the volatility you already know.

**R2: swing-low breaks are cleaner than outward placebo prices.**
- Independent pivot code (k = 5, confirmed at p + 5); the reference is the latest confirmed swing low.
- Attempt/resolution coded again from the definitions in TAXONOMY_TRAPS §0 (W = 3, T = 3, 0.5 ATR).
- Placebo: the level minus U(0.5, 1.5) × 1H ATR. Attempts with the open beyond the level are excluded.
- Report P(wick) and P(accepted), real versus placebo, with day-clustered t per period and per-year differences.
- Sensitivity: k = 3 / 5 / 8; placebo band 0.25–0.75 / 0.5–1.5 / 1.5–3.0 × 1H ATR; W = 2 / 3 / 5.
- The swing-high mirror is reported next to it. The finding stays labelled "one-sided, narrow" unless the swing-high
  side also confirms.

## Cost model (COSTS.md)
Round-trip cost in points = commission and fees / point value + spread crossed + slippage. Each instrument is
reported separately at low / base / high assumptions. Assumptions, to be replaced by the owner's broker statement:

| Instrument | Point value | Tick | Fees + commission round trip | Spread crossed | Slippage per round trip | RT cost low / base / high (pt) |
|---|---|---|---|---|---|---|
| GC | $100 | 0.10 ($10) | $4 / $6 / $8 | 0.10 | 0 / 0.10 / 0.20 | 0.14 / 0.26 / 0.38 |
| MGC | $10 | 0.10 ($1) | $1.5 / $2.5 / $3.5 | 0.10 | 0 / 0.10 / 0.20 | 0.25 / 0.45 / 0.65 |
| XAU/USD CFD | per broker | 0.01 | 0 | 0.15 / 0.30 / 0.45 | 0 / 0.05 / 0.10 | 0.15 / 0.35 / 0.55 |

Cost as a share of the bar's ATR is reported per instrument and per period, on the instrument's own data (GC on GC
bars, spot on spot bars).

## Phase 2: GC volume (dataset gc_5m; volume features `rv`, `rv_pct`, `effort_result`, plus `vol2_share`)
`vol2_share` = the share of the bar's volume traded in the second half of its 1m sub-bars (computed from GC 1m).
Activity tercile cut points are frozen on GDISC. Controls are matched on (30-minute slot × activity tercile × 1H
bias). Bars before an event remain eligible as controls (the A2 fix).

| ID | Question | Event / measure | Outcomes (primary first) | Test |
|---|---|---|---|---|
| V1 | Relative volume by time of day | Median volume by 5-minute slot, by session | Descriptive | — |
| V2 | Volume per unit of range | `effort_result` deciles (GDISC cut points) | frange_10; fwd_10 signed by bar direction | Top − bottom decile, two-sided |
| V3 | High volume, low range | rv_pct ≥ 0.9 and rr_pct ≤ 0.4 | frange_10; fwd_10 signed by bar direction; fwd_10 signed by close location (clv ≥ 0.5 → +1) | Against matched controls, two-sided |
| V4 | Low volume, high range | rv_pct ≤ 0.3 and rr_pct ≥ 0.8 | Same three | Same |
| V5 | Volume early versus late in the bar | Top versus bottom tercile of vol2_share | frange_10; fwd_10 signed by bar direction | Top − bottom, two-sided |
| V6 | Volume at Desk Context levels | rv_pct of the attempt bar | P(accepted) (logit slope); reversal fwd_10 after wick sweeps, high (rv_pct ≥ 0.7) minus low (≤ 0.3) | Day-clustered |
| V7 | Does volume add information beyond geometry (direction)? | fp11 logit: geometry + speed versus + volume set | Log-loss gain, fit GDISC, evaluate GCONF | Bootstrap CI |
| V8 | Does volume improve range forecasts? | log range model M2 (above) versus M2 + volume set | MSE gain, fit GDISC, evaluate GCONF | Bootstrap CI |
| V9 | Does it differ by session / regime? | The V3 and V8 results split by session and activity tercile | As V3 / V8 | Reported with t; no pass claimed |

Volume set: log rv, rv_pct, log effort_result, vol2_share.

**Pass bar (as phase 1):** GDISC |t| ≥ 3 and BH (q = 0.10 across V2–V6, primary outcomes); GCONF same sign and
|t| ≥ 2. Directional results must also be positive net of the **GC and MGC base costs** in GCONF.

**Language rule:** high-volume, low-range bars are called a "possible absorption signature" at most. Absorption is
never claimed (no aggressor-side or order-book data).

**Known limitation, stated in advance:** GC history is 3 years, all of it inside the period earlier studies already
read. Any GC "pass" is provisional until it repeats on data after 2026-12-02.
