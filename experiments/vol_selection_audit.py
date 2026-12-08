"""Milestone 7F population-selection audit (diagnostic only; vol-spec-v2.4 stays FROZEN; VP-1..VP-8 NOT run).
Uses only AS-OF information at bar t (predictors, clock, calendar, exclusion reasons); NEVER the target values.
Re-uses the orchestration functions of experiments/vol_runner.py (load, prepare) - no new eligibility logic.
Writes experiments/results_vol_v24_audit/*.csv and audit_summary.json."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("vol_runner", ROOT / "experiments/vol_runner.py")
VR = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(VR)
OUT = ROOT / "experiments/results_vol_v24_audit"
ASOF = ["f_spd", "f_act_lag", "f_atr_lag", "f_har_b", "f_har_c", "log_seas"]     # all known at the close of bar t


def smd(a, b):
    """Standardised mean difference (mean_a - mean_b) / sqrt((var_a + var_b)/2), finite values only."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 2 or len(b) < 2:
        return float("nan")
    s = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return float((a.mean() - b.mean()) / s) if s > 0 else 0.0


def overlap_coef(a, b, bins=50):
    """Distribution overlap (sum of min of normalised histograms on common bins), 1 = identical, 0 = disjoint."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) == 0 or len(b) == 0:
        return float("nan")
    lo, hi = np.nanquantile(np.r_[a, b], [0.001, 0.999])
    ha, e = np.histogram(np.clip(a, lo, hi), bins=bins, range=(lo, hi)); hb, _ = np.histogram(np.clip(b, lo, hi), bins=e)
    return float(np.minimum(ha / ha.sum(), hb / hb.sum()).sum())


def frame(a, P):
    """As-of covariates per row (no target)."""
    F = P["F"]
    d = pd.DataFrame({k: F[k] for k in ("f_spd", "f_act_lag", "f_atr_lag", "f_har_b", "f_har_c")})
    with np.errstate(divide="ignore", invalid="ignore"):
        d["log_seas"] = np.log(a["seas"])                 # absolute volatility level of the slot (diagnostic covariate)
    d["period"] = a["period"]; d["session"] = F["session"]
    d["hour_ny"] = ((a["mtd"] // 60) + 18) % 24
    d["year"] = pd.DatetimeIndex(a["tday"].astype("datetime64[ns]")).year
    d["eligible"] = P["elig"]
    for k, m in P["reasons"].items():
        d["r_" + k] = m
    for k, m in P["target_sub"].items():
        d["t_" + k] = m
    fitp = VR.fit_period(a["is_gc"])
    base = d["period"] == fitp
    for col, q, name in (("f_har_c", 3, "vol_tercile"), ("f_act_lag", 10, "act_decile"), ("f_spd", 10, "spd_decile")):
        cuts = np.nanquantile(d.loc[base, col], np.linspace(0, 1, q + 1)[1:-1])     # cuts from fit-period CANDIDATES
        d[name] = np.where(np.isfinite(d[col]), np.digitize(d[col], cuts), -1)
    return d


def shares_by(d, key, flag):
    g = d.groupby(["period", key])
    return g.agg(candidates=(flag, "size"), excluded_share=(flag, "mean")).reset_index().rename(columns={key: "cell"}).assign(by=key, flag=flag)


def smd_table(d, groups):
    rows = []
    for per in sorted(d["period"].unique()):
        p = d[d["period"] == per]
        for gname, (ma, mb) in groups.items():
            A, B = p[ma(p)], p[mb(p)]
            for v_ in ASOF:
                rows.append(dict(period=per, comparison=gname, variable=v_, n_a=int(np.isfinite(A[v_]).sum()), n_b=int(np.isfinite(B[v_]).sum()),
                                 smd=smd(A[v_], B[v_]), mean_a=float(np.nanmean(A[v_])) if len(A) else np.nan, mean_b=float(np.nanmean(B[v_])) if len(B) else np.nan,
                                 p10_a=float(np.nanquantile(A[v_], .1)) if np.isfinite(A[v_]).any() else np.nan,
                                 p50_a=float(np.nanquantile(A[v_], .5)) if np.isfinite(A[v_]).any() else np.nan,
                                 p90_a=float(np.nanquantile(A[v_], .9)) if np.isfinite(A[v_]).any() else np.nan,
                                 p10_b=float(np.nanquantile(B[v_], .1)) if np.isfinite(B[v_]).any() else np.nan,
                                 p50_b=float(np.nanquantile(B[v_], .5)) if np.isfinite(B[v_]).any() else np.nan,
                                 p90_b=float(np.nanquantile(B[v_], .9)) if np.isfinite(B[v_]).any() else np.nan))
    return pd.DataFrame(rows)


def standardise(d, flag, ref_period, target_period, keys):
    """Exclusion share of `target_period` if its cell composition (keys) were that of `ref_period`:
    sum over cells of share_target(cell) * weight_ref(cell). Separates 'within-cell' from 'composition' differences."""
    t = d[d.period == target_period].groupby(keys)[flag].mean()
    w = d[d.period == ref_period].groupby(keys).size(); w = w / w.sum()
    common = t.index.intersection(w.index)
    return float((t[common] * w[common]).sum() / w[common].sum()), float(w[common].sum())


def audit_dataset(ds, H=10):
    a = VR.load(ds); P = VR.prepare(a, H); d = frame(a, P)
    flag_inc = "t_incomplete_bar_in_window"
    d["excluded"] = ~d["eligible"]
    out = {}
    tabs = []
    for key in ("year", "session", "hour_ny", "vol_tercile", "act_decile", "spd_decile"):
        tabs.append(shares_by(d, key, "excluded")); tabs.append(shares_by(d, key, flag_inc))
    out["breakdown"] = pd.concat(tabs, ignore_index=True)
    out["smd"] = smd_table(d, {
        "eligible_vs_excluded_all": (lambda p: p["eligible"], lambda p: ~p["eligible"]),
        "eligible_vs_excluded_incomplete_window": (lambda p: p["eligible"], lambda p: p[flag_inc] & ~p["r_bar_t_incomplete"])})
    reasons = [c for c in d.columns if c.startswith("r_") or c.startswith("t_")]
    out["reasons"] = d.groupby("period")[reasons].mean().reset_index()
    fitp = VR.fit_period(a["is_gc"])
    others = [p for p in sorted(d.period.unique()) if p != fitp and not p.endswith("SEEN")]
    dec = []
    for tp in others:
        raw_fit, raw_t = d.loc[d.period == fitp, flag_inc].mean(), d.loc[d.period == tp, flag_inc].mean()
        for keys in (["session"], ["hour_ny"], ["session", "vol_tercile"], ["hour_ny", "act_decile"]):
            adj, cover = standardise(d, flag_inc, tp, fitp, keys)
            dec.append(dict(fit_period=fitp, other=tp, keys="x".join(keys), raw_fit=raw_fit, raw_other=raw_t,
                            fit_reweighted_to_other_composition=adj, composition_explains_share=(raw_fit - adj) / (raw_fit - raw_t) if raw_fit != raw_t else np.nan,
                            weight_covered=cover))
    out["decomposition"] = pd.DataFrame(dec)
    # population comparability: fit-period eligible vs scoring-period eligible
    comp = []
    for tp in others:
        A = d[(d.period == fitp) & d.eligible]; B = d[(d.period == tp) & d.eligible]
        for v_ in ASOF:
            comp.append(dict(fit=fitp, other=tp, variable=v_, smd=smd(A[v_], B[v_]), overlap=overlap_coef(A[v_], B[v_])))
        for key in ("session", "hour_ny"):
            pa = A[key].value_counts(normalize=True); pb = B[key].value_counts(normalize=True)
            comp.append(dict(fit=fitp, other=tp, variable=key + " composition (total variation distance)", smd=np.nan,
                             overlap=float(1 - 0.5 * pa.subtract(pb, fill_value=0).abs().sum())))
    out["comparability"] = pd.DataFrame(comp)
    return out, d


def h_population(ds="spot_xau_5m"):
    a = VR.load(ds)
    Ps = {H: VR.prepare(a, H) for H in (10, 20, 60)}
    d = frame(a, Ps[10])
    for H, P in Ps.items():
        d[f"elig_H{H}"] = P["elig"]
    rows = []
    for key in ("session", "hour_ny", "year", "vol_tercile", "act_decile"):
        g = d.groupby(["period", key])
        t = g[[f"elig_H{H}" for H in (10, 20, 60)]].mean().reset_index().rename(columns={key: "cell"})
        t["by"] = key; rows.append(t)
    smd_rows = []
    for per in sorted(d.period.unique()):
        p = d[d.period == per]
        for v_ in ASOF:
            smd_rows.append(dict(period=per, variable=v_, smd_H60_vs_H10=smd(p.loc[p.elig_H60, v_], p.loc[p.elig_H10, v_]),
                                 smd_H20_vs_H10=smd(p.loc[p.elig_H20, v_], p.loc[p.elig_H10, v_]),
                                 smd_H10excluded_by_H60_vs_kept=smd(p.loc[p.elig_H10 & ~p.elig_H60, v_], p.loc[p.elig_H60, v_])))
    return pd.concat(rows, ignore_index=True), pd.DataFrame(smd_rows)


if __name__ == "__main__":
    if VR.GATE.exists():
        sys.exit("STOP: a VP gate file exists; this audit must run before any gate")
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for ds in ("spot_xau_5m", "gc_5m", "spot_xag_5m"):
        res, d = audit_dataset(ds)
        for k, t in res.items():
            t.to_csv(OUT / f"{ds}_{k}.csv", index=False)
        summary[ds] = {"rows": int(len(d))}
        print(ds, "audited", flush=True)
    hp, hs = h_population()
    hp.to_csv(OUT / "spot_xau_5m_H_population_cells.csv", index=False); hs.to_csv(OUT / "spot_xau_5m_H_population_smd.csv", index=False)
    (OUT / "audit_summary.json").write_text(json.dumps(dict(summary=summary, vp_run=False, gate_exists=VR.GATE.exists()), indent=2))
    print("H population done")
