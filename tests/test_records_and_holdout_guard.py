"""v0.3.3 (Milestone 6): missing confirmation n can never pass; dual-control reporting; forward-holdout guard."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import holdout_guard as hg  # noqa: E402
from ci.decide import Rules, TestRecord, decide  # noqa: E402
from ci.records import (ResultRecordError, check_dual_control, check_result_table, control_rule,  # noqa: E402
                        record_from_row, run_dual_control)

ADV = {"passed": True, "detail": "test"}


def _row(**kw):
    base = dict(test="x", effect=0.1, t=5.0, n=500, p_adj=0.001, conf_effect=0.1, conf_t=4.0, conf_n=400)
    base.update(kw)
    return pd.Series(base)


# ---------------------------------------------------------------- conf n
def test_complete_record_passes():
    assert decide(record_from_row(_row(), "F", adversarial=ADV), Rules())["verdict"] == "PASS"


@pytest.mark.parametrize("bad", [None, np.nan, "drop"])
def test_missing_conf_n_never_passes(bad):
    r = _row()
    if bad == "drop":
        r = r.drop("conf_n")
    else:
        r["conf_n"] = bad
    out = decide(record_from_row(r, "F", adversarial=ADV), Rules())
    assert out["verdict"] == "INVALID" and out["stage"] == "confirmation"


def test_conf_dict_without_n_is_invalid_directly():
    rec = TestRecord("x", "F", disc=dict(effect=0.1, t=5, n=500, p_adj=0.001), conf=dict(effect=0.1, t=4), adversarial=ADV)
    assert decide(rec, Rules())["verdict"] == "INVALID"


def test_check_result_table_rejects_missing_conf_n_column():
    T = pd.DataFrame([dict(test="a", t=4.0, conf_effect=0.1, conf_t=3.0)])
    with pytest.raises(ResultRecordError):
        check_result_table(T)


def test_check_result_table_rejects_nan_conf_n_on_a_run_row():
    T = pd.DataFrame([dict(test="a", conf_t=3.0, conf_n=np.nan), dict(test="b", conf_t=np.nan, conf_n=np.nan)])
    with pytest.raises(ResultRecordError):
        check_result_table(T)


def test_check_result_table_accepts_unrun_rows_and_complete_rows():
    T = pd.DataFrame([dict(test="a", conf_t=3.0, conf_n=120, rob_t=1.0, rob_n=80),
                      dict(test="b", conf_t=np.nan, conf_n=np.nan, rob_t=np.nan, rob_n=np.nan)])
    assert check_result_table(T) is T


def test_check_result_table_rejects_missing_rob_n():
    T = pd.DataFrame([dict(test="a", conf_t=3.0, conf_n=10, rob_t=1.0)])
    with pytest.raises(ResultRecordError):
        check_result_table(T)


def test_check_result_table_rejects_fractional_n():
    with pytest.raises(ResultRecordError):
        check_result_table(pd.DataFrame([dict(test="a", conf_t=3.0, conf_n=10.5)]))


# ---------------------------------------------------------------- dual control
def test_run_dual_control_reports_both_rules_primary_first_and_restores_env():
    before = os.environ.get("CI_CONTROL_EXCLUDE_AFTER")
    seen = []

    def fn():
        seen.append(os.environ["CI_CONTROL_EXCLUDE_AFTER"])
        return pd.DataFrame([dict(test="a", effect=1.0), dict(test="b", effect=2.0)])

    R = run_dual_control(fn)
    assert seen == ["3", "10"]
    assert list(R["control_rule"]) == ["primary", "primary", "ctrl10", "ctrl10"]
    assert set(R.loc[R.control_rule == "ctrl10", "control_role"]) == {"sensitivity"}
    assert os.environ.get("CI_CONTROL_EXCLUDE_AFTER") == before


def test_control_rule_drives_matched_controls_exclusion():
    from ci.controls import matched_controls
    n = 200
    keys = pd.DataFrame({"slot30": np.zeros(n, int), "vol_terc": np.zeros(n, int), "h1_bias": np.zeros(n, int)})
    ev = np.array([50, 120])
    valid = np.ones(n, bool)
    for nm, k in (("primary", 3), ("ctrl10", 10)):
        with control_rule(nm):
            mc = matched_controls(keys, ev, valid, n_per_event=50, seed=1)
        c = mc["control_pos"].to_numpy()
        for e in ev:
            assert not np.any((c >= e) & (c <= e + k)), nm


def test_check_dual_control_rejects_missing_rule_and_swapped_role():
    with pytest.raises(ResultRecordError):
        check_dual_control(pd.DataFrame([dict(test="a", control_rule="primary")]))
    bad = pd.DataFrame([dict(test="a", control_rule="primary", control_role="sensitivity"),
                        dict(test="a", control_rule="ctrl10", control_role="primary analysis")])
    with pytest.raises(ResultRecordError):
        check_dual_control(bad)


# ---------------------------------------------------------------- holdout guard
def test_cutoff_is_frozen_value():
    assert hg.HOLDOUT_CUTOFF_UTC == pd.Timestamp("2026-12-03T00:00:00Z")


def test_truncate_dev_drops_bars_opening_at_or_after_cutoff():
    idx = pd.DatetimeIndex(["2026-12-02T23:58Z", "2026-12-02T23:59Z", "2026-12-03T00:00Z", "2026-12-03T00:01Z"])
    df = pd.DataFrame({"x": range(4)}, index=idx.tz_convert("America/New_York"))
    out = hg.truncate_dev(df)
    # the 23:59 bar closes at the cutoff but opened before it: development data, kept
    assert list(out["x"]) == [0, 1] and out.attrs["holdout_rows_dropped"] == 2


def test_truncate_dev_requires_tz():
    with pytest.raises(ValueError):
        hg.truncate_dev(pd.DataFrame({"x": [1]}, index=pd.DatetimeIndex(["2026-12-01"])))


def test_holdout_paths_are_refused():
    with pytest.raises(hg.HoldoutAccessError):
        hg.assert_dev_path(hg.HOLDOUT_DIR / "raw" / "GC.csv")
    with pytest.raises(hg.HoldoutAccessError):
        hg.assert_dev_path(hg.HOLDOUT_DIR)
    assert hg.assert_dev_path(Path(__file__)) == Path(__file__).resolve()


def test_dev_loader_refuses_holdout_file(tmp_path):
    from ci import data
    with pytest.raises(hg.HoldoutAccessError):
        data._load_et_csv(hg.HOLDOUT_DIR / "raw" / "anything.csv", "datetime_et")


def test_dev_loader_truncates_csv(tmp_path):
    from ci import data
    p = tmp_path / "x.csv"
    pd.DataFrame({"datetime_et": ["2026-12-02 18:59", "2026-12-02 19:00", "2026-12-02 19:01"],
                  "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}).to_csv(p, index=False)
    out = data._load_et_csv(p, "datetime_et")      # 19:00 New York (EST) = 00:00 UTC Dec 3 -> excluded
    assert len(out) == 1 and out.attrs["holdout_rows_dropped"] == 2


def test_holdout_validator_integrity_counts(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "holdout_tools"))
    import holdout_seal as hs
    t = pd.date_range("2026-12-02 18:57", periods=8, freq="min", tz="America/New_York")
    df = pd.DataFrame({"time": [x.strftime("%Y-%m-%d %H:%M") for x in t], "open": 10., "high": 11., "low": 9.,
                       "close": 10.5, "volume": 5})
    df.loc[5, "high"] = 8.0
    df.loc[6, "volume"] = -1
    df = pd.concat([df, df.iloc[[7]]]).drop(index=4)
    p = tmp_path / "s.csv"
    df.to_csv(p, index=False)
    v = hs.validate(p, "time", "naive_local", "America/New_York")
    assert (v["rows_before_cutoff_excluded"], v["rows_eligible"]) == (3, 5)
    assert v["first_eligible_open_utc"] == "2026-12-03T00:00:00Z"
    assert (v["duplicate_timestamps_eligible"], v["invalid_ohlc_relationship_eligible"],
            v["volume_negative_eligible"], v["minutes_absent_in_span"]) == (1, 1, 1, 1)
    # integrity only: no market statistic keys
    assert not any(k in v for k in ("mean", "return", "range", "volatility", "std"))


def test_holdout_validator_refuses_to_guess_ambiguous_local_time(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "holdout_tools"))
    import holdout_seal as hs
    p = tmp_path / "a.csv"
    pd.DataFrame({"time": ["2027-11-07 01:30"], "open": 1., "high": 1., "low": 1., "close": 1.}).to_csv(p, index=False)
    assert hs.validate(p, "time", "naive_local", "America/New_York")["timestamps_parsed"] is False
