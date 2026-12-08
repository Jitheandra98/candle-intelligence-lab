# Market regime intelligence: research plan (Phase 4, pre-registered design, 2026-12-02)

**Question.** Does the same event have different consequences depending on the market's state just before it?
This is the review's key question.

**Regime labels: defined independently of the events and computed causally (known at the bar before the event).**
| Axis | Definition | Source |
|---|---|---|
| Direction | 15m DMI: trend up if ADX ≥ 25 and rising with +DI > −DI; trend down mirrored; balance if ADX < 20; otherwise transition | context.py (fixed 15m, completed bars) |
| Efficiency | ER over 24 bars: ≥ 0.5 directional, ≤ 0.2 rotational | anatomy |
| Volatility | Activity tercile, frozen on DISC | controls |
| Exploration | Two-sided: both the 2-hour high and low exceeded within the last 24 bars; one-sided: only one | new, simple |
| Session | Asia / London / NY / other, and minutes since open | context |

Because the axes overlap, every result is reported per axis **and** for a two-axis grid (direction × volatility),
not as one big table.

| ID | Question | Design | Pass |
|---|---|---|---|
| RG-1 | Do the labels mean anything? | Do future range, the efficiency of the next 24 bars and the sign autocorrelation differ by label? (Descriptive, with CIs.) | A label is kept only if it separates future behaviour out of sample |
| RG-2 | How long do regimes last, and how do they change? | Transition matrices by hour, durations, hazard of change | Descriptive |
| RG-3 | Does state change the meaning of an event? | For the phase-1 event families (wick rejection, sweep, failed break, expansion, NR7), event-minus-control effects by regime; **interaction** tests, BH across all | Interaction t ≥ 3 in DISC, same sign t ≥ 2 in CONF; directional also net of COSTS.md base cost |
| RG-4 | Regime-transition events | Balance → expansion (ER crosses up while activity rises): future range and direction | As RG-3 |
| RG-5 | Prior evidence check | Replay observation: sweep-reclaims in TRANSITION beat random in every period but PF < 1. Re-test with matched controls | As RG-3 |

**Expected difficulty, stated in advance.**
- 5 event families × about 12 regime cells × 3 outcomes is about 180 tests, so BH will be strict.
- Phase 1 already showed no regime interaction for directional families (E009).
- A null result here is informative, not a failure.
