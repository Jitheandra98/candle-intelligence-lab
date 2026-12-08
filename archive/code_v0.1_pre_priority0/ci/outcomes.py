"""L5 outcome battery. Written separately from features; joined only inside an analysis.

Decision at the CLOSE of bar t; entry at the OPEN of bar t+1. Scale A = atr_prev of bar t (known at t).
Stored for the UP direction. Down-direction outcomes follow by symmetry:
  fwd_dn = -fwd_up, mfe_dn = mae_up, mae_dn = mfe_up. First-passage columns are stored for BOTH sides, because
a bar that touches both barriers is unknown from OHLC and is counted as the STOP first for whichever side is
being scored (conservative), flagged in `fp_ambiguous`. Values: +1 target first, -1 stop first, 0 neither in 20 bars.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HORIZONS = (1, 3, 5, 10, 20)
FP_H = 20


def _shift(x: np.ndarray, k: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    if k < len(x):
        out[:len(x) - k] = x[k:]
    return out


def compute_outcomes(bars: pd.DataFrame, atr_prev: np.ndarray, seas_r: np.ndarray,
                     horizons=HORIZONS, fp_h: int = FP_H) -> pd.DataFrame:
    o, h, l, c = (bars[k].to_numpy() for k in ("open", "high", "low", "close"))
    minutes = int(bars["minutes"].iloc[0])
    A = np.where(atr_prev > 0, atr_prev, np.nan)
    entry = _shift(o, 1)
    out = pd.DataFrame(index=bars.index)
    out["entry"] = entry
    t_ns = bars.index.asi8
    hmax = np.full(len(c), -np.inf)
    lmin = np.full(len(c), np.inf)
    H = max(max(horizons), fp_h)
    t_mfe = np.zeros(len(c)); t_mae = np.zeros(len(c))
    for j in range(1, H + 1):
        hj, lj = _shift(h, j), _shift(l, j)
        new_hi = hj > hmax
        new_lo = lj < lmin
        t_mfe = np.where(new_hi, j, t_mfe); t_mae = np.where(new_lo, j, t_mae)
        hmax = np.fmax(hmax, hj); lmin = np.fmin(lmin, lj)
        if j in horizons:
            out[f"fwd_{j}"] = (_shift(c, j) - entry) / A
            out[f"mfe_{j}"] = (hmax - entry) / A
            out[f"mae_{j}"] = (entry - lmin) / A
            out[f"frange_{j}"] = (hmax - lmin) / (np.where(seas_r > 0, seas_r, np.nan) * j)
            # window must not jump a session break / weekend / hole (more than 1 hour of missing time)
            span = (_shift(t_ns.astype(float), j) - _shift(t_ns.astype(float), 1)) / 6e10
            out[f"valid_{j}"] = np.isfinite(span) & (span <= (j - 1) * minutes + 60) & np.isfinite(A)
    out["t_mfe_20"] = t_mfe; out["t_mae_20"] = t_mae

    # first passage from the entry: +1A vs -1A, and +2A vs -1A (and the mirror -2A vs +1A)
    def first_passage(up_k, dn_k, tie):
        res = np.zeros(len(c)); amb = np.zeros(len(c), dtype=bool); done = np.zeros(len(c), dtype=bool)
        up_b = entry + up_k * A; dn_b = entry - dn_k * A
        for j in range(1, fp_h + 1):
            hj, lj = _shift(h, j), _shift(l, j)
            hit_up = (hj >= up_b) & ~done
            hit_dn = (lj <= dn_b) & ~done
            both = hit_up & hit_dn
            res = np.where(both, tie, np.where(hit_up, 1, np.where(hit_dn, -1, res)))
            amb |= both
            done |= hit_up | hit_dn
        res[~np.isfinite(entry) | ~np.isfinite(A)] = np.nan
        return res, amb

    out["fp11_up"], amb1 = first_passage(1, 1, tie=-1)       # long: +1A target vs -1A stop
    d11, _ = first_passage(1, 1, tie=+1)                      # tie -> price "went up first" = short stopped
    out["fp11_dn"] = -d11
    out["fp21_up"], amb2 = first_passage(2, 1, tie=-1)       # long: +2A target vs -1A stop
    d21, amb3 = first_passage(1, 2, tie=+1)                  # short: -2A target vs +1A stop
    out["fp21_dn"] = -d21
    out["fp_ambiguous"] = amb1 | amb2 | amb3
    return out
