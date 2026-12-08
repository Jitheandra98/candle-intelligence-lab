"""L4 events: the event store and the level attempt/resolution detector (TAXONOMY_TRAPS.md section 0).

Every event row carries three times, as bar positions and timestamps:
  attempt  - the bar that first traded through the reference (features for Q1 are taken at its close)
  confirm  - the bar whose close made the resolution certain
  decision - the bar whose close is the earliest point a decision could use the event (= confirm here)
Outcomes are joined at the decision bar, so nothing that happened before the decision counts as a result.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

EVENTS_VERSION = "0.2.0"     # 0.2.0: gap censoring (Priority-0 C)
REQUIRED = ["event_id", "type", "ref", "side", "pos_attempt", "t_attempt", "pos_confirm", "t_confirm",
            "pos_decision", "t_decision", "resolution"]
import os
STORE = Path(os.environ.get("CI_DATA_ROOT", Path(__file__).resolve().parents[2] / "data" / "processed")) / "events"


def write_events(name: str, df: pd.DataFrame, definition: dict, dataset: str) -> Path:
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"event table {name} lacks {missing}")
    bad = (df["pos_decision"] < df["pos_attempt"]) | (df["pos_confirm"] < df["pos_attempt"])
    if bad.any():
        raise ValueError(f"{int(bad.sum())} events decide before they happen")
    d = STORE / dataset
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{name}.parquet"
    df.to_parquet(path, index=False)
    meta = {"name": name, "dataset": dataset, "version": EVENTS_VERSION, "rows": int(len(df)),
            "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "definition": definition}
    (d / f"{name}.json").write_text(json.dumps(meta, indent=2, default=str))
    return path


def level_attempts(bars: pd.DataFrame, atr_prev: np.ndarray, levels: dict[str, tuple[np.ndarray, str]],
                   W: int = 3, T: int = 3, accept_atr: float = 0.5, max_bars: int = 12,
                   max_gap_bars: float = 0.0) -> pd.DataFrame:
    """Every attempt through every level instance, with its resolution.

    levels: name -> (array of the level known BEFORE each bar opens, side) with side "up" (a high is attacked from
    below) or "down". A level instance is a run of identical values. The reference price is fixed at the attempt.

    Resolution, scanning bars j = attempt .. attempt + max_bars - 1 (up side; down is the mirror):
      close back inside (c <= L) on the attempt bar          -> "wick_sweep"
      close back inside within W bars after the attempt      -> "failed_break"
      >= 2 closes beyond, >= T bars elapsed, high reached L + accept_atr*A, no close back inside -> "accepted"
      close back inside later, before acceptance             -> "late_failure"
      none of the above within max_bars                      -> "unresolved"
      a gap in the data before resolution                    -> "censored_gap"
    GAP CENSORING (Priority-0 C, v0.2.0): a gap = any bar whose gap_before exceeds `max_gap_bars` (default 0: any
    missing bar, the daily 17:00-18:00 break, weekends, holidays, data holes). Time without data is not observed
    market behaviour, so the scan stops at the LAST bar before the gap: resolution "censored_gap", pos_confirm = that
    bar, censor_gap_bars = size of the gap. The attempt bar and its timestamp are unchanged. The level may be attacked
    again after the gap. v0.1 only flagged `crosses_gap` and kept scanning through the gap as if it were continuous.
    After a wick_sweep / failed_break / late_failure the same level can be attacked again (attempt_no + 1).
    After "accepted" or "unresolved" the instance is consumed.
    """
    o, h, l, c = (bars[k].to_numpy() for k in ("open", "high", "low", "close"))
    gapsz = bars["gap_before"].to_numpy(dtype=float)
    t = bars.index
    n = len(c)
    A = atr_prev
    rows = []
    for name, (lvl, side) in levels.items():
        lv = np.asarray(lvl, dtype=float)
        up = side == "up"
        sgn = 1.0 if up else -1.0
        ok = np.isfinite(lv)
        inst = np.cumsum(np.r_[True, (lv[1:] != lv[:-1]) & ~(np.isnan(lv[1:]) & np.isnan(lv[:-1]))])
        through = ok & ((h > lv) if up else (l < lv)) & np.isfinite(A)
        cand = np.flatnonzero(through)
        consumed_inst = -1
        next_free = -1
        attempt_no: dict[int, int] = {}
        for i in cand:
            k = inst[i]
            if k == consumed_inst or i < next_free:
                continue
            L = lv[i]
            a = A[i]
            res, jr, closes_beyond, ext = "unresolved", min(i + max_bars - 1, n - 1), 0, 0.0
            crosses_gap, gap_size = False, 0.0
            for j in range(i, min(i + max_bars, n)):
                if j > i and gapsz[j] > max_gap_bars:
                    crosses_gap, gap_size = True, float(gapsz[j])
                    res, jr = "censored_gap", j - 1
                    break
                ext = max(ext, sgn * ((h[j] if up else l[j]) - L))
                inside = (c[j] <= L) if up else (c[j] >= L)
                if inside:
                    res = "wick_sweep" if j == i else ("failed_break" if j - i <= W else "late_failure")
                    jr = j
                    break
                closes_beyond += 1
                if closes_beyond >= 2 and (j - i + 1) >= T and ext >= accept_atr * a:
                    res, jr = "accepted", j
                    break
            attempt_no[k] = attempt_no.get(k, 0) + 1
            rows.append((name, side, int(i), int(jr), res, attempt_no[k], L, a,
                         sgn * ((h[i] if up else l[i]) - L) / a, ext / a, closes_beyond,
                         bool(sgn * (o[i] - L) > 0), crosses_gap, gap_size,
                         sgn * (c[i - 1] - c[i - 4]) / (3 * a) if i >= 4 else np.nan))
            if res in ("accepted", "unresolved"):           # censored: the level stays live after the gap
                consumed_inst = k
            next_free = jr + 1
    cols = ["ref", "side", "pos_attempt", "pos_confirm", "resolution", "attempt_no", "level", "atr",
            "pen_attempt_atr", "max_ext_atr", "closes_beyond", "open_beyond", "crosses_gap", "censor_gap_bars",
            "approach_vel_atr"]
    ev = pd.DataFrame(rows, columns=cols)
    ev["pos_decision"] = ev["pos_confirm"]
    ev["t_attempt"] = t[ev["pos_attempt"].to_numpy()]
    ev["t_confirm"] = t[ev["pos_confirm"].to_numpy()]
    ev["t_decision"] = ev["t_confirm"]
    ev["bars_to_resolve"] = ev["pos_confirm"] - ev["pos_attempt"]
    ev["type"] = "level_attempt"
    ev = ev.sort_values(["pos_attempt", "ref"]).reset_index(drop=True)
    ev["event_id"] = [f"LA{EVENTS_VERSION}-{r}-{p}" for r, p in zip(ev["ref"], ev["pos_attempt"])]
    return ev


def analysable(ev: pd.DataFrame, include_censored: bool = False) -> pd.DataFrame:
    """Events usable in outcome experiments. Censored events are excluded unless asked for (then analyse them
    separately, never pooled with resolved events)."""
    if include_censored:
        return ev
    return ev[ev["resolution"] != "censored_gap"]
