# QuantumFlow Research Initiative 001: Candle Intelligence & Market Behaviour Lab
## Stage 1: inventory, architecture and research plan (written 2026-12-02, before any experiment)

Status: **plan only.** No experiment has been run and no result appears in this document. The rest of the
taxonomy is in `TAXONOMY_CANDLES.md` and `TAXONOMY_TRAPS.md`.

Every statement below is tagged with one of three labels:
- **[OBS]**: checked in our files or data today.
- **[PRIOR]**: a result from an earlier study of ours, with its folder named.
- **[HYP]**: a hypothesis that has not been tested.

---

## A. Project understanding

**Your idea, restated.** Stop treating a candle as a shape with a fixed meaning. A candle is a compressed record of an
auction. It has an opening state, a path, contacts with liquidity, excursions, failures, recoveries and a closing
state. The same shape means different things depending on where it forms and in what market state. The lab's job is
to measure what can be measured, to say plainly what cannot, and to find out which behaviours actually change what
happens next. It is not to produce signals. The BUY/SELL engine (Desk Context / QuantumFlow) stays separate until a
finding survives validation.

**The research question, in a form we can test.** Use only information available at decision time *t*. Does any
observable behaviour change the distribution of what price does next, compared with matched controls, by more than
noise, costs and multiple testing explain? "What price does next" means three things:
1. **Direction**: the signed forward return, or first passage to +k versus −k.
2. **Magnitude**: the future range or volatility, whatever the direction.
3. **Path shape**: MFE and MAE, the time to each, and whether the move is two-sided or one-sided.

**What I expect, and why it matters.** [PRIOR] Earlier studies found that intraday gold direction behaves almost like a
coin flip once costs are included. Magnitude and path shape are different: volatility clustering is one of the most
reliable facts in finance, so the most likely real findings are about **how much** and **how** price moves, not
**which way**. That is still useful to the future engine. It tells it when *not* to trade (expected range below
costs, two-sided chop) and how wide stops have to be. Any directional claim must clear a higher bar.

**The central distinction: attempt and resolution.** Each behaviour is recorded as an *attempt* (known at `t_a`) and a
*resolution* (success or failure, known at a later `t_r`). A "trap" is a failed attempt, so it is an outcome label,
not a feature. There are two separate prediction questions:
- **Q1**: at `t_a`, using only data up to `t_a`, can we predict success versus failure?
- **Q2**: at `t_r`, once failure is confirmed, does the failure predict what comes next?

Most trading education quietly mixes the two. It labels the trap after the fact and then credits it to the entry.
The lab never does.

---

## B. Existing asset inventory [OBS]

### B1. Data
| Dataset | Range | Bars | Volume | Notes |
|---|---|---|---|---|
| XAU/USD spot 1m and 5m (HistData, lake `trading-video-intel/data/market/XAUUSD`) | 2012-01-02 → 2026-09-24 | 5.17 M (1m) | **none (0 %)** | Clock corrected in the lake (F19). Quote bars from one source, not exchange trades. 15m, 1h and 4h files also exist. |
| XAG/USD spot, same source | 2012 → 2026-11-13 | 5.07 M (1m) | none | Cross-market check |
| Other lake markets: FX majors, SPX/NSX CFDs, DXY, WTI ≤ 2023, BTC/ETH, 35 stocks daily | various | | mostly none | Replication markets |
| **GC futures 1m** (`research/gold101/data/gc1m.csv`, New York time) | 2023-11-06 → 2026-11-08 | 1.06 M | **yes (100 %)** | Continuous contract, **not adjusted for rolls** (see G) |
| **GC futures 5m** (same folder) | 2022-11-06 → 2026-11-08 | 284 k | yes | Same roll issue |
| MGC 5m (same folder, timestamps in UTC) | 2023-01-02 → 2026-03-24 | 222 k | yes | |
| ES, SI, HG, TY 5m (same folder) | 2022-11 → 2026-11 | | yes | Cross-market check |

Not available: **tick data, bid/ask trades, footprint, order book, 1-second bars, an economic-release calendar, or the
owner's own fills.**

### B2. Code we reuse instead of rewriting
- `trading-video-intel/backend/tvie/detectors/core.py`: causal events. ATR, ET sessions, trading-day ids, swings,
  displacements, FVGs, first touch, structure breaks, liquidity pools, sweeps, HTF trend. Every event has a
  `known_bar`.
- `detectors/zones.py`: order blocks, CISD, rejections, breakaway gaps, range regime.
- `detectors/signals.py`: jump detection (Lee–Mykland), volatility squeeze, opening-range break, clock events.
- `validation/montecarlo.py`: stationary block bootstrap, shuffle drawdown, sign-flip, placebo and replicate-placebo
  tests.
- `validation/overfitting.py`: PSR, deflated Sharpe, minimum track record, PBO-CSCV, Hansen SPA.
- `market/lake.py`: multi-market Parquet lake with a data-hole mask (R2-9).
- `research/structure_exits_2026-11-09/engine.py`: SMC structure engine. Swings (k = 5), BOS/CHoCH, sweep, OB and FVG
  events, fills, a stop-first exit walker and a placebo.
- `research/tokyo_obfvg_2026-11-08/qf_zones.py`: port of the QF CORE OB/FVG logic.
- `research/replay_watch_2026-11-07/review_sep30_nov6.py`: Desk Context recomputed in Python; it matches the chart on
  99 % of bars.
- `trading-video-intel/tools/pine_runner/`: PineTS, which runs any of the 332 saved Pine scripts unchanged on our data.
- Agents: `quant-advisor` (design review) and `engine-auditor`.
- `research/IDEA_LEDGER.md`: **at least 5,668 gold rule variants** already tried, plus 152,760 exit cells. This sets
  the multiple-testing bar.
- Environment: Python with pandas 2.2, numpy, scipy, statsmodels, scikit-learn and torch 2.2. LightGBM and Polars are
  not installed. **8 GB of RAM**, so 1m work has to run in yearly chunks. About 39 GB of disk is free.

### B3. Desk Context audit (`DESK_CONTEXT.pine`; the pasted copy matches the file)
Desk Context is the context layer the lab will reuse. The audit found no look-ahead. The 1H bias uses the correct
confirmed-bar pattern, the table reads closed bars, and pivots are used only after confirmation. Weaknesses that
matter for research:
1. **One-bar sweep test** (lines 198–207, 299–304). The first bar that trades through a level decides everything. If
   that bar closes beyond the level, the level is retired with no event. A false breakout over 2–3 bars is never
   seen. The lab therefore needs the multi-bar attempt/resolution model.
2. **PWH/PWL are drawn but never checked for sweeps.** EQH/EQL sweeps are detected but not reported (line 412).
3. Asia and London levels from up to 5 sessions back stay live, and the alert name does not give their age.
4. **The ATR percentile on 1–5m charts mostly measures the clock** (line 441). The New York open is always "HIGH" and
   Asia always "LOW". The lab normalises volatility by time of day.
5. ADX(14) on a 1m chart covers 14 minutes, so the regime flips many times an hour, and a 1m and a 15m chart disagree.
6. VWAP bands are meaningless for the first 30–60 minutes after 18:00, because the SD starts near 0.
7. The risk box ignores fees and slippage. GC usually rounds to 0 contracts.
8. On the spot data the "VWAP" is an equal-weight average (TWAP), because there is no volume. [PRIOR] The VWAP study
   already ran this way.

### B4. What earlier studies already tell us (baselines, not repeats)
| Question in this brief | Earlier result |
|---|---|
| Sweep, then close back inside | [PRIOR] PF 0.82–0.90 with Desk Context's own alert; about the same as a random control (asia_sweep_theorem_2026-11-07) |
| Do levels hold? | [PRIOR] Price broke through 70 % of level touches and reached the next level 22 % of the time (sr_plan_2026-11-08) |
| Structure entries on 5m (sweep, OB, FVG, BOS) | [PRIOR] About 0R before fees and −0.38R after; fees are about 0.3R (structure_exits_2026-11-09) |
| Candle velocity / displacement signals | [PRIOR] PF 0.71–0.91 across 24k signals (QF-CVE, 2026-12-02) |
| VWAP pullback in trend | [PRIOR] PF 0.66, and pullback days were the weak days (vwap_bands_2026-11-08) |
| Sweep-reclaim in the TRANSITION regime | [PRIOR] Beat random in every period by +0.04 to +0.14R, but PF < 1 (replay_watch_2026-11-07) |
| Gold intraday momentum | [PRIOR] Real (t 4.8) but smaller than costs (noise_breakout_2026-11-08) |

These studies tested **trading rules** with stops and targets. None of them measured the **conditional
distributions** this lab measures. The new experiments ask different questions and are not repeats. Where an
experiment overlaps an earlier one, its spec has to cite the earlier result.

---

## C. Research architecture

```
L0 raw bars (immutable)  →  L1 clean bars  →  L2 bar anatomy  →  L3 context  →  L4 events  ⇢  L5 outcomes  →  L6 analysis
                             roll-adjusted     geometry, path      levels, VWAP,   attempts,     forward-only,
                             hole mask         (1m inside 5m+)     structure,      resolutions   stored apart,
                             session ids       volume (GC only)    regime, HTF     traps, seqs   joined last
```
- **Features and outcomes never share a table.** L5 is written by its own module and joined only inside an analysis.
  A leakage test fails the build if any L2–L4 column changes when bars after `t` are altered.
- **Every event record** stores `event_id`, `type`, `ref_level`, `t_attempt`, `t_confirm`, `t_decision` (the bar close
  where it becomes actionable), its features as of `t_decision`, and the outcome windows measured *from the next
  bar's open*.
- **Module names follow your proposed tree** (`candle_anatomy/`, `intrabar_paths/`, `liquidity/`, `trap_detection/`,
  `sequence_discovery/`, `regime_detection/`, `statistical_testing/` and so on), inside `candle_intelligence/src/`.
  The lake, detectors and validation code are imported from `trading-video-intel`, not copied.
- **The interpretation engine (Stage 8)** returns your structure for each event: what happened, the attempt, the
  status (success / failure / unconfirmed / indeterminate), the evidence for and against, what would confirm it, the
  invalidation, and the historical expectation with *n* and confidence intervals. Its "opportunity" field reads
  **"insufficient evidence"** until the event family passes the validation bar.

## D. and E. Taxonomies
These are in `TAXONOMY_CANDLES.md` (the 64 behaviours you listed, plus 5 families I added) and `TAXONOMY_TRAPS.md`
(every trap you listed, all built from one grammar). Each entry has a formula, a confirmation time and its
data needs. Historical frequencies and outcomes are left empty until the experiments fill them.

## F. Feature engineering framework
| Layer | Features (all causal) |
|---|---|
| Scale | ATR(14) from the previous bar; **seasonal range** S_t = median range in the same 5-minute slot over the previous 20 trading days; percentile ranks within that same-slot history |
| Geometry | body ratio, upper and lower wick ratios, CLV, direction, range/S_t, range/ATR, TR, open and close location inside the previous bar, close change in ATR, gap |
| Relation | inside, outside, HH, LL, engulfing (body and range versions), close beyond the previous extreme |
| Sequence | run length, NR4/NR7, contraction ratio, Kaufman efficiency ER_n, variance ratio, sign autocorrelation |
| Path (1m inside 5m/15m/1h bars only) | which extreme came first, time of high and low (fraction of the bar), path efficiency = net move / sum of 1m moves, count of 1m direction changes, early versus late displacement, drawdown and draw-up inside the bar. **Labelled "1m-resolution"; never treated as tick paths.** |
| Participation (GC only) | relative volume against the same slot, volume per unit of range ("effort versus result"), true VWAP, volume share in the first versus second half of the bar |
| Location | distance in ATR to every Desk Context level and to round numbers ($10/$50/$100), VWAP z-score, premium/discount position in the current swing range, test count of the level |
| Context | session, minutes since session open, time-of-day-normalised volatility regime, ADX/DI on a **fixed 15m** timeframe (the same on every chart), confirmed 1H EMA50 bias, structure state |

Thresholds are set as percentiles on the discovery period and then **frozen**. Raw constants such as "body ≥ 0.6"
are allowed only when written down before any data is seen.

## G. Data availability assessment
**Integrity problems found today [OBS]:**
1. **The GC continuous series is not roll-adjusted.** The GC − spot basis jumps by +14 to +47 points on each roll
   date (2022-11-29, 2023-01-29, 03-30, 05-28, 07-28, 11-29, 2024-01-30, 03-27, 05-30, 07-30, 11-28, …). The step
   appears as a 5m "move" at the 18:00 reopen; 2023-07-27 18:00 shows +1.99 % and 2024-07-29 18:00 shows +1.91 %.
   Without adjustment these produce fake gaps, fake sweeps of the previous day's and week's highs and lows, fake
   expansion candles, and a broken ATR and VWAP on those days. **Fix:** back-adjust by the difference at each detected
   roll and flag roll days. Level events whose level was set before a roll are dropped.
2. The basis was unstable for weeks in Dec 2024 – Feb 2025 (daily swings of ±5 to ±17 points), so spot and futures
   can disagree on levels during that window. The 5m return correlation between GC and spot is 0.982 overall.
3. Spot has no volume: every volume, VWAP and absorption question is **GC-only, 2022-11 → 2026-11**.
4. There are 988 gaps over 2 hours in the spot data (weekends and holidays, plus holes already masked).

**What each research part can use:**
| Part | Data we have | Verdict |
|---|---|---|
| Candle geometry, sequences, regimes, liquidity levels (I, II, VI, IX, XI) | 14 years of spot plus 4 years of GC | **Can proceed** |
| Intrabar path (III), velocity (IV) | 1m inside 5m/15m/1h candles | Can proceed at 1m resolution only. **1m candles themselves: not observable.** |
| Auction acceptance and rejection (V) | Time and closes beyond a level: yes. Volume at price: GC 1m only, approximate (volume per 1m bar, not per tick) | Partial |
| Order flow, absorption, delta (VIII) | No aggressor side and no book | **Not observable.** Only an OHLCV "possible absorption signature" on GC |
| Multi-timeframe (X) | Built from 1m; nothing below 1 minute | Can proceed for 1m and up |
| News behaviour (XII) | No calendar | Blocked until a calendar is built from public FOMC and BLS release schedules |

**What would unlock more (your decision; the charter allows no paid data without a stated budget):**
- Free: HistData also publishes XAU/USD tick *quotes* (bid/ask, no volume, no aggressor). I have not downloaded or
  checked them. They would give sub-minute paths for spot.
- Free, but slow: recording GC/MGC ticks going forward from a broker's demo feed.
- Paid: historical CME GC trades and depth (for example Databento or CME DataMine). This is needed for real delta,
  footprint and absorption.

## H. Research methodology
1. **One pre-registered spec per experiment**, written before any result: question, hypothesis, event definition,
   control, outcome battery, the test, and the pass bar. Each one is added to `IDEA_LEDGER.md` *before* it runs.
2. **Standard outcome battery**, measured from the open of the bar after `t_decision`:
   - forward return in ATR units at 1, 3, 5, 10 and 20 bars (signed in the event's direction);
   - MFE and MAE in ATR, and the time to each;
   - first passage to +1 ATR before −1 ATR, and to +2 before −1;
   - future realised range divided by S_t (magnitude);
   - the share of the eventual move already finished at `t_decision` (the "late entry" measure).
3. **Matched controls for every event.** Same time-of-day slot, same volatility tercile and same trend state, sampled
   from bars where the event did not occur. Plus a **placebo level** test: the same rules applied to fake levels
   placed at the same distances. If real levels behave like fake ones, the "liquidity" claim fails.
4. **Drift handling.** Gold roughly doubled in 2020–26. Buy-side and sell-side events are reported separately and also
   as a symmetric average, so drift cannot pose as an effect.
5. **Periods** (fixed now):
   - Discovery: spot 2012–2019.
   - Confirmation: spot 2020 → 2023-06, opened once per experiment.
   - Robustness: 2023-07 → 2026-09 spot and GC. This window has already been read by many studies (F18), so it is
     **not clean** and is used for robustness only.
   - **The only clean holdout:** GC/MGC data after 2026-09-24, which grows every week.
   - Volume features: GC 2022-11 → 2024-12 for discovery and 2025 → 2026-09 for confirmation, both marked "seen
     period".
6. **Replication.** An auction mechanism that is real should also appear in silver, ES, TY or FX. A gold-only effect
   is treated as suspect, as Rule 6 was.
7. **Simple first.** Conditional means, logistic regression and survival curves come before any machine learning.
   ML is allowed only if it beats those baselines out of sample.

## I. Statistical validation methodology
- **Dependence:** stationary block bootstrap by trading day (already in `montecarlo.py`), with standard errors
  clustered by day. Overlapping forward windows are never counted as independent.
- **Multiple testing:**
  - Benjamini–Hochberg FDR at q = 0.10 for discovery screens.
  - Romano–Wolf / Hansen SPA for any claim of "the best of N".
  - Deflated Sharpe for anything traded as a rule.
  - Every test is counted in the ledger.
- **Power:** before running, each spec states the smallest effect it can detect (about 2.8 × σ/√n). If n is too small
  to detect an effect that would beat costs, the experiment is redesigned or dropped instead of reported as "no
  effect".
- **Economic bar:** a directional effect must exceed the round-trip cost (MGC 0.4 pt, doubled for the stress test) in
  ATR terms on the timeframe used.
- **Calibration:** any confidence score is a calibrated probability, checked with reliability curves and Brier score
  on data it was not fitted on.
- **Adversarial checklist** (your Part XVI), run on every survivor:
  - by month, year, session, regime and contract month;
  - doubled cost, a one-bar delay and a one-tick worse fill;
  - parameter changes of ±20 %;
  - dropping the best year and the best 5 % of events;
  - drift removed;
  - other markets.
- **Pass bar for "validated finding":**
  - discovery effect with t ≥ 3 after FDR;
  - confirmation effect with the same sign and t ≥ 2;
  - beats both the matched control and the placebo;
  - survives the checklist.
  Directional findings must also beat doubled costs. Anything less is reported as "observed, not validated".

## J. Implementation roadmap
| Milestone | Content | Output |
|---|---|---|
| M1 (this document) | Stage 1–2: inventory, architecture, taxonomies | 3 documents |
| M2 | Stage 3: data layer. GC roll adjustment, bar builder (1m → 5m/15m/1h on the 18:00 day), Desk Context port reused, event store, outcome battery, matched-control sampler, leakage tests | `src/` + tests |
| M3 | Stage 4: experiments E000, 001, 002, 009 | Reports with tables and charts |
| M4 | Stage 5: 003, 004, 005, 006, 007, 010 | Reports |
| M5 | Stages 6–7: 008 sequence discovery + adversarial pass | Findings report and rejected-hypotheses report |
| M6 | Stages 8–9: interpretation engine + integration plan for Desk Context (context and no-trade layers first) | Specification |
| Separate track (needs your decision) | Tick data | |

Your 16 deliverable documents grow out of the experiment reports. Writing 16 encyclopedias before any measurement
would just be a glossary, which your brief rules out.

## K. Limitations
- No tick data, aggressor side or book, so absorption, delta and real stop cascades stay hypotheses.
- Intrabar paths are only as fine as 1m bars.
- Spot quotes are not exchange trades.
- Volume covers only 4 years, inside a period that has already been read.
- No clean historical holdout remains; forward data is the final judge.
- Gold's 2020–26 trend contaminates direction results.
- Rare events (PWH/PWL sweeps, news bars) will have small samples.
- The ledger already counts more than 5,668 variants, so a "discovery" has to clear a very high bar.
- 8 GB of RAM limits 1m-wide feature tables to chunked processing.

## L. The first ten experiments (your list, made testable, in the order I recommend)
**E000 Foundation** (prerequisite): base rates of every outcome by session, slot and volatility regime; the
matched-control machinery; and the **placebo-level test** (do Desk Context levels and round numbers behave differently
from fake levels?). Every later experiment depends on this.

| # | Question | Design | Control and test | Data |
|---|---|---|---|---|
| 001 | Do long lower wicks behave differently by location? | Lower wick ≥ 0.5 of range and range ≥ median slot range. Location cells: crossed a Desk Context level / at VWAP −1 or −2 SD / at a swing low / no level within 0.25 ATR | Matched non-wick bars; outcome battery; BH-FDR across cells | Spot 5m and 15m |
| 009 | Do the same patterns behave differently by volatility regime? | Families A–D × time-of-day-normalised volatility tercile; interaction test | Matched controls; interaction t-tests | Spot (runs inside 001's tables) |
| 002 | Does a sweep followed by displacement beat a sweep alone? | **2×2 design**: sweep yes/no × displacement within 3 bars yes/no, all measured from the same decision time `t_sweep + 3` | Interaction term; placebo levels | Spot 5m |
| 006 | Does acceptance beat a simple breakout close? | **Landmark design**: at `t_break + d`, compare accepted breaks with breaks that are still beyond the level but not accepted, so survivorship cannot create a fake win | Matched; block bootstrap | Spot and GC |
| 005 | How many failed attempts come before a successful breakout? | Survival analysis: the hazard of success at attempt *n*, given *n* − 1 failures | Same analysis on placebo levels | Spot |
| 007 | How do retests change the odds that a level holds? | Hazard of a hold at retest *n* after a break | Placebo levels | Spot |
| 004 | Large candle then compression: continuation or reversal? | Range ≥ 2 × S_t, then 2–5 bars inside it; direction of the eventual break | Large candles without compression; random boxes | Spot |
| 003 | Does candle speed predict continuation or exhaustion? | Deciles of range/S_t and of 1m path efficiency inside 5m bars; direction **and** magnitude outcomes | Monotonic trend test; compared with QF-CVE | Spot 1m → 5m |
| 010 | Do path features separate candles with the same OHLC shape? | Bin candles by geometry, then test whether the 1m path features add predictive power out of sample (likelihood ratio and AUC gain) | Geometry-only model as the baseline | Spot 1m → 5m/15m |
| 008 | Which 3–10 bar sequences come before significant moves? | Symbolise bars (about 12–24 symbols); enumerate lengths 3–5 (longer ones are too sparse); also try k-means/SAX motifs | Shuffled-within-day null, BH-FDR, one confirmation opening. Expected result: almost every apparent pattern is noise, and the report says how many survive against the number expected by chance | Spot 5m |
