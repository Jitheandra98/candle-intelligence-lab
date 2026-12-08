"""L3 market context: the Desk Context layer, rebuilt causally for research.

Two timing conventions, kept apart on purpose:
- `lvl_*` columns are levels known BEFORE the bar opens (used to detect attempts through them).
- every other column is known at the bar's CLOSE (decision time).

Desk Context definitions reused (DESK_CONTEXT.pine): sessions Asia 18:00-24:00, London 02:00-05:00, NY 08:00-11:00
(New York time); trading day from 18:00; PDH/PDL, PWH/PWL; VWAP anchored 18:00 on hlc3 (volume-weighted when the
feed has volume, equal-weight otherwise -> on spot this is a TWAP and is labelled vwap_weighting="equal");
1H close vs 1H EMA50 using completed 1H bars only.
Changes for research, documented in STAGE1 B3: ADX/DI on a FIXED 15m timeframe (identical on every chart) from
completed 15m bars; VWAP warm-up flag for the first 60 minutes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data
from .anatomy import true_range, wilder_atr, wilder_rma

SESSIONS = {"asia": (0, 360), "london": (480, 660), "ny": (840, 1020)}   # minutes since 18:00


# ----------------------------------------------------------------- helpers
def aggregate(bars: pd.DataFrame, minutes: int, instrument: str | None = None) -> pd.DataFrame:
    """Aggregate base bars into higher-timeframe (HTF) bars on the same 18:00 anchor.

    Returns OHLC, close_time (true UTC end of the HTF window, shown in New York time), n_base, `status` and
    `complete` (= status == "complete"). Status comes from ci.calendar.classify_htf: the SET of present, strictly
    complete base-bar slots must equal the set of slots the instrument's calendar expects in that window (v0.2 compared
    counts and used the 80 % base-bar rule). Callers must use complete HTF bars only (compute_context does)."""
    from .calendar import classify_htf
    base_min = int(bars["minutes"].iloc[0])
    if minutes % base_min:
        raise ValueError("HTF minutes must be a multiple of the base bar length")
    k = bars["mtd"].to_numpy() // minutes
    off = data.utc_offset_minutes(bars.index)                 # keeps a repeated DST hour in separate groups
    g = pd.DataFrame({"open": bars["open"].to_numpy(), "high": bars["high"].to_numpy(), "low": bars["low"].to_numpy(),
                      "close": bars["close"].to_numpy(), "tday": bars["tday"].to_numpy(), "k": k, "off": off})
    a = g.groupby(["tday", "k", "off"], sort=True).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                                      close=("close", "last"), n_base=("open", "size"))
    a = a.reset_index()
    st = classify_htf(bars, minutes, instrument)
    a["status"] = st["status"].to_numpy()                       # same (tday, k, off) sort order
    a["complete"] = a["status"] == "complete"
    start_local = a["tday"].to_numpy().astype("datetime64[m]").astype(np.int64) + a["k"].to_numpy() * minutes - 6 * 60
    end_utc = (start_local - a["off"].to_numpy() + minutes) * 60_000_000_000
    a["close_time"] = pd.DatetimeIndex(end_utc.astype("datetime64[ns]")).tz_localize("UTC").tz_convert(bars.index.tz)
    return a.sort_values("close_time").reset_index(drop=True)


def asof_close(bars: pd.DataFrame, htf: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Attach HTF values whose HTF bar CLOSED at or before each base bar's close (no look-ahead)."""
    base_close = bars.index + pd.Timedelta(minutes=int(bars["minutes"].iloc[0]))
    left = pd.DataFrame({"t": base_close.tz_convert("UTC")}).reset_index(drop=True)
    right = htf[["close_time", *cols]].copy()
    right["t"] = right["close_time"].dt.tz_convert("UTC")
    m = pd.merge_asof(left.sort_values("t"), right.drop(columns="close_time").sort_values("t"), on="t", direction="backward")
    m.index = bars.index
    return m[cols]


def dmi(h, l, c, n=14):
    """+DI, -DI, ADX as Pine ta.dmi(n, n): Wilder RMA (SMA-seeded) of TR, +DM, -DM and DX."""
    up = np.r_[np.nan, np.diff(h)]
    dn = np.r_[np.nan, -np.diff(l)]
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    pdm[0] = np.nan; mdm[0] = np.nan                            # no change on the first bar
    tr = true_range(np.asarray(h, float), np.asarray(l, float), np.asarray(c, float)); tr[0] = np.nan
    atr = wilder_rma(tr, n)
    with np.errstate(all="ignore"):
        pdi = 100 * wilder_rma(pdm, n) / atr
        mdi = 100 * wilder_rma(mdm, n) / atr
        s_ = pdi + mdi
        dx = 100 * np.abs(pdi - mdi) / np.where(s_ == 0, 1.0, s_)
    adx = wilder_rma(dx, n)
    return pdi, mdi, adx


def confirmed_swings(h: np.ndarray, l: np.ndarray, k: int):
    """Pivot at p: high[p] > the k highs before and >= the k highs after. Known at the close of bar p+k.
    Returns, for every bar, the latest swing high/low KNOWN AT ITS CLOSE (price and pivot index)."""
    n = len(h)
    sh = np.full(n, np.nan); sh_i = np.full(n, -1)
    sl = np.full(n, np.nan); sl_i = np.full(n, -1)
    hs = pd.Series(h); ls = pd.Series(l)
    left_max = hs.shift(1).rolling(k, min_periods=k).max().to_numpy()
    right_max = hs[::-1].shift(1).rolling(k, min_periods=k).max()[::-1].to_numpy()
    left_min = ls.shift(1).rolling(k, min_periods=k).min().to_numpy()
    right_min = ls[::-1].shift(1).rolling(k, min_periods=k).min()[::-1].to_numpy()
    piv_h = np.flatnonzero((h > left_max) & (h >= right_max))
    piv_l = np.flatnonzero((l < left_min) & (l <= right_min))
    for piv, arr, arri, src in ((piv_h, sh, sh_i, h), (piv_l, sl, sl_i, l)):
        known = piv + k
        ok = known < n
        arr[known[ok]] = src[piv[ok]]
        arri[known[ok]] = piv[ok]
    sh = pd.Series(sh).ffill().to_numpy(); sl = pd.Series(sl).ffill().to_numpy()
    sh_i = pd.Series(np.where(sh_i >= 0, sh_i, np.nan)).ffill().to_numpy()
    sl_i = pd.Series(np.where(sl_i >= 0, sl_i, np.nan)).ffill().to_numpy()
    return sh, sh_i, sl, sl_i


def structure_state(c: np.ndarray, sh: np.ndarray, sl: np.ndarray) -> np.ndarray:
    """+1 / -1 = direction of the last close-break of a confirmed swing (each swing price breaks once), 0 = none yet.
    Uses swings known at the PREVIOUS bar's close, so a bar cannot break a swing confirmed on itself."""
    n = len(c)
    out = np.zeros(n, dtype=np.int8)
    state = 0
    used_h = np.nan; used_l = np.nan
    for i in range(1, n):
        h_ref, l_ref = sh[i - 1], sl[i - 1]
        if h_ref == h_ref and h_ref != used_h and c[i] > h_ref:
            state = 1; used_h = h_ref
        elif l_ref == l_ref and l_ref != used_l and c[i] < l_ref:
            state = -1; used_l = l_ref
        out[i] = state
    return out


# ----------------------------------------------------------------- main
def compute_context(bars: pd.DataFrame, atr_prev: np.ndarray, instrument: str | None = None) -> pd.DataFrame:
    minutes = int(bars["minutes"].iloc[0])
    o, h, l, c = (bars[k].to_numpy() for k in ("open", "high", "low", "close"))
    tday, mtd = bars["tday"].to_numpy(), bars["mtd"].to_numpy()
    start = bars.index
    end = start + pd.Timedelta(minutes=minutes)
    f = pd.DataFrame(index=bars.index)

    # --- sessions
    sess = np.full(len(bars), "", dtype=object)
    for name, (a, b) in SESSIONS.items():
        sess[(mtd >= a) & (mtd < b)] = name
    f["session"] = sess
    f["mins_since_open"] = mtd + minutes

    # --- day / week levels (known before the bar opens)
    day = pd.DataFrame({"tday": tday, "h": h, "l": l, "o": o}).groupby("tday").agg(h=("h", "max"), l=("l", "min"), o=("o", "first"))
    prev = day.shift(1)
    f["lvl_pdh"] = prev["h"].reindex(tday).to_numpy()
    f["lvl_pdl"] = prev["l"].reindex(tday).to_numpy()
    f["lvl_topen"] = day["o"].reindex(tday).to_numpy()
    tdt = pd.DatetimeIndex(pd.Series(tday).astype("datetime64[ns]"))
    wk = (tdt - pd.to_timedelta(tdt.weekday, unit="D")).to_numpy()
    week = pd.DataFrame({"wk": wk, "h": h, "l": l}).groupby("wk").agg(h=("h", "max"), l=("l", "min"))
    pw = week.shift(1)
    f["lvl_pwh"] = pw["h"].reindex(wk).to_numpy()
    f["lvl_pwl"] = pw["l"].reindex(wk).to_numpy()

    # --- completed session H/L (known before the bar opens: session ended at or before the bar's start)
    for name in SESSIONS:
        m = sess == name
        s = pd.DataFrame({"tday": tday[m], "h": h[m], "l": l[m], "end": end[m]}).groupby("tday").agg(
            h=("h", "max"), l=("l", "min"), end=("end", "max")).reset_index()
        left = pd.DataFrame({"t": start.tz_convert("UTC")})
        right = pd.DataFrame({"t": s["end"].dt.tz_convert("UTC"), "h": s["h"], "l": s["l"]}).sort_values("t")
        mm = pd.merge_asof(left, right, on="t", direction="backward", allow_exact_matches=True)
        f[f"lvl_{name}_h"] = mm["h"].to_numpy()
        f[f"lvl_{name}_l"] = mm["l"].to_numpy()

    # --- confirmed swings: value known at bar close; lvl_ version known before the bar opens
    for k, tag in ((2, "int"), (5, "ext")):
        sh, sh_i, sl, sl_i = confirmed_swings(h, l, k)
        f[f"swing_{tag}_h"] = sh
        f[f"swing_{tag}_l"] = sl
        f[f"lvl_swing_{tag}_h"] = np.r_[np.nan, sh[:-1]]
        f[f"lvl_swing_{tag}_l"] = np.r_[np.nan, sl[:-1]]
        f[f"struct_{tag}"] = structure_state(c, sh, sl)

    # --- VWAP anchored 18:00 (includes the bar itself: known at its close)
    v = bars["volume"].to_numpy(dtype=float)
    has_vol = np.isfinite(v).any() and np.nanmax(v) > 0
    w = np.where(np.isfinite(v) & (v > 0), v, 1.0) if has_vol else np.ones(len(bars))
    src = (h + l + c) / 3.0
    gpv = pd.Series(src * w).groupby(tday).cumsum().to_numpy()
    gv = pd.Series(w).groupby(tday).cumsum().to_numpy()
    gpv2 = pd.Series(src * src * w).groupby(tday).cumsum().to_numpy()
    vwap = gpv / gv
    sd = np.sqrt(np.maximum(gpv2 / gv - vwap * vwap, 0.0))
    f["vwap"] = vwap
    f["vwap_sd"] = sd
    with np.errstate(all="ignore"):
        f["vwap_z"] = (c - vwap) / np.where(sd > 0, sd, np.nan)
    f["vwap_warm"] = (mtd + minutes) >= 60
    f.attrs["vwap_weighting"] = "volume" if has_vol else "equal"
    f.attrs["htf_incomplete_share"] = None

    # --- fixed-timeframe regime (15m DMI) and 1H bias, from completed HTF bars only
    m15_all = aggregate(bars, 15, instrument)
    m15 = m15_all[m15_all["complete"]].reset_index(drop=True)          # only finished, complete HTF bars
    pdi, mdi, adx = dmi(m15["high"].to_numpy(), m15["low"].to_numpy(), m15["close"].to_numpy())
    m15["pdi"], m15["mdi"], m15["adx"] = pdi, mdi, adx
    m15["adx_up"] = m15["adx"] > m15["adx"].shift(1)
    m15["adx_up"] = m15["adx_up"].astype(float)
    att15 = asof_close(bars, m15, ["pdi", "mdi", "adx", "adx_up"])
    for src_col, dst in (("pdi", "dmi15_pdi"), ("mdi", "dmi15_mdi"), ("adx", "adx15"), ("adx_up", "adx15_up")):
        f[dst] = att15[src_col].to_numpy(dtype=float)
    h1_all = aggregate(bars, 60, instrument)
    h1 = h1_all[h1_all["complete"]].reset_index(drop=True)
    h1["ema50"] = h1["close"].ewm(span=50, adjust=False).mean()
    h1.loc[h1.index < 50, "ema50"] = np.nan
    h1["ema50_slope"] = h1["ema50"] - h1["ema50"].shift(3)
    h1["atr1h"] = wilder_atr(h1["high"].to_numpy(), h1["low"].to_numpy(), h1["close"].to_numpy())
    h1["h1_close"] = h1["close"]
    att = asof_close(bars, h1, ["h1_close", "ema50", "ema50_slope", "atr1h"])
    f.attrs["htf_incomplete_share"] = {"15m": float(1 - m15_all["complete"].mean()), "60m": float(1 - h1_all["complete"].mean())}
    f.attrs["htf_status_counts"] = {"15m": m15_all["status"].value_counts().to_dict(), "60m": h1_all["status"].value_counts().to_dict()}
    f["h1_close"], f["h1_ema50"], f["h1_ema50_slope"], f["h1_atr"] = (att[k].to_numpy() for k in att.columns)
    with np.errstate(all="ignore"):
        dist = (f["h1_close"] - f["h1_ema50"]) / f["h1_atr"]
    f["h1_bias"] = np.select([dist > 0.1, dist < -0.1], [1, -1], 0)
    f.loc[f["h1_ema50"].isna(), "h1_bias"] = 0
    f["h1_strong"] = (np.sign(f["h1_ema50_slope"].fillna(0)) == f["h1_bias"]) & (f["h1_bias"] != 0)

    # --- distances (in ATR of the previous bar) from the close to every level known before the bar
    a = np.where(atr_prev > 0, atr_prev, np.nan)
    for col in [x for x in f.columns if x.startswith("lvl_")]:
        f["d_" + col[4:]] = (c - f[col].to_numpy()) / a
    raw = c - (bars["adj_shift"].to_numpy() if "adj_shift" in bars.columns else 0.0)   # real contract price
    for step in (10.0, 50.0):
        nearest = np.round(raw / step) * step
        f[f"d_round{int(step)}"] = (raw - nearest) / a
    return f
