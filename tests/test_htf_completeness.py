"""Priority-0 D (part 2): higher-timeframe bars - completeness, alignment, future mutation."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import anatomy, context, data  # noqa: E402

HTF_COLS = ["dmi15_pdi", "dmi15_mdi", "adx15", "adx15_up", "h1_close", "h1_ema50", "h1_ema50_slope", "h1_atr", "h1_bias"]


@pytest.fixture(scope="module")
def sample():
    g1 = data.load_gc("1m").loc["2024-05-01":"2024-06-28"]
    return data.resample(g1, 5)


def ctx(bars, instrument="GC"):
    an = anatomy.compute_anatomy(bars)
    return context.compute_context(bars, an["atr_prev"].to_numpy(), instrument)


def test_missing_base_bar_makes_htf_incomplete(sample):
    b = sample.copy()
    t_drop = b.index[b.index.tz_localize(None) == pd.Timestamp("2024-05-14 10:20")][0]
    b2 = data.finish(b.drop(index=t_drop), 5)
    h = context.aggregate(b2, 60)
    row = h[h["close_time"] == pd.Timestamp("2024-05-14 11:00", tz=data.TZ)]
    assert len(row) == 1 and not row["complete"].iloc[0] and row["n_base"].iloc[0] == 11
    ok = h[h["close_time"] == pd.Timestamp("2024-05-14 10:00", tz=data.TZ)]
    assert ok["complete"].iloc[0] and ok["n_base"].iloc[0] == 12
    # the incomplete 10:00-11:00 bar is never exposed: right after 11:00 the 1H close is still the 09:00-10:00 bar's
    f = ctx(b2)
    after = f.index[f.index.tz_localize(None) == pd.Timestamp("2024-05-14 10:55")][0]   # closes 11:00
    assert f.loc[after, "h1_close"] == b2.loc[b2.index.tz_localize(None) == pd.Timestamp("2024-05-14 09:55"), "close"].iloc[0]


def test_htf_value_appears_exactly_when_the_htf_bar_closes(sample):
    f = ctx(sample.copy())
    loc = f.index.tz_localize(None)
    c955 = sample.loc[loc == pd.Timestamp("2024-05-15 09:55"), "close"].iloc[0]      # last 5m close of the 09:00 hour
    # the 09:55 bar closes at 10:00 = the 09:00-10:00 HTF close -> visible on it, not on the 09:50 bar
    assert f.loc[loc == pd.Timestamp("2024-05-15 09:55"), "h1_close"].iloc[0] == c955
    assert f.loc[loc == pd.Timestamp("2024-05-15 09:50"), "h1_close"].iloc[0] != c955


def test_htf_future_mutation(sample):
    f0 = ctx(sample.copy())
    cut = sample.index[len(sample) // 2]
    b = sample.copy()
    m = b.index >= cut
    for c in ("open", "high", "low", "close"):
        b.loc[m, c] = b.loc[m, c] * 1.01 + 5
    f1 = ctx(b)
    before = f0.index < cut
    for col in HTF_COLS:
        x, y = f0.loc[before, col].to_numpy(float), f1.loc[before, col].to_numpy(float)
        assert np.allclose(x, y, equal_nan=True), col


def test_real_incomplete_share_reported(sample):
    """v0.2 asserted < 5 % incomplete under the 80 % base-bar rule. Under the reviewed STRICT rule the share is a
    reported fact, not a bound (GC 2024-05/06: about 3 % of 15m and 8 % of 1h bars); the status counts must add up."""
    f = ctx(sample.copy())
    share = f.attrs["htf_incomplete_share"]
    counts = f.attrs["htf_status_counts"]
    for tf in ("15m", "60m"):
        assert 0 <= share[tf] < 1
        n = sum(counts[tf].values())
        assert abs(1 - counts[tf].get("complete", 0) / n - share[tf]) < 1e-12
