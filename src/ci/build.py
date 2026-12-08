"""Build processed datasets: bars + features (L2/L3) + outcomes (L5, separate file) + level-attempt events (L4).

Datasets:
  spot_xau_<m>m : HistData XAU/USD 2012-01 -> 2026-09-24, no volume (TWAP), bid-quote bars
  gc_<m>m       : GC futures 2023-11 -> 2026-11-08 from 1m, roll back-adjusted, real volume
                  (gc 5m also available from 2022-11 directly from the 5m file: gc5file_5m)
"""
from __future__ import annotations

import gc as _gc
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import anatomy, context, data, events, outcomes, paths

import os
OUT = Path(os.environ.get("CI_DATA_ROOT", Path(__file__).resolve().parents[2] / "data" / "processed"))
LEVEL_REFS = {
    "pdh": "up", "pdl": "down", "pwh": "up", "pwl": "down",
    "asia_h": "up", "asia_l": "down", "london_h": "up", "london_l": "down", "ny_h": "up", "ny_l": "down",
    "swing_ext_h": "up", "swing_ext_l": "down",
}


def features_for(bars: pd.DataFrame, df1m: pd.DataFrame | None, instrument: str | None = None) -> pd.DataFrame:
    an = anatomy.compute_anatomy(bars)
    cx = context.compute_context(bars, an["atr_prev"].to_numpy(), instrument)
    parts = [an, cx]
    if df1m is not None and int(bars["minutes"].iloc[0]) >= 5:
        years = sorted(set(bars.index.year))
        pf = []
        for y in years:                                   # chunked: path features need no history
            sub1 = df1m.loc[str(y)]
            subb = bars.loc[str(y)]
            pf.append(paths.path_features(sub1, subb))
            _gc.collect()
        p = pd.concat(pf)
        p = p[~p.index.duplicated(keep="first")].reindex(bars.index)
        p["p_pullback_atr"] = p["p_pullback"] / an["atr_prev"]
        parts.append(p)
    f = pd.concat(parts, axis=1)
    f.attrs["vwap_weighting"] = cx.attrs.get("vwap_weighting")
    return f


def build(name: str, df1m: pd.DataFrame | None, bars: pd.DataFrame, notes: dict) -> dict:
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    from .costs import DATASET_INSTRUMENT
    from . import calendar as cal
    inst = DATASET_INSTRUMENT.get(name)
    cal_inst = inst if inst in cal.CALENDAR_VERSIONS else None
    f = features_for(bars, df1m, cal_inst)
    oc = outcomes.compute_outcomes(bars, f["atr_prev"].to_numpy(), f["seas_r"].to_numpy())
    keep = ["open", "high", "low", "close", "volume", "tday", "mtd", "slot", "minutes", "complete", "gap_before"] + \
        [c for c in ("n_sub", "roll_day", "adj_shift", "coverage", "n_no_trade_verified", "n_missing_unknown",
                     "max_missing_run", "dst_dup") if c in bars.columns]
    bars[keep].to_parquet(d / "bars.parquet")
    f.to_parquet(d / "features.parquet")
    oc.to_parquet(d / "outcomes.parquet")
    lv = {k: (f[f"lvl_{k}"].to_numpy(), s) for k, s in LEVEL_REFS.items()}
    ev = events.level_attempts(bars, f["atr_prev"].to_numpy(), lv)
    events.write_events("level_attempts", ev, {
        "detector": "events.level_attempts", "W": 3, "T": 3, "accept_atr": 0.5, "max_bars": 12,
        "refs": LEVEL_REFS}, name)
    meta = {"dataset": name, "bars": int(len(bars)), "first": str(bars.index[0]), "last": str(bars.index[-1]),
            "minutes": int(bars["minutes"].iloc[0]), "vwap_weighting": f.attrs.get("vwap_weighting"),
            "feature_columns": list(f.columns), "outcome_columns": list(oc.columns),
            "level_attempts": int(len(ev)), "events_version": events.EVENTS_VERSION,
            "coverage_policy": str(bars.attrs.get("coverage_policy")), "instrument": inst,
            "calendar_version": cal.CALENDAR_VERSIONS.get(cal_inst) if cal_inst else None,
            "calendar_sha256": cal.calendar_hash(cal_inst) if cal_inst else None,
            "htf_status_counts": {k: {s_: int(n) for s_, n in v.items()} for k, v in f.attrs.get("htf_status_counts", {}).items()},
            "data_root": str(OUT), **notes}
    (d / "meta.json").write_text(json.dumps(meta, indent=2, default=str))
    return meta
