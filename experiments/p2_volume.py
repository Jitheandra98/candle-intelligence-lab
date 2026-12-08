"""Phase 2: GC volume research V1-V9 (PREREGISTRATION_P2.md). gc_5m, roll-adjusted, real volume."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import data, stats  # noqa: E402
from ci.records import check_result_table  # noqa: E402
from ci.controls import frozen_terciles, match_keys  # noqa: E402

import os  # noqa: E402
OUT = Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).resolve().parent / "results")); OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(7)
log = []
pd.set_option("display.width", 240)


def say(s=""):
    print(s); log.append(str(s))


feat = ["rv", "rv_pct", "effort_result", "rr", "rr_pct", "dir", "br", "uw", "lw", "clv", "flat", "session", "rel_activity", "seas_r"]
C = stats.Ctx("gc_5m", feat)
t = C.tday.astype("datetime64[D]")
C.per = np.where(t <= np.datetime64("2025-06-30"), "GDISC", np.where(t <= np.datetime64("2026-09-24"), "GCONF", "GSEEN"))
f2 = C.f.copy(); f2["mtd"] = C.b["mtd"].to_numpy()
C.cuts = frozen_terciles(f2["rel_activity"], C.per == "GDISC")
C.keys = match_keys(f2, C.cuts)
f = C.f
n = C.n

# vol2_share from 1m: volume in minutes 3-4 of the 5m bar / (minutes 0-1 + 3-4); minute 2 left out to split evenly
g1 = data.load_gc("1m")
td1, mtd1 = data.tday_keys(g1.index)
off = mtd1 % 5
v = g1["volume"].to_numpy()
key = pd.MultiIndex.from_arrays([td1, mtd1 // 5])
first = pd.Series(np.where(off <= 1, v, 0.0), index=key).groupby(level=[0, 1]).sum()
second = pd.Series(np.where(off >= 3, v, 0.0), index=key).groupby(level=[0, 1]).sum()
share = (second / (first + second)).where((first + second) > 0)
bkey = pd.MultiIndex.from_arrays([C.b["tday"].to_numpy(), C.b["slot"].to_numpy()])
vol2 = share.reindex(bkey).to_numpy()
del g1
say(f"gc_5m bars {n:,}; periods: " + ", ".join(f"{p} {int((C.per == p).sum()):,}" for p in ("GDISC", "GCONF", "GSEEN")))

# ---------------------------------------------------------------- V1 descriptive
vol = C.b["volume"].to_numpy()
hr = (C.b["mtd"].to_numpy() // 60 + 18) % 24
V1 = pd.DataFrame({"hour_NY": hr, "volume": vol, "per": C.per})[C.per == "GDISC"].groupby("hour_NY")["volume"].median()
say("\nV1 median 5m volume by New York hour (GDISC): " + " ".join(f"{h:02d}:{v_:.0f}" for h, v_ in V1.items()))
say(f"   max/min hourly median ratio {V1.max() / V1.min():.1f}x  -> raw volume is mostly a clock; rv divides by the same slot's median")


# ---------------------------------------------------------------- helpers
def eff_in(pos, s, oc, p):
    r = C.effect(pos, s, oc, periods=(p,)).iloc[0]
    return dict(effect=r.get("effect", np.nan), t=r.get("t", np.nan), n=int(r.get("n", 0)))


def top_bottom(meas, q_lo, q_hi, s_arr, oc, p, base_mask):
    vv = meas
    lo_cut, hi_cut = np.nanquantile(vv[base_mask & (C.per == "GDISC")], [q_lo, q_hi])
    res = {}
    for nm, m in (("top", vv >= hi_cut), ("bot", vv <= lo_cut)):
        pos = np.flatnonzero(m & base_mask & (C.per == p) & C.valid)
        mc = stats.matched_controls(C.keys, pos, C.valid, seed=11)
        cy = pd.Series(stats.signed(C.o, oc, mc["control_pos"].to_numpy(), s_arr[mc["event_pos"].to_numpy()])).groupby(mc["event_pos"].to_numpy()).mean()
        res[nm] = (stats.signed(C.o, oc, pos, s_arr[pos]) - cy.reindex(pos).to_numpy(), pos)
    r = stats.diff_t(res["top"][0], C.tday[res["top"][1]], res["bot"][0], C.tday[res["bot"][1]])
    return dict(effect=r["diff"], t=r["t"], n=r["n_a"] + r["n_b"])


notflat = ~f["flat"].to_numpy()
dirn = f["dir"].to_numpy().astype(float)
ones = np.ones(n)
clvsign = np.where(f["clv"].to_numpy() >= 0.5, 1.0, -1.0)
rvp, rrp = f["rv_pct"].to_numpy(), f["rr_pct"].to_numpy()
hvlr = notflat & (rvp >= 0.9) & (rrp <= 0.4)
lvhr = notflat & (rvp <= 0.3) & (rrp >= 0.8)
effort = np.log(f["effort_result"].to_numpy())

tests = []   # (label, function(period)->dict, kind)
tests.append(("V2 effort/range top-bottom decile -> frange_10", lambda p: top_bottom(effort, 0.1, 0.9, ones, "frange_10", p, notflat & np.isfinite(effort)), "mag"))
tests.append(("V2 effort/range top-bottom decile -> fwd_10 (bar dir)", lambda p: top_bottom(effort, 0.1, 0.9, dirn, "fwd_10", p, notflat & np.isfinite(effort) & (dirn != 0)), "dir"))
for lab, ev in (("V3 high-vol low-range", hvlr), ("V4 low-vol high-range", lvhr)):
    tests.append((f"{lab} -> frange_10", lambda p, ev=ev: eff_in(np.flatnonzero(ev & (C.per == p)), ones[np.flatnonzero(ev & (C.per == p))], "frange_10", p), "mag"))
    tests.append((f"{lab} -> fwd_10 (bar dir)", lambda p, ev=ev: eff_in(np.flatnonzero(ev & (dirn != 0) & (C.per == p)), dirn[np.flatnonzero(ev & (dirn != 0) & (C.per == p))], "fwd_10", p), "dir"))
    tests.append((f"{lab} -> fwd_10 (close location)", lambda p, ev=ev: eff_in(np.flatnonzero(ev & (C.per == p)), clvsign[np.flatnonzero(ev & (C.per == p))], "fwd_10", p), "dir"))
tests.append(("V5 2nd-half volume share top-bottom tercile -> frange_10", lambda p: top_bottom(vol2, 1 / 3, 2 / 3, ones, "frange_10", p, notflat & np.isfinite(vol2)), "mag"))
tests.append(("V5 2nd-half volume share top-bottom tercile -> fwd_10 (bar dir)", lambda p: top_bottom(vol2, 1 / 3, 2 / 3, dirn, "fwd_10", p, notflat & np.isfinite(vol2) & (dirn != 0)), "dir"))

# V6 volume at level attempts
ev = pd.read_parquet(stats.P / "events" / "gc_5m" / "level_attempts.parquet")
ev = ev[~ev["open_beyond"] & (ev["resolution"] != "unresolved")]
ev["rvp"] = rvp[ev["pos_attempt"]]
ev["per"] = C.per[ev["pos_attempt"]]
ev["day"] = C.tday[ev["pos_attempt"]]
ev["acc"] = (ev["resolution"] == "accepted").astype(float)
sgn_away = np.where(ev["side"] == "up", -1.0, 1.0)
okd = C.valid[ev["pos_decision"]]
ev["rev_fwd"] = np.where(okd, C.o["fwd_10"].to_numpy()[ev["pos_decision"]] * sgn_away, np.nan)


def v6a(p):
    D = ev[(ev["per"] == p) & np.isfinite(ev["rvp"])]
    X = np.c_[np.ones(len(D)), D["rvp"]]
    b, se, tt = stats.logit_cluster(D["acc"].to_numpy(), X, D["day"].to_numpy())
    return dict(effect=b[1], t=tt[1], n=len(D))


def v6b(p):
    D = ev[(ev["per"] == p) & ev["resolution"].isin(["wick_sweep"]) & np.isfinite(ev["rev_fwd"])]
    hi, lo = D[D["rvp"] >= 0.7], D[D["rvp"] <= 0.3]
    r = stats.diff_t(hi["rev_fwd"].to_numpy(), hi["day"].to_numpy(), lo["rev_fwd"].to_numpy(), lo["day"].to_numpy())
    return dict(effect=r["diff"], t=r["t"], n=r["n_a"] + r["n_b"])


tests.append(("V6 rv_pct at attempt -> P(accepted) (logit slope)", v6a, "mag"))
tests.append(("V6 wick sweep reversal fwd_10: high minus low volume", v6b, "dir"))

rows = []
for lab, fn, kind in tests:
    r = fn("GDISC")
    rows.append(dict(test=lab, kind=kind, n=r["n"], effect=r["effect"], t=r["t"]))
T = pd.DataFrame(rows)
T["p"] = stats.p_two(T["t"].to_numpy())
T["bh"] = stats.bh(T["p"].to_numpy())
T["disc_pass"] = T["bh"] & (T["t"].abs() >= 3)
T["verdict"] = "NO EFFECT"
for i in np.flatnonzero(T["disc_pass"].to_numpy()):
    cf = tests[i][1]("GCONF"); sn = tests[i][1]("GSEEN")
    T.loc[i, ["conf_n", "conf_effect", "conf_t", "seen_effect", "seen_t"]] = [cf["n"], cf["effect"], cf["t"], sn["effect"], sn["t"]]
    same = np.sign(cf["effect"]) == np.sign(T.loc[i, "effect"])
    T.loc[i, "verdict"] = ("REJECTED (sign flipped)" if not same else
                           "PASSES GDISC+GCONF (provisional: seen period)" if abs(cf["t"]) >= 2 else "OBSERVED, NOT CONFIRMED")
say("\nV2-V6 (BH across all tests; GSEEN = previously inspected window, not a holdout)")
say(T.round(4).to_string(index=False))
check_result_table(T)                         # v0.3.3: conf statistics must carry their n
T.to_csv(OUT / "p2_volume_tests.csv", index=False)

# directional cost check for any directional pass
for i in np.flatnonzero((T["kind"] == "dir") & T["verdict"].str.startswith("PASSES")):
    say(f"   cost check needed for {T.loc[i, 'test']}")

# ---------------------------------------------------------------- V7 / V8 incremental information
seas = f["seas_r"].to_numpy()
y_fr = C.o["frange_10"].to_numpy()
ly = np.log(np.clip(y_fr, 0.02, None))
slot = C.b["slot"].to_numpy()
fx = pd.DataFrame({
    "act": np.log(np.clip(f["rel_activity"].to_numpy(), 0.02, None)),
    "speed": np.log(np.clip(f["rr"].to_numpy(), 0.02, None)),
    "br": f["br"], "uw": f["uw"], "lw": f["lw"], "clv": f["clv"], "dir": f["dir"], "rr_pct": f["rr_pct"],
    "lrv": np.log(np.clip(f["rv"].to_numpy(), 0.01, None)), "rv_pct": f["rv_pct"],
    "leff": np.log(np.clip(f["effort_result"].to_numpy(), 0.01, None)), "vol2": vol2})
use = C.valid & notflat & fx.notna().all(axis=1).to_numpy() & np.isfinite(ly)
dmask = use & (C.per == "GDISC")
slot_mean = pd.Series(ly[dmask]).groupby(slot[dmask]).mean()
fx["slot"] = slot_mean.reindex(slot).to_numpy()
use &= np.isfinite(fx["slot"].to_numpy())
dmask = use & (C.per == "GDISC")
GEO = ["slot", "act", "speed", "br", "uw", "lw", "clv", "dir"]
VOL = ["lrv", "rv_pct", "leff", "vol2"]


def boot_gain(gain, days, reps=1000):
    codes, uniq = pd.factorize(days); G = len(uniq)
    s_ = np.zeros(G); c_ = np.zeros(G)
    np.add.at(s_, codes, gain); np.add.at(c_, codes, 1)
    bs = [s_[k].sum() / c_[k].sum() for k in (RNG.integers(0, G, G) for _ in range(reps))]
    return np.percentile(bs, [2.5, 97.5])


from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

say("\nV7/V8 incremental information of volume (fit GDISC, evaluate GCONF; GSEEN shown for information)")
v78 = []
for p in ("GCONF", "GSEEN"):
    te = use & (C.per == p)
    # V8 range
    pr = {}
    for nm, cols in (("geometry", GEO), ("geometry+volume", GEO + VOL)):
        X = np.c_[np.ones(n), fx[cols].to_numpy()]
        beta = np.linalg.lstsq(X[dmask], ly[dmask], rcond=None)[0]
        pr[nm] = X @ beta
    e0 = (ly[te] - pr["geometry"][te]) ** 2; e1 = (ly[te] - pr["geometry+volume"][te]) ** 2
    ci = boot_gain(e0 - e1, C.tday[te])
    r2 = lambda e: 1 - e.mean() / np.var(ly[te])
    v78.append(dict(period=p, test="V8 log future range: MSE gain from volume", gain=(e0 - e1).mean(), ci_lo=ci[0], ci_hi=ci[1],
                    rel=(e0 - e1).mean() / e0.mean(), R2_geometry=r2(e0), R2_with_volume=r2(e1)))
    # V7 direction (fp11 up-first)
    yb = (C.o["fp11_up"].to_numpy() == 1).astype(float)
    ll = {}
    for nm, cols in (("geometry", GEO), ("geometry+volume", GEO + VOL)):
        sc = StandardScaler().fit(fx.loc[dmask, cols])
        lg = LogisticRegression(max_iter=400).fit(sc.transform(fx.loc[dmask, cols]), yb[dmask])
        q = np.clip(lg.predict_proba(sc.transform(fx.loc[te, cols]))[:, 1], 1e-6, 1 - 1e-6)
        ll[nm] = -(yb[te] * np.log(q) + (1 - yb[te]) * np.log(1 - q))
    g = ll["geometry"] - ll["geometry+volume"]
    ci = boot_gain(g, C.tday[te])
    v78.append(dict(period=p, test="V7 direction (fp11) log-loss gain from volume", gain=g.mean(), ci_lo=ci[0], ci_hi=ci[1],
                    rel=g.mean() / ll["geometry"].mean()))
V78 = pd.DataFrame(v78)
say(V78.round(5).to_string(index=False))
V78.to_csv(OUT / "p2_volume_incremental.csv", index=False)

# ---------------------------------------------------------------- V9 splits
say("\nV9 splits (GDISC+GCONF pooled; reported, no pass claimed)")
sess = f["session"].to_numpy()
terc = C.keys["vol_terc"].to_numpy()
rows = []
both = (C.per == "GDISC") | (C.per == "GCONF")
for nm, m in [(f"session {s or 'other'}", sess == s) for s in ("asia", "london", "ny", "")] + [(f"activity tercile {k}", terc == k) for k in (0, 1, 2)]:
    pos = np.flatnonzero(hvlr & m & both)
    r = C.effect(pos, ones[pos], "frange_10", periods=("GDISC",)).iloc[0]
    X = np.c_[np.ones(n), fx[GEO].to_numpy()]; X2 = np.c_[np.ones(n), fx[GEO + VOL].to_numpy()]
    te = use & m & (C.per == "GCONF")
    b0 = np.linalg.lstsq(X[dmask], ly[dmask], rcond=None)[0]; b1 = np.linalg.lstsq(X2[dmask], ly[dmask], rcond=None)[0]
    gain = ((ly[te] - X[te] @ b0) ** 2 - (ly[te] - X2[te] @ b1) ** 2)
    rows.append(dict(split=nm, hvlr_n_gdisc=int(r.get("n", 0)), hvlr_frange_effect_gdisc=r.get("effect", np.nan), t=r.get("t", np.nan),
                     V8_gain_gconf=gain.mean(), V8_rel_gain=gain.mean() / ((ly[te] - X[te] @ b0) ** 2).mean()))
V9 = pd.DataFrame(rows)
say(V9.round(4).to_string(index=False))
V9.to_csv(OUT / "p2_volume_splits.csv", index=False)
(OUT / "p2_volume.txt").write_text("\n".join(log))
