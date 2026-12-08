"""L0/L1 data layer: loaders, GC roll adjustment, bar builder on the 18:00 New York trading day.

Conventions (used by every module):
- Index = bar START time, tz-aware America/New_York. A bar is known at its close = start + bar length.
- tday = trading day (18:00 -> 17:00 NY), labelled by the calendar date of (local time + 6 h).
- mtd  = minutes since 18:00 of the trading day (0 .. 1379).
Raw files are never modified; adjusted data lives in memory or in data/processed.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .holdout_guard import assert_dev_path, truncate_dev

ROOT = Path(__file__).resolve().parents[3]          # .../hey hey
LAKE = ROOT / "trading-video-intel" / "data" / "market"
G101 = ROOT / "research" / "gold101" / "data"
TZ = "America/New_York"


# ----------------------------------------------------------------- loaders
def _std(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].astype("float64")
    df = df[~df.index.duplicated(keep="first")].sort_index()
    return df


def load_spot_1m(symbol: str = "XAUUSD", start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """HistData spot 1m from the lake (UTC, clock already corrected - F19). Volume is all zero -> set to NaN."""
    df = pd.read_parquet(assert_dev_path(LAKE / symbol / "1m.parquet"))
    df.index = pd.DatetimeIndex(df.index).tz_convert(TZ)
    df = truncate_dev(_std(df))
    df["volume"] = np.nan
    if start or end:
        df = df.loc[start:end]
    return df


def _load_et_csv(path: Path, ts_col: str) -> pd.DataFrame:
    raw = pd.read_csv(assert_dev_path(path))
    ts = pd.DatetimeIndex(pd.to_datetime(raw[ts_col]))
    ts = ts.tz_localize(TZ, ambiguous="infer", nonexistent="shift_forward")
    raw.index = ts
    return truncate_dev(_std(raw))


def load_gc(tf: str = "1m", adjust: bool = True) -> pd.DataFrame:
    """GC continuous futures (TradingView export, New York clock). adjust=True applies the roll table."""
    df = _load_et_csv(G101 / f"gc{tf}.csv", "datetime_et")
    df["roll_day"] = False
    if adjust:
        df = back_adjust(df, gc_roll_table())
    return df


# ----------------------------------------------------------------- trading-day keys
def tday_keys(idx: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """(tday as datetime64[D], minutes since 18:00) from a tz-aware NY index."""
    local = idx.tz_localize(None) + pd.Timedelta(hours=6)
    day = local.normalize()
    mtd = ((local - day) // pd.Timedelta(minutes=1)).to_numpy().astype(np.int64)
    return day.to_numpy().astype("datetime64[D]"), mtd


# ----------------------------------------------------------------- rolls
def detect_rolls(fut: pd.DataFrame, spot: pd.DataFrame, min_step: float = 6.0, w: int = 12) -> pd.DataFrame:
    """Find roll steps as persistent jumps in the futures-minus-spot basis, located to the bar.

    Gold is in contango, so a roll to a later contract raises the continuous price. The switch can happen at the
    18:00 reopen or inside a session (e.g. 2024-03-27). For every bar i in a roll window (18th of an odd month ..
    5th of the next month): step_i = median(basis[i : i+w]) - median(basis[i-w : i]). The bar with the largest step
    in the window is the roll if step >= min_step and the step persists (median basis of the 3 trading days from the
    roll minus the 3 trading days before it >= min_step).
    """
    j = pd.concat([fut["close"].rename("f"), spot["close"].rename("s")], axis=1, join="inner").dropna()
    basis = (j["f"] - j["s"])
    td, _ = tday_keys(basis.index)
    bv = basis.to_numpy()
    s = pd.Series(bv)
    after = s[::-1].rolling(w, min_periods=w).median()[::-1].to_numpy()      # median of bars i..i+w-1
    before = s.rolling(w, min_periods=w).median().shift(1).to_numpy()        # median of bars i-w..i-1
    step = after - before
    tdt = pd.DatetimeIndex(td.astype("datetime64[ns]"))
    in_win = ((tdt.month % 2 == 1) & (tdt.day >= 18)) | ((tdt.month % 2 == 0) & (tdt.day <= 5))
    win_key = np.where(tdt.month % 2 == 1, tdt.year * 100 + tdt.month,
                       np.where(tdt.month == 12, tdt.year * 100 + 11, tdt.year * 100 + tdt.month - 1))
    daymed = pd.Series(bv).groupby(td).median()
    days = daymed.index.to_numpy()
    rows = []
    for key in np.unique(win_key[in_win]):
        m = np.flatnonzero(in_win & (win_key == key) & np.isfinite(step))
        if not len(m):
            continue
        i = m[np.nanargmax(step[m])]
        # exact split: the change point minimising squared error of a two-level fit within +-2w bars
        lo, hi = max(0, i - 2 * w), min(len(bv), i + 2 * w)
        i = lo + best_split(bv[lo:hi])
        k = int(np.searchsorted(days, td[i]))
        if k < 3:
            continue
        persist = float(daymed.iloc[k:k + 3].median() - daymed.iloc[k - 3:k].median())
        if step[i] >= min_step and persist >= min_step:
            rt = snap_to_jump(fut, basis.index[i - 1] if i > 0 else None, basis.index[i])
            rows.append(dict(tday=pd.Timestamp(tday_keys(pd.DatetimeIndex([rt]))[0][0]), roll_time=rt,
                             step=float(step[i]), persist=persist))
    return pd.DataFrame(rows, columns=["tday", "roll_time", "step", "persist"])


def snap_to_jump(fut: pd.DataFrame, prev_t, split_t):
    """The switch happened after the last matched pre-roll bar and at or before the split bar. When futures bars
    exist in between (e.g. spot has no 18:00-19:00 bars), take the one with the largest open-vs-previous-close jump."""
    if prev_t is None:
        return split_t
    seg = fut.loc[(fut.index > prev_t) & (fut.index <= split_t)]
    if len(seg) <= 1:
        return split_t
    prev_close = fut["close"].shift(1).loc[seg.index]
    jump = (seg["open"] - prev_close).abs()
    return jump.idxmax()


def best_split(x: np.ndarray, min_seg: int = 3) -> int:
    """Index s (min_seg <= s <= len-min_seg) where x[:s] and x[s:] are best fit by two constants."""
    x = np.asarray(x, float)
    n = len(x)
    cs, cs2 = np.cumsum(x), np.cumsum(x * x)
    best, arg = np.inf, n // 2
    for s in range(min_seg, n - min_seg + 1):
        l1, l2 = s, n - s
        sse = (cs2[s - 1] - cs[s - 1] ** 2 / l1) + ((cs2[-1] - cs2[s - 1]) - (cs[-1] - cs[s - 1]) ** 2 / l2)
        if sse < best:
            best, arg = sse, s
    return arg


def refine_rolls(rolls: pd.DataFrame, fut1m: pd.DataFrame, spot1m: pd.DataFrame, w: int = 10) -> pd.DataFrame:
    """Locate each roll to the minute with 1m data (+-60 min around the 5m estimate). Keeps the 5m value if no 1m."""
    out = rolls.copy()
    out["roll_time_1m"] = out["roll_time"]
    for k, r in out.iterrows():
        a, b = r["roll_time"] - pd.Timedelta(minutes=60), r["roll_time"] + pd.Timedelta(minutes=65)
        f = fut1m["close"].loc[a:b]
        s = spot1m["close"].loc[a:b]
        j = pd.concat([f.rename("f"), s.rename("s")], axis=1, join="inner").dropna()
        if len(j) < 2 * w + 5:
            continue
        sp = best_split((j["f"] - j["s"]).to_numpy())
        out.loc[k, "roll_time_1m"] = snap_to_jump(fut1m, j.index[sp - 1], j.index[sp])
    return out


_ROLL_CACHE = ROOT / "candle_intelligence" / "data" / "metadata" / "gc_rolls.csv"


def gc_roll_table(rebuild: bool = False) -> pd.DataFrame:
    """Roll table for the GC continuous series, detected on GC 5m vs spot 5m (spot ends 2026-09-24)."""
    if _ROLL_CACHE.exists() and not rebuild:
        r = pd.read_csv(_ROLL_CACHE)
        for c in ("roll_time", "roll_time_1m"):
            r[c] = pd.to_datetime(r[c], utc=True).dt.tz_convert(TZ)
        r["tday"] = pd.to_datetime(r["tday"])
        return r
    fut = _load_et_csv(G101 / "gc5m.csv", "datetime_et")
    spot = pd.read_parquet(assert_dev_path(LAKE / "XAUUSD" / "5m.parquet"))
    spot.index = pd.DatetimeIndex(spot.index).tz_convert(TZ)
    spot = truncate_dev(spot)
    r = detect_rolls(fut, spot)
    r = refine_rolls(r, _load_et_csv(G101 / "gc1m.csv", "datetime_et"), load_spot_1m(start="2023-11-01"))
    _ROLL_CACHE.parent.mkdir(parents=True, exist_ok=True)
    r.to_csv(_ROLL_CACHE, index=False)
    return r


def back_adjust(df: pd.DataFrame, rolls: pd.DataFrame, minute_precise: bool = True) -> pd.DataFrame:
    """Difference back-adjustment: ADD each roll step to every bar before the roll, so history lines up with the
    latest contract (contango -> later contracts trade higher). Marks the trading day of each roll (roll_day=True)
    so level events whose level was set before a roll can be dropped. A 1m bar frame uses the minute-precise roll
    time; a 5m frame uses the 5m bar of the roll."""
    out = df.copy()
    shift = np.zeros(len(out))
    t = out.index
    td, _ = tday_keys(t)
    col = "roll_time_1m" if (minute_precise and "roll_time_1m" in rolls.columns) else "roll_time"
    out["roll_day"] = False
    for _, r in rolls.iterrows():
        rt = r[col]
        if col == "roll_time_1m" and len(t) > 1 and (t[1] - t[0]) >= pd.Timedelta(minutes=5):
            rt = r["roll_time"]
        shift[t < rt] += r["step"]
        out.loc[td == np.datetime64(pd.Timestamp(r["tday"]).date()), "roll_day"] = True
    for c in ("open", "high", "low", "close"):
        out[c] = out[c] + shift
    out["adj_shift"] = shift          # raw contract price = adjusted price - adj_shift (needed for round numbers)
    return out


# ----------------------------------------------------------------- bar builder
def utc_offset_minutes(idx: pd.DatetimeIndex) -> np.ndarray:
    """Actual UTC offset (minutes) of every timestamp of a tz-aware index (-240 EDT, -300 EST)."""
    return ((idx.tz_localize(None) - idx.tz_convert("UTC").tz_localize(None)) // pd.Timedelta(minutes=1)).to_numpy().astype(np.int64)


def bin_start_utc(idx: pd.DatetimeIndex, minutes: int) -> np.ndarray:
    """UTC instant (int64 ns) of the start of the `minutes` bin, anchored to 18:00 NY, that each timestamp belongs to.

    The bin is found on the LOCAL clock (so bins follow the 18:00 trading day), but the bin start is converted back to
    UTC with each timestamp's OWN offset. On the fall-back night the repeated local hour therefore yields two
    different bins (EDT and EST) instead of being merged; on the spring-forward night no bin straddles the skipped
    hour because bins are whole divisors of an hour. (v0.1 localised every bin start with ambiguous=False, which
    would merge the repeated hour and label it EST - see PRIORITY0_FIXES.md B.)"""
    td, mtd = tday_keys(idx)
    off = utc_offset_minutes(idx)
    start_local = td.astype("datetime64[m]").astype(np.int64) + (mtd // minutes) * minutes - 6 * 60   # minutes, naive local
    return ((start_local - off) * 60_000_000_000).astype(np.int64)


def resample(df1m: pd.DataFrame, minutes: int, coverage_policy: float | None = None) -> pd.DataFrame:
    """Aggregate 1m bars into `minutes` bars anchored to 18:00 NY. DST-safe: grouping is by the true UTC bin start.
    Adds tday, mtd, slot, n_sub, complete, gap_before, dst_dup."""
    key = bin_start_utc(df1m.index, minutes)
    g = pd.DataFrame({
        "key": key, "open": df1m["open"].to_numpy(), "high": df1m["high"].to_numpy(),
        "low": df1m["low"].to_numpy(), "close": df1m["close"].to_numpy(), "volume": df1m["volume"].to_numpy(),
        "adj_shift": df1m["adj_shift"].to_numpy() if "adj_shift" in df1m.columns else 0.0,
        "roll_day": df1m["roll_day"].to_numpy() if "roll_day" in df1m.columns else False,
    })
    agg = g.groupby("key", sort=True).agg(
        open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"),
        volume=("volume", "sum"), n_sub=("open", "size"), adj_shift=("adj_shift", "last"), roll_day=("roll_day", "max"))
    # longest run of missing minutes inside the bar (minute offsets from the true UTC bin start)
    off = ((df1m.index.tz_convert("UTC").tz_localize(None).asi8 - key) // 60_000_000_000).astype(np.int64)
    present = np.zeros((len(agg), minutes), dtype=bool)
    pos = np.searchsorted(agg.index.to_numpy(), key)
    present[pos, np.clip(off, 0, minutes - 1)] = True
    run = np.zeros(len(agg), dtype=np.int64); cur = np.zeros(len(agg), dtype=np.int64)
    for m in range(minutes):
        cur = np.where(present[:, m], 0, cur + 1)
        run = np.maximum(run, cur)
    agg["max_missing_run"] = run
    idx = pd.DatetimeIndex(agg.index.to_numpy().astype("datetime64[ns]")).tz_localize("UTC").tz_convert(TZ)
    out = agg.set_index(idx)
    out.index.name = "ts"
    if df1m["volume"].isna().all():
        out["volume"] = np.nan
    if "roll_day" not in df1m.columns:
        out = out.drop(columns="roll_day")
    if "adj_shift" not in df1m.columns:
        out = out.drop(columns="adj_shift")
    return finish(out, minutes, coverage_policy)


COVERAGE_POLICY = 1.0      # primary (reviewed): a base bar is complete only with every 1m sub-bar; 0.8 / 0.9 = sensitivity builds
# Reviewed three-state minute accounting (2026-12-02): each expected minute is observed, no_trade_verified (needs
# INDEPENDENT evidence of zero trades - none exists in this project yet, so the count is always 0) or missing_unknown.
# A base bar is HTF-eligible under the primary policy only if observed + no_trade_verified == all minutes.
# Sensitivity policies (never mixed into primary results): 0.8, 0.9 (coverage share) and "run3" (no run of >= 3
# consecutive missing minutes inside the bar).


def finish(bars: pd.DataFrame, minutes: int, coverage_policy=None) -> pd.DataFrame:
    """Add the standard key columns to any bar frame (tday, mtd, slot, minutes, coverage, complete).
    complete = coverage >= coverage_policy (default COVERAGE_POLICY = 1.0, strict) and no repeated DST slot.
    v0.2 used a fixed 80 % rule."""
    td, mtd = tday_keys(bars.index)
    bars["tday"] = td
    bars["mtd"] = mtd
    bars["slot"] = mtd // minutes
    bars["minutes"] = minutes
    policy = COVERAGE_POLICY if coverage_policy is None else coverage_policy
    if "n_sub" in bars.columns:
        if "n_no_trade_verified" not in bars.columns:
            bars["n_no_trade_verified"] = 0                   # no independent no-trade evidence available
        obs = bars["n_sub"].to_numpy()
        ver = bars["n_no_trade_verified"].to_numpy()
        bars["n_missing_unknown"] = np.clip(minutes - obs - ver, 0, None)
        bars["coverage"] = obs / minutes
        if policy == "run3":
            run = bars["max_missing_run"].to_numpy() if "max_missing_run" in bars.columns else np.where(obs < minutes, minutes, 0)
            bars["complete"] = (run < 3) & (obs <= minutes)
        else:
            bars["complete"] = ((obs + ver) / minutes >= float(policy) - 1e-12) & (obs <= minutes)
    else:
        bars["coverage"] = 1.0
        bars["complete"] = True
    bars.attrs["coverage_policy"] = policy
    # gap before this bar, in bars (weekend, holiday, data hole); elapsed REAL time, so DST nights are measured correctly
    dt = bars.index.to_series().diff().dt.total_seconds().div(60 * minutes).fillna(1.0)
    bars["gap_before"] = (dt.to_numpy() - 1.0).clip(min=0)
    # a repeated local hour (fall-back night) gives two bars with the same (tday, slot); the second is flagged
    bars["dst_dup"] = pd.DataFrame({"d": td, "s": bars["slot"].to_numpy()}).duplicated().to_numpy()
    if bars["dst_dup"].any():
        bars.loc[bars["dst_dup"], "complete"] = False
    return bars
