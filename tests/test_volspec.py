"""Software tests for the volatility study spec (vol-spec-v2). Synthetic data only; no market data is analysed."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import volspec as v  # noqa: E402

STEP = 5 * 60_000_000_000


def bars(n=400, seed=0, gaps=()):
    rng = np.random.default_rng(seed)
    t = np.arange(n, dtype=np.int64) * STEP
    for g in gaps:
        t[g:] += STEP                    # one missing bar before row g
    c = 2000 + np.cumsum(rng.normal(0, 1, n))
    h = c + rng.uniform(0.1, 2, n); l = c - rng.uniform(0.1, 2, n)
    return t, h, l, c


# ---------------------------------------------------------------- target definition
def test_target_is_high_low_envelope_of_window():
    t, h, l, c = bars()
    rng, ok = v.target(h, l, t, np.ones(len(h), bool), np.array(["DISC"] * len(h)), 5, 10)
    for i in (0, 37, 200):
        assert ok[i]
        assert rng[i] == pytest.approx(h[i + 1:i + 11].max() - l[i + 1:i + 11].min())
        assert rng[i] != pytest.approx((h - l)[i + 1:i + 11].sum())          # not a sum of bar ranges


def test_target_window_excludes_bar_t():
    t, h, l, c = bars()
    h2 = h.copy(); h2[50] += 1000
    r1, _ = v.target(h, l, t, np.ones(len(h), bool), np.array(["D"] * len(h)), 5, 10)
    r2, _ = v.target(h2, l, t, np.ones(len(h), bool), np.array(["D"] * len(h)), 5, 10)
    assert r1[50] == r2[50] and r2[49] > r1[49]


def test_missing_bar_inside_window_invalidates():
    t, h, l, c = bars(gaps=(100,))
    _, ok = v.target(h, l, t, np.ones(len(h), bool), np.array(["D"] * len(h)), 5, 10)
    assert not ok[90:100].any() and ok[89] and ok[100]


def test_incomplete_bar_invalidates_windows_containing_it():
    t, h, l, c = bars()
    comp = np.ones(len(h), bool); comp[60] = False
    _, ok = v.target(h, l, t, comp, np.array(["D"] * len(h)), 5, 10)
    assert not ok[50:61].any() and ok[49] and ok[61]


def test_split_boundary_purge():
    t, h, l, c = bars()
    per = np.array(["DISC"] * 200 + ["CONF"] * 200)
    _, ok = v.target(h, l, t, np.ones(400, bool), per, 5, 10)
    assert not ok[190:200].any() and ok[189] and ok[200]


def test_roll_inside_window_invalidates():
    t, h, l, c = bars()
    _, ok = v.target(h, l, t, np.ones(400, bool), np.array(["D"] * 400), 5, 10, roll_ns=[t[120] + STEP // 2])
    assert not ok[110:121].any() and ok[109] and ok[121]    # windows t+1..t+10 containing bar 120, and t=120 itself


def test_unknown_calendar_day_invalidates():
    t, h, l, c = bars()
    u = np.zeros(400, bool); u[300] = True
    _, ok = v.target(h, l, t, np.ones(400, bool), np.array(["D"] * 400), 5, 10, unknown_day=u)
    assert not ok[290:301].any() and ok[289] and ok[301]


def test_last_H_rows_invalid():
    t, h, l, c = bars()
    _, ok = v.target(h, l, t, np.ones(400, bool), np.array(["D"] * 400), 5, 10)
    assert not ok[-10:].any()


def test_y_target_formula_and_floor():
    assert v.y_target(np.array([20.0]), np.array([2.0]), 10)[0] == pytest.approx(0.0)
    assert v.y_target(np.array([0.0]), np.array([2.0]), 10)[0] == pytest.approx(np.log(0.02))


# ---------------------------------------------------------------- leakage
def test_predictors_do_not_change_when_future_changes():
    t, h, l, c = bars()
    seas = np.full(400, 2.0); mtd = (np.arange(400) * 5) % 1440
    F1 = v.features(h, l, c, seas, mtd, 5)
    h2, l2, c2 = h.copy(), l.copy(), c.copy()
    h2[301:] += 500; l2[301:] -= 500; c2[301:] += 300
    F2 = v.features(h2, l2, c2, seas, mtd, 5)
    for k in ("f_spd", "f_act_lag", "f_atr_lag", "f_har_a", "f_har_b", "f_har_c"):
        np.testing.assert_array_equal(F1[k][:301], F2[k][:301])


def test_lagged_predictors_exclude_current_bar():
    t, h, l, c = bars()
    seas = np.full(400, 2.0); mtd = np.zeros(400, int)
    F1 = v.features(h, l, c, seas, mtd, 5)
    h2 = h.copy(); h2[350] += 50
    F2 = v.features(h2, l, c, seas, mtd, 5)
    for k in ("f_act_lag", "f_atr_lag", "f_har_a", "f_har_b", "f_har_c"):
        assert F1[k][350] == F2[k][350], k
    assert F1["f_spd"][350] != F2["f_spd"][350]


def test_seasonal_uses_only_earlier_days():
    from ci.anatomy import seasonal_stats
    days = np.repeat(np.arange(30), 4); slot = np.tile(np.arange(4), 30)
    vals = np.random.default_rng(1).uniform(1, 2, 120)
    m1, _ = seasonal_stats(vals, days, slot)
    vals2 = vals.copy(); vals2[days >= 25] *= 100
    m2, _ = seasonal_stats(vals2, days, slot)
    np.testing.assert_array_equal(m1[days <= 25], m2[days <= 25])


def test_slot_means_fit_only_on_fit_rows():
    y = np.arange(8, dtype=float); slot = np.array([0, 1, 0, 1, 0, 1, 0, 1]); fit = np.array([1, 1, 1, 1, 0, 0, 0, 0], bool)
    m = v.slot_means(y, slot, fit)
    assert m[0] == 1.0 and m[1] == 2.0 and m[6] == 1.0


def test_model_fitting_uses_fit_rows_only():
    rng = np.random.default_rng(3); X = np.c_[np.ones(100), rng.normal(size=100)]; y = X[:, 1] * 2
    fit = np.arange(100) < 50
    y2 = y.copy(); y2[50:] = 999
    p1, b1 = v.fit_predict(X, y, fit, np.ones(100, bool)); p2, b2 = v.fit_predict(X, y2, fit, np.ones(100, bool))
    np.testing.assert_allclose(b1, b2)


# ---------------------------------------------------------------- identities that drove the v2 model membership
def test_f_rng_equals_f_spd_minus_f_atr_lag():
    t, h, l, c = bars()
    seas = np.full(400, 2.0); mtd = np.zeros(400, int)
    F = v.features(h, l, c, seas, mtd, 5)
    ok = np.isfinite(F["f_rng"]) & np.isfinite(F["f_atr_lag"])
    np.testing.assert_allclose(F["f_rng"][ok], F["f_spd"][ok] - F["f_atr_lag"][ok], atol=1e-12)


def test_v1_b1_with_f_rng_would_make_s1_identical():
    """Draft v1 B1 (with f_rng and f_atr_lag) spans f_spd exactly -> S1 adds nothing: zero MSE gain by construction."""
    t, h, l, c = bars(n=600)
    seas = np.random.default_rng(5).uniform(1, 3, 600); mtd = np.zeros(600, int)
    F = v.features(h, l, c, seas, mtd, 5)
    y = np.random.default_rng(6).normal(size=600)
    X_b = np.c_[np.ones(600), F["f_rng"], F["f_atr_lag"]]; X_s = np.c_[X_b, F["f_spd"]]
    m = v.common_rows(X_s, y); fit = m.copy()
    pb, _ = v.fit_predict(X_b[m], y[m], fit[m], np.ones(m.sum(), bool)); ps, _ = v.fit_predict(X_s[m], y[m], fit[m], np.ones(m.sum(), bool))
    assert abs(v.mse_gain(y[m], pb, ps)[0]) < 1e-10


def test_har_a_is_previous_bar_not_current_speed():
    t, h, l, c = bars()
    seas = np.full(400, 2.0); F = v.features(h, l, c, seas, np.zeros(400, int), 5)
    np.testing.assert_allclose(F["f_har_a"][1:], F["f_spd"][:-1], atol=1e-12)


def test_model_membership_matches_json_and_only_candidates_have_speed():
    spec = json.loads((ROOT / "experiments/vol_spec_v2.json").read_text())
    assert spec["models"] == v.MODELS
    assert [m for m, f in v.MODELS.items() if "f_spd" in f] == ["S1", "S2"]
    assert v.MODELS["S1"] == v.MODELS["B1"] + ["f_spd"] and v.MODELS["S2"] == v.MODELS["B2"] + ["f_spd"]
    assert not any("f_rng" in f for f in v.MODELS.values())


def test_tod_dummies_have_reference_levels():
    X = v.tod_dummies(np.array(["other", "asia"]), np.array([0, 3]))
    assert X[0].sum() == 0 and X[1].sum() == 2


def test_minutes_to_open_bucket():
    assert list(v.minutes_to_open_bucket(np.array([0, 450, 479, 480, 1020, 1439]))) == [0, 1, 0, 0, 14, 0]


# ---------------------------------------------------------------- statistics, multiplicity, subgroup rules
def test_mse_gain_sign_and_relative():
    y = np.zeros(4); g, ri = v.mse_gain(y, np.ones(4), np.full(4, 0.5))
    assert g == pytest.approx(0.75) and ri == pytest.approx(0.75)


def test_nmae_reduction_positive_when_candidate_closer():
    rng_true = np.full(5, 10.0); seas = np.ones(5)
    nr = v.nmae_reduction(rng_true, np.log(np.full(5, 0.5)), np.log(np.full(5, 0.9)), seas, 10, 10.0)
    assert nr == pytest.approx(0.4)



def test_bh_family_of_two():
    assert list(v.bh([0.01, 0.2])) == [True, False]
    assert list(v.bh([0.04, 0.09])) == [True, True]
    assert list(v.bh([0.06, 0.2])) == [False, False]



def test_bonferroni_levels():
    assert v.bonferroni_level(8) == pytest.approx(1 - 0.05 / 8) and v.bonferroni_level(6) == pytest.approx(1 - 0.05 / 6)


def test_underpowered_subgroup_is_inconclusive_never_pass():
    assert v.subgroup_cell(1999, 500, (0.1, 0.2)) == "INCONCLUSIVE"
    assert v.subgroup_cell(5000, 99, (0.1, 0.2)) == "INCONCLUSIVE"
    assert v.subgroup_item(["OK", "INCONCLUSIVE"]) == "INCONCLUSIVE"
    assert v.subgroup_item(["OK", "HARM", "INCONCLUSIVE"]) == "FAIL"
    assert v.subgroup_cell(5000, 500, (-0.3, -0.01)) == "HARM"


def test_tier3_cannot_rescue_failed_primary():
    assert v.overall("FAIL", "PASS", {"VP-4": "PASS", "VP-5": "PASS", "VP-6": "PASS"}).startswith("NOT VALIDATED")
    assert v.overall("PASS", "FAIL", {"VP-5": "FAIL"}) == "PRIMARY PASS, ROBUSTNESS FAILED"
    assert v.overall("PASS", "FAIL", {"VP-5": "INCONCLUSIVE"}) == "PRIMARY PASS, ROBUSTNESS INCOMPLETE"
    assert v.overall("PASS", "PASS", {"VP-5": "PASS"}).startswith("VALIDATED")


def test_forward_precision_rule():
    assert v.forward_precision_rule(60, 0.001, 0.0, 60) == "NOT_ELIGIBLE"
    assert v.forward_precision_rule(59, 0.001, 0.004, 60) == "WAIT"
    assert v.forward_precision_rule(60, 0.003, 0.004, 60) == "EVALUATE"
    assert v.forward_precision_rule(60, 0.005, 0.004, 60) == "EXTEND"
    assert v.forward_precision_rule(120, 0.005, 0.004, 120) == "INCONCLUSIVE"
    with pytest.raises(ValueError):
        v.forward_precision_rule(90, 0.001, 0.004, 90)


def test_json_constants_match_code():
    spec = json.loads((ROOT / "experiments/vol_spec_v2.json").read_text())
    assert spec["target"]["horizons_rows"] == list(v.HORIZONS) and spec["target"]["primary_H"] == v.PRIMARY_H
    assert spec["families"]["primary"]["size"] == 2
    assert spec["families"]["VP-5"]["min_per_cell"] == {"rows": v.SUBGROUP_MIN_ROWS, "trading_days": v.SUBGROUP_MIN_DAYS}
    assert str(v.SEED) in spec["statistics"]["ci"]


def test_warmup_excludes_first_20_trading_days():
    tday = np.repeat(np.arange(25), 3)
    m = v.warmup_mask(tday)
    assert not m[:60].any() and m[60:].all()



# ---------------------------------------------------------------- v2.1 rules (7C review)
import pandas as pd  # noqa: E402


def _sessions(n):
    return np.arange(np.datetime64("2021-01-04"), np.datetime64("2021-01-04") + n).astype("datetime64[D]")


def test_moving_blocks_are_consecutive_and_wrap():
    ix = v.moving_block_indices(10, 5, np.random.default_rng(0))
    assert len(ix) == 10
    for b in range(2):
        blk = ix[b * 5:(b + 1) * 5]
        assert all((blk[i + 1] - blk[i]) % 10 == 1 for i in range(4))


def test_paired_inference_detects_clear_gain_under_all_block_lengths():
    rng = np.random.default_rng(0); sess = _sessions(300)
    day = np.repeat(sess, 20); y = rng.normal(size=len(day))
    pc = y + rng.normal(0, 0.5, len(y)); pb = y + rng.normal(0, 1.0, len(y))
    r = v.paired_inference(y, pb, pc, day, sess, reps=300)
    assert r["G"] > 0 and r["ci_lower_min"] > 0 and r["p_max"] < 0.01
    assert set(r["per_L"]) == set(v.BLOCK_LENGTHS)
    assert r["halfwidth_max"] == max(x["halfwidth"] for x in r["per_L"].values())


def test_paired_inference_identical_predictions_give_zero_and_p1():
    sess = _sessions(50); day = np.repeat(sess, 10); y = np.random.default_rng(1).normal(size=500); p = np.zeros(500)
    r = v.paired_inference(y, p, p, day, sess, reps=100)
    assert r["G"] == 0 and r["p_max"] == 1.0


def test_paired_inference_is_deterministic_and_rejects_off_calendar_days():
    sess = _sessions(60); day = np.repeat(sess, 5); rng = np.random.default_rng(2); y = rng.normal(size=300)
    a = v.paired_inference(y, y * 0, y * 0.5, day, sess, reps=100); b = v.paired_inference(y, y * 0, y * 0.5, day, sess, reps=100)
    assert a["per_L"] == b["per_L"]
    with pytest.raises(ValueError):
        v.paired_inference(y, y * 0, y * 0.5, day, sess[:-3], reps=10)


def test_empty_scheduled_sessions_stay_in_sequence():
    sess = _sessions(80); keep = np.r_[np.arange(0, 40), np.arange(50, 80)]   # 10 sessions with no rows
    day = np.repeat(sess[keep], 5); rng = np.random.default_rng(3); y = rng.normal(size=len(day))
    r = v.paired_inference(y, y * 0, y * 0.9, day, sess, reps=100)
    assert r["n_days"] == 70 and np.isfinite(r["ci_lower_min"])


def _res(p, lo, n=5000, d=200, status="OK"):
    return dict(p_max=p, ci_lower_min=lo, n_rows=n, n_days=d, status=status)


def test_primary_decision_bh_within_each_period_and_both_periods_required():
    res = {"VP-1": {"CONF": _res(0.01, 0.1), "ROB": _res(0.01, 0.1)}, "VP-2": {"CONF": _res(0.30, 0.1), "ROB": _res(0.01, 0.1)}}
    verdict, bh_ok = v.primary_decision(res)
    assert verdict == {"VP-1": "PASS", "VP-2": "FAIL"}
    res["VP-1"]["ROB"] = _res(0.01, -0.01)
    assert v.primary_decision(res)[0]["VP-1"] == "FAIL"
    res["VP-1"]["ROB"] = _res(0.01, 0.1, n=100)
    assert v.primary_decision(res)[0]["VP-1"] == "INCONCLUSIVE"



def test_eligible_rows_excludes_repeated_dst_hour():
    m = v.eligible_rows([1, 1, 1], [1, 1, 1], [1, 1, 1], [1, 1, 1], [0, 1, 0])
    assert list(m) == [True, False, True]


def test_canonical_time_keys_are_new_york_wall_clock_across_dst():
    from ci.data import tday_keys
    idx = pd.DatetimeIndex(["2024-01-10 18:00", "2024-07-10 18:00", "2024-07-11 08:00"]).tz_localize(v.CANONICAL_TZ)
    td, mtd = tday_keys(idx)
    assert list(mtd) == [0, 0, 840]
    assert str(td[0]) == "2024-01-11" and str(td[1]) == "2024-07-11"


def test_fall_back_repeated_hour_is_flagged_and_incomplete():
    from ci.data import finish
    utc = pd.date_range("2024-11-03 04:30", "2024-11-03 07:00", freq="30min", tz="UTC")   # covers 01:xx EDT and EST
    b = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0}, index=utc.tz_convert(v.CANONICAL_TZ))
    b = finish(b, 30)
    assert b["dst_dup"].sum() == 2 and not b.loc[b["dst_dup"], "complete"].any()


def test_forward_rule_uses_same_units_as_dev_gain():
    """dev_gain and the forward half-width are both absolute MSE gains of y_10 (squared-log units) from paired_inference."""
    sess = _sessions(60); day = np.repeat(sess, 10); rng = np.random.default_rng(4); y = rng.normal(size=600)
    fwd = v.paired_inference(y, y * 0, y * 0.5, day, sess, reps=200)
    dev_gain = fwd["G"]                                  # same estimator; units identical by construction
    assert v.forward_precision_rule(60, fwd["halfwidth_max"], dev_gain, 60) in ("EVALUATE", "EXTEND")


# ---------------------------------------------------------------- v2.2: valid null test (7D review)
def _sim(n_sess=120, rows=24, effect=0.0, seed=0, overlap=10, rho=0.6, sess_sd=0.5, unequal=False, empty=0):
    """Dependent synthetic loss differentials: AR(1) noise running continuously ACROSS sessions, a moving average of
    `overlap` rows (mimics overlapping target windows), a random per-session level, true mean = effect."""
    rng = np.random.default_rng(seed)
    sess = _sessions(n_sess)
    counts = rng.integers(rows // 3, rows * 2, n_sess) if unequal else np.full(n_sess, rows)
    if empty:
        counts[rng.choice(n_sess, empty, replace=False)] = 0
    n = counts.sum()
    e = np.empty(n); e[0] = rng.normal()
    z = rng.normal(size=n)
    for i in range(1, n):
        e[i] = rho * e[i - 1] + z[i]
    e = np.convolve(e, np.ones(overlap) / overlap, mode="same")
    day = np.repeat(sess, counts)
    lvl = np.repeat(rng.normal(0, sess_sd, n_sess), counts)
    d = effect + e + lvl                      # POPULATION mean = effect; the sample mean varies (null true in the DGP,
                                              # not forced on the sample - forcing it made p = 1 by construction)
    # encode d as a paired comparison: base pred 0, cand pred c with (y-0)^2 - (y-c)^2 = d: c = y - sqrt(y^2 - d)
    y = np.full(n, 20.0)
    assert (y ** 2 - d > 0).all()
    pc = y - np.sqrt(y ** 2 - d)
    return y, np.zeros(n), pc, day, sess


def test_centered_p_basics():
    assert v.centered_p(np.array([0.0, 0.0]), 0.0) == 1.0                         # identical predictions
    assert v.centered_p(np.r_[np.full(99, 1.0)], 1.0) == pytest.approx(1 / 100)    # all deviations 0 < |G|
    assert v.centered_p(np.array([np.nan]), 1.0) != v.centered_p(np.array([np.nan]), 1.0)   # NaN when no valid reps
    assert v.centered_p(np.r_[np.full(10, 5.0), -5.0], 0.0) == 1.0                # capped at 1


def test_positive_effect_detected_negative_effect_signed():
    pos = v.paired_inference(*_sim(effect=0.6, seed=1), reps=199)
    neg = v.paired_inference(*_sim(effect=-0.6, seed=2), reps=199)
    assert pos["G"] > 0 and pos["ci_lower_min"] > 0 and pos["p_max"] <= 0.05
    assert neg["G"] < 0 and max(x["ci"][1] for x in neg["per_L"].values()) < 0 and neg["p_max"] <= 0.05
    verdict, _ = v.primary_decision({"VP-1": {"CONF": neg, "ROB": neg}, "VP-2": {"CONF": pos, "ROB": pos}})
    assert verdict["VP-1"] in ("FAIL", "INCONCLUSIVE") and verdict["VP-1"] != "PASS"


def test_null_false_positive_rate_under_dependent_overlapping_data():
    """Exact-null dependent data (cross-session AR, overlapping windows, session levels): rejection rate at 5% stays
    near 5% for the conservative decision p (max over L). 120 simulated datasets; generous bound for MC error."""
    rej = 0
    for k in range(120):
        r = v.paired_inference(*_sim(effect=0.0, seed=100 + k, unequal=(k % 2 == 0)), reps=199)
        rej += r["p_max"] <= 0.05
    assert rej / 120 <= 0.10


def test_unequal_counts_and_empty_sessions_are_handled():
    r = v.paired_inference(*_sim(effect=0.3, seed=7, unequal=True, empty=10), reps=199)
    assert r["status"] == "OK" and r["n_days"] == 110 and r["n_sessions"] == 120


def test_invalid_replicates_counted_and_flag_invalid():
    sess = _sessions(60)
    day = np.repeat(sess[:1], 30)                        # only one session has rows -> most replicates empty
    y = np.random.default_rng(0).normal(size=30)
    r = v.paired_inference(y, y * 0, y * 0.5, day, sess, reps=200)
    assert r["status"] == "INVALID" and r["per_L"][1]["invalid_replicates"] > 0
    verdict, _ = v.primary_decision({"VP-1": {"CONF": r, "ROB": r}, "VP-2": {"CONF": r, "ROB": r}})
    assert verdict["VP-1"] == "INVALID"


def test_basic_ci_inverts_centred_test():
    r = v.paired_inference(*_sim(effect=0.6, seed=3), reps=199)
    for x in r["per_L"].values():
        lo, hi = x["boot"]["ci_basic"]; plo, phi = x["boot"]["ci_percentile"]
        assert lo == pytest.approx(2 * r["G"] - phi) and hi == pytest.approx(2 * r["G"] - plo)
        # reported CI is the union of bootstrap and cluster-t CIs; reported p is the larger p
        assert x["ci"][0] == min(lo, x["cluster_t"]["ci"][0]) and x["p"] == max(x["boot"]["p"], x["cluster_t"]["p"])


def test_pairing_same_session_indices_for_both_models():
    """Resampling is by session over d_i: swapping base and candidate flips G and the CI exactly (same draws)."""
    y, pb, pc, day, sess = _sim(effect=0.4, seed=9)
    a = v.paired_inference(y, pb, pc, day, sess, reps=150); b = v.paired_inference(y, pc, pb, day, sess, reps=150)
    assert b["G"] == pytest.approx(-a["G"])
    for L in v.BLOCK_LENGTHS:
        assert b["per_L"][L]["ci"][0] == pytest.approx(-a["per_L"][L]["ci"][1])


def test_block_truncation_keeps_exactly_S_sessions():
    for S_, L in ((10, 3), (7, 5), (12, 1)):
        assert len(v.moving_block_indices(S_, L, np.random.default_rng(0))) == S_


def test_deterministic_under_frozen_seed():
    a = v.paired_inference(*_sim(effect=0.1, seed=11), reps=120); b = v.paired_inference(*_sim(effect=0.1, seed=11), reps=120)
    assert a["per_L"] == b["per_L"]


def test_floor_report_distinguishes_below_clipped_zero():
    r = v.floor_report(np.array([0.0, 0.01, 0.02, 0.5, np.nan]))
    assert r == dict(n=4, below=0.5, clipped=0.5, zero=0.25)


def test_exclusion_report_first_reason_and_non_exclusive():
    reasons = {"seasonal_insufficient": np.array([1, 0, 0, 1, 0], bool), "dst_dup": np.array([0, 1, 0, 1, 0], bool),
               "target_window_invalid": np.array([0, 0, 1, 1, 0], bool)}
    rows = {r["reason"]: r for r in v.exclusion_report(reasons)}
    assert rows["dst_dup"]["fails"] == 2 and rows["dst_dup"]["first_reason"] == 1
    assert rows["target_window_invalid"]["first_reason"] == 1 and rows["ELIGIBLE"]["fails"] == 1


def test_seasonal_absent_slot_not_substituted():
    """A slot absent on some days (spring forward) uses only that slot's own earlier values; no neighbour, no
    interpolation; fewer than 10 valid -> NaN."""
    from ci.anatomy import seasonal_stats
    days = np.repeat(np.arange(25), 3); slot = np.tile(np.arange(3), 25)
    vals = np.tile([1.0, 100.0, 10000.0], 25)
    keep = ~((slot == 1) & (days >= 5))                  # slot 1 missing on days 5..24
    m, _ = seasonal_stats(vals[keep], days[keep], slot[keep])
    s0 = m[(slot[keep] == 0) & (days[keep] == 24)][0]; s2 = m[(slot[keep] == 2) & (days[keep] == 24)][0]
    assert s0 == 1.0 and s2 == 10000.0                  # neighbours unaffected, nothing borrowed
    assert np.isnan(m[(slot[keep] == 1) & (days[keep] == 4)][0])   # slot 1 on day 4: only 4 prior values < 10



def test_batch_cluster_t_matches_hand_computation():
    S = np.array([1.0, 2.0, 0.0, 3.0, 1.0, 1.0]); C = np.array([2.0, 2.0, 0.0, 2.0, 1.0, 1.0])
    r = v.batch_cluster_t(S, C, 2)                       # batches: (3,4), (3,2), (2,2)
    sb = np.array([3.0, 3.0, 2.0]); cb = np.array([4.0, 2.0, 2.0]); G = sb.sum() / cb.sum()
    se = np.sqrt(3 / 2 * np.sum((sb - G * cb) ** 2)) / cb.sum()
    from scipy.stats import t as tdist
    assert r["batches"] == 3 and r["se"] == pytest.approx(se) and r["p"] == pytest.approx(2 * tdist.sf(abs(G / se), 2))


def test_batch_cluster_t_too_few_batches_is_invalid():
    assert np.isnan(v.batch_cluster_t(np.ones(4), np.ones(4), 2)["p"])
    sess = _sessions(4); day = np.repeat(sess, 10); y = np.random.default_rng(0).normal(size=40)
    assert v.paired_inference(y, y * 0, y * 0.5, day, sess, reps=50)["status"] == "INVALID"



# ---------------------------------------------------------------- v2.4 (7D-R review)
def test_block_lengths_for_horizon():
    assert v.block_lengths_for(5) == (1, 2, 5) and v.block_lengths_for(10) == (1, 2, 5)
    assert v.block_lengths_for(20) == (1, 2, 5, 10) and v.block_lengths_for(60) == (1, 2, 5, 10)


def test_bootstrap_and_cluster_t_share_observations_and_estimand():
    y, pb, pc, day, sess = _sim(effect=0.2, seed=21, unequal=True, empty=5)
    r = v.paired_inference(y, pb, pc, day, sess, reps=120, block_lengths=(1, 2, 5, 10))
    d = (y - pb) ** 2 - (y - pc) ** 2
    for L, x in r["per_L"].items():
        ct = x["cluster_t"]
        assert (ct["ci"][0] + ct["ci"][1]) / 2 == pytest.approx(r["G"]) == pytest.approx(d.mean())   # same G
        assert ct["batches"] == len({(i // L) for i, s_ in enumerate(sess) if s_ in set(day)})       # non-empty batches
        assert x["ci"][0] <= min(x["boot"]["ci_basic"][0], ct["ci"][0]) + 1e-15                    # union lower bound
    assert r["ci_lower_min"] == min(x["ci"][0] for x in r["per_L"].values())
    assert set(r["per_L"]) == {1, 2, 5, 10}


def test_cluster_t_unequal_session_sizes_weighting():
    """Ratio estimator weights sessions by row count: G equals the pooled row mean, not the mean of session means."""
    r = v.batch_cluster_t(np.array([10.0, 0.0, 0.0, 6.0, 0.0, 0.0]), np.array([10.0, 1.0, 1.0, 2.0, 1.0, 1.0]), 1)
    assert (r["ci"][0] + r["ci"][1]) / 2 == pytest.approx(16 / 16)
