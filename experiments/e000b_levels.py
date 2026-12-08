"""E000b (amendment A1, outward placebo, no open-beyond attempts): are Desk Context levels different from placebo levels? (PREREGISTRATION.md)"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import build, events, stats  # noqa: E402
from ci.records import check_result_table  # noqa: E402

DS = sys.argv[1] if len(sys.argv) > 1 else "spot_xau_5m"
import os  # noqa: E402
OUT = Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).resolve().parent / "results")); OUT.mkdir(parents=True, exist_ok=True)
OUT.mkdir(exist_ok=True)
GROUP = {"pdh": "day_week", "pdl": "day_week", "pwh": "day_week", "pwl": "day_week",
         "asia_h": "session", "asia_l": "session", "london_h": "session", "london_l": "session",
         "ny_h": "session", "ny_l": "session", "swing_ext_h": "swing", "swing_ext_l": "swing"}

lvl_cols = [f"lvl_{k}" for k in build.LEVEL_REFS]
b, f, o = stats.load(DS, lvl_cols + ["atr_prev", "h1_atr", "session"], ["fwd_10", "valid_20", "fp11_up", "frange_10"])
atr = f["atr_prev"].to_numpy()
h1atr = f["h1_atr"].to_numpy()
rng = np.random.default_rng(0)

real_lv, plac_lv = {}, {}
for k, side in build.LEVEL_REFS.items():
    lv = f[f"lvl_{k}"].to_numpy()
    real_lv[k] = (lv, side)
    inst = np.cumsum(np.r_[True, (lv[1:] != lv[:-1]) & ~(np.isnan(lv[1:]) & np.isnan(lv[:-1]))])
    first = np.r_[0, np.flatnonzero(np.diff(inst)) + 1]
    a = h1atr[first]
    a = np.where(np.isfinite(a), a, np.nanmedian(h1atr))
    delta = (1.0 if side == "up" else -1.0) * rng.uniform(0.5, 1.5, len(first)) * a
    plac_lv[k] = (lv + delta[inst - 1], side)

ev_r = events.level_attempts(b, atr, real_lv)
ev_p = events.level_attempts(b, atr, plac_lv)
ev_p.to_parquet(OUT / f"e000b_placebo_attempts_{DS}.parquet", index=False)
tday = b["tday"].to_numpy()
fwd = o["fwd_10"].to_numpy(); valid = o["valid_20"].to_numpy()
per = stats.period(tday)


def prep(ev):
    ev = ev.copy()
    ev["group"] = ev["ref"].map(GROUP)
    ev["day"] = tday[ev["pos_attempt"]]
    ev["per"] = per[ev["pos_attempt"]]
    ev["wick"] = (ev["resolution"] == "wick_sweep").astype(float)
    ev["acc"] = (ev["resolution"] == "accepted").astype(float)
    rev = ev["resolution"].isin(["wick_sweep", "failed_break"])
    s = np.where(ev["side"] == "up", -1.0, 1.0)
    pd_ = ev["pos_decision"].to_numpy()
    ok = valid[pd_]
    ev["rev_fwd"] = np.where(rev & ok, fwd[pd_] * s, np.nan)
    return ev


R, Pl = prep(ev_r[~ev_r["open_beyond"]]), prep(ev_p[~ev_p["open_beyond"]])
rows = []
for side in ("up", "down"):
    for g in ("day_week", "session", "swing"):
        for test, col, onesided in (("a_P(wick)", "wick", False), ("b_P(accepted)", "acc", False), ("c_reversal_fwd10", "rev_fwd", True)):
            def cell(E, p):
                m = (E["side"] == side) & (E["group"] == g) & (E["per"] == p) & np.isfinite(E[col])
                return E.loc[m, col].to_numpy(), E.loc[m, "day"].to_numpy()
            xa, ga = cell(R, "DISC"); xb, gb = cell(Pl, "DISC")
            r = stats.diff_t(xa, ga, xb, gb)
            rows.append(dict(side=side, group=g, test=test, onesided=onesided, real=float(np.nanmean(xa)),
                             placebo=float(np.nanmean(xb)), diff=r["diff"], t=r["t"], n_real=r["n_a"], n_plac=r["n_b"]))
T = pd.DataFrame(rows)
T["p"] = np.where(T["onesided"], 1 - __import__("scipy").stats.norm.cdf(T["t"]), stats.p_two(T["t"]))
T["bh"] = stats.bh(T["p"].to_numpy())
T["disc_pass"] = T["bh"] & np.where(T["onesided"], T["t"] >= 3, T["t"].abs() >= 3)

# confirmation only for discovery passers
conf = []
for i, r in T[T["disc_pass"]].iterrows():
    col = {"a_P(wick)": "wick", "b_P(accepted)": "acc", "c_reversal_fwd10": "rev_fwd"}[r["test"]]
    def cell(E, p):
        m = (E["side"] == r["side"]) & (E["group"] == r["group"]) & (E["per"] == p) & np.isfinite(E[col])
        return E.loc[m, col].to_numpy(), E.loc[m, "day"].to_numpy()
    xa, ga = cell(R, "CONF"); xb, gb = cell(Pl, "CONF")
    c = stats.diff_t(xa, ga, xb, gb)
    xa2, ga2 = cell(R, "ROB"); xb2, gb2 = cell(Pl, "ROB")
    rb = stats.diff_t(xa2, ga2, xb2, gb2)
    same = np.sign(c["diff"]) == np.sign(r["diff"])
    conf.append(dict(idx=i, conf_real=float(np.nanmean(xa)), conf_plac=float(np.nanmean(xb)), conf_diff=c["diff"],
                     conf_t=c["t"], conf_n=c["n_a"], conf_n_plac=c["n_b"], rob_diff=rb["diff"], rob_t=rb["t"],
                     rob_n=rb["n_a"], rob_n_plac=rb["n_b"],
                     verdict="CONFIRMED" if (same and abs(c["t"]) >= 2) else ("SIGN FLIPPED" if not same else "NOT CONFIRMED")))
C = pd.DataFrame(conf).set_index("idx") if conf else pd.DataFrame()
T = T.join(C) if len(C) else T
check_result_table(T)                         # v0.3.3: conf/rob statistics must carry their n
T.to_csv(OUT / f"e000b_{DS}.csv", index=False)

# descriptive base rates (no test)
m = valid & (per == "DISC")
base = pd.DataFrame({"session": f["session"].to_numpy()[m], "fwd_10": fwd[m], "fp11_up": o["fp11_up"].to_numpy()[m],
                     "frange_10": o["frange_10"].to_numpy()[m]}).replace("", "other")
B = base.groupby("session").agg(n=("fwd_10", "size"), mean_fwd10=("fwd_10", "mean"), sd_fwd10=("fwd_10", "std"),
                                p_up_first=("fp11_up", lambda x: np.mean(x == 1)), p_dn_first=("fp11_up", lambda x: np.mean(x == -1)),
                                frange10=("frange_10", "mean"))
B.to_csv(OUT / f"e000b_base_rates_{DS}.csv")
pd.set_option("display.width", 250)
print(T.drop(columns=["onesided"]).round(4).to_string())
print(B.round(4).to_string())
print("real attempts", len(R), "placebo attempts", len(Pl))
