"""M4: E006, E005, E007, E004, E003, E010 (PREREGISTRATION.md)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import stats  # noqa: E402
from ci.records import check_result_table  # noqa: E402

DS = sys.argv[1] if len(sys.argv) > 1 else "spot_xau_5m"
import os  # noqa: E402
OUT = Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).resolve().parent / "results")); OUT.mkdir(parents=True, exist_ok=True)
pd.set_option("display.width", 250)
feat = ["dir", "rr", "rr_pct", "p_eff", "br", "uw", "lw", "clv", "rr_atr", "p_hl_order", "p_t_high", "p_t_low",
        "p_early_share", "p_n_rev", "p_pullback_atr", "flat"]
C = stats.Ctx(DS, feat)
f, b = C.f, C.b
h, l, c = b["high"].to_numpy(), b["low"].to_numpy(), b["close"].to_numpy()
ev = pd.read_parquet(stats.P / "events" / DS / "level_attempts.parquet")
plac = pd.read_parquet(OUT / f"e000b_placebo_attempts_{DS}.parquet")
plac = plac[~plac["open_beyond"]]
ev_r = ev[~ev["open_beyond"]]
REPORT = []


def show(title, df):
    s = f"\n=== {title}\n" + df.round(4).to_string()
    print(s)
    REPORT.append(s)


def finalize(T, tests, name):
    """BH + CONF/ROB for discovery passers (tests: list of (label, pos, s, outcome, onesided))."""
    T["p"] = np.where(T["onesided"], norm.sf(T["t"]), stats.p_two(T["t"]))
    T["bh"] = stats.bh(T["p"].to_numpy())
    T["disc_pass"] = T["bh"] & np.where(T["onesided"], T["t"] >= 3, T["t"].abs() >= 3)
    T["verdict"] = "NO EFFECT"
    for i in np.flatnonzero(T["disc_pass"].to_numpy()):
        fn = tests[i]
        cf, rb = fn("CONF"), fn("ROB")
        T.loc[i, ["conf_effect", "conf_t", "conf_n", "rob_effect", "rob_t", "rob_n"]] = [cf["effect"], cf["t"], cf["n"], rb["effect"], rb["t"], rb["n"]]
        same = np.sign(cf["effect"]) == np.sign(T.loc[i, "effect"])
        T.loc[i, "verdict"] = ("REJECTED (sign flipped)" if not same else
                               "PASSES DISC+CONF (adversarial pending)" if abs(cf["t"]) >= 2 else "OBSERVED, NOT VALIDATED")
    check_result_table(T)                     # v0.3.3: conf/rob statistics must carry their n
    T.to_csv(OUT / f"{name}_{DS}.csv", index=False)
    return T


def eff_fn(pos, s, oc):
    def fn(p):
        r = C.effect(pos, s, oc, periods=(p,)).iloc[0]
        return dict(effect=r.get("effect", np.nan), t=r.get("t", np.nan), n=r.get("n", 0))
    return fn


def diff_fn(ya, pa, yb, pb):
    def fn(p):
        ma, mb = (C.per[pa] == p) & np.isfinite(ya), (C.per[pb] == p) & np.isfinite(yb)
        r = stats.diff_t(ya[ma], C.tday[pa][ma], yb[mb], C.tday[pb][mb])
        return dict(effect=r["diff"], t=r["t"], n=r["n_a"])
    return fn


# ------------------------------------------------------------- E006 acceptance vs simple breakout
br = ev_r[ev_r["resolution"] != "wick_sweep"].copy()
br["land"] = br["pos_attempt"] + 2
br = br[br["land"] < C.n]
acc = (br["resolution"] == "accepted") & (br["pos_confirm"] <= br["land"])
fail = br["resolution"].isin(["failed_break"]) & (br["pos_confirm"] <= br["land"])
pend = ~acc & ~fail
tests, rows = [], []
for side, s in (("up", 1), ("down", -1)):
    m = br["side"] == side
    la, lp = br.loc[m & acc, "land"].to_numpy(), br.loc[m & pend, "land"].to_numpy()
    la, lp = la[C.valid[la]], lp[C.valid[lp]]
    ya, yp = stats.signed(C.o, "fwd_10", la, np.full(len(la), s)), stats.signed(C.o, "fwd_10", lp, np.full(len(lp), s))
    fn = diff_fn(ya, la, yp, lp)
    r = fn("DISC"); rows.append(dict(test=f"{side}: ACC - PEND (break dir)", n=r["n"], effect=r["effect"], t=r["t"], onesided=True)); tests.append(fn)
    lf = br.loc[m & fail, "land"].to_numpy()
    fn = eff_fn(lf, np.full(len(lf), -s), "fwd_10")
    r = fn("DISC"); rows.append(dict(test=f"{side}: FAIL vs control (reversal dir)", n=r["n"], effect=r["effect"], t=r["t"], onesided=True)); tests.append(fn)
    ls = br.loc[m, "pos_attempt"].to_numpy()
    fn = eff_fn(ls, np.full(len(ls), s), "fwd_10")
    r = fn("DISC"); rows.append(dict(test=f"{side}: simple break vs control (break dir)", n=r["n"], effect=r["effect"], t=r["t"], onesided=True)); tests.append(fn)
show("E006 acceptance vs breakout", finalize(pd.DataFrame(rows), tests, "e006"))

# ------------------------------------------------------------- E005 attempt-number hazard (real vs outward placebo)
def hazard(E, label):
    E = E[E["resolution"] != "unresolved"].copy()
    E["n"] = np.minimum(E["attempt_no"], 4)
    E["acc"] = (E["resolution"] == "accepted").astype(float)
    E["day"] = C.tday[E["pos_attempt"]]
    E["per"] = C.per[E["pos_attempt"]]
    E["placebo"] = float(label == "placebo")
    return E


H = pd.concat([hazard(ev_r, "real"), hazard(plac, "placebo")])
tab = H.groupby(["per", "placebo", "n"])["acc"].agg(["mean", "size"]).unstack("n")
show("E005 hazard P(accepted | attempt n) [placebo 0=real 1=outward placebo]", tab)
rows, tests = [], []


def e005(p):
    D = H[H["per"] == p]
    X = np.c_[np.ones(len(D)), D["n"], D["placebo"], D["n"] * D["placebo"]]
    pr, se, tv = stats.logit_cluster(D["acc"].to_numpy(), X, D["day"].to_numpy())
    return dict(effect=-pr[3], t=-tv[3], n=len(D), slope_real=pr[1], slope_plac=pr[1] + pr[3])


r = e005("DISC")
rows.append(dict(test="slope(real) - slope(placebo), logit acc ~ n", n=r["n"], effect=r["effect"], t=r["t"],
                 slope_real=r["slope_real"], slope_placebo=r["slope_plac"], onesided=False))
show("E005 test", finalize(pd.DataFrame(rows), [e005], "e005"))

# ------------------------------------------------------------- E007 retests after acceptance
def retests(E):
    out = []
    for r in E[E["resolution"] == "accepted"].itertuples():
        up = r.side == "up"
        L, A = r.level, r.atr
        away, n, inret = True, 0, False
        for j in range(r.pos_confirm + 1, min(r.pos_confirm + 97, C.n)):
            near = (l[j] <= L + 0.1 * A) if up else (h[j] >= L - 0.1 * A)
            far = (h[j] >= L + 0.5 * A) if up else (l[j] <= L - 0.5 * A)
            back = (c[j] < L) if up else (c[j] > L)
            if not inret and away and near:
                inret, away, n = True, False, n + 1
            if inret:
                if back:
                    out.append((n, 1.0, r.pos_attempt)); break
                if far:
                    out.append((n, 0.0, r.pos_attempt)); inret, away = False, True
    return pd.DataFrame(out, columns=["n", "fail", "pos"])


RT = pd.concat([retests(ev_r).assign(placebo=0.0), retests(plac).assign(placebo=1.0)])
RT["n3"] = np.minimum(RT["n"], 3)
RT["day"] = C.tday[RT["pos"]]
RT["per"] = C.per[RT["pos"]]
show("E007 P(fail | retest n)", RT.groupby(["per", "placebo", "n3"])["fail"].agg(["mean", "size"]).unstack("n3"))


def e007(p):
    D = RT[RT["per"] == p]
    X = np.c_[np.ones(len(D)), D["n3"], D["placebo"], D["n3"] * D["placebo"]]
    pr, se, tv = stats.logit_cluster(D["fail"].to_numpy(), X, D["day"].to_numpy())
    return dict(effect=-pr[3], t=-tv[3], n=len(D), slope_real=pr[1], slope_plac=pr[1] + pr[3])


r = e007("DISC")
show("E007 test", finalize(pd.DataFrame([dict(test="slope(real) - slope(placebo), logit fail ~ retest n", n=r["n"],
                                              effect=r["effect"], t=r["t"], slope_real=r["slope_real"],
                                              slope_placebo=r["slope_plac"], onesided=False)]), [e007], "e007"))

# ------------------------------------------------------------- E004 large candle then compression
rr = f["rr"].to_numpy(); d = f["dir"].to_numpy()
moth = np.flatnonzero((rr >= 2.0) & (d != 0))
comp_end, comp_dir, ctl_dir, ctl_pos = [], [], [], []
for i in moth:
    if i + 26 >= C.n:
        continue
    mh, ml = h[i], l[i]
    k = 0
    while k < 6 and h[i + 1 + k] <= mh and l[i + 1 + k] >= ml:
        k += 1
    start = i + 1 + k if 2 <= k <= 5 else (i + 1 if k == 0 else None)
    if start is None:
        continue
    seg = c[start:start + 20]
    out = np.flatnonzero((seg > mh) | (seg < ml))
    bdir = 0 if not len(out) else (1 if seg[out[0]] > mh else -1)
    if k >= 2:
        comp_end.append(i + k); comp_dir.append((bdir * d[i], i))
    else:
        ctl_dir.append((bdir * d[i], i))
cd = pd.DataFrame(comp_dir, columns=["same", "pos"]); cc = pd.DataFrame(ctl_dir, columns=["same", "pos"])
cd = cd[cd["same"] != 0]; cc = cc[cc["same"] != 0]
ya, pa = (cd["same"] > 0).astype(float).to_numpy(), cd["pos"].to_numpy()
yb, pb = (cc["same"] > 0).astype(float).to_numpy(), cc["pos"].to_numpy()
ce = np.array(comp_end)
s_ce = d[ce - np.array([x[1] for x in comp_dir]) * 0 - (ce - np.array([x[1] for x in comp_dir]))]
tests = [diff_fn(ya, pa, yb, pb), eff_fn(ce, s_ce, "fwd_10")]
rows = []
r = tests[0]("DISC"); rows.append(dict(test="P(break with mother) compression - no-compression", n=r["n"], effect=r["effect"], t=r["t"], onesided=False,
                                       p_comp=float(np.mean(ya[C.per[pa] == "DISC"])), p_ctrl=float(np.mean(yb[C.per[pb] == "DISC"]))))
r = tests[1]("DISC"); rows.append(dict(test="fwd_10 (mother dir) after compression vs control", n=r["n"], effect=r["effect"], t=r["t"], onesided=False))
show("E004 large candle then compression", finalize(pd.DataFrame(rows), tests, "e004"))

# ------------------------------------------------------------- E003 speed deciles
dirbar = (d != 0) & ~f["flat"].to_numpy()
rows, tests = [], []
dec_tab = []
for meas in ("rr_pct", "p_eff"):
    v = f[meas].to_numpy()
    cuts = np.nanquantile(v[(C.per == "DISC") & dirbar], np.linspace(0.1, 0.9, 9))
    dec = np.digitize(v, cuts)
    for oc in ("fwd_10", "frange_10"):
        means = []
        for q in range(10):
            pos = np.flatnonzero(dirbar & (dec == q) & (C.per == "DISC"))
            pos = pos[np.random.default_rng(q).choice(len(pos), min(len(pos), 40000), replace=False)]
            e = C.effect(pos, d[pos].astype(float), oc).iloc[0]
            means.append(e["effect"])
        rho = spearmanr(range(10), means).correlation
        dec_tab.append(dict(measure=meas, outcome=oc, rho=rho, **{f"d{q}": m for q, m in enumerate(means)}))

        def fn(p, meas=meas, oc=oc, dec=dec):
            res = {}
            for q in (0, 9):
                pos = np.flatnonzero(dirbar & (dec == q) & (C.per == p) & C.valid)
                mc = stats.matched_controls(C.keys, pos, C.valid, seed=q)
                cy = pd.Series(stats.signed(C.o, oc, mc["control_pos"].to_numpy(), d[mc["event_pos"].to_numpy()].astype(float))).groupby(mc["event_pos"].to_numpy()).mean()
                res[q] = (stats.signed(C.o, oc, pos, d[pos].astype(float)) - cy.reindex(pos).to_numpy(), pos)
            r = stats.diff_t(res[9][0], C.tday[res[9][1]], res[0][0], C.tday[res[0][1]])
            return dict(effect=r["diff"], t=r["t"], n=r["n_a"] + r["n_b"])
        r = fn("DISC")
        rows.append(dict(test=f"{meas} top - bottom decile, {oc}", n=r["n"], effect=r["effect"], t=r["t"], onesided=False))
        tests.append(fn)
show("E003 decile effects (DISC, event - control)", pd.DataFrame(dec_tab))
show("E003 tests", finalize(pd.DataFrame(rows), tests, "e003"))

# ------------------------------------------------------------- E010 path features beyond geometry
from sklearn.linear_model import LinearRegression, LogisticRegression  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

G = ["br", "uw", "lw", "clv", "dir", "rr_pct", "rr_atr"]
PTH = ["p_hl_order", "p_t_high", "p_t_low", "p_eff", "p_early_share", "p_n_rev", "p_pullback_atr"]
X = f[G + PTH].copy()
X["p_early_share"] = X["p_early_share"].clip(-3, 3)
X["p_pullback_atr"] = X["p_pullback_atr"].clip(0, 5)
X["rr_atr"] = X["rr_atr"].clip(0, 6)
y_fp = (C.o["fp11_up"].to_numpy() == 1).astype(float)
y_fr = C.o["frange_10"].to_numpy()
ok = C.valid & X.notna().all(axis=1).to_numpy() & np.isfinite(y_fr) & ~f["flat"].to_numpy()
tr = np.flatnonzero(ok & (C.per == "DISC")); tr = np.random.default_rng(0).choice(tr, min(300000, len(tr)), replace=False)
rows = []
for p in ("CONF", "ROB"):
    te = np.flatnonzero(ok & (C.per == p))
    res = {}
    for nm, cols in (("geom", G), ("geom+path", G + PTH)):
        sc = StandardScaler().fit(X.iloc[tr][cols])
        lg = LogisticRegression(max_iter=300).fit(sc.transform(X.iloc[tr][cols]), y_fp[tr])
        pr = np.clip(lg.predict_proba(sc.transform(X.iloc[te][cols]))[:, 1], 1e-6, 1 - 1e-6)
        ll = -(y_fp[te] * np.log(pr) + (1 - y_fp[te]) * np.log(1 - pr))
        lr = LinearRegression().fit(sc.transform(X.iloc[tr][cols]), y_fr[tr])
        se = (y_fr[te] - lr.predict(sc.transform(X.iloc[te][cols]))) ** 2
        res[nm] = (ll, se)
    for k, nm in ((0, "fp11 log-loss gain"), (1, "frange_10 squared-error gain")):
        gain = res["geom"][k] - res["geom+path"][k]
        r = stats.mean_t(gain, C.tday[te])
        base = res["geom"][k].mean() if k == 0 else np.var(y_fr[te])
        rows.append(dict(period=p, test=nm, mean_gain=r["mean"], t=r["t"], rel_gain=r["mean"] / base,
                         ci_lo=r["mean"] - 1.96 * r["se"], ci_hi=r["mean"] + 1.96 * r["se"],
                         verdict="PATH ADDS INFORMATION" if r["mean"] - 1.96 * r["se"] > 0 else "NO GAIN"))
E10 = pd.DataFrame(rows)
E10.to_csv(OUT / f"e010_{DS}.csv", index=False)
show("E010 path features beyond geometry (fit DISC, evaluate out of sample)", E10)
(OUT / f"m4_report_{DS}.txt").write_text("\n".join(REPORT))
