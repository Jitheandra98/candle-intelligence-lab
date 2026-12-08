"""Volatility study runner (vol-spec-v2.4, FROZEN). ORCHESTRATION ONLY: loads development arrays and passes them to the
frozen functions in ci.volspec / ci.anatomy / ci.calendar. It implements no target, feature, inference or decision formula.

Modes
  diagnostics : Phase 3 gate tables (exclusions, floor, sample adequacy) - development data only.
  vp          : VP-1..VP-8 - REFUSES unless experiments/VOL_V24_GATE_APPROVED exists (written only after the reviewer
                approves the diagnostics gate).

Wiring choices (not formulas), stated here and in the run record:
  - data root data/processed_v02 (verified in 7A); seas_t = features.seas_r (ci.anatomy.seasonal_stats output).
  - bar-open time = bars.ts (tz-aware) -> UTC ns; periods: spot ci.stats.period (DISC/CONF/ROB); GC GDISC <= 2025-06-30,
    GCONF <= 2026-09-24, later GSEEN (descriptive only, never scored).
  - scheduled sessions for the bootstrap: ci.calendar.scheduled_sessions with GC calendar for GC, spot calendar
    (XAUUSD_CFD, continuous 18->18) for spot gold AND spot silver (no separate silver calendar exists).
  - unknown_calendar days: GC only (spec); GC roll times: data/metadata/gc_rolls.csv roll_time_1m.
  - f_slot fit rows: fit-period rows passing exclusion reasons 1-5 (the target is needed to fit it).
  - floor diagnostics re-evaluate the SAME frozen functions with volspec.FLOOR temporarily 0 and invert the log
    (exp) to obtain raw ratios; FLOOR is always restored.
"""
from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("CI_DATA_ROOT", str(ROOT / "data/processed_v02"))
sys.path.insert(0, str(ROOT / "src"))
from ci import calendar as cal, stats, volspec as v  # noqa: E402

GATE = ROOT / "experiments/VOL_V24_GATE_APPROVED"
DATASETS = {"spot_xau_5m": ("XAUUSD_CFD", 5, False), "spot_xau_15m": ("XAUUSD_CFD", 15, False),
            "gc_5m": ("GC", 5, True), "gc_15m": ("GC", 15, True), "spot_xag_5m": ("XAUUSD_CFD", 5, False)}
REASONS = ["bar_t_incomplete", "dst_dup", "warm_up", "seasonal_history_insufficient", "target_window_invalid",
           "predictor_not_finite"]
TARGET_SUB = ["missing_bar_or_end_of_data", "incomplete_bar_in_window", "period_purge", "gc_roll", "unknown_calendar"]


def periods_for(tday, is_gc):
    t = np.asarray(tday).astype("datetime64[D]")
    if is_gc:
        return np.where(t <= np.datetime64("2025-06-30"), "GDISC", np.where(t <= np.datetime64("2026-09-24"), "GCONF", "GSEEN"))
    return stats.period(t)


def fit_period(is_gc):
    return "GDISC" if is_gc else "DISC"


def load(ds):
    inst, minutes, is_gc = DATASETS[ds]
    b = pd.read_parquet(stats.P / ds / "bars.parquet")
    f = pd.read_parquet(stats.P / ds / "features.parquet", columns=["seas_r"])
    ts = pd.DatetimeIndex(b["ts"]) if "ts" in b.columns else pd.DatetimeIndex(b.index)
    if ts.tz is None:
        raise ValueError(f"{ds}: bar timestamps must be tz-aware")
    a = dict(ds=ds, inst=inst, minutes=minutes, is_gc=is_gc,
             high=b["high"].to_numpy(float), low=b["low"].to_numpy(float), close=b["close"].to_numpy(float),
             open_ns=ts.tz_convert("UTC").asi8, tday=b["tday"].to_numpy().astype("datetime64[D]"), mtd=b["mtd"].to_numpy(int),
             slot=b["slot"].to_numpy(int), complete=b["complete"].to_numpy(bool), dst_dup=b["dst_dup"].to_numpy(bool),
             seas=f["seas_r"].to_numpy(float))
    a["period"] = periods_for(a["tday"], is_gc)
    a["roll_ns"] = np.array([], np.int64)
    a["unknown_day"] = np.zeros(len(a["high"]), bool)
    if is_gc:
        r = pd.read_csv(ROOT / "data/metadata/gc_rolls.csv")
        a["roll_ns"] = pd.DatetimeIndex(pd.to_datetime(r["roll_time_1m"], utc=True)).asi8
        days = np.unique(a["tday"])
        unk = {d for d in days if cal.session_for(inst, pd.Timestamp(d).date())["kind"] == "unknown"}
        a["unknown_day"] = np.isin(a["tday"], np.array(sorted(unk), dtype="datetime64[D]")) if unk else a["unknown_day"]
    return a


@contextmanager
def floor_off():
    old = v.FLOOR
    v.FLOOR = 0.0
    try:
        yield
    finally:
        v.FLOOR = old


def prepare(a, H):
    """All frozen computations for one dataset and horizon; returns masks, targets, predictors and per-row reasons."""
    n = len(a["high"])
    const_per = np.full(n, "X")
    ones = np.ones(n, bool)
    rng, ok = v.target(a["high"], a["low"], a["open_ns"], a["complete"], a["period"], a["minutes"], H, a["roll_ns"],
                       a["unknown_day"] if a["is_gc"] else None)
    # sub-reasons: the frozen target() evaluated with exactly one condition switched on (non-exclusive counts)
    _, ok_base = v.target(a["high"], a["low"], a["open_ns"], ones, const_per, a["minutes"], H)
    _, ok_inc = v.target(a["high"], a["low"], a["open_ns"], a["complete"], const_per, a["minutes"], H)
    _, ok_per = v.target(a["high"], a["low"], a["open_ns"], ones, a["period"], a["minutes"], H)
    _, ok_roll = v.target(a["high"], a["low"], a["open_ns"], ones, const_per, a["minutes"], H, a["roll_ns"])
    _, ok_unk = v.target(a["high"], a["low"], a["open_ns"], ones, const_per, a["minutes"], H, (),
                         a["unknown_day"] if a["is_gc"] else None)
    y = v.y_target(rng, a["seas"], H)
    F = v.features(a["high"], a["low"], a["close"], a["seas"], a["mtd"], a["minutes"])
    warm = v.warmup_mask(a["tday"])
    r1, r2, r3 = ~a["complete"], a["dst_dup"], ~warm
    r4 = ~np.isfinite(a["seas"])
    r5 = ~ok
    pre6 = ~(r1 | r2 | r3 | r4 | r5)
    fitp = fit_period(a["is_gc"])
    f_slot = v.slot_means(y, a["slot"], pre6 & (a["period"] == fitp))
    X = {m: v.design(m, F, f_slot) for m in v.MODELS}
    allfin = v.common_rows(*X.values(), y)
    r6 = ~allfin
    elig = v.eligible_rows(a["complete"], ok, allfin, warm, a["dst_dup"])
    reasons = dict(zip(REASONS, [r1, r2, r3, r4, r5, r6]))
    sub = dict(zip(TARGET_SUB, [~ok_base, ~ok_inc & ok_base, ~ok_per & ok_base, ~ok_roll & ok_base, ~ok_unk & ok_base]))
    return dict(rng=rng, y=y, F=F, f_slot=f_slot, X=X, elig=elig, reasons=reasons, target_sub=sub, H=H)


def floor_rows(a, P, mask_cand, mask_elig, H):
    """Raw ratios from the frozen functions with FLOOR = 0 (inverse log), then volspec.floor_report (frozen floor 0.02)."""
    with floor_off():
        F0 = v.features(a["high"], a["low"], a["close"], a["seas"], a["mtd"], a["minutes"])
        y0 = v.y_target(P["rng"], a["seas"], H)
    with np.errstate(over="ignore"):
        ratios = {"target": np.exp(y0), **{k: np.exp(F0[k]) for k in ("f_spd", "f_act_lag", "f_atr_lag", "f_har_a", "f_har_b", "f_har_c")}}
    out = []
    for name, r in ratios.items():
        for lab, m in (("candidate", mask_cand), ("eligible", mask_elig)):
            rep = v.floor_report(r[m])
            out.append(dict(variable=name, rows=lab, **rep))
    return out


def diagnostics(ds, horizons):
    a = load(ds)
    inst = a["inst"]
    res = dict(dataset=ds, exclusions=[], target_sub=[], floor=[], adequacy=[], breakdown=[])
    for H in horizons:
        P = prepare(a, H)
        for per in [p for p in np.unique(a["period"])]:
            base = a["period"] == per
            for r in v.exclusion_report(P["reasons"], base):
                res["exclusions"].append(dict(H=H, period=per, candidates=int(base.sum()), **r))
            for k, m in P["target_sub"].items():
                res["target_sub"].append(dict(H=H, period=per, reason=k, fails=int((m & base).sum()), share=float((m & base).sum() / max(base.sum(), 1))))
            el = P["elig"] & base
            for fr in floor_rows(a, P, base, el, H):
                res["floor"].append(dict(H=H, period=per, **fr))
            # adequacy
            d0, d1 = a["tday"][base].min(), a["tday"][base].max()
            sess = np.array(cal.scheduled_sessions(inst, pd.Timestamp(d0).date(), pd.Timestamp(d1).date()), dtype="datetime64[D]")
            days_el = np.unique(a["tday"][el])
            nonempty = np.isin(sess, days_el)
            batches = {L: int(sum(nonempty[i * L:(i + 1) * L].any() for i in range(int(np.ceil(len(sess) / L))))) for L in v.block_lengths_for(H)}
            off_cal = int((~np.isin(days_el, sess)).sum())
            res["adequacy"].append(dict(H=H, period=per, eligible_rows=int(el.sum()), scheduled_sessions=int(len(sess)),
                                        nonempty_sessions=int(nonempty.sum()), eligible_days_off_calendar=off_cal,
                                        **{f"batches_L{L}": b for L, b in batches.items()},
                                        meets_n_rule=bool(el.sum() >= v.SUBGROUP_MIN_ROWS and nonempty.sum() >= v.SUBGROUP_MIN_DAYS)))
            sess_lab = P["F"]["session"]
            for s_ in ("asia", "london", "ny", "other"):
                m = el & (sess_lab == s_)
                res["breakdown"].append(dict(H=H, period=per, kind="session", cell=s_, rows=int(m.sum()), days=int(len(np.unique(a["tday"][m]))),
                                             underpowered=bool(m.sum() < v.SUBGROUP_MIN_ROWS or len(np.unique(a["tday"][m])) < v.SUBGROUP_MIN_DAYS)))
            yrs = pd.DatetimeIndex(a["tday"].astype("datetime64[ns]")).year.to_numpy()
            for yv in np.unique(yrs[base]):
                m = el & (yrs == yv); c = base & (yrs == yv)
                res["breakdown"].append(dict(H=H, period=per, kind="year", cell=int(yv), rows=int(m.sum()), days=int(len(np.unique(a["tday"][m]))),
                                             candidates=int(c.sum()), excluded_share=float(1 - m.sum() / max(c.sum(), 1)),
                                             underpowered=bool(len(np.unique(a["tday"][m])) < v.YEAR_MIN_DAYS)))
    return res


def run_vp(*_a, **_k):
    if not GATE.exists():
        raise PermissionError("VP-1..VP-8 are gated: the reviewer has not approved the diagnostics gate (experiments/VOL_V24_GATE_APPROVED absent)")
    raise NotImplementedError("VP orchestration is written after the gate is approved")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "diagnostics"
    if mode == "vp":
        run_vp()
    out = ROOT / "experiments/results_vol_v24_diag"
    out.mkdir(parents=True, exist_ok=True)
    plan = {"spot_xau_5m": (5, 10, 20, 60), "spot_xau_15m": (10,), "gc_5m": (10,), "gc_15m": (10,), "spot_xag_5m": (10,)}
    allres = {}
    for ds, Hs in plan.items():
        r = diagnostics(ds, Hs)
        allres[ds] = r
        for k in ("exclusions", "target_sub", "floor", "adequacy", "breakdown"):
            pd.DataFrame(r[k]).to_csv(out / f"{ds}_{k}.csv", index=False)
        print(ds, "done", flush=True)
    (out / "run_record.json").write_text(json.dumps(dict(spec=v.SPEC_VERSION, data_root=str(stats.P), plan={k: list(h) for k, h in plan.items()},
                                                         floor_restored=v.FLOOR == 0.02), indent=2))
