"""L2 intrabar path signature from the 1m bars inside each bar of >= 5 minutes (P0b item 4, reviewed).

RESOLUTION LABEL: "1m" - reconstructed lower-timeframe paths, never tick paths.
v0.3 (P0b): positions are MINUTE OFFSETS from the parent bar's true UTC start (v0.2 used arrival order, which
compressed the clock when a minute was missing); rows are sorted by (parent, offset) before anything order-dependent;
coverage diagnostics are reported; path features are NaN unless the parent has every minute exactly once (strict).
Missing minutes are never filled.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import bin_start_utc

FEATURES = ["p_hl_order", "p_t_high", "p_t_low", "p_eff", "p_early_share", "p_n_rev", "p_pullback"]


def path_table(df1m: pd.DataFrame, parent_start_utc_ns: np.ndarray, minutes: int) -> pd.DataFrame:
    """CONTRACT: many parent bars per call; `parent_start_utc_ns` has one entry PER 1m ROW (the row's parent start).
    Returns one row per parent (index = parent start, UTC ns) with diagnostics and strict features."""
    key = np.asarray(parent_start_utc_ns, dtype=np.int64)
    if len(key) != len(df1m):
        raise ValueError("one parent key per 1m row is required")
    t = df1m.index.tz_convert("UTC").tz_localize(None).asi8
    off = (t - key) // 60_000_000_000
    if (t < key).any() or (off >= minutes).any():
        raise ValueError("1m row outside its parent bar")
    g = pd.DataFrame({"key": key, "off": off.astype(np.int64), "o": df1m["open"].to_numpy(), "h": df1m["high"].to_numpy(),
                      "l": df1m["low"].to_numpy(), "c": df1m["close"].to_numpy()})
    g = g.sort_values(["key", "off"], kind="mergesort").reset_index(drop=True)
    dup = g.duplicated(["key", "off"])
    res = pd.DataFrame({"p_expected": minutes, "p_actual": g.groupby("key").size(),
                        "p_duplicates": dup.groupby(g["key"]).sum().astype(int)})
    full = np.arange(minutes)
    res["p_missing_minutes"] = g.groupby("key")["off"].apply(lambda s: ",".join(str(m) for m in full[~np.isin(full, s.to_numpy())]))
    res["p_coverage"] = g[~dup].groupby("key").size().reindex(res.index).fillna(0) / minutes
    res["p_valid"] = (res["p_coverage"] == 1.0) & (res["p_duplicates"] == 0)
    g = g[~dup]
    grp = g.groupby("key")
    hmax = grp["h"].transform("max"); lmin = grp["l"].transform("min")
    t_high = g["off"].where(g["h"] == hmax).groupby(g["key"]).min()
    t_low = g["off"].where(g["l"] == lmin).groupby(g["key"]).min()
    first_o = grp["o"].first(); last_c = grp["c"].last()
    step = g["c"] - grp["c"].shift(1).fillna(g["key"].map(first_o))
    path_len = step.abs().groupby(g["key"]).sum()
    sgn = np.sign(step)
    n_rev = ((sgn * sgn.groupby(g["key"]).shift(1)) < 0).groupby(g["key"]).sum()
    c_mid = g["c"].where(g["off"] == minutes // 2 - 1).groupby(g["key"]).max()
    run_max = grp["c"].cummax(); run_min = grp["c"].cummin()
    dd = (run_max - g["c"]).groupby(g["key"]).max(); du = (g["c"] - run_min).groupby(g["key"]).max()
    net = last_c - first_o
    res["p_t_high"] = t_high / (minutes - 1)
    res["p_t_low"] = t_low / (minutes - 1)
    res["p_hl_order"] = np.sign(t_low - t_high).astype(float)
    with np.errstate(all="ignore"):
        res["p_eff"] = net.abs() / path_len.where(path_len > 0)
        res["p_early_share"] = ((c_mid - first_o) / net).where(net.abs() > 0)
    res["p_n_rev"] = n_rev.astype(float)
    res["p_pullback"] = np.where(net >= 0, dd, du)
    res.loc[~res["p_valid"], FEATURES] = np.nan
    return res


def path_features(df1m: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    """Path table aligned to a bar frame built by data.resample (same DST-safe parent keys)."""
    minutes = int(bars["minutes"].iloc[0])
    res = path_table(df1m, bin_start_utc(df1m.index, minutes), minutes)
    res = res.reindex(bars.index.tz_convert("UTC").tz_localize(None).asi8)
    res.index = bars.index
    res["p_n_sub"] = res["p_actual"]
    return res
