# Market trap and failure taxonomy (definitions only; outcomes will be filled in by the experiments)

## 0. One grammar for every trap
A trap is **not** a pattern you can see at the moment it happens. It is a **failed attempt**, and the failure is
known only later. Every entry below is one instance of:

**Reference** → **Attempt** (known at t_a) → **Resolution** within a window W (known at t_r) → **Follow-through**,
which is the measured outcome.

- **References**:
  - static levels: PDH/PDL, PWH/PWL, Asia/London/NY highs and lows, EQH/EQL, internal and external swings, round
    numbers, the opening range;
  - dynamic levels: VWAP and the ±1/±2 SD bands;
  - structural levels: the swing that a BOS or CHoCH breaks;
  - boxes: a compression box, the Asia range.
- **Attempt types**:
  - trade-through: a wick beyond the reference by at least 1 tick;
  - close-through: a bar closes beyond it;
  - retest: price returns to a broken reference from the other side.
- **Acceptance** (success). All three must hold:
  - at least 2 closes beyond the reference;
  - at least T bars spent beyond it†;
  - at least 0.5 A reached beyond it with no close back inside.
  Every element is measured: closes, time, distance, number of visits and, on GC, volume beyond the reference.
- **Failure**: a close back inside within W bars† (W = 3 on 5m), before acceptance.
  - The same bar closing back inside is a **wick sweep**.
  - A later bar closing back inside is a **delayed failure / false breakout**.
- **Confirmation time t_r** is the bar close where the failure is first certain. **Nothing is drawn or counted earlier
  than t_r.**
- **Invalidation of the trap reading**: a close beyond the attempt's extreme after t_r (the trap was itself a trap).
- **"Who may be trapped"** is always a hypothesis about positioning. We never observe it.

The template fields J–O (frequency, forward returns, MFE/MAE, failure probability, regimes) are filled only by the
experiments named in the last column.

## 1. Breakout traps
| Trap | Reference / attempt | Failure → confirmation | Plausibly trapped | Competing explanation | Exp |
|---|---|---|---|---|---|
| Bull trap / false upside breakout | Close-through above R | Close back below R within W; confirmed at that close | Breakout buyers | Normal noise around a level; R was not a real level (placebo test) | 006, E000 |
| Bear trap / false downside breakout | Mirror | Mirror | Breakdown sellers | Mirror | 006 |
| Breakout without acceptance | Close-through, acceptance not reached by T | Classified at t_a + T | Both sides | Low volatility | 006 |
| Breakout exhaustion / after excessive extension | Close-through when the 10-bar move is ≥ 3 A | Failure as above | Late buyers | Volatility clustering | 006, 003 |
| Breakout retest failure | Retest of a broken R closes back through it | Retest bar close | Retest buyers | | 007 |
| Breakout continuation failure | Accepted break, then failure within 2W | Close back inside | | | 006 |
| Multi-candle false breakout | 2 or more closes beyond, then failure | Close back inside | | | 006 |
| Range expansion trap | Compression-box break (C#43) | Close back inside the box | | | 004 |
| Opening-range breakout failure | Break of the first 15/30 minutes after 08:20 or 09:30 | Close back inside | | | E000 |

## 2. Liquidity traps
| Trap | Definition | Note |
|---|---|---|
| Buy-side / sell-side sweep | Trade-through of a static high / low reference | **Neutral event.** No reversal is assumed (Exp 002) |
| Sweep, then reversal / continuation / no follow-through | Resolution labels: +1 A away before a close beyond the sweep extreme / acceptance beyond / neither within W | 002 |
| Equal-high / equal-low sweep | Reference = EQH/EQL (confirmed only after the right-side bars) | 002 |
| Session high/low, PDH/PDL, PWH/PWL sweep | Reference type is a factor in the analysis; significance is **measured**, not assumed | 002, E000 |
| Double-sided sweep | Both sides of the same session range swept within one session | 002 |
| Repeated sweep of one level | Attempt count n on the same reference | 005 |
| Internal / external liquidity inducement | Sweep of a minor swing (k = 2) or a major one (k = 5+) *inside* an existing leg, followed by a move to the leg's target | 002 (hypothesis) |

## 3. Momentum traps
| Trap | Definition | Exp |
|---|---|---|
| Late-entry / FOMO trap | An entry where the share of the eventual move already done at t_decision is ≥ 0.7 and MAE ≥ 1 A follows. **This measures execution, and it applies to every event family.** | all |
| Momentum exhaustion / acceleration failure | C#57, then a CHoCH | 003 |
| Momentum divergence | A new extreme with lower rr·br than the previous extreme | 003 |
| Overextended continuation | Continuation entry with a VWAP z-score ≥ 2 | 001 |
| Counter-trend premature entry | Reversal attempt (CHoCH) while the 15m ADX ≥ 25 against it, then failure | 006 |
| Pullback failure / failed trend resumption | In a trend, the pullback low is broken before a new trend extreme | 007 |

## 4. Structure traps
| Trap | Definition |
|---|---|
| False BOS / false CHoCH | A close beyond a confirmed swing, then a close back inside within W (E#59 / E#60) |
| Failed higher low / lower high | A swing low confirmed above the previous one, then taken out before a new high |
| Minor break against major structure | A k = 2 break opposite to the k = 5 state; outcome measured |
| Major break with no follow-through | A k = 5 break with MFE < 1 A over 20 bars |
| "Internal structure manipulation" | **Hypothesis only.** No observable test beyond the false-break statistics above. |

## 5. VWAP traps (GC uses true VWAP; spot uses TWAP, labelled as such)
| Trap | Definition |
|---|---|
| False VWAP reclaim / breakdown | Close across VWAP (with a 0.1 SD dead band), then a close back within W |
| VWAP rejection failure | A touch-and-hold bar, then a close through VWAP within W |
| Crossover whipsaw | 3 or more VWAP crosses in 20 bars (a balance state) |
| Deviation exhaustion / mean-reversion failure | A close beyond ±2 SD, then a return to VWAP versus further extension; both outcomes measured |
| Trend continuation failure | Continuation entry on the VWAP side, then a close on the other side |
| **Warm-up rule** | Nothing is classified in the first 60 minutes after 18:00 |

## 6. Session traps
Asia-range breakout failure, London opening fakeout, London sweep, London continuation failure, NY opening reversal,
NY opening breakout failure, London→NY reversal, session-transition trap, overnight range breakout trap, and
end-of-session exhaustion. Each is **a section-1 or section-2 trap with the reference and time window fixed to a
session**:
- Reference = the Asia box, the London H/L or the overnight range.
- Attempt window = the first 60 minutes of the next session.

Each is measured against the same trap at other times, to separate the clock from the trap.

## 7. Execution traps (properties of our own entries, measured inside every experiment)
| Trap | How it is measured |
|---|---|
| Slippage trap | Result with 1 tick worse and with doubled cost |
| Thin-liquidity jump | Lee–Mykland jump flag (`detectors/signals.py`) on the entry bar |
| Stop cascade (**possible** signature) | After a level break, 2 or more bars with rr ≥ q90 in the same direction and ≥ 2 A within 3 bars (GC: plus rv ≥ q90). Stops cannot be seen in our data. |
| Spread expansion | **Not observable** in our bar data (only with tick quotes) |
| Delayed confirmation / entry after most of the move | The share of the eventual move already done at t_decision |
| Poor fill location / chasing | Entry price minus the best price available in the decision bar, in ATR |

## 8. News traps
A spike of rr ≥ q99 at a scheduled release time, then a full retracement within W. **Blocked until a release calendar
exists** (public FOMC and BLS schedules).
