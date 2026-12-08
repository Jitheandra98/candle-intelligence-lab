"""E008 sequence discovery (PREREGISTRATION.md): 3- and 4-bar symbol sequences, BH q=0.10, shuffled-within-day null."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import stats  # noqa: E402
from ci.costs import CostConfig  # noqa: E402
COST = CostConfig("MGC", "legacy_study013", "spot_xau_5m", proxy=True)   # phase-1 assumption, made explicit

DS = sys.argv[1] if len(sys.argv) > 1 else "spot_xau_5m"
import os  # noqa: E402
OUT = Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).resolve().parent / "results")); OUT.mkdir(parents=True, exist_ok=True)
C = stats.Ctx(DS, ["dir", "rr_pct", "clv", "flat"])
f = C.f
d = f["dir"].to_numpy(); rp = f["rr_pct"].to_numpy(); cl = f["clv"].to_numpy()
size = np.digitize(rp, [1 / 3, 2 / 3]); loc = np.digitize(np.nan_to_num(cl, nan=0.5), [1 / 3, 2 / 3])
sym = np.where((d == 0) | f["flat"].to_numpy() | np.isnan(rp), 18, (d > 0) * 9 + size * 3 + loc).astype(np.int64)
gap = C.b["gap_before"].to_numpy() > 0
tday = C.tday
fwd = C.o["fwd_10"].to_numpy()
# residual vs (slot30 x activity tercile) cell mean, cell means from DISCOVERY only
cell = C.keys["slot30"].to_numpy() * 10 + C.keys["vol_terc"].to_numpy()
disc_ok = C.valid & (C.per == "DISC") & np.isfinite(fwd)
cm = pd.Series(fwd[disc_ok]).groupby(cell[disc_ok]).mean()
resid = fwd - cm.reindex(cell).to_numpy()
SYMS = [f"{'+' if k >= 9 else '-'}{'SML'[(k % 9) // 3]}{'lmh'[k % 3]}" for k in range(18)] + ["0"]


def seq_codes(s, L):
    code = np.zeros(len(s), np.int64)
    ok = np.ones(len(s), bool)
    for k in range(L):
        sh = np.r_[np.full(k, -1), s[: len(s) - k]]
        code = code * 19 + np.where(sh < 0, 0, sh)
        if k < L - 1:
            g = np.r_[np.full(k, True), gap[: len(s) - k]] if k > 0 else gap
            ok &= ~np.r_[np.full(k, True), np.zeros(len(s) - k, bool)]
            ok &= ~np.r_[gap[k:], np.zeros(k, bool)][::1] if False else ok
    # all bars of the window must lie in one gap-free run: no gap_before inside bars t-L+2 .. t
    run = np.cumsum(gap)
    first = np.r_[np.full(L - 1, -1), run[: len(s) - (L - 1)]]
    ok &= (run == first)
    return code, ok


def scan(s, per, min_n=300):
    res = []
    for L in (3, 4):
        code, ok = seq_codes(s, L)
        m = ok & C.valid & (per) & np.isfinite(resid)
        df = pd.DataFrame({"code": code[m], "day": tday[m], "y": resid[m]})
        g = df.groupby(["code", "day"])["y"].agg(["sum", "count"]).reset_index()
        tot = g.groupby("code").agg(S=("sum", "sum"), N=("count", "sum"), G=("day", "size"))
        tot = tot[tot["N"] >= min_n]
        mean = tot["S"] / tot["N"]
        g = g[g["code"].isin(tot.index)]
        g["dev"] = (g["sum"] - g["count"] * mean.reindex(g["code"]).to_numpy()) ** 2
        v = g.groupby("code")["dev"].sum() * tot["G"] / (tot["G"] - 1) / tot["N"] ** 2
        t = mean / np.sqrt(v)
        res.append(pd.DataFrame({"L": L, "n": tot["N"], "days": tot["G"], "effect": mean, "t": t}))
    R = pd.concat(res)
    R["p"] = stats.p_two(R["t"].to_numpy())
    R["bh"] = stats.bh(R["p"].to_numpy())
    return R


def name(code, L):
    out = []
    for _ in range(L):
        out.append(SYMS[code % 19]); code //= 19
    return " > ".join(out[::-1])


R = scan(sym, C.per == "DISC")
R["seq"] = [name(cd, L) for cd, L in zip(R.index, R["L"])]
R["disc_pass"] = R["bh"] & (R["t"].abs() >= 3)
print(f"E008 DISC: {len(R)} sequences tested (n>=300); BH discoveries {int(R['bh'].sum())}; |t|>=3 & BH {int(R['disc_pass'].sum())}")

# null: shuffle symbols within each day, 5 times
rng = np.random.default_rng(0)
null_counts = []
order = np.argsort(tday, kind="stable")
for rep in range(5):
    s2 = sym.copy()
    dd = pd.Series(np.arange(len(sym))).groupby(tday)
    for _, idx in dd:
        ix = idx.to_numpy()
        s2[ix] = rng.permutation(sym[ix])
    Rn = scan(s2, C.per == "DISC")
    null_counts.append(int((Rn["bh"] & (Rn["t"].abs() >= 3)).sum()))
print("null discoveries (shuffled within day, 5 reps):", null_counts)

# survivors -> confirmation once, sign fixed by discovery; cost check
surv = R[R["disc_pass"]].copy()
atr = C.atr
rows = []
for cd, r in surv.iterrows():
    code, ok = seq_codes(sym, int(r["L"]))
    sgn = np.sign(r["effect"])
    for p in ("CONF", "ROB"):
        m = ok & (code == cd) & C.valid & (C.per == p) & np.isfinite(resid)
        if m.sum() < 30:
            continue
        rt = stats.mean_t(resid[m] * sgn, tday[m])
        net = fwd[m] * sgn - COST.points / atr[m]
        rows.append(dict(seq=r["seq"], period=p, n=int(m.sum()), effect=rt["mean"], t=rt["t"], net_mean=float(np.nanmean(net))))
    mD = ok & (code == cd) & C.valid & (C.per == "DISC")
    surv.loc[cd, "disc_net_mean"] = float(np.nanmean(fwd[mD] * sgn - COST.points / atr[mD]))
CF = pd.DataFrame(rows)
R.to_csv(OUT / f"e008_all_{DS}.csv")
surv.to_csv(OUT / f"e008_survivors_{DS}.csv")
CF.to_csv(OUT / f"e008_confirm_{DS}.csv", index=False)
pd.set_option("display.width", 250)
print("top 10 by |t| (DISC):")
print(R.reindex(R["t"].abs().sort_values(ascending=False).index).head(10)[["seq", "L", "n", "effect", "t", "p", "bh"]].round(4).to_string())
if len(CF):
    print(CF.round(4).to_string())
