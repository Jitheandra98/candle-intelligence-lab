"""M2 integrity, leakage and correctness tests.  Run: python -m pytest tests -q"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import build, data, events, outcomes  # noqa: E402


# ------------------------------------------------------------------ fixtures
@pytest.fixture(scope="module")
def gc_sample():
    g1 = data.load_gc("1m").loc["2024-01-02":"2024-04-20"]      # spans the 2024-01-29 and 2024-03-27 rolls
    return g1, data.resample(g1, 5)


def _same(a: pd.DataFrame, b: pd.DataFrame):
    a = a.loc[b.index]
    for col in b.columns:
        x, y = a[col].to_numpy(), b[col].to_numpy()
        if x.dtype.kind in "fc" or y.dtype.kind in "fc":
            x = x.astype(float); y = y.astype(float)
            ok = np.isclose(x, y, rtol=1e-9, atol=1e-9, equal_nan=True)
        else:
            ok = x == y
        assert ok.all(), f"{col} differs at {b.index[~ok][:3].tolist()}"


# ------------------------------------------------------------------ data integrity
def test_rolls_found_and_removed():
    r = data.gc_roll_table()
    assert len(r) >= 18 and (r["step"] > 6).all()
    assert pd.Timestamp("2024-03-27") in set(pd.to_datetime(r["tday"]).dt.normalize()), "intraday 2024-03 roll missed"
    g5 = data.load_gc("5m")
    ret = np.log(g5["close"]).diff().abs()
    for rt in r["roll_time"]:
        w = ret.loc[rt - pd.Timedelta(minutes=10): rt + pd.Timedelta(minutes=10)]
        assert w.max() < 0.012, f"roll step still visible at {rt}: {w.max():.4f}"


def test_resample_matches_vendor_5m():
    g1 = data.load_gc("1m").loc["2024-06-01":"2024-09-30"]
    b = data.resample(g1, 5)
    f = data.load_gc("5m").loc["2024-06-01":"2024-09-30"]
    j = b.join(f, rsuffix="_f", how="inner")
    for c in ("open", "high", "low", "close", "volume"):
        assert ((j[c] - j[c + "_f"]).abs() <= 0.051).mean() > 0.999, c


# ------------------------------------------------------------------ leakage: truncation and future mutation
@pytest.mark.parametrize("cut_frac", [0.35, 0.62, 0.9])
def test_features_do_not_use_future(gc_sample, cut_frac):
    g1, b = gc_sample
    full = build.features_for(b.copy(), g1)
    cut = b.index[int(len(b) * cut_frac)]
    b_tr = b.loc[: cut - pd.Timedelta(seconds=1)].copy()
    g_tr = g1.loc[: cut + pd.Timedelta(minutes=4, seconds=59)]
    g_tr = g_tr.loc[g_tr.index < cut]
    trunc = build.features_for(data.finish(b_tr, 5), g_tr)
    _same(full, trunc)


def test_future_mutation_changes_nothing_before(gc_sample):
    g1, b = gc_sample
    full = build.features_for(b.copy(), g1)
    cut = b.index[int(len(b) * 0.5)]
    bm = b.copy()
    rng = np.random.default_rng(1)
    after = bm.index >= cut
    noise = rng.normal(0, 5, after.sum())
    for c in ("open", "high", "low", "close"):
        bm.loc[after, c] = bm.loc[after, c] + noise
    bm.loc[after, "high"] = bm.loc[after, ["open", "high", "low", "close"]].max(axis=1)
    bm.loc[after, "low"] = bm.loc[after, ["open", "high", "low", "close"]].min(axis=1)
    gm = g1.copy()
    gm.loc[gm.index >= cut, ["open", "high", "low", "close"]] += 3.0
    mut = build.features_for(bm, gm)
    _same(full.loc[full.index < cut], mut.loc[mut.index < cut])


def test_events_do_not_use_future(gc_sample):
    g1, b = gc_sample
    f = build.features_for(b.copy(), g1)
    lv = {k: (f[f"lvl_{k}"].to_numpy(), s) for k, s in build.LEVEL_REFS.items()}
    ev = events.level_attempts(b, f["atr_prev"].to_numpy(), lv)
    cutpos = int(len(b) * 0.6)
    bt = data.finish(b.iloc[:cutpos].copy(), 5)
    ft = f.iloc[:cutpos]
    lvt = {k: (ft[f"lvl_{k}"].to_numpy(), s) for k, s in build.LEVEL_REFS.items()}
    evt = events.level_attempts(bt, ft["atr_prev"].to_numpy(), lvt)
    done = ev[ev["pos_confirm"] < cutpos - 1].drop(columns=["event_id"]).reset_index(drop=True)
    done_t = evt[evt["pos_confirm"] < cutpos - 1].drop(columns=["event_id"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(done, done_t)
    assert (ev["pos_decision"] >= ev["pos_attempt"]).all()


# ------------------------------------------------------------------ outcome correctness on a synthetic path
def test_outcomes_synthetic():
    idx = pd.date_range("2024-01-02 18:00", periods=30, freq="5min", tz=data.TZ)
    px = 100 + np.r_[np.zeros(5), np.arange(1, 26)]        # flat, then +1 per bar
    b = pd.DataFrame({"open": px, "high": px + 0.5, "low": px - 0.5, "close": px, "volume": 1.0}, index=idx)
    b = data.finish(b, 5)
    A = np.full(len(b), 2.0)
    o = outcomes.compute_outcomes(b, A, np.full(len(b), 1.0))
    t = 4                                                    # decision at close of bar 4, entry = open of bar 5 = 101
    assert o["entry"].iloc[t] == 101
    assert np.isclose(o["fwd_3"].iloc[t], (103 - 101) / 2)    # close of bar 7 = 103
    assert np.isclose(o["mfe_3"].iloc[t], (103.5 - 101) / 2)
    assert o["fp11_up"].iloc[t] == 1 and o["fp11_dn"].iloc[t] == -1


def test_level_attempt_resolution_synthetic():
    idx = pd.date_range("2024-01-02 18:00", periods=12, freq="5min", tz=data.TZ)
    h = np.array([99, 99, 101, 99.5, 99.5, 101, 102, 103, 104, 104, 104, 104], float)
    l = h - 1.5
    c = np.array([98.5, 98.5, 99.8, 99, 99, 100.6, 101.5, 102.5, 103, 103, 103, 103], float)
    b = data.finish(pd.DataFrame({"open": c, "high": h, "low": l, "close": c, "volume": 1.0}, index=idx), 5)
    lvl = np.full(12, 100.0)
    ev = events.level_attempts(b, np.full(12, 1.0), {"x": (lvl, "up")})
    assert ev["resolution"].tolist() == ["wick_sweep", "accepted"]
    assert ev["attempt_no"].tolist() == [1, 2]
    assert ev["pos_confirm"].tolist() == [2, 7]


def test_controls_causal():
    """Control eligibility of bar t must not depend on events after t."""
    from ci.controls import matched_controls
    n = 2000
    rng = np.random.default_rng(0)
    keys = pd.DataFrame({"slot30": rng.integers(0, 3, n), "vol_terc": rng.integers(0, 3, n), "h1_bias": np.zeros(n, int)})
    valid = np.ones(n, bool)
    ev = np.array([500, 1500])
    a = matched_controls(keys, ev, valid, n_per_event=200, exclude=3, seed=1)
    used = set(a["control_pos"])
    assert not ({500, 501, 502, 503, 1500, 1501, 1502, 1503} & used)
    # bars just BEFORE an event stay eligible (excluding them would condition on the future)
    big = matched_controls(keys, ev, valid, n_per_event=3000, exclude=3, seed=2)
    assert {497, 498, 499} & set(big["control_pos"])
