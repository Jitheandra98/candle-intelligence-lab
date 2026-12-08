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
                     exclude: int = 3, seed: int = 0) -> pd.DataFrame:
    """Returns rows (event_pos, control_pos). Positions are integer row positions in `keys`."""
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
