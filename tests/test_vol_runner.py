"""The volatility runner is orchestration only: it must pass data unchanged into the frozen ci.volspec functions."""
import importlib.util
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import volspec as v  # noqa: E402

spec = importlib.util.spec_from_file_location("vol_runner", ROOT / "experiments/vol_runner.py")
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)


def synth(n=3000, seed=0, gc=False):
    rng = np.random.default_rng(seed)
    step = 5 * 60_000_000_000
    t0 = np.datetime64("2019-06-03T22:00").astype("datetime64[ns]").astype(np.int64)
    open_ns = t0 + np.arange(n, dtype=np.int64) * step
    open_ns[1500:] += 3 * step                               # a hole
    c = 1500 + np.cumsum(rng.normal(0, 1, n)); h = c + rng.uniform(.1, 2, n); l = c - rng.uniform(.1, 2, n)
    local = (open_ns // 60_000_000_000) - 4 * 60 + 6 * 60    # crude NY local + 6h minutes, for synthetic keys only
    tday = (np.datetime64("1970-01-01") + (local // 1440).astype("timedelta64[D]")).astype("datetime64[D]")
    mtd = (local % 1440).astype(int)
    comp = rng.random(n) > 0.02
    per = np.where(np.arange(n) < 2000, "DISC", "CONF")
    return dict(ds="synthetic", inst="XAUUSD_CFD", minutes=5, is_gc=gc, high=h, low=l, close=c, open_ns=open_ns, tday=tday,
                mtd=mtd, slot=mtd // 5, complete=comp, dst_dup=np.zeros(n, bool), seas=rng.uniform(1, 3, n), period=per,
                roll_ns=np.array([open_ns[2500] + step // 2]) if gc else np.array([], np.int64),
                unknown_day=np.zeros(n, bool))


@pytest.mark.parametrize("gc", [False, True])
def test_prepare_equals_direct_frozen_calls(gc):
    a = synth(gc=gc)
    P = R.prepare(a, 10)
    rng, ok = v.target(a["high"], a["low"], a["open_ns"], a["complete"], a["period"], 5, 10, a["roll_ns"],
                       a["unknown_day"] if gc else None)
    np.testing.assert_array_equal(np.nan_to_num(P["rng"], nan=-1), np.nan_to_num(rng, nan=-1))
    F = v.features(a["high"], a["low"], a["close"], a["seas"], a["mtd"], 5)
    for k in ("f_spd", "f_act_lag", "f_atr_lag", "f_har_a", "f_har_b", "f_har_c"):
        np.testing.assert_array_equal(np.nan_to_num(P["F"][k], nan=-9), np.nan_to_num(F[k], nan=-9))
    allfin = v.common_rows(*P["X"].values(), P["y"])
    np.testing.assert_array_equal(P["elig"], v.eligible_rows(a["complete"], ok, allfin, v.warmup_mask(a["tday"]), a["dst_dup"]))
    # reasons are a partition-compatible description of eligibility
    any_fail = np.zeros(len(a["high"]), bool)
    for m in P["reasons"].values():
        any_fail |= m
    np.testing.assert_array_equal(~any_fail, P["elig"])


def test_target_sub_reasons_detect_hole_and_roll():
    a = synth(gc=True)
    P = R.prepare(a, 10)
    assert P["target_sub"]["missing_bar_or_end_of_data"][1490:1500].all()
    assert P["target_sub"]["gc_roll"][2490:2501].any()
    assert P["target_sub"]["period_purge"][1990:2000].all()


def test_floor_diagnostics_restore_floor_and_match_frozen_report():
    a = synth()
    P = R.prepare(a, 10)
    rows = R.floor_rows(a, P, np.ones(len(a["high"]), bool), P["elig"], 10)
    assert v.FLOOR == 0.02
    spd = [r for r in rows if r["variable"] == "f_spd" and r["rows"] == "candidate"][0]
    direct = v.floor_report((a["high"] - a["low"]) / a["seas"])          # test-side reference only
    assert spd["n"] == direct["n"] and spd["below"] == pytest.approx(direct["below"])


def test_vp_mode_is_gated():
    if R.GATE.exists():
        pytest.skip("gate approved")
    with pytest.raises(PermissionError):
        R.run_vp()


def test_runner_contains_no_formulas():
    src = (ROOT / "experiments/vol_runner.py").read_text()
    code = "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
    code = re.sub(r'""".*?"""', "", code, flags=re.S)
    for pat in (r"np\.log\(", r"np\.maximum\(", r"high\"\]\s*-\s*a\[\"low", r"\*\*\s*2", r"np\.median\(", r"lstsq", r"quantile"):
        assert not re.search(pat, code), pat
    assert code.count("np.exp(") <= 2          # only the documented inverse-log in floor_rows
