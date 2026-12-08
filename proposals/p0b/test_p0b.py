"""Tests for the P0b proposals, revision 2 - including every defect raised in the reviewer's Part-2 code review.
Run: python -m pytest proposals/p0b -q"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p0b  # noqa: E402

RNG = np.random.default_rng(0)


# ============================================================== 1 logit
def unpenalised_reference(y, X):
    """Independent unpenalised MLE: BFGS on the exact negative log-likelihood (NOT sklearn's regularised fit)."""
    nll = lambda b: -np.sum(y * (X @ b) - np.logaddexp(0, X @ b))
    grad = lambda b: -X.T @ (y - 1 / (1 + np.exp(-(X @ b))))
    return minimize(nll, np.zeros(X.shape[1]), jac=grad, method="BFGS", options={"gtol": 1e-10}).x


def test_logit_matches_unpenalised_reference():
    n = 5000
    X = np.c_[np.ones(n), RNG.normal(size=n), RNG.normal(size=n)]
    y = (RNG.random(n) < 1 / (1 + np.exp(-(X @ np.array([-0.3, 0.8, -0.5]))))).astype(float)
    r = p0b.logit_fit(y, X, RNG.integers(0, 300, n))
    assert r.status == "ok" and np.allclose(r.params, unpenalised_reference(y, X), atol=1e-5) and np.all(r.se > 0)


def test_logit_extreme_but_finite_predictor_is_ok():
    n = 4000
    x = RNG.normal(size=n) * 1000.0                        # large scale, finite MLE (slope 0.002)
    X = np.c_[np.ones(n), x]
    y = (RNG.random(n) < 1 / (1 + np.exp(-(0.1 + 0.002 * x)))).astype(float)
    r = p0b.logit_fit(y, X, RNG.integers(0, 200, n))
    assert r.status == "ok"
    assert np.allclose(r.params, unpenalised_reference(y, X), rtol=1e-4, atol=1e-7)


def test_logit_complete_separation():
    n = 2000; x = RNG.normal(size=n)
    r = p0b.logit_fit((x > 0).astype(float), np.c_[np.ones(n), x], RNG.integers(0, 200, n))
    assert r.status == "separation_detected" and r.params is None and r.t is None


def test_logit_quasi_separation():
    # x = -1 -> always 0, x = +1 -> always 1, x = 0 -> mixed: quasi-complete separation, the MLE does not exist
    x = np.repeat([-1.0, 0.0, 1.0], 400)
    y = np.r_[np.zeros(400), (RNG.random(400) < 0.5).astype(float), np.ones(400)]
    r = p0b.logit_fit(y, np.c_[np.ones(len(x)), x], RNG.integers(0, 100, len(x)))
    assert r.status in ("separation_detected",) and r.params is None


def test_logit_rank_deficient_names_columns():
    n = 1000; x = RNG.normal(size=n)
    r = p0b.logit_fit((RNG.random(n) < 0.5).astype(float), np.c_[np.ones(n), x, 2 * x], RNG.integers(0, 100, n),
                      names=["const", "x", "two_x"])
    assert r.status == "rank_deficient" and "'x'" in r.detail and "two_x" in r.detail


def test_logit_single_class_and_invalid_inputs():
    n = 500; X = np.c_[np.ones(n), RNG.normal(size=n)]; g = RNG.integers(0, 50, n)
    assert p0b.logit_fit(np.zeros(n), X, g).status == "single_class"
    assert p0b.logit_fit(np.array([]), np.empty((0, 2)), np.array([])).status == "invalid_input"
    assert p0b.logit_fit(np.r_[np.zeros(250), np.ones(250)], X, g[:10]).status == "invalid_input"
    Xn = X.copy(); Xn[3, 1] = np.nan
    assert p0b.logit_fit(np.r_[np.zeros(250), np.ones(250)], Xn, g).status == "invalid_input"
    assert p0b.logit_fit(np.r_[np.zeros(250), np.ones(250)], X, np.zeros(n)).status == "insufficient_clusters"


def test_logit_not_converged():
    n = 3000
    X = np.c_[np.ones(n), RNG.normal(size=n)]
    y = (RNG.random(n) < 1 / (1 + np.exp(-(X @ np.array([0.2, 1.5]))))).astype(float)
    r = p0b.logit_fit(y, X, RNG.integers(0, 100, n), max_iter=1)
    assert r.status == "not_converged" and r.params is None


def test_logit_failed_line_search_never_updates(monkeypatch):
    """Reviewer defect #1: a line search that finds no acceptable step must stop with a failure status."""
    calls = {"n": 0}
    real = p0b._logit_module._loglik

    def worse_after_start(y, eta):
        calls["n"] += 1
        return real(y, eta) if calls["n"] == 1 else -1e300      # every candidate is worse than the start
    monkeypatch.setattr(p0b._logit_module, "_loglik", worse_after_start)
    n = 1000; X = np.c_[np.ones(n), RNG.normal(size=n)]
    y = (RNG.random(n) < 0.5).astype(float)
    r = p0b.logit_fit(y, X, RNG.integers(0, 100, n))
    assert r.status == "line_search_failed" and r.params is None and r.iterations == 1


# ============================================================== 2 decide
def rec(**kw):
    base = dict(name="t", family="f", disc=dict(effect=0.2, t=4.0, n=500, p_adj=0.01), conf=dict(effect=0.15, t=2.5, n=300),
                cost=dict(config="GC/base", net_disc=0.05, net_conf=0.04, net2_conf=0.01),
                placebo=dict(passed=True), adversarial=dict(passed=True))
    base.update(kw)
    return p0b.TestRecord(**base)


@pytest.mark.parametrize("kw, rules, verdict, stage", [
    ({}, dict(directional=True, needs_placebo=True), "PASS", "complete"),
    (dict(disc=None), {}, "INVALID", "discovery"),
    (dict(disc=dict(effect=0.2, t=4.0, n=10, p_adj=0.01)), {}, "INCONCLUSIVE", "discovery"),
    (dict(disc=dict(effect=0.2, t=2.9, n=500, p_adj=0.01)), {}, "FAIL", "discovery"),
    (dict(disc=dict(effect=0.2, t=4.0, n=500, p_adj=0.2)), {}, "FAIL", "discovery"),
    (dict(disc=dict(effect=-0.2, t=-4.0, n=500, p_adj=0.01)), dict(sided="one"), "FAIL", "discovery"),
    (dict(disc=dict(effect=-0.2, t=-4.0, n=500, p_adj=0.01), conf=dict(effect=-0.1, t=-2.5, n=300)), dict(sided="two"), "PASS", "complete"),
    (dict(conf=None), {}, "INCONCLUSIVE", "confirmation"),
    (dict(conf=dict(effect=-0.1, t=-3.0, n=300)), {}, "FAIL", "confirmation"),
    (dict(conf=dict(effect=0.1, t=1.5, n=300)), {}, "FAIL", "confirmation"),
    (dict(conf=dict(effect=0.1, t=-2.5, n=300)), {}, "FAIL", "confirmation"),          # t and effect disagree
    (dict(cost=None), dict(directional=True), "INCONCLUSIVE", "cost"),
    (dict(cost=dict(config="MGC/base", net_disc=0.05, net_conf=0.04, net2_conf=-0.01)), dict(directional=True), "FAIL", "cost"),
    (dict(placebo=None), dict(needs_placebo=True), "INCONCLUSIVE", "placebo"),
    (dict(placebo=dict(passed=False, detail="same as fake levels")), dict(needs_placebo=True), "FAIL", "placebo"),
    (dict(adversarial=None), {}, "INCONCLUSIVE", "adversarial"),
    (dict(adversarial=dict(passed=False, detail="sign flips by year")), {}, "FAIL", "adversarial"),
    # malformed inputs (reviewer defect #2): INVALID, never an exception, never a pass
    (dict(conf=dict(effect=0.15, n=300)), {}, "INVALID", "confirmation"),
    (dict(conf=dict(effect=float("nan"), t=2.5, n=300)), {}, "INVALID", "confirmation"),
    (dict(disc=dict(effect=0.2, t=float("inf"), n=500, p_adj=0.01)), {}, "INVALID", "discovery"),
    (dict(disc=dict(effect=0.2, t=4.0, n=500, p_adj=1.5)), {}, "INVALID", "discovery"),
    (dict(disc=dict(effect=0.2, t=4.0, n=500.5, p_adj=0.01)), {}, "INVALID", "discovery"),
    (dict(disc=dict(effect=0.2, t=4.0, n=True, p_adj=0.01)), {}, "INVALID", "discovery"),
    ({}, dict(sided="three"), "INVALID", "rules"),
    (dict(cost=dict(config="GC/base", net_disc=float("nan"), net_conf=0.04, net2_conf=0.01)), dict(directional=True), "INVALID", "cost"),
    (dict(cost=dict(net_disc=0.05, net_conf=0.04, net2_conf=0.01)), dict(directional=True), "INVALID", "cost"),
    (dict(placebo=dict(passed="yes")), dict(needs_placebo=True), "INVALID", "placebo"),
    (dict(adversarial=["passed"]), {}, "INVALID", "adversarial"),
])
def test_decide_truth_table(kw, rules, verdict, stage):
    d = p0b.decide(rec(**kw), p0b.Rules(**rules))
    assert (d["verdict"], d["stage"]) == (verdict, stage)
    assert d["rules_version"] == "prereg-2026-12-02-v1" and "statistics" in d


def test_decide_robustness_is_reported_not_gated():
    d = p0b.decide(rec(rob=dict(effect=-0.3, t=-4.0, n=200)), p0b.Rules())
    assert d["verdict"] == "PASS" and d["statistics"]["rob"]["t"] == -4.0


# ============================================================== 3 ATR
def test_wilder_atr_hand_computed():
    h = np.array([10, 11, 12, 11.5, 12.5, 13.0]); l = np.array([9, 10, 10.5, 10.5, 11.5, 12.0]); c = np.array([9.5, 10.5, 11.5, 11, 12, 12.5])
    a = p0b.wilder_atr(h, l, c, n=3)
    tr = [1.0, max(1, abs(11 - 9.5), abs(10 - 9.5)), max(1.5, abs(12 - 10.5), abs(10.5 - 10.5))]
    assert np.isnan(a[:2]).all() and np.isclose(a[2], np.mean(tr))
    tr3 = max(1.0, abs(11.5 - 11.5), abs(10.5 - 11.5))
    assert np.isclose(a[3], a[2] + (tr3 - a[2]) / 3)


# ============================================================== 4 paths
def make_rows(parents):
    """parents: list of (utc_start, present_minute_offsets). Returns 1m frame (NY tz) and per-row parent keys."""
    idx, keys, px = [], [], []
    for start, mins in parents:
        t0 = pd.Timestamp(start, tz="UTC")
        for m in mins:
            idx.append(t0 + pd.Timedelta(minutes=m)); keys.append(t0.value); px.append(100 + m + 10 * len(keys) % 3)
    px = np.array(px, float)
    df = pd.DataFrame({"open": px, "high": px + 0.4, "low": px - 0.2, "close": px + 0.3},
                      index=pd.DatetimeIndex(idx).tz_convert("America/New_York"))
    return df, np.array(keys, dtype=np.int64)


def test_paths_many_parents_and_minute_offsets():
    df, key = make_rows([("2024-05-14 14:00", [0, 1, 2, 3, 4]), ("2024-05-14 14:05", [0, 1, 3, 4])])
    r = p0b.path_features_v2(df, key, 5)
    a, b = r.iloc[0], r.iloc[1]
    assert a["p_valid"] and a["p_coverage"] == 1.0
    assert not b["p_valid"] and b["p_coverage"] == 0.8 and b["p_missing_minutes"] == "2" and np.isnan(b["p_t_high"])


def test_paths_row_order_does_not_matter():
    """Reviewer defect #3: rows out of chronological order must give identical features."""
    df, key = make_rows([("2024-05-14 14:00", [0, 1, 2, 3, 4]), ("2024-05-14 14:05", [0, 1, 2, 3, 4])])
    base = p0b.path_features_v2(df, key, 5)
    perm = RNG.permutation(len(df))
    shuffled = p0b.path_features_v2(df.iloc[perm], key[perm], 5)
    pd.testing.assert_frame_equal(base, shuffled)


def test_paths_duplicate_minute_invalidates():
    df, key = make_rows([("2024-05-14 14:00", [0, 1, 2, 2, 3, 4])])
    r = p0b.path_features_v2(df, key, 5).iloc[0]
    assert r["p_duplicates"] == 1 and not r["p_valid"] and np.isnan(r["p_eff"])


def test_paths_reject_rows_outside_parent_and_bad_keys():
    df, key = make_rows([("2024-05-14 14:00", [0, 1, 2, 3, 4, 5])])
    with pytest.raises(ValueError):
        p0b.path_features_v2(df, key, 5)
    df2, key2 = make_rows([("2024-05-14 14:00", [0, 1, 2, 3, 4])])
    with pytest.raises(ValueError):
        p0b.path_features_v2(df2, key2[:3], 5)


# ============================================================== 5 control diagnostics
def test_control_diagnostics_values_and_labels():
    tday = np.repeat(np.arange(10), 100)
    d = p0b.control_diagnostics(np.array([5, 8, 50, 300, 305]), np.array([20, 20, 9, 400, 401, 402]), tday, window=10)
    assert d["events"] == 5 and d["unique_controls"] == 5 and d["reuse_max"] == 2
    assert d["consecutive_gap_overlap_rate"] == 0.5 and "event_overlap_rate" not in d
    assert d["control_in_event_window_rate"] == pytest.approx(1 / 6)
    assert d["greedy_nonoverlap_events"] == 3 and "effective_events_nonoverlap" not in d


def test_control_diagnostics_edge_cases():
    tday = np.repeat(np.arange(3), 50)
    assert p0b.control_diagnostics(np.array([], int), np.array([1, 2]), tday)["warnings"] == ["no events"]
    assert "no control draws" in p0b.control_diagnostics(np.array([10]), np.array([], int), tday)["warnings"]
    assert any("fewer than two" in w for w in p0b.control_diagnostics(np.array([10, 30]), np.array([60]), tday)["warnings"])
    assert p0b.control_diagnostics(np.array([145]), np.array([5]), tday)["events_window_truncated_at_end"] == 1
    with pytest.raises(ValueError):
        p0b.control_diagnostics(np.array([500]), np.array([1]), tday)


# ============================================================== 6 block bootstrap
def test_block_bootstrap_dependence_and_specification():
    tday = np.repeat(np.arange(301), 20)                       # odd number of days: last 2-day block is truncated
    shock = np.repeat(RNG.normal(0, 1, 301), 20)
    shock2 = shock + np.r_[shock[20:], np.zeros(20)]          # dependence across consecutive days
    diff = 0.1 + shock2 + RNG.normal(0, 1, len(tday))
    one = p0b.block_bootstrap(diff, tday, block_days=1, reps=800)
    two = p0b.block_bootstrap(diff, tday, block_days=2, reps=800)
    naive = diff.std(ddof=1) / np.sqrt(len(diff))
    assert one["status"] == two["status"] == "ok" and one["days"] == two["days"] == 301
    assert one["se_boot"] > 3 * naive
    assert two["se_boot"] > one["se_boot"]                    # cross-day dependence widens the 2-day block SE
    assert two["weighting"] == "observation" and two["ci95"][0] < two["mean"] < two["ci95"][1]


def test_block_bootstrap_too_few_days():
    assert p0b.block_bootstrap(np.ones(10), np.repeat([1, 2, 3], [4, 3, 3]), block_days=2)["status"] == "too_few_days"
    assert p0b.block_bootstrap(np.full(5, np.nan), np.arange(5))["status"] == "no_data"


# ============================================================== integration review additions (logit)
def test_logit_missing_cluster_ids_rejected():
    n = 400; X = np.c_[np.ones(n), RNG.normal(size=n)]; y = (RNG.random(n) < 0.5).astype(float)
    g = RNG.integers(0, 40, n).astype(object); g[7] = None
    assert p0b.logit_fit(y, X, g).status == "invalid_input"
    g2 = RNG.integers(0, 40, n).astype(float); g2[3] = np.nan
    assert p0b.logit_fit(y, X, g2).status == "invalid_input"


def test_logit_highly_imbalanced_outcome():
    n = 20000; x = RNG.normal(size=n); X = np.c_[np.ones(n), x]
    y = (RNG.random(n) < 1 / (1 + np.exp(-(-4.6 + 0.5 * x)))).astype(float)   # ~1 % ones
    r = p0b.logit_fit(y, X, RNG.integers(0, 500, n))
    assert r.status == "ok" and np.allclose(r.params, unpenalised_reference(y, X), atol=1e-4)


def test_logit_near_collinear_never_crashes_or_lies():
    n = 3000; x = RNG.normal(size=n); X = np.c_[np.ones(n), x, x + 1e-9 * RNG.normal(size=n)]
    r = p0b.logit_fit((RNG.random(n) < 0.5).astype(float), X, RNG.integers(0, 100, n))
    assert r.status in ("rank_deficient", "singular_hessian", "invalid_covariance", "not_converged", "line_search_failed", "ok")
    if r.status == "ok":
        assert np.all(np.isfinite(r.se))


def test_logit_few_clusters_flagged():
    n = 1000; X = np.c_[np.ones(n), RNG.normal(size=n)]
    y = (RNG.random(n) < 1 / (1 + np.exp(-X[:, 1]))).astype(float)
    r = p0b.logit_fit(y, X, RNG.integers(0, 3, n))
    assert r.status == "ok" and "few clusters" in r.detail


def test_logit_extreme_magnitudes_no_overflow():
    n = 2000; X = np.c_[np.ones(n), RNG.normal(size=n) * 1e6]
    y = (RNG.random(n) < 0.5).astype(float)
    with np.errstate(all="raise"):
        try:
            r = p0b.logit_fit(y, X, RNG.integers(0, 100, n))
        except FloatingPointError as e:                    # an overflow inside the fit is a failure of this test
            raise AssertionError(f"floating point error: {e}")
    assert r.status in ("ok", "not_converged", "line_search_failed")
