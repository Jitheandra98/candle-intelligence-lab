"""P0b: versioned CME calendar, HTF status classification, strict coverage policy, bootstrap over scheduled sessions."""
import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import calendar as cal  # noqa: E402
from ci import context, data, stats  # noqa: E402


def test_holiday_rules_2024_and_observed_shifts():
    h = cal.cme_holidays(2024)
    D = dt.date
    assert h[D(2024, 1, 1)] == "closed" and h[D(2024, 3, 29)] == "closed" and h[D(2024, 12, 25)] == "closed"   # Good Friday 2024-03-29
    for d in (D(2024, 1, 15), D(2024, 2, 19), D(2024, 5, 27), D(2024, 6, 19), D(2024, 7, 4), D(2024, 9, 2), D(2024, 11, 28)):
        assert h[d] == "early_halt", d
    for d in (D(2024, 11, 29), D(2024, 12, 24), D(2024, 12, 31)):
        assert h[d] == "early_close", d
    assert cal.cme_holidays(2023)[D(2023, 1, 2)] == "closed"            # Jan 1 2023 was a Sunday -> observed Monday
    assert cal.cme_holidays(2022)[D(2022, 6, 20)] == "early_halt"       # Juneteenth 2022 on Sunday -> Monday
    assert D(2021, 6, 18) not in cal.cme_holidays(2021) and D(2021, 6, 19) not in cal.cme_holidays(2021)   # before 2022


def test_sessions_and_hash_are_versioned():
    # v2 (reviewer ruling): GC holiday-affected dates are UNKNOWN until verified against official CME notices
    s = cal.session_for("GC", dt.date(2024, 7, 4))
    assert s["kind"] == "unknown" and s["holiday_rule_v1"] == "early_halt"
    assert cal.session_for("GC", dt.date(2024, 3, 29))["kind"] == "unknown"
    assert cal.session_for("GC", dt.date(2024, 7, 2))["kind"] == "regular"
    assert cal.CALENDAR_VERSIONS["GC"] == "cme_metals_rules_v2"
    assert cal.session_for("XAUUSD_CFD", dt.date(2024, 7, 4))["kind"] == "unknown"          # spot holidays not assumed
    assert cal.session_for("GC", dt.date(2024, 7, 6))["kind"] == "weekend"
    h1, h2 = cal.calendar_hash("GC"), cal.calendar_hash("GC")
    assert h1 == h2 and len(h1) == 64 and cal.calendar_hash("XAUUSD_CFD") != h1
    with pytest.raises(ValueError):
        cal.session_for("ES", dt.date(2024, 7, 1))


def synth_day(tday: str, minutes_present=None, drop_5m=()):
    """Base 5m bars for one GC trading day (18:00 previous day -> 17:00), all 1m minutes present unless stated."""
    d = pd.Timestamp(tday)
    start = (d - pd.Timedelta(days=1)).replace(hour=18).tz_localize(data.TZ)
    idx = pd.date_range(start, periods=23 * 12, freq="5min")
    keep = [t for t in idx if t.tz_localize(None).strftime("%H:%M") not in drop_5m]
    idx = pd.DatetimeIndex(keep)
    b = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0,
                      "n_sub": 5}, index=idx)
    return data.finish(b, 5)


def status_at(st, tday, hour_local):
    k = ((hour_local - 18) % 24) * 60 // 60
    row = st[(st["tday"] == pd.Timestamp(tday).date()) & (st["k"] == k)]
    return row["status"].iloc[0]


def test_htf_classification_statuses(monkeypatch):
    b = synth_day("2024-05-14", drop_5m=("10:20",))
    st = cal.classify_htf(b, 60, "GC")
    assert status_at(st, "2024-05-14", 9) == "complete"
    assert status_at(st, "2024-05-14", 10) == "data_hole"
    b2 = synth_day("2024-05-15"); b2.loc[b2.index.tz_localize(None) == pd.Timestamp("2024-05-15 14:05"), "n_sub"] = 4
    b2 = data.finish(b2, 5)                                              # one base bar 80 % covered -> not complete (strict)
    assert status_at(cal.classify_htf(b2, 60, "GC"), "2024-05-15", 14) == "data_hole"
    assert status_at(cal.classify_htf(b2.assign(complete=True), 60, "GC"), "2024-05-15", 14) == "complete"
    hol = synth_day("2024-07-04")
    assert (cal.classify_htf(hol, 60, "GC")["status"] == "unknown_calendar").all()            # v2: holiday hours unknown
    # the holiday-hours machinery itself, as it would run once hours are VERIFIED (policy switched for this test only)
    monkeypatch.setattr(cal, "HOLIDAY_POLICY", "rules_v1")
    assert status_at(cal.classify_htf(hol, 60, "GC"), "2024-07-04", 13) == "unknown_calendar"   # bars after 13:30 contradict the rule
    hol2 = hol[hol.index.tz_localize(None) < pd.Timestamp("2024-07-04 13:30")]
    hol2 = data.finish(hol2.copy(), 5)
    assert status_at(cal.classify_htf(hol2, 60, "GC"), "2024-07-04", 13) == "holiday_short"
    monkeypatch.setattr(cal, "HOLIDAY_POLICY", "unknown")
    gf = synth_day("2024-03-29")                                        # Good Friday: holiday-affected -> unknown
    assert (cal.classify_htf(gf, 60, "GC")["status"] == "unknown_calendar").all()
    st4 = cal.classify_htf(synth_day("2024-05-14"), 240, "GC")           # 4h bins: 14:00-18:00 crosses the 17:00 break
    assert st4.sort_values("k")["status"].iloc[-1] == "maintenance_short"
    assert (cal.classify_htf(synth_day("2024-07-04"), 60, "XAUUSD_CFD")["status"] == "unknown_calendar").all()


def test_context_uses_only_complete_htf_bars():
    b = synth_day("2024-05-14", drop_5m=("10:20",))
    h = context.aggregate(b, 60, "GC")
    assert (h["complete"] == (h["status"] == "complete")).all()
    assert not h.loc[h["close_time"] == pd.Timestamp("2024-05-14 11:00", tz=data.TZ), "complete"].iloc[0]


def test_three_state_minutes_and_run3_policy():
    idx = pd.date_range("2024-05-14 09:00", periods=3, freq="5min", tz=data.TZ)
    b = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0, "n_sub": [5, 3, 3],
                      "max_missing_run": [0, 2, 1]}, index=idx)
    strict = data.finish(b.copy(), 5)
    assert strict["n_missing_unknown"].tolist() == [0, 2, 2] and strict["complete"].tolist() == [True, False, False]
    b2 = b.copy(); b2["n_no_trade_verified"] = [0, 2, 0]                 # independent no-trade evidence for bar 2 only
    assert data.finish(b2, 5)["complete"].tolist() == [True, True, False]
    r3 = data.finish(b.copy(), 5, coverage_policy="run3")
    assert r3["complete"].tolist() == [True, True, True]
    b3 = b.copy(); b3["max_missing_run"] = [0, 3, 1]
    assert data.finish(b3, 5, coverage_policy="run3")["complete"].tolist() == [True, False, True]


def test_resample_max_missing_run():
    idx = pd.date_range("2024-05-14 13:00", periods=10, freq="1min", tz="UTC").tz_convert(data.TZ)
    df = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}, index=idx)
    df = df.drop(index=[idx[1], idx[2], idx[3], idx[8]])                # bar 1: minutes 1-3 missing; bar 2: minute 3
    r = data.resample(df, 5)
    assert r["max_missing_run"].tolist() == [3, 1] and r["n_sub"].tolist() == [2, 4]


def test_coverage_policy_strict_and_sensitivity():
    idx = pd.date_range("2024-05-14 09:00", periods=6, freq="5min", tz=data.TZ)
    b = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0, "n_sub": [5, 4, 3, 5, 5, 5]}, index=idx)
    strict = data.finish(b.copy(), 5)
    assert strict.attrs["coverage_policy"] == 1.0 and strict["complete"].tolist() == [True, False, False, True, True, True]
    s80 = data.finish(b.copy(), 5, coverage_policy=0.8)
    assert s80["complete"].tolist() == [True, True, False, True, True, True]


def test_bootstrap_over_scheduled_sessions_keeps_holes():
    sessions = cal.scheduled_sessions("GC", dt.date(2024, 5, 1), dt.date(2024, 8, 30))
    sess = np.array(sessions, dtype="datetime64[D]")
    rng = np.random.default_rng(0)
    present = sess[np.arange(len(sess)) % 7 != 3]                       # every 7th session is a data hole
    tday = np.repeat(present, 10)
    diff = rng.normal(0.1, 1, len(tday))
    r = stats.block_bootstrap(diff, tday, block_days=2, reps=300, sessions=sess)
    assert r["status"] == "ok" and r["calendar_supplied"] and r["days"] == len(sess)
    assert r["empty_sessions"] == len(sess) - len(present)
    bad = stats.block_bootstrap(diff, np.r_[tday[:-1], np.datetime64("2024-07-06")], sessions=sess)   # a Saturday
    assert bad["status"] == "data_outside_calendar"
