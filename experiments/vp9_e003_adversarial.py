"""VP-9: complete E003's never-run adversarial items (experiments/VP9_SPEC.md, frozen before this ran).
Reuses the exact E003 statistic from m4_experiments.py (same deciles, controls, seeds, test). Writes only to
CI_RESULTS_DIR (default experiments/results_vp9). Primary control rule only (E003's pre-registered rule)."""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import stats  # noqa: E402
from ci.records import check_result_table  # noqa: E402

assert os.environ.get("CI_CONTROL_EXCLUDE_AFTER") in (None, "3"), "VP-9 uses E003's primary control rule only"
OUT = Path(os.environ.get("CI_RESULTS_DIR", ROOT / "experiments/results_vp9")); OUT.mkdir(parents=True, exist_ok=True)
DS = "spot_xau_5m"
C = stats.Ctx(DS, ["dir", "rr_pct", "flat", "session"])
f = C.f
d = f["dir"].to_numpy()
dirbar = (d != 0) & ~f["flat"].to_numpy()
v = f["rr_pct"].to_numpy()
cuts = np.nanquantile(v[(C.per == "DISC") & dirbar], np.linspace(0.1, 0.9, 9))
dec = np.digitize(v, cuts)
PERIODS = ("DISC", "CONF", "ROB")
fr = C.o["frange_10"].to_numpy()
tday = C.tday
# one-bar delay outcome: frange_10 of bar t+1 (window t+2..t+11), only if t+1 is in the same trading day
fr_next = np.r_[fr[1:], np.nan]
same_day_next = np.r_[tday[1:] == tday[:-1], False]
fr_delay = np.where(same_day_next, fr_next, np.nan)
session = f["session"].fillna("").replace("", "other").to_numpy()
regime = C.keys["vol_terc"].to_numpy()
month = pd.DatetimeIndex(tday.astype("datetime64[ns]")).month.to_numpy()
year = pd.DatetimeIndex(tday.astype("datetime64[ns]")).year.to_numpy()


def residuals(p, outcome):
    """Exactly m4's fn(p): per-bar (event outcome - mean of its matched controls' outcome) for q = 9 and q = 0."""
    res = {}
    for q in (0, 9):
        pos = np.flatnonzero(dirbar & (dec == q) & (C.per == p) & C.valid)
        mc = stats.matched_controls(C.keys, pos, C.valid, seed=q)
        cy = pd.Series(outcome[mc["control_pos"].to_numpy()]).groupby(mc["event_pos"].to_numpy()).mean()
        res[q] = (outcome[pos] - cy.reindex(pos).to_numpy(), pos)
    return res


def test(res_by_p, keep=lambda pos: np.ones(len(pos), bool), periods=PERIODS):
    a, ga, b, gb = [], [], [], []
    for p in periods:
        r = res_by_p[p]
        ka, kb = keep(r[9][1]), keep(r[0][1])
        a.append(r[9][0][ka]); ga.append(tday[r[9][1]][ka]); b.append(r[0][0][kb]); gb.append(tday[r[0][1]][kb])
    a, ga, b, gb = map(np.concatenate, (a, ga, b, gb))
    ma, mb = np.isfinite(a), np.isfinite(b)
    if ma.sum() < 30 or mb.sum() < 30:
        return dict(effect=np.nan, t=np.nan, se=np.nan, n_top=int(ma.sum()), n_bottom=int(mb.sum()), available=False)
    r = stats.diff_t(a[ma], ga[ma], b[mb], gb[mb])
    return dict(effect=r["diff"], t=r["t"], se=r["se"], n_top=int(ma.sum()), n_bottom=int(mb.sum()), available=True)


base = {p: residuals(p, fr) for p in PERIODS}
delay = {p: residuals(p, fr_delay) for p in PERIODS}
rows = []


def add(item, cell, r, scope, rule=""):
    lo, hi = (r["effect"] - 1.96 * r["se"], r["effect"] + 1.96 * r["se"]) if r["available"] else (np.nan, np.nan)
    p = math.erfc(abs(r["t"]) / math.sqrt(2)) if r["available"] else np.nan
    rows.append(dict(item=item, cell=str(cell), scope=scope, n_top=r["n_top"], n_bottom=r["n_bottom"], n=r["n_top"] + r["n_bottom"],
                     effect=r["effect"], ci_lo=lo, ci_hi=hi, ci_method="effect +/- 1.96 x day-clustered SE", t=r["t"], p_raw_two_sided=p,
                     available=r["available"], cell_rule=rule))


# original (reproduction check) per period + pooled
for p in PERIODS:
    add("original", p, test(base, periods=(p,)), p)
add("original", "pooled", test(base), "DISC+CONF+ROB")
# 1-3 cells (periods pooled)
for item, var, cells in (("month", month, range(1, 13)), ("session", session, ["asia", "london", "ny", "other"]), ("regime", regime, [0, 1, 2])):
    for cval in cells:
        add(item, cval, test(base, keep=lambda pos, var=var, cval=cval: var[pos] == cval), "DISC+CONF+ROB", "positive effect")
# 5 one-bar delay
for p in PERIODS:
    add("one_bar_delay", p, test(delay, periods=(p,)), p, "effect > 0 and t >= 2")
add("one_bar_delay", "pooled", test(delay), "DISC+CONF+ROB", "(reported only)")
# 6 drop best year (best = largest pooled per-year effect; ties -> earliest)
yrs = sorted(set(np.concatenate([year[base[p][q][1]] for p in PERIODS for q in (0, 9)])))
yeff = {y: test(base, keep=lambda pos, y=y: year[pos] == y)["effect"] for y in yrs}
best_year = sorted(yeff.items(), key=lambda kv: (-np.nan_to_num(kv[1], nan=-np.inf), kv[0]))[0][0]
for y, e in yeff.items():
    rows.append(dict(item="year_effects_for_selection", cell=str(y), scope="DISC+CONF+ROB", effect=e, available=np.isfinite(e)))
for p in PERIODS:
    r = test(base, keep=lambda pos: year[pos] != best_year, periods=(p,))
    add("drop_best_year", f"{p} (without {best_year})", r, p, "effect > 0 and t >= 2 (if the period still has data)")
add("drop_best_year", f"pooled (without {best_year})", test(base, keep=lambda pos: year[pos] != best_year), "DISC+CONF+ROB", "(reported only)")


# 7 drop best 5 % of events (top-decile residuals, descending; ties by position)
def drop_top(res_p, frac=0.05, both=False):
    out = {}
    for q in (0, 9):
        x, pos = res_p[q]
        keep = np.ones(len(x), bool)
        fin = np.flatnonzero(np.isfinite(x))
        if q == 9 or both:
            k = math.ceil(frac * len(fin))
            sgn = -1 if q == 9 else 1      # top arm: drop largest; bottom arm (two-sided supplement): drop smallest
            order = fin[np.lexsort((pos[fin], sgn * x[fin]))]
            keep[order[:k]] = False
        out[q] = (np.where(keep, x, np.nan), pos)
    return out


for p in PERIODS:
    add("drop_best_5pct_events", p, test({p: drop_top(base[p])}, periods=(p,)), p, "effect > 0 and t >= 2")
    add("drop_best_5pct_two_sided_SUPPLEMENT", p, test({p: drop_top(base[p], both=True)}, periods=(p,)), p, "(supplementary, non-deciding)")
T = pd.DataFrame(rows)
T.to_csv(OUT / "VP9_RESULT_TABLE_raw.csv", index=False)

# item verdicts (frozen rules, VP9_SPEC.md)
def cells_pass(item, need):
    c = T[T.item == item]
    if not c["available"].all():
        return "UNAVAILABLE", c
    k = int((c["effect"] > 0).sum())
    return ("PASS" if k >= need else "FAIL"), c


summary = []
for item, need in (("month", 10), ("session", 4), ("regime", 3)):
    v_, c = cells_pass(item, need)
    summary.append(dict(item=item, verdict=v_, detail=f"{int((c['effect'] > 0).sum())}/{len(c)} cells positive (need {need})"))
summary.append(dict(item="gc_contract_month", verdict="NOT RUN - STOP (ambiguity A1)", detail="no contract identity in GC data; E003 is a spot test"))
for item in ("one_bar_delay", "drop_best_year", "drop_best_5pct_events"):
    c = T[(T.item == item) & (T.scope.isin(PERIODS))]
    c = c[c["available"]]
    ok = bool(((c["effect"] > 0) & (c["t"] >= 2)).all()) and len(c) > 0
    summary.append(dict(item=item, verdict="PASS" if ok else "FAIL",
                        detail="; ".join(f"{r.scope}: {r.effect:+.4f} t {r.t:+.2f}" for r in c.itertuples())))
summary += [dict(item="cost (2x, one-tick worse fill)", verdict="NOT APPLICABLE (not passed)", detail="magnitude outcome; prereg magnitude bar has no cost item"),
            dict(item="drift removed", verdict="NOT APPLICABLE (not passed)", detail="range is invariant to a constant drift")]
S = pd.DataFrame(summary)
S.to_csv(OUT / "VP9_ITEM_VERDICTS.csv", index=False)
(OUT / "vp9_meta.json").write_text(json.dumps(dict(best_year=int(best_year), cuts=cuts.tolist(), dataset=DS,
                                                   data_root=str(stats.P)), indent=2))
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 120)
print(T.drop(columns=["ci_method", "cell_rule"]).round(4).to_string(index=False))
print(S.to_string(index=False))
