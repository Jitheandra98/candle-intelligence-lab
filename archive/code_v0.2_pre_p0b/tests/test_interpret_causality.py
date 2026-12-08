"""Priority-0 A: the interpretation engine must use only information available at the interpreted bar's close."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import interpret as I  # noqa: E402

DS = "spot_xau_5m"


@pytest.fixture(scope="module")
def real():
    b, f, o, ev = I._load(DS)
    return b, f, o, ev


def pick_bar(b, ev, when="2019-06-12 10:00"):
    i = int(b.index.get_indexer([pd.Timestamp(when, tz="America/New_York")], method="pad")[0])
    assert (b["gap_before"].iloc[i - 15:i + 16] == 0).all()
    return i


def dump(d):
    return json.dumps(d, sort_keys=True, default=str)


def test_future_mutation_leaves_interpretation_unchanged(real):
    b, f, o, ev = real
    i = pick_bar(b, ev)
    ts = b.index[i]
    base = I.interpret(DS, ts, data=(b, f, o, ev))
    rng = np.random.default_rng(0)
    b2, f2, o2, ev2 = b.copy(), f.copy(), o.copy(), ev.copy()
    after = np.arange(len(b)) > i
    for c in ("open", "high", "low", "close"):
        b2.loc[after, c] = b2.loc[after, c] + rng.normal(0, 5, after.sum())
    num = f2.select_dtypes("float").columns
    f2.loc[after, num] = f2.loc[after, num] * 1.37 + 0.5
    # every outcome whose window had not closed at bar i: rows d with d + 11 > i
    open_out = np.arange(len(o)) > i - (I.OUT_H + 1)
    for c in ("fwd_10", "frange_10"):
        o2.loc[open_out, c] = rng.normal(0, 3, open_out.sum())
    # every event outcome after T: resolution and confirmation bars of events not confirmed by bar i
    fut = ev2["pos_confirm"] > i
    ev2.loc[fut, "resolution"] = rng.choice(["wick_sweep", "failed_break", "late_failure", "accepted", "unresolved", "censored_gap"], fut.sum())
    ev2.loc[fut, "pos_confirm"] = np.minimum(np.maximum(ev2.loc[fut, "pos_confirm"].to_numpy(), i + 1) + rng.integers(0, 6, fut.sum()), len(b) - 1)
    ev2.loc[fut, "pos_decision"] = ev2.loc[fut, "pos_confirm"]
    ev2.loc[fut, ["max_ext_atr", "closes_beyond", "bars_to_resolve"]] = 99
    mutated = I.interpret(DS, ts, data=(b2, f2, o2, ev2))
    assert dump(base) == dump(mutated)


def synth_events(ev, i, specs, refs):
    """Real events near bar i removed; synthetic attempts at bar i with given (resolution, bars to confirm)."""
    keep = ev[(ev["pos_attempt"] < i - 15) | (ev["pos_attempt"] > i + 15)]
    keep = keep[(keep["pos_confirm"] < i - 15) | (keep["pos_attempt"] > i + 15)]
    rows = []
    for k, (res, dt) in enumerate(specs):
        r = {c: np.nan for c in ev.columns}
        r.update(event_id=f"SYN-{k}", ref=refs[k], side="down",
                 level=1000.0 + k, atr=1.0, attempt_no=1, pen_attempt_atr=0.4, open_beyond=False, approach_vel_atr=0.1,
                 pos_attempt=i, pos_confirm=i + dt, pos_decision=i + dt, resolution=res, type="level_attempt",
                 crosses_gap=res == "censored_gap", censor_gap_bars=12.0 if res == "censored_gap" else 0.0)
        rows.append(r)
    out = pd.concat([keep, pd.DataFrame(rows)], ignore_index=True)
    out["t_attempt"] = pd.NaT
    return out


SPECS = [("wick_sweep", 0), ("failed_break", 2), ("accepted", 2), ("late_failure", 5), ("unresolved", 11), ("censored_gap", 1)]


@pytest.mark.parametrize("k", range(len(SPECS)))
def test_each_resolution_hidden_until_confirmed(real, k):
    b, f, o, ev = real
    i = pick_bar(b, ev)
    res, dt = SPECS[k]
    ref = ["pdl", "asia_l", "london_l", "ny_l", "swing_ext_l", "pwl"][k]
    e = synth_events(ev, i, [SPECS[k]], [ref])
    name = I.LEVEL_NAMES[ref]
    at_attempt = I.interpret(DS, b.index[i], data=(b, f, o, e))
    text = dump(at_attempt)
    if dt == 0:
        assert f"{name}: {res.replace('_', ' ')} - confirmed" in text
    else:
        assert f"{name}: UNCONFIRMED" in text
        assert res.replace("_", " ") not in " ".join(at_attempt["C_status"] + at_attempt["D_participants"] + at_attempt["I_historical_expectation"])
        assert at_attempt["D_participants"][0].startswith("No participant hypothesis")
        assert not any(name in x for x in at_attempt["I_historical_expectation"])
        # the state never shows the resolution or window quantities early
        st = at_attempt["event_state"][0]
        assert st["status"] == "unconfirmed" and np.isnan(st["pos_confirm_known"])
        assert "max_ext_atr" not in st and "resolution" not in st
    for j in range(i + 1, i + dt):                  # every bar strictly before confirmation
        mid = I.interpret(DS, b.index[j], data=(b, f, o, e))
        assert mid["event_state"][0]["status"] == "unconfirmed"
    at_conf = I.interpret(DS, b.index[i + dt], data=(b, f, o, e))
    st = at_conf["event_state"][0]
    assert st["status"] == res
    hyp = " ".join(at_conf["D_participants"])
    if res in ("wick_sweep", "failed_break", "late_failure"):
        assert "may be trapped" in hyp
    elif res == "accepted":
        assert "wrong-footed" in hyp
    else:                                           # unresolved / censored: no reading at all
        assert hyp.startswith("No participant hypothesis")
    if res == "censored_gap":
        assert any("CENSORED" in s for s in at_conf["C_status"])


def test_expectation_tables_only_use_finished_history(real):
    b, f, o, ev = real
    i = pick_bar(b, ev)
    out = I.interpret(DS, b.index[i], data=(b, f, o, ev))
    cutoff = pd.Timestamp(out["history_cutoff"])
    assert cutoff <= b.index[i] + pd.Timedelta(minutes=5)
    assert out["evidence_class"]["D_participants"] == "hypothesis"
    assert out["evidence_class"]["A_what_happened"] == "observation"
