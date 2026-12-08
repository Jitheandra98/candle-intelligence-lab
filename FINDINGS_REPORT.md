# Candle Intelligence Lab: findings and rejected hypotheses (2026-12-02)

> **Phase-2 update (2026-12-02), supersedes parts of this report:**
> - **Fast candle → bigger range** was REPRODUCED by independent code (identical values on 1,029,628 bars; 27/27
>   sensitivity cells). Its practical value is modest: +2–3 % forecast gain beyond recent volatility
>   (REPRODUCTION_REPORT.md).
> - **Swing-level breaks** are DOWNGRADED to "historical, decaying, implementation-sensitive" (REPRODUCTION_REPORT.md
>   §2).
> - **"CLEAN FORWARD" is withdrawn.** GC after 2026-09-24 had already been read. The clean holdout starts after
>   2026-12-02 (DATA_AUDIT.md).
> - **The single 0.4 pt cost** was an MGC assumption applied to spot. It is replaced by per-instrument costs
>   (COSTS.md).
> - **GC volume adds nothing beyond price** (GC_VOLUME_REPORT.md).
> - The full rejected list is in REJECTED_HYPOTHESES.md; the next phases are in ROADMAP.md.


Specs: `experiments/PREREGISTRATION.md`, written before any result, plus amendments A1 and A2, each written before
its re-run. Code: `src/ci/`, `experiments/`. Raw outputs: `experiments/results/`. The main dataset is spot XAU/USD
5m, 2012-01 → 2026-09. Robustness: spot 15m, GC 5m with real volume (2023-11 → 2026-11) and silver 5m. Periods:
DISCOVERY 2012–19, CONFIRMATION 2020 → 2023-06 (opened only for discovery passers), ROBUSTNESS 2023-07 → 2026-09,
and GSEEN GC after 2026-09-24 (previously inspected; see DATA_AUDIT.md). Effects are in ATR units against matched controls, with day-clustered t.

## 1. Bottom line
- **No candle shape, location, sweep, breakout, acceptance, retest or 3–4 bar sequence predicted direction** in a
  way that survived discovery, confirmation and costs.
- **What survives is magnitude.** Fast candles are followed by bigger ranges, in every year, in gold and silver, on
  spot and futures. This is volatility clustering. It tells you how far price may move, not which way.
- **Desk Context's liquidity levels do not cause reversals.** After a sweep, price came back away from a real level
  no more often than from an unmarked price just beyond it (E000b).
- **Costs decide everything on 5m.** A round trip (0.4 pt) costs a median 0.59 ATR in 2012–19, 0.34 in 2020–23 and
  0.19 in 2023–26 on spot 5m. No directional effect measured here was even a third of that.

## 2. Validated findings (pass every pre-registered bar)
| Finding | Discovery | Confirmation | Robustness | Other markets | Adversarial |
|---|---|---|---|---|---|
| Fast candle (speed decile 10) → bigger 10-bar range (E003) | top − bottom decile +0.131, t 10.4 | +0.163, t 8.4 | +0.174, t 8.6 | spot 15m t 13.6, GC t 12.4, silver t 18.8 | 15/15 years (spot 5m, 15m, silver), 4/4 years GC |
| Real swing lows break more cleanly than unmarked prices beyond them (E000b) | P(wick) −5.3 pp, t −7.8; P(accepted) +4.0 pp, t 6.7 | −3.9 pp, t −3.8; +3.1 pp, t 3.3 | −2.3 pp, t −2.1; +1.2 pp, t 1.3 | — | Swing highs did **not** confirm, so this is one-sided and weak |

## 3. Rejected or unproven hypotheses (the larger and more important list)
| Hypothesis | Result | Verdict |
|---|---|---|
| Liquidity sweeps at Desk Context levels lead to reversals (E000b c) | Real minus placebo reversal: −0.22 to +0.20 ATR; no cell reached t ≥ 3 (best: swing highs, t 2.9) | **NO EFFECT** |
| Session/day/week levels reject price more than ordinary prices (E000b a/b) | More acceptances and fewer wicks in 2012–19 (t 3.8–5.2), but **none confirmed** in 2020–23 | **NOT VALIDATED** |
| Long lower/upper wicks predict reversal, especially after a sweep or at the VWAP band (E001) | All 8 cells \|t\| < 1.5; sweep minus no-level contrast t −1.1 | **NO EFFECT** |
| Wick candles → bigger future range (E001 secondary) | +0.04, t 7.9 | Observed (secondary, not tested for a pass) |
| Expansion, engulfing and wick patterns mean different things in different volatility regimes (E009) | No direction effect in any regime; one engulfing cell t −3.4 failed confirmation | **NO EFFECT** |
| Inside bars / NR7 → smaller (or larger) future range (E009) | The sign flipped between discovery and confirmation | **REJECTED** |
| Sweep + displacement beats sweep alone (E002) | Interaction t +0.48 (bull) / −0.36 (bear) | **NO EFFECT** |
| Acceptance beats a simple breakout (E006) | ACC − PEND t −0.97 / +1.37 | **NO EFFECT** |
| A close through a level continues (E006) | +0.02 ATR, t 0.7 (after the control fix); clean forward GC −0.11, t −0.6 | **NO EFFECT** |
| A failed break reverses (E006) | t 0.6 / −0.7 | **NO EFFECT** |
| Levels weaken with each failed attempt (E005) | Real levels: the first attempt is accepted more often (32.5 % vs 27.3 % placebo), then it declines; not confirmed (t −0.75) | **NOT VALIDATED** |
| Each retest makes a broken level weaker (E007) | t 0.6 | **NO EFFECT** |
| A big candle followed by compression breaks in its direction (E004) | 50.1 % in the big candle's direction: a coin flip. The 71 % for the "no compression" group comes from how that group was defined (its next bar has usually already broken out), so the difference is an **artifact** | **NO EFFECT** |
| Candle speed predicts continuation or exhaustion (E003) | Discovery t −3.9 (exhaustion), confirmation +0.2 | **REJECTED (sign flipped)** |
| Path efficiency predicts range (E003) | Discovery t 3.6, confirmation t 1.4 | **NOT VALIDATED** |
| Intrabar 1m path adds information beyond OHLC geometry (E010) | Direction: 0 gain. Range: statistically real (t 6.2) but 0.1 % of variance | No direction value; negligible for range |
| Some 3–4 bar sequences predict direction (E008) | 0 of 512 sequences (n ≥ 300) survive BH; best \|t\| 2.89, about the chance maximum for 512 tests; shuffled null also 0 | **NO EFFECT** |

## 4. Errors found and fixed during the work (anti-leakage audit)
1. **GC futures CSVs were not roll-adjusted.** There were 20 rolls with +15 to +59 pt steps, some inside a
   session (2024-03-26 20:14). Fixed by difference back-adjustment, with a test.
2. **My own placebo design (E000) was biased.** Random-sign shifts placed fake levels in prices the session had
   already traded through. Kept as run; corrected in E000b (amendment A1).
3. **My control sampler used the future.** It excluded bars just *before* events, which removed exactly the bars
   about to break out and pushed every control downward by about 0.2 ATR. That made a false "breakout continuation"
   pass discovery and confirmation and a false "NR7 → smaller range" look robust. Found in the M5 stress test, fixed
   (exclusion now covers only the event bar and the bars after it), guarded by `test_controls_causal`, and every
   affected experiment was re-run (amendment A2). The superseded outputs are kept.
4. First-passage ties (both barriers inside one bar) count as the stop for whichever side is scored.
5. statsmodels 0.14 fails to import against scipy 1.17 here. The logistic models use an in-house Newton solver with
   clustered errors.

Standing guarantees: 10 tests pass, including feature truncation, future mutation, event truncation and control
causality.

## 5. Your 16 requested documents: where each stands
| # | Document | Where / status |
|---|---|---|
| 1 | Candle anatomy encyclopedia | `TAXONOMY_CANDLES.md` (definitions) + E001/E003/E009 (outcomes) |
| 2 | Intrabar path encyclopedia | `src/ci/paths.py` + E010. 1m resolution only; tick paths **not observable** |
| 3 | Velocity / acceleration | E003 (speed → range validated; → direction rejected) |
| 4 | Auction behaviour | Attempt/resolution model (`TAXONOMY_TRAPS.md` §0) + E005/E006/E007 |
| 5 | Liquidity interaction | E000/E000b/E002 |
| 6 | Trap & failure encyclopedia | `TAXONOMY_TRAPS.md`; failed-break and sweep outcomes in E000b/E006 |
| 7 | Absorption & exhaustion | **Not producible.** No aggressor-side or order-book data. GC volume features are built (`rv`, `effort_result`) but untested |
| 8 | Multi-candle sequences | E008 (none survive) |
| 9 | Multi-timeframe | 15m DMI and 1H bias are built as context; no dedicated MTF experiment was run (not in the first ten) |
| 10 | Regime matrix | E009 |
| 11 | Gold futures behaviour | Roll study (§4.1), cost-share finding (§1), GC replication (M5) |
| 12 | Statistical validation | This report + `PREREGISTRATION.md` |
| 13 | ML feasibility | E010: simple logistic and linear models first. The path and geometry features carry no directional information, so a larger model has nothing to learn here. Not pursued further, as the brief asks ("reject the sophisticated model") |
| 14 | Anti-repainting / leakage audit | §4 + `tests/test_m2.py` |
| 15 | Technical specification | `README.md`, `STAGE1_RESEARCH_PLAN.md`, `src/ci/` |
| 16 | Findings and rejected hypotheses | This file |

## 6. What is still open
- **Order flow.** Absorption, delta and stop cascades need tick data with aggressor side. That is paid data (CME via
  a vendor), or free data recorded going forward from a demo feed.
- **News.** There is no release calendar. FOMC, CPI and NFP behaviour is untested.
- **GC volume features** (relative volume, effort versus result): built, not yet tested; only 3 years of data, all
  inside the already-seen period.
- **Clean forward test.** GC after 2026-09-24 has 6 weeks so far. Every claim here should be re-checked as that
  window grows.
