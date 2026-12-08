"""E001 (wick by location), E009 (regime interaction), E002 (sweep x displacement). PREREGISTRATION.md."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import stats  # noqa: E402
from ci.costs import CostConfig  # noqa: E402
from ci.records import check_result_table  # noqa: E402

DS = sys.argv[1] if len(sys.argv) > 1 else "spot_xau_5m"
import os  # noqa: E402
OUT = Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).resolve().parent / "results")); OUT.mkdir(parents=True, exist_ok=True)
DOWN = ["pdl", "pwl", "asia_l", "london_l", "ny_l", "swing_ext_l"]
UP = ["pdh", "pwh", "asia_h", "london_h", "ny_h", "swing_ext_h"]
feat = ["lw", "uw", "clv", "br", "dir", "rr_pct", "rr_atr", "flat", "vwap", "vwap_sd", "vwap_warm", "inside", "nr7",
        "engulf_body", "lvl_swing_ext_l", "lvl_swing_ext_h"] + [f"lvl_{k}" for k in DOWN + UP]
C = stats.Ctx(DS, feat, cost=CostConfig("MGC", "legacy_study013", DS, proxy=True))   # phase-1 assumption, made explicit
f, b = C.f, C.b
h, l, c = b["high"].to_numpy(), b["low"].to_numpy(), b["close"].to_numpy()
A = C.atr
pd.set_option("display.width", 250)


def run_tests(tests, name):
    """tests: list of (label, pos, s, outcome, onesided). DISC first; CONF+ROB only for discovery passers."""
    rows = []
    for lab, pos, s, oc, one in tests:
        r = C.effect(pos, s, oc, cost=oc.startswith("fwd"), periods=("DISC",)).iloc[0].to_dict()
        r.update(test=lab, outcome=oc, onesided=one)
        rows.append(r)
    T = pd.DataFrame(rows)
    T["p"] = np.where(T["onesided"], norm.sf(T["t"]), stats.p_two(T["t"]))
    T["bh"] = stats.bh(T["p"].to_numpy())
    T["disc_pass"] = T["bh"] & np.where(T["onesided"], T["t"] >= 3, T["t"].abs() >= 3)
    extra = []
    for i, (lab, pos, s, oc, one) in enumerate(tests):
        if not T.loc[i, "disc_pass"]:
            extra.append({})
            continue
        e = C.effect(pos, s, oc, cost=oc.startswith("fwd"), periods=("CONF", "ROB"))
        cf, rb = e.iloc[0].to_dict(), e.iloc[1].to_dict()
        same = np.sign(cf.get("effect", np.nan)) == np.sign(T.loc[i, "effect"])
        ok_cost = (not oc.startswith("fwd")) or (T.loc[i, "net_event_mean"] > 0 and cf.get("net_event_mean", -1) > 0
                                                  and cf.get("net2_event_mean", -1) > 0)
        v = ("REJECTED (sign flipped)" if not same else
             "PASSES DISC+CONF (adversarial pending)" if (abs(cf["t"]) >= 2 and ok_cost) else
             "REAL BUT BELOW COSTS" if abs(cf["t"]) >= 2 else "OBSERVED, NOT VALIDATED")
        extra.append(dict(conf_n=cf.get("n"), conf_effect=cf.get("effect"), conf_t=cf.get("t"),
                          conf_net=cf.get("net_event_mean"), rob_n=rb.get("n"), rob_effect=rb.get("effect"), rob_t=rb.get("t"), verdict=v))
    T = pd.concat([T, pd.DataFrame(extra)], axis=1)
    T.loc[~T["disc_pass"], "verdict"] = "NO EFFECT"
    check_result_table(T)                     # v0.3.3: conf/rob statistics must carry their n
    T.to_csv(OUT / f"{name}_{DS}.csv", index=False)
    cols = [x for x in ["test", "outcome", "n", "event_mean", "control_mean", "effect", "t", "bh", "net_event_mean",
                        "conf_effect", "conf_t", "conf_net", "rob_effect", "rob_t", "verdict"] if x in T.columns]
    print(f"\n=== {name} ({DS})\n" + T[cols].round(4).to_string())
    return T


# ---------------------------------------------------------------- E001
notflat = ~f["flat"].to_numpy()
rrp = f["rr_pct"].to_numpy()
bull = notflat & (f["lw"].to_numpy() >= 0.5) & (rrp >= 0.5) & (f["clv"].to_numpy() >= 0.5)
bear = notflat & (f["uw"].to_numpy() >= 0.5) & (rrp >= 0.5) & (f["clv"].to_numpy() <= 0.5)
swept_dn = np.zeros(C.n, bool)
for k in DOWN:
    L = f[f"lvl_{k}"].to_numpy()
    swept_dn |= np.isfinite(L) & (l < L) & (c > L)
swept_up = np.zeros(C.n, bool)
for k in UP:
    L = f[f"lvl_{k}"].to_numpy()
    swept_up |= np.isfinite(L) & (h > L) & (c < L)
warm = f["vwap_warm"].to_numpy()
band_dn = warm & (l <= f["vwap"].to_numpy() - f["vwap_sd"].to_numpy())
band_up = warm & (h >= f["vwap"].to_numpy() + f["vwap_sd"].to_numpy())
sl, sh = f["lvl_swing_ext_l"].to_numpy(), f["lvl_swing_ext_h"].to_numpy()
near_dn = np.isfinite(sl) & (np.abs(l - sl) <= 0.25 * A)
near_up = np.isfinite(sh) & (np.abs(h - sh) <= 0.25 * A)


def loc(swept, band, near):
    return np.select([swept, band, near], [1, 2, 3], 4)


loc_b, loc_s = loc(swept_dn, band_dn, near_dn), loc(swept_up, band_up, near_up)
NAMES = {1: "L1 swept level", 2: "L2 VWAP band", 3: "L3 near swing", 4: "L4 none"}
tests = []
for side, ev, lc, s in (("bull lower-wick", bull, loc_b, 1), ("bear upper-wick", bear, loc_s, -1)):
    for k in (1, 2, 3, 4):
        pos = np.flatnonzero(ev & (lc == k))
        tests.append((f"{side} {NAMES[k]}", pos, np.full(len(pos), s), "fwd_10", True))
E1 = run_tests(tests, "e001")
# pre-registered key contrast L1 - L4 (DISC), secondary outcomes reported for completeness
for side, ev, lc, s in (("bull", bull, loc_b, 1), ("bear", bear, loc_s, -1)):
    d = []
    for k in (1, 4):
        pos = np.flatnonzero(ev & (lc == k) & (C.per == "DISC") & C.valid)
        d.append((stats.signed(C.o, "fwd_10", pos, np.full(len(pos), s)), C.tday[pos]))
    r = stats.diff_t(d[0][0], d[0][1], d[1][0], d[1][1])
    print(f"E001 contrast {side} L1 swept - L4 none (DISC): diff {r['diff']:+.4f} ATR, t {r['t']:+.2f}")
    for oc in ("fp11", "frange_10", "mfe_10", "mae_10"):
        pos = np.flatnonzero(ev & (C.per == "DISC") & C.valid)
        e = C.effect(pos, np.full(len(pos), s), oc).iloc[0]
        print(f"   secondary {side} all-wicks {oc}: effect {e['effect']:+.4f} t {e['t']:+.2f}")

# ---------------------------------------------------------------- E009
terc = C.keys["vol_terc"].to_numpy()
d = f["dir"].to_numpy()
fam = {
    "full-body expansion": (notflat & (f["br"].to_numpy() >= 0.8) & (rrp >= 0.8), d.astype(float), "fwd_10"),
    "engulfing body": (f["engulf_body"].to_numpy() != 0, f["engulf_body"].to_numpy().astype(float), "fwd_10"),
    "wick rejection": (bull | bear, np.where(bull, 1.0, -1.0), "fwd_10"),
    "inside bar": (f["inside"].to_numpy(), np.ones(C.n), "frange_10"),
    "NR7": (f["nr7"].to_numpy() & notflat, np.ones(C.n), "frange_10"),
}
tests9, inter = [], []
for nm, (ev, s, oc) in fam.items():
    for tt, tn in ((0, "LOW"), (1, "MID"), (2, "HIGH")):
        pos = np.flatnonzero(ev & (terc == tt))
        tests9.append((f"{nm} | {tn} activity", pos, s[pos], oc, False))
E9 = run_tests(tests9, "e009")
rows = []
for nm, (ev, s, oc) in fam.items():
    res = {}
    for tt in (0, 2):
        pos = np.flatnonzero(ev & (terc == tt) & (C.per == "DISC") & C.valid)
        mc = stats.matched_controls(C.keys, np.flatnonzero(ev), C.valid, seed=1)
        mc = mc[np.isin(mc["event_pos"], pos)]
        cy = pd.Series(stats.signed(C.o, oc, mc["control_pos"].to_numpy(), s[mc["event_pos"].to_numpy()])).groupby(mc["event_pos"].to_numpy()).mean()
        res[tt] = (stats.signed(C.o, oc, pos, s[pos]) - cy.reindex(pos).to_numpy(), C.tday[pos])
    r = stats.diff_t(res[2][0], res[2][1], res[0][0], res[0][1])
    rows.append(dict(family=nm, outcome=oc, interaction_HIGH_minus_LOW=r["diff"], t=r["t"]))
I9 = pd.DataFrame(rows)
I9["p"] = stats.p_two(I9["t"])
allp = np.r_[E9["p"].to_numpy(), I9["p"].to_numpy()]
I9["bh_all20"] = stats.bh(allp)[-len(I9):]
I9.to_csv(OUT / f"e009_interaction_{DS}.csv", index=False)
print("\nE009 interaction (DISC):\n" + I9.round(4).to_string())

# ---------------------------------------------------------------- E002 (2x2 landmark design)
ev = pd.read_parquet(stats.P / "events" / DS / "level_attempts.parquet")
rev = ev[ev["resolution"].isin(["wick_sweep", "failed_break"])]
rows = []
for side, s, refside in (("bull", 1, "down"), ("bear", -1, "up")):
    S = np.zeros(C.n, bool)
    conf = rev.loc[rev["side"] == refside, "pos_confirm"].to_numpy() + 3
    S[conf[conf < C.n]] = True
    dbar = (f["dir"].to_numpy() == s) & (f["br"].to_numpy() >= 0.6) & (f["rr_atr"].to_numpy() >= 1.2) & \
        ((f["clv"].to_numpy() >= 0.7) if s == 1 else (f["clv"].to_numpy() <= 0.3))
    D = np.zeros(C.n, bool)
    for k in (0, 1, 2):
        D[k:] |= dbar[: C.n - k]
    y = stats.signed(C.o, "fwd_10", np.arange(C.n), np.full(C.n, s))
    for p in ("DISC", "CONF", "ROB"):
        m = C.valid & (C.per == p) & np.isfinite(y)
        X = np.c_[np.ones(m.sum()), S[m], D[m], (S & D)[m]]
        beta, se, t, n, G = stats.ols_cluster(y[m], X.astype(float), C.tday[m])
        cells = {k: (int(((S == a) & (D == bb) & m).sum()), float(np.nanmean(y[(S == a) & (D == bb) & m])))
                 for k, a, bb in (("SD", 1, 1), ("S~D", 1, 0), ("~SD", 0, 1), ("~S~D", 0, 0))}
        sd_vs_s = stats.diff_t(y[S & D & m], C.tday[S & D & m], y[S & ~D & m], C.tday[S & ~D & m])
        rows.append(dict(side=side, period=p, interaction=beta[3], t_interaction=t[3], sweep_main=beta[1], t_sweep=t[1],
                         disp_main=beta[2], t_disp=t[2], SD_minus_SnotD=sd_vs_s["diff"], t_SD_vs_SnotD=sd_vs_s["t"],
                         **{f"n_{k}": v[0] for k, v in cells.items()}, **{f"mean_{k}": v[1] for k, v in cells.items()}))
E2 = pd.DataFrame(rows)
disc = E2[E2.period == "DISC"].copy()
disc["p"] = norm.sf(disc["t_interaction"])
disc["bh"] = stats.bh(disc["p"].to_numpy())
print("\nE002 (bh on DISC interaction):", disc[["side", "t_interaction", "bh"]].to_dict("records"))
E2.to_csv(OUT / f"e002_{DS}.csv", index=False)
print(E2.round(4).to_string())
