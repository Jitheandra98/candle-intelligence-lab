# Milestone 5: causal after-event control-exclusion sensitivity

- **Rule** (written before running): `experiments/M5_CONTROL_RULE.md`.
  - **Primary (unchanged):** an event bar and the 3 bars after it are not eligible as controls.
  - **Sensitivity "ctrl10":** a bar is not eligible if, *at its own timestamp*, it is already inside an active
    10-bar window of an event of the same family (e ≤ t ≤ e + 10).
  - Only past events are used. Pre-event bars stay eligible. No resolutions are used.
- **Implementation:** the same `matched_controls` with `exclude = 10`, selected only by
  `CI_CONTROL_EXCLUDE_AFTER=10` (code v0.3.2: only `controls.py` changed; with the variable unset the code behaves as
  v0.3.1).
- **Determinism check:** re-running the primary rule reproduced the stored v0.2 control-dependence numbers
  **exactly** (effects and SEs identical).
- **Outputs:** `experiments/results_v02_ctrl10/` (E001, E009, E003, E004, E006, GC V2–V6, diagnostics, bootstraps).
  The primary `results_v02` is untouched.

## Control pools and reuse (spot 5m)
| Family | Period | Eligible (primary) | Eligible (ctrl10) | Excluded | Unique controls (ctrl10) | Reuse mean / max | Controls in an event window |
|---|---|---|---|---|---|---|---|
| E001 bull lower-wick | DISC | 417,228 | 272,407 | 144,821 | 160,477 | 1.20 / 7 | 19.8 % → **0 %** |
| E001 bull lower-wick | CONF | 177,335 | 118,179 | 59,156 | 75,372 | 1.06 / 4 | 7.1 % → 0 % |
| E001 bear upper-wick | DISC | 419,046 | 275,631 | 143,415 | 158,258 | 1.19 / 7 | → 0 % |
| E009 full-body expansion | DISC | 443,642 | 317,641 | 126,001 | 128,688 | 1.16 / 8 | → 0 % |
| Fast candle | DISC | 352,008 | 212,134 | 139,874 | 222,346 | 1.72 / **24** | 23.7 % → 0 % |
| Fast candle | CONF | 149,274 | 93,186 | 56,088 | 141,075 | 1.19 / 5 | → 0 % |

## Effects: primary against ctrl10 (day-clustered t; bootstraps over scheduled sessions)
| Family | Period | Primary effect (t) | ctrl10 effect (t) | ctrl10 SE: clustered / 1-day / 2-session |
|---|---|---|---|---|
| E001 bull lower-wick (fwd_10) | DISC | −0.020 (−1.14) | −0.021 (−1.17) | 0.0178 / 0.0178 / 0.0170 |
| E001 bull lower-wick | CONF | −0.024 (−0.90) | +0.001 (+0.03) | 0.0274 / 0.0267 / 0.0271 |
| E001 bear upper-wick | DISC | +0.028 (+1.54) | +0.044 (+2.44) | 0.0182 / 0.0186 / 0.0179 |
| E001 bear upper-wick | CONF | +0.001 (+0.05) | −0.011 (−0.41) | 0.0274 / 0.0268 / 0.0258 |
| Full-body, pooled (exploratory) | DISC | −0.046 (−2.65) | −0.040 (−2.30) | 0.0175 / 0.0169 / 0.0178 |
| Full-body, pooled (exploratory) | CONF | −0.051 (−2.19) | −0.025 (**−1.08**) | 0.0231 / 0.0231 / 0.0221 |
| **Fast candle (frange_10)** | DISC | +0.107 (+8.52) | +0.093 (+7.44) | 0.0125 / 0.0123 / 0.0145 |
| **Fast candle** | CONF | +0.117 (+6.18) | +0.113 (+5.96) | 0.0189 / 0.0178 / 0.0206 |

**E003 pre-registered test** (top − bottom speed decile → frange_10):
| | DISC | CONF | ROB |
|---|---|---|---|
| Primary | +0.132 [0.108, 0.157], t 10.52 | +0.159 [0.121, 0.196], t 8.34 | t 8.64 |
| ctrl10 | +0.111 [0.086, 0.135], t 8.80 | +0.157 [0.120, 0.194], t 8.28 | t 8.44 |

## Verdict changes (scripts' own rules) across 47 control-based tests: 5 changes
| Test | Primary | ctrl10 | Meaning |
|---|---|---|---|
| E009 NR7, low activity (frange_10) | REJECTED (DISC +0.009 t +4.68, CONF t −3.84) | **PASSES DISC+CONF (adversarial pending)** (DISC −0.007 t −3.42, CONF −0.026 t −9.98, ROB t −11.6) | **The sign of the discovery effect depends on the control rule.** This is a control-construction artifact and a robustness failure, not a finding. Central verdict under ctrl10: INCONCLUSIVE (adversarial not run) |
| E009 inside bar, low and mid activity | REJECTED | NO EFFECT | Discovery effects shrink to t 0.26 / 2.56 |
| E009 NR7, mid activity | REJECTED | NO EFFECT | DISC t 3.18 → 0.87 |
| E003 path efficiency → range | OBSERVED, NOT VALIDATED | NO EFFECT | DISC t 3.29 → 1.45 |

- No other test changed verdict. E001, E004, E006 and GC V2–V6 kept theirs: V5/V6 still "pass" on the script's
  rules and are still explained by bar size in the stress tests.

## Reading
1. **The fast-candle finding is robust to the control rule.** Effects change by under 0.02 ratio units, t stays
   above 5.9 everywhere, and the bootstraps agree.
2. **The magnitude effects of small bars (NR7, inside bars) are not robust.** Their sign and significance depend on
   which bars are allowed as controls, so they can't be interpreted.
3. **The exploratory full-body mean reversion roughly halves in confirmation under ctrl10** (t −2.19 → −1.08). It
   stays exploratory and is not promoted.
4. **A side effect of ctrl10:** the stricter pool concentrates reuse (fast candle DISC: max 24 draws of one bar). It
   is reported, and does not change any conclusion.
