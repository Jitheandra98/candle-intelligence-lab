"""Priority-0 B: DST-safe resampling.  Run: python -m pytest tests/test_dst_resampling.py -q"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import data  # noqa: E402

TZ = "America/New_York"


def synth_1m(start_utc: str, hours: float) -> pd.DataFrame:
    """Continuous 1m bars in REAL time (UTC), shown on the New York clock."""
    idx = pd.date_range(start_utc, periods=int(hours * 60), freq="1min", tz="UTC").tz_convert(TZ)
    px = 2000 + np.arange(len(idx)) * 0.1
    return pd.DataFrame({"open": px, "high": px + 0.05, "low": px - 0.05, "close": px + 0.02,
                         "volume": np.arange(len(idx), dtype=float) + 1}, index=idx)


def check_exact_aggregation(df1m, bars, minutes):
    assert not bars.index.tz_convert("UTC").duplicated().any(), "duplicate UTC bar timestamps"
    assert bars.index.is_monotonic_increasing
    for t, r in bars.iterrows():
        sub = df1m[(df1m.index >= t) & (df1m.index < t + pd.Timedelta(minutes=minutes))]
        assert len(sub) == r["n_sub"]
        assert r["open"] == sub["open"].iloc[0] and r["close"] == sub["close"].iloc[-1]
        assert r["high"] == sub["high"].max() and r["low"] == sub["low"].min()
        assert r["volume"] == sub["volume"].sum()
    assert bars["n_sub"].sum() == len(df1m), "1m bars lost or double-counted"


def test_fall_back_repeated_hour_is_not_merged():
    # 2024-11-03 06:00 UTC = 01:00 EST (second occurrence); 04:00 UTC = 00:00 EDT. Window covers both 01:xx hours.
    df1m = synth_1m("2024-11-03 03:00", 5)
    bars = data.resample(df1m, 5)
    check_exact_aggregation(df1m, bars, 5)
    assert len(bars) == 5 * 60 // 5 and (bars["n_sub"] == 5).all()
    rep = bars[(bars.index.tz_localize(None) >= "2024-11-03 01:00") & (bars.index.tz_localize(None) < "2024-11-03 02:00")]
    assert len(rep) == 24, "the repeated local hour must appear twice (12 EDT + 12 EST bars)"
    offs = data.utc_offset_minutes(rep.index)
    assert sorted(set(offs)) == [-300, -240]
    # same trading day and the same local slots; the second occurrence is flagged
    assert rep["tday"].nunique() == 1
    assert (rep[offs == -240]["slot"].to_numpy() == rep[offs == -300]["slot"].to_numpy()).all()
    assert rep["dst_dup"].sum() == 12 and not rep.loc[rep["dst_dup"], "complete"].any()
    assert (bars["gap_before"] == 0).all(), "no real time is missing"


def test_spring_forward_skipped_hour():
    # 2024-03-10 07:00 UTC = 03:00 EDT; local 02:00-03:00 does not exist.
    df1m = synth_1m("2024-03-10 05:00", 4)
    bars = data.resample(df1m, 5)
    check_exact_aggregation(df1m, bars, 5)
    loc = bars.index.tz_localize(None)
    i = np.flatnonzero(loc == pd.Timestamp("2024-03-10 03:00"))[0]
    assert loc[i - 1] == pd.Timestamp("2024-03-10 01:55")
    assert bars["slot"].iloc[i] - bars["slot"].iloc[i - 1] == 13, "local slot jumps over the skipped hour"
    assert bars["gap_before"].iloc[i] == 0, "elapsed real time is continuous"
    assert not bars["dst_dup"].any()


@pytest.mark.parametrize("minutes", [5, 15, 60])
def test_tday_and_slot_assignment(minutes):
    df1m = synth_1m("2024-06-11 20:00", 4)          # 16:00 -> 20:00 EDT, crosses the 18:00 trading-day start
    bars = data.resample(df1m, minutes)
    check_exact_aggregation(df1m, bars, minutes)
    loc = bars.index.tz_localize(None)
    assert (bars.loc[loc < "2024-06-11 18:00", "tday"] == np.datetime64("2024-06-11")).all()
    assert (bars.loc[loc >= "2024-06-11 18:00", "tday"] == np.datetime64("2024-06-12")).all()
    first = bars[loc == pd.Timestamp("2024-06-11 18:00")]
    assert first["slot"].iloc[0] == 0 and first["mtd"].iloc[0] == 0


def test_v01_behaviour_documented():
    """The archived v0.1 resample merged the repeated hour (and labelled it EST). Kept as evidence of the old bug."""
    spec = importlib.util.spec_from_file_location("ci_v01_data", ROOT / "archive/code_v0.1_pre_priority0/ci/data.py")
    v01 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v01)
    df1m = synth_1m("2024-11-03 03:00", 5)
    old = v01.resample(df1m, 5)
    assert len(old) == 48, "v0.1 merges 24 real bars of the repeated hour into 12"
    assert (old["n_sub"] == 10).sum() == 12


def test_real_data_has_no_bars_in_repeated_or_skipped_hours():
    """Why the v0.1 bug did not change any real result: gold is closed (weekend) at both DST instants."""
    for df in (data.load_gc("1m", adjust=False).loc["2024-03-08":"2024-03-12"], data.load_gc("1m", adjust=False).loc["2024-11-01":"2024-11-05"]):
        loc = df.index.tz_localize(None)
        assert not pd.Index(loc).duplicated().any()
        sunday_early = (loc.dayofweek == 6) & (loc.hour < 4)
        assert not sunday_early.any()


def test_vendor_5m_alignment_across_dst_weeks():
    for a, b in (("2024-03-07", "2024-03-14"), ("2024-10-31", "2024-11-07")):
        g1 = data.load_gc("1m").loc[a:b]
        bars = data.resample(g1, 5)
        f = data.load_gc("5m").loc[a:b]
        j = bars.join(f, rsuffix="_f", how="inner")
        assert len(j) > 1000
        for c in ("open", "high", "low", "close", "volume"):
            assert ((j[c] - j[c + "_f"]).abs() <= 0.051).mean() > 0.999, (a, c)
        assert not bars.index.tz_convert("UTC").duplicated().any()
