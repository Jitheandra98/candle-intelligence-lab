"""L2 intrabar path signature, built from the 1m bars inside each bar of >= 5 minutes.

RESOLUTION LABEL: "1m". These are reconstructed lower-timeframe paths, not tick paths. Inside a single 1m bar the
order of high and low is unknown, so ties between the sub-bar holding the high and the one holding the low are
reported as hl_order = 0 (unknown). Nothing here is defined for 1m bars themselves.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import bin_start_utc


def path_features(df1m: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    minutes = int(bars["minutes"].iloc[0])
    key = pd.MultiIndex.from_arrays([bin_start_utc(df1m.index, minutes), np.zeros(len(df1m), dtype=np.int8)])
    g = pd.DataFrame({"o": df1m["open"].to_numpy(), "h": df1m["high"].to_numpy(),
                      "l": df1m["low"].to_numpy(), "c": df1m["close"].to_numpy()}, index=key)
    g["pos"] = g.groupby(level=[0, 1]).cumcount()
    n = g.groupby(level=[0, 1]).size()
    # position (in sub-bars) of the high and the low
    ih = g["h"].groupby(level=[0, 1]).transform("max") == g["h"]
    il = g["l"].groupby(level=[0, 1]).transform("min") == g["l"]
    pos_h = g["pos"].where(ih).groupby(level=[0, 1]).min()
    pos_l = g["pos"].where(il).groupby(level=[0, 1]).min()
    # close-to-close path inside the bar (first step measured from the bar's open)
    first_o = g["o"].groupby(level=[0, 1]).transform("first")
    prev_c = g["c"].groupby(level=[0, 1]).shift(1)
    step = g["c"] - prev_c.fillna(first_o)
    path_len = step.abs().groupby(level=[0, 1]).sum()
    sgn = np.sign(step)
    sgn_prev = sgn.groupby(level=[0, 1]).shift(1)
    n_rev = ((sgn * sgn_prev) < 0).groupby(level=[0, 1]).sum()
    # early share: net move achieved by the middle sub-bar
    half = (n // 2).clip(lower=1)
    mid_pos = g["pos"] == (half.reindex(g.index).to_numpy() - 1)
    c_mid = g["c"].where(mid_pos).groupby(level=[0, 1]).max()
    o_bar = g["o"].groupby(level=[0, 1]).first()
    c_bar = g["c"].groupby(level=[0, 1]).last()
    # largest pullback against the bar's final direction, inside the bar
    run_max = g["c"].groupby(level=[0, 1]).cummax()
    run_min = g["c"].groupby(level=[0, 1]).cummin()
    dd = (run_max - g["c"]).groupby(level=[0, 1]).max()
    du = (g["c"] - run_min).groupby(level=[0, 1]).max()

    out = pd.DataFrame({"n_sub": n, "pos_h": pos_h, "pos_l": pos_l, "path_len": path_len, "n_rev": n_rev,
                        "c_mid": c_mid, "o_bar": o_bar, "c_bar": c_bar, "dd": dd, "du": du})
    net = out["c_bar"] - out["o_bar"]
    denom = (out["n_sub"] - 1).where(out["n_sub"] > 1)
    res = pd.DataFrame(index=out.index)
    res["p_hl_order"] = np.sign(out["pos_l"] - out["pos_h"]).astype("float")    # +1 high came first, -1 low first, 0 same sub-bar
    res["p_t_high"] = out["pos_h"] / denom
    res["p_t_low"] = out["pos_l"] / denom
    with np.errstate(all="ignore"):
        res["p_eff"] = net.abs() / out["path_len"].where(out["path_len"] > 0)
        res["p_early_share"] = ((out["c_mid"] - out["o_bar"]) / net).where(net.abs() > 0)
    res["p_n_rev"] = out["n_rev"]
    res["p_pullback"] = np.where(net >= 0, out["dd"], out["du"])                 # in price; normalise later by ATR
    res["p_n_sub"] = out["n_sub"]
    # align to the bar frame
    # bars are keyed by their true UTC start (DST-safe), the same key resample() used
    bkey = pd.MultiIndex.from_arrays([bars.index.tz_convert("UTC").tz_localize(None).asi8, np.zeros(len(bars), dtype=np.int8)])
    res = res.reindex(bkey)
    res.index = bars.index
    return res
