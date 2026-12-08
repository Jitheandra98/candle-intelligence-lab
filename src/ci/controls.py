"""Matched controls: for every event bar, draw non-event bars from the same context cell.

Default cell = (30-minute slot of the trading day, relative-activity tercile, 1H bias). Tercile cut points must be
FROZEN on the discovery period and passed in, so the confirmation period never shapes its own controls.
An event bar and the `exclude` bars after it are not eligible as controls (never bars before an event: that would use the future).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def frozen_terciles(values: pd.Series, mask_discovery: np.ndarray) -> tuple[float, float]:
    v = values[mask_discovery].dropna()
    return float(v.quantile(1 / 3)), float(v.quantile(2 / 3))


def match_keys(meta: pd.DataFrame, cuts: tuple[float, float]) -> pd.DataFrame:
    act = meta["rel_activity"].to_numpy()
    terc = np.where(np.isnan(act), -1, np.where(act < cuts[0], 0, np.where(act < cuts[1], 1, 2)))
    return pd.DataFrame({"slot30": (meta["mtd"].to_numpy() // 30), "vol_terc": terc,
                         "h1_bias": meta["h1_bias"].to_numpy()}, index=meta.index)


def matched_controls(keys: pd.DataFrame, event_pos: np.ndarray, valid: np.ndarray, n_per_event: int = 5,
                     exclude: int | None = None, seed: int = 0) -> pd.DataFrame:
    """Returns rows (event_pos, control_pos). Positions are integer row positions in `keys`."""
    if exclude is None:                      # primary = 3; the M5 causal sensitivity sets CI_CONTROL_EXCLUDE_AFTER=10
        import os
        exclude = int(os.environ.get("CI_CONTROL_EXCLUDE_AFTER", 3))
    rng = np.random.default_rng(seed)
    n = len(keys)
    near = np.zeros(n, dtype=bool)
    # Only the event bar and the bars AFTER it are excluded. Excluding bars BEFORE an event (v0.1 did -exclude..+exclude)
    # uses the future: it removes exactly the bars that were about to become events, which biased every control
    # downward for frequent events (found in M5, 2026-12-02). test_controls_causal guards this.
    for d in range(0, exclude + 1):
        p = event_pos + d
        near[p[(p >= 0) & (p < n)]] = True
    cand = valid & ~near & (keys["vol_terc"].to_numpy() >= 0)
    cell = pd.Series(list(zip(keys["slot30"], keys["vol_terc"], keys["h1_bias"])))
    codes, uniq = pd.factorize(cell)
    pools: dict[int, np.ndarray] = {}
    order = np.flatnonzero(cand)
    for code, grp in pd.Series(order).groupby(codes[order]):
        pools[int(code)] = grp.to_numpy()
    rows_e, rows_c = [], []
    for e in event_pos:
        pool = pools.get(int(codes[e]))
        if pool is None or len(pool) == 0:
            continue
        pick = rng.choice(pool, size=n_per_event, replace=len(pool) < n_per_event)
        rows_e.extend([e] * n_per_event)
        rows_c.extend(pick.tolist())
    return pd.DataFrame({"event_pos": rows_e, "control_pos": rows_c})


def control_diagnostics(event_pos, control_pos, tday, window: int = 10) -> dict:
    """Diagnostics for one matched-control draw. Positions are row positions into `tday` (length = dataset size).
    Labels are deliberate: `consecutive_gap_overlap_rate` = share of gaps between consecutive events that are shorter
    than `window` (not the share of all events whose windows overlap); `greedy_nonoverlap_events` is a greedy count,
    NOT an effective independent sample size."""
    tday = np.asarray(tday); N = len(tday)
    ev = np.unique(np.asarray(event_pos, dtype=np.int64)); cp = np.asarray(control_pos, dtype=np.int64)
    if ((ev < 0) | (ev >= N)).any() or ((cp < 0) | (cp >= N)).any():
        raise ValueError("event or control position out of range")
    out = dict(events=int(len(ev)), control_draws=int(len(cp)), window=window, dataset_bars=int(N), warnings=[])
    if len(ev) == 0:
        out["warnings"].append("no events")
        return out
    uses = pd.Series(cp).value_counts() if len(cp) else pd.Series(dtype=int)
    covered = np.zeros(N, dtype=bool)
    for k in range(1, window + 1):
        p = ev + k
        covered[p[p < N]] = True
    gaps = np.diff(ev)
    ov = gaps < window
    keep, last = 0, -10 ** 12
    for p in ev:
        if p - last >= window:
            keep += 1; last = p
    days = np.unique(tday[ev])
    out.update(
        unique_controls=int(uses.size), reuse_mean=float(uses.mean()) if len(uses) else 0.0,
        reuse_p99=float(uses.quantile(0.99)) if len(uses) else 0.0, reuse_max=int(uses.max()) if len(uses) else 0,
        consecutive_gap_overlap_rate=float(ov.mean()) if len(gaps) else 0.0,
        consecutive_gap_overlap_cross_day_rate=float((ov & (tday[ev[1:]] != tday[ev[:-1]])).mean()) if len(gaps) else 0.0,
        control_in_event_window_rate=float(covered[cp].mean()) if len(cp) else 0.0,
        events_window_truncated_at_end=int((ev + window >= N).sum()),
        greedy_nonoverlap_events=int(keep), distinct_event_days=int(len(days)))
    if len(cp) == 0:
        out["warnings"].append("no control draws")
    if len(days) < 2:
        out["warnings"].append("fewer than two trading days: clustered inference unavailable")
    return out
