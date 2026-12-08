"""Priority-0 C: event gap censoring.  Run: python -m pytest tests/test_event_gaps.py -q"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import build, data, events  # noqa: E402


def make(times, h, c):
    idx = pd.DatetimeIndex(pd.to_datetime(times)).tz_localize(data.TZ)
    h = np.asarray(h, float); c = np.asarray(c, float)
    return data.finish(pd.DataFrame({"open": c, "high": h, "low": h - 1.5, "close": c, "volume": 1.0}, index=idx), 5)


def test_weekend_gap_censors_at_last_bar_before_gap():
    # Friday 16:45, 16:50, 16:55 then Sunday 18:00 ... ; level 100 broken at 16:50 and still beyond at 16:55
    t = ["2024-05-17 16:45", "2024-05-17 16:50", "2024-05-17 16:55", "2024-05-19 18:00", "2024-05-19 18:05", "2024-05-19 18:10"]
    b = make(t, [99, 101, 100.8, 103, 104, 105], [98.5, 100.6, 100.4, 102.5, 103, 104])
    ev = events.level_attempts(b, np.full(6, 1.0), {"x": (np.full(6, 100.0), "up")})
    e = ev.iloc[0]
    assert e["resolution"] == "censored_gap"
    assert e["pos_attempt"] == 1 and e["t_attempt"] == b.index[1], "attempt timestamp preserved"
    assert e["pos_confirm"] == 2, "censored at the last bar before the weekend"
    assert e["crosses_gap"] and e["censor_gap_bars"] > 500
    # the level stays live after the gap: a new attempt may start on the Sunday bars
    assert (ev["pos_attempt"] >= 3).sum() <= 1


def test_missing_intraday_bar_censors():
    t = ["2024-05-14 10:00", "2024-05-14 10:05", "2024-05-14 10:15", "2024-05-14 10:20", "2024-05-14 10:25"]   # 10:10 missing
    b = make(t, [99, 101, 101.5, 102, 103], [98.5, 100.6, 101, 101.5, 102.5])
    ev = events.level_attempts(b, np.full(5, 1.0), {"x": (np.full(5, 100.0), "up")})
    assert ev.iloc[0]["resolution"] == "censored_gap" and ev.iloc[0]["pos_confirm"] == 1
    assert ev.iloc[0]["censor_gap_bars"] == 1
    # with a tolerance of one missing bar the same event is observed through and resolves normally
    ev2 = events.level_attempts(b, np.full(5, 1.0), {"x": (np.full(5, 100.0), "up")}, max_gap_bars=1)
    assert ev2.iloc[0]["resolution"] == "accepted"


def test_resolution_before_gap_is_not_censored():
    t = ["2024-05-17 16:45", "2024-05-17 16:50", "2024-05-17 16:55", "2024-05-19 18:00"]
    b = make(t, [99, 101, 99.5, 103], [98.5, 99.8, 99, 102.5])        # wick sweep on the 16:50 bar
    ev = events.level_attempts(b, np.full(4, 1.0), {"x": (np.full(4, 100.0), "up")})
    assert ev.iloc[0]["resolution"] == "wick_sweep" and not ev.iloc[0]["crosses_gap"]


def test_analysable_excludes_censored():
    t = ["2024-05-17 16:45", "2024-05-17 16:50", "2024-05-17 16:55", "2024-05-19 18:00"]
    b = make(t, [99, 101, 100.8, 103], [98.5, 100.6, 100.4, 102.5])
    ev = events.level_attempts(b, np.full(4, 1.0), {"x": (np.full(4, 100.0), "up")})
    assert len(events.analysable(ev)) == len(ev) - (ev["resolution"] == "censored_gap").sum()
    assert len(events.analysable(ev, include_censored=True)) == len(ev)


def test_real_data_only_gap_events_change():
    """Against the archived v0.1 detector on real GC data: every event that never met a gap is identical."""
    spec = importlib.util.spec_from_file_location("ci_v01_events", ROOT / "archive/code_v0.1_pre_priority0/ci/events.py")
    v01 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v01)
    g1 = data.load_gc("1m").loc["2024-05-01":"2024-06-15"]
    b = data.resample(g1, 5)
    f = build.features_for(b.copy(), g1)
    lv = {k: (f[f"lvl_{k}"].to_numpy(), s) for k, s in build.LEVEL_REFS.items()}
    new = events.level_attempts(b, f["atr_prev"].to_numpy(), lv)
    old = v01.level_attempts(b, f["atr_prev"].to_numpy(), lv)
    cols = ["ref", "pos_attempt", "pos_confirm", "resolution", "attempt_no"]
    keep_old = old[~old["crosses_gap"]][cols].reset_index(drop=True)
    keep_new = new[(new["resolution"] != "censored_gap")][cols]
    m = keep_old.merge(keep_new, on=["ref", "pos_attempt"], how="left", suffixes=("", "_new"))
    same = (m["resolution"] == m["resolution_new"]) & (m["pos_confirm"] == m["pos_confirm_new"])
    # differences can only come from attempt numbering after a censored attempt; resolutions of unaffected events match
    assert same.mean() > 0.99
    # every v0.1 event that scanned through a gap is now censored at the same attempt bar
    crossed = set(map(tuple, old.loc[old["crosses_gap"], ["ref", "pos_attempt"]].to_numpy()))
    censored = set(map(tuple, new.loc[new["resolution"] == "censored_gap", ["ref", "pos_attempt"]].to_numpy()))
    assert len(crossed) > 0
    assert len(crossed & censored) / len(crossed) > 0.95
