"""P0b outstanding items: three causal event views, exact history-cutoff boundary, censored-event lifecycle,
no resolution window across a gap."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import data, events  # noqa: E402
from ci import interpret as I  # noqa: E402


def ev_frame(rows):
    base = dict(event_id="e", ref="pdl", side="down", level=100.0, atr=1.0, attempt_no=1, pen_attempt_atr=0.3,
                open_beyond=False, approach_vel_atr=0.0, t_attempt=pd.NaT, max_ext_atr=9.0, closes_beyond=9)
    out = []
    for k, (pa, pc, res) in enumerate(rows):
        r = dict(base); r.update(event_id=f"e{k}", pos_attempt=pa, pos_confirm=pc, pos_decision=pc, resolution=res)
        out.append(r)
    return pd.DataFrame(out)


# ---------------------------------------------------------------- three views
def test_views_partition_and_semantics():
    ev = ev_frame([(10, 10, "wick_sweep"), (10, 13, "failed_break"), (12, 20, "accepted"), (5, 8, "accepted"), (30, 31, "late_failure")])
    i = 13
    act, now, hist = I.active_events(ev, i), I.resolutions_at(ev, i), I.resolved_history(ev, i)
    assert set(act.event_id) == {"e2"} and (act.status == "unconfirmed").all() and act.pos_confirm_known.isna().all()
    assert set(now.event_id) == {"e1"} and now.status.tolist() == ["failed_break"]
    assert set(hist.event_id) == {"e0", "e3"}
    assert "e4" not in set(act.event_id) | set(now.event_id) | set(hist.event_id)       # not yet attempted
    for v in (act, now, hist):                                                           # no window quantities
        assert "max_ext_atr" not in v.columns and "closes_beyond" not in v.columns and "resolution" not in v.columns
    state = I.event_state_asof(ev, i)
    assert set(state.event_id) == {"e1", "e2"}


def test_resolution_never_visible_early():
    ev = ev_frame([(10, 15, "failed_break")])
    for i in range(10, 15):
        assert I.active_events(ev, i).status.tolist() == ["unconfirmed"] and I.resolutions_at(ev, i).empty
        assert I.resolved_history(ev, i).empty
    assert I.resolutions_at(ev, 15).status.tolist() == ["failed_break"]
    assert I.resolved_history(ev, 16).status.tolist() == ["failed_break"] and I.active_events(ev, 16).empty


# ---------------------------------------------------------------- history cutoff boundary
def test_history_cutoff_boundary_exact():
    idx = pd.date_range("2019-03-05 09:00", periods=40, freq="5min", tz="America/New_York")
    hb = pd.DataFrame({"minutes": 5}, index=idx)
    ho = pd.DataFrame({"valid_20": np.ones(40, bool)}, index=idx)
    d = 10
    cutoff = idx[d] + pd.Timedelta(minutes=5 * (I.OUT_H + 1))           # close of decision d's 10th outcome bar
    m = I.history_done_mask(hb, ho, cutoff)
    assert m[d], "outcome window closing exactly AT the cutoff is included"
    assert not m[d + 1], "one bar later is excluded"
    assert m[:d + 1].all() and not m[d + 1:].any()


# ---------------------------------------------------------------- censored lifecycle
def bars_from(times, h, c):
    idx = pd.DatetimeIndex(pd.to_datetime(times)).tz_localize(data.TZ)
    h = np.asarray(h, float); c = np.asarray(c, float)
    return data.finish(pd.DataFrame({"open": c, "high": h, "low": h - 1.5, "close": c, "volume": 1.0}, index=idx), 5)


def test_censored_level_lifecycle_and_no_window_across_gap():
    t = ["2024-05-17 16:45", "2024-05-17 16:50", "2024-05-17 16:55",            # attempt 1 closes beyond, then the weekend
         "2024-05-19 18:00", "2024-05-19 18:05", "2024-05-19 18:10", "2024-05-19 18:15", "2024-05-19 18:20"]
    h = [99, 101, 101.2, 99.5, 101.0, 101.5, 102.5, 103.0]
    c = [98.5, 100.6, 100.8, 99.0, 100.4, 101.2, 102.0, 102.8]
    b = bars_from(t, h, c)
    ev = events.level_attempts(b, np.full(len(b), 1.0), {"x": (np.full(len(b), 100.0), "up")})
    assert ev["resolution"].tolist() == ["censored_gap", "accepted"]
    first, second = ev.iloc[0], ev.iloc[1]
    # censored attempt: confirmed at the last bar before the gap, never counted as a sweep / failure / acceptance
    assert first["pos_confirm"] == 2 and first["crosses_gap"] and first["resolution"] not in ("wick_sweep", "failed_break", "accepted")
    assert len(events.analysable(ev)) == 1
    # the same level is attacked again after the gap with a FRESH state
    assert second["pos_attempt"] == 4 and second["attempt_no"] == first["attempt_no"] + 1
    assert second["closes_beyond"] == 3, "counts only its own closes beyond (bars 4, 5, 6)"
    assert np.isclose(second["max_ext_atr"], max(h[4:7]) - 100.0)
    # no resolution window spans a gap
    gap = b["gap_before"].to_numpy() > 0
    for r in ev.itertuples():
        assert not gap[r.pos_attempt + 1: r.pos_confirm + 1].any()
