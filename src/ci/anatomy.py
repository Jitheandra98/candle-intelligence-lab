"""L2 bar anatomy (TAXONOMY_CANDLES.md primitives). Every column is known at the CLOSE of its bar.

Scales never include the bar they normalise:
- atr_prev = Wilder ATR(14) of the previous bar.
- seas_r   = median range of the same time slot over the previous 20 trading days (current day excluded).
- rr_pct   = share of those previous same-slot ranges <= this bar's range.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

SEAS_DAYS = 20
SEAS_MIN = 10


def wilder_rma(x: np.ndarray, n: int) -> np.ndarray:
    """Wilder's moving average as Pine ta.rma: skip leading NaNs; seed = mean of the first n values (at the n-th value),
    then r_t = r_{t-1} + (x_t - r_{t-1}) / n. NaN before the seed. (P0b item 3; v0.2 seeded an EWM with the first value.)"""
    x = np.asarray(x, float)
    out = np.full(len(x), np.nan)
    fin = np.flatnonzero(np.isfinite(x))
    if len(fin) == 0:
        return out
    f = fin[0]
    if len(x) - f < n:
        return out
    seed_at = f + n - 1
    out[seed_at] = np.mean(x[f:f + n])
    for k in range(seed_at + 1, len(x)):
        xk = x[k]
        out[k] = out[k - 1] + ((xk if np.isfinite(xk) else out[k - 1]) - out[k - 1]) / n
    return out


def true_range(h: np.ndarray, l: np.ndarray, c: np.ndarray) -> np.ndarray:
    pc = np.r_[np.nan, c[:-1]]
    tr = np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc)))
    tr[0] = h[0] - l[0]
    return tr


def wilder_atr(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    """ATR as Pine ta.atr: Wilder RMA of the true range, seeded with the SMA of the first n true ranges."""
    return wilder_rma(true_range(np.asarray(h, float), np.asarray(l, float), np.asarray(c, float)), n)


def _day_slot_matrix(values: np.ndarray, tday: np.ndarray, slot: np.ndarray, first_only: np.ndarray | None = None):
    days, di = np.unique(tday, return_inverse=True)
    nslot = int(slot.max()) + 1
    M = np.full((len(days), nslot), np.nan)
    keep = np.ones(len(values), bool) if first_only is None else first_only
    M[di[keep], slot[keep]] = values[keep]      # a repeated DST hour never overwrites the first occurrence
    return M, di


def seasonal_stats(values: np.ndarray, tday: np.ndarray, slot: np.ndarray, days: int = SEAS_DAYS, dst_dup=None):
    """For each bar: median of the same slot over the previous `days` trading days, and the share of those
    previous values <= the bar's own value. Only strictly earlier days are used. Each bar is compared with its OWN
    value (v0.1 compared the matrix cell, which a duplicated DST slot would have overwritten)."""
    first = None if dst_dup is None else ~np.asarray(dst_dup, bool)
    M, di = _day_slot_matrix(values, tday, slot, first)
    nd, ns = M.shape
    pad = np.vstack([np.full((days, ns), np.nan), M])
    win = sliding_window_view(pad, days, axis=0)[:nd]          # window k covers days k-days .. k-1
    cnt = np.sum(np.isfinite(win), axis=2)
    with np.errstate(all="ignore"):
        med = np.nanmedian(win, axis=2)
        med[cnt < SEAS_MIN] = np.nan
        rows = win[di, slot]                                    # (n_bars, days) previous same-slot values
        c = cnt[di, slot]
        le = np.sum(rows <= np.asarray(values, float)[:, None], axis=1) / np.where(c > 0, c, np.nan)
    le[c < SEAS_MIN] = np.nan
    return med[di, slot], le


def efficiency(c: np.ndarray, n: int) -> np.ndarray:
    d = np.abs(np.diff(c, prepend=np.nan))
    path = pd.Series(d).rolling(n, min_periods=n).sum().to_numpy()
    net = np.abs(c - np.r_[np.full(n, np.nan), c[:-n]])
    with np.errstate(all="ignore"):
        return net / path


def compute_anatomy(bars: pd.DataFrame) -> pd.DataFrame:
    o, h, l, c = (bars[k].to_numpy() for k in ("open", "high", "low", "close"))
    tday, slot = bars["tday"].to_numpy(), bars["slot"].to_numpy()
    R = h - l
    B = np.abs(c - o)
    with np.errstate(all="ignore"):
        Rn = np.where(R > 0, R, np.nan)
        f = pd.DataFrame(index=bars.index)
        f["range"] = R
        f["flat"] = R <= 0
        f["dir"] = np.sign(c - o).astype(np.int8)
        f["br"] = B / Rn
        f["uw"] = (h - np.maximum(o, c)) / Rn
        f["lw"] = (np.minimum(o, c) - l) / Rn
        f["clv"] = (c - l) / Rn
        atr = wilder_atr(h, l, c)
        f["atr_prev"] = np.r_[np.nan, atr[:-1]]
        f["rr_atr"] = R / f["atr_prev"].to_numpy()
        dup = bars["dst_dup"].to_numpy() if "dst_dup" in bars.columns else None
        seas_r, rr_pct = seasonal_stats(R, tday, slot, dst_dup=dup)
        f["seas_r"] = seas_r
        f["rr"] = R / seas_r
        f["rr_pct"] = rr_pct
        # relation to the previous bar
        ph, pl, pc, po = (np.r_[np.nan, x[:-1]] for x in (h, l, c, o))
        f["inside"] = (h <= ph) & (l >= pl)
        f["outside"] = (h > ph) & (l < pl)
        f["hh"] = h > ph
        f["ll"] = l < pl
        f["dc_atr"] = (c - pc) / f["atr_prev"].to_numpy()
        f["open_loc_prev"] = (o - pl) / (ph - pl)                # position of the open inside the previous bar
        f["close_loc_prev"] = (c - pl) / (ph - pl)
        f["gap_atr"] = (o - pc) / f["atr_prev"].to_numpy()
        pdir = np.sign(pc - po)
        f["engulf_body"] = np.where((f["dir"] == 1) & (pdir == -1) & (o <= pc) & (c >= po), 1,
                                    np.where((f["dir"] == -1) & (pdir == 1) & (o >= pc) & (c <= po), -1, 0)).astype(np.int8)
        f["engulf_range"] = np.where(f["outside"] & (f["dir"] == 1) & (c > ph), 1,
                                     np.where(f["outside"] & (f["dir"] == -1) & (c < pl), -1, 0)).astype(np.int8)
        # sequence state
        f["er5"] = efficiency(c, 5)
        f["er10"] = efficiency(c, 10)
        rs = pd.Series(R)
        f["nr4"] = (rs == rs.rolling(4, min_periods=4).min()).to_numpy()
        f["nr7"] = (rs == rs.rolling(7, min_periods=7).min()).to_numpy()
        f["cr5"] = (rs.rolling(5).mean() / rs.shift(5).rolling(20).mean()).to_numpy()
        d = f["dir"].to_numpy()
        grp = np.cumsum(np.r_[True, d[1:] != d[:-1]])
        f["run_len"] = pd.Series(np.ones(len(d))).groupby(grp).cumsum().to_numpy() * (d != 0)
        f["rel_activity"] = (rs.rolling(12, min_periods=6).mean() / pd.Series(seas_r).rolling(12, min_periods=6).mean()).to_numpy()
        # participation (only where real volume exists)
        v = bars["volume"].to_numpy(dtype=float)
        if np.isfinite(v).any() and np.nanmax(v) > 0:
            seas_v, rv_pct = seasonal_stats(v, tday, slot, dst_dup=dup)
            f["rv"] = v / seas_v
            f["rv_pct"] = rv_pct
            f["effort_result"] = f["rv"].to_numpy() / f["rr"].to_numpy()   # high = much volume, little range
        else:
            f["rv"] = np.nan
            f["rv_pct"] = np.nan
            f["effort_result"] = np.nan
    # a bar after a gap (weekend, holiday, hole) has no valid "previous bar" relation
    gap = bars["gap_before"].to_numpy() > 0
    for col in ("inside", "outside", "hh", "ll"):
        f.loc[gap, col] = False
    f.loc[gap, ["dc_atr", "open_loc_prev", "close_loc_prev"]] = np.nan
    f.loc[gap, ["engulf_body", "engulf_range"]] = 0
    return f
