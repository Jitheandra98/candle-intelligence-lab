"""Phase-2 Phase 1: INDEPENDENT reproduction of the two surviving findings (PREREGISTRATION_P2.md).

Deliberately does not import the ci package: bars, seasonal scales, outcomes, pivots, attempts, placebo and statistics
are all re-implemented here from the raw lake 1m file, with a different control method (slot x year fixed effects).
The phase-1 outputs are read only at the end, to check agreement on identical bars.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LAKE = ROOT / "trading-video-intel/data/market/XAUUSD/1m.parquet"
import os  # noqa: E402
PROC = Path(os.environ.get("CI_DATA_ROOT", ROOT / "candle_intelligence/data/processed")) / "spot_xau_5m"
OUT = Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).resolve().parent / "results")); OUT.mkdir(parents=True, exist_ok=True)
TZ = "America/New_York"
RNG = np.random.default_rng(20261202)
log = []


def say(s=""):
    print(s); log.append(str(s))


# ---------------------------------------------------------------- bars (independent build)
m1 = pd.read_parquet(LAKE)
m1.index = pd.DatetimeIndex(m1.index).tz_convert(TZ)
bars = m1.resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
del m1
loc = bars.index.tz_localize(None)
shifted = loc + pd.Timedelta(hours=6)
bars["tday"] = shifted.normalize()
bars["slot"] = ((shifted - shifted.normalize()) // pd.Timedelta(minutes=5)).astype(int)
o, h, l, c = (bars[k].to_numpy() for k in ("open", "high", "low", "close"))
R = h - l
N = len(bars)
tday = bars["tday"].to_numpy()
year = bars.index.year.to_numpy()
per = np.where(tday < np.datetime64("2020-01-01"), "DISC", np.where(tday < np.datetime64("2023-07-01"), "CONF", "ROB"))
tmin = (bars.index.asi8 // 60_000_000_000).astype(np.int64)
say(f"independent 5m bars: {N:,} from {bars.index[0]} to {bars.index[-1]}")


def seasonal(values, W):
    """Median of the same slot over the previous W trading days, and share of those values <= current value."""
    pv = pd.DataFrame({"d": tday, "s": bars["slot"].to_numpy(), "v": values}).pivot_table(index="d", columns="s", values="v", aggfunc="mean")
    med = pv.rolling(W, min_periods=10).median().shift(1)
    le = np.zeros(pv.shape); cnt = np.zeros(pv.shape)
    for k in range(1, W + 1):
        prev = pv.shift(k).to_numpy()
        ok = np.isfinite(prev)
        le += np.where(ok, prev <= pv.to_numpy(), False); cnt += ok
    pct = pd.DataFrame(np.where(cnt >= 10, le / np.maximum(cnt, 1), np.nan), index=pv.index, columns=pv.columns)
    key = pd.MultiIndex.from_arrays([pd.DatetimeIndex(tday), bars["slot"].to_numpy()])
    return med.stack(dropna=False).reindex(key).to_numpy(), pct.stack(dropna=False).reindex(key).to_numpy()


def fwd_range(H):
    hm = pd.Series(h).shift(-1)[::-1].rolling(H, min_periods=H).max()[::-1].to_numpy()
    lm = pd.Series(l).shift(-1)[::-1].rolling(H, min_periods=H).min()[::-1].to_numpy()
    span = np.r_[tmin[H:], np.full(H, np.nan)] - np.r_[tmin[1:], np.nan]
    valid = np.isfinite(span) & (span <= (H - 1) * 5 + 60)
    return hm - lm, valid


def cluster_diff(y, g, groups):
    """mean(y|g=1) - mean(y|g=0), CR1 day-clustered SE (own implementation)."""
    ok = np.isfinite(y)
    y, g, groups = y[ok], g[ok].astype(float), groups[ok]
    X = np.c_[np.ones(len(y)), g]
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ X.T @ y
    u = y - X @ b
    codes, uniq = pd.factorize(groups)
    S = np.zeros((len(uniq), 2)); np.add.at(S, codes, X * u[:, None])
    G = len(uniq)
    V = G / (G - 1) * XtXi @ (S.T @ S) @ XtXi
    se = np.sqrt(V[1, 1])
    return b[1], se, b[1] / se


def day_bootstrap(yw, g, groups, reps=1000):
    codes, uniq = pd.factorize(groups)
    G = len(uniq)
    st = np.zeros(G); nt = np.zeros(G); so = np.zeros(G); no = np.zeros(G)
    np.add.at(st, codes[g], yw[g]); np.add.at(nt, codes[g], 1)
    np.add.at(so, codes[~g], yw[~g]); np.add.at(no, codes[~g], 1)
    est = []
    for _ in range(reps):
        k = RNG.integers(0, G, G)
        est.append(st[k].sum() / nt[k].sum() - so[k].sum() / no[k].sum())
    return np.percentile(est, [2.5, 97.5])


from scipy.stats import norm  # noqa: E402

# ================================================================ R1 fast candle -> future range
say("\n================ R1: fast candle -> bigger future range (spot XAU/USD 5m)")
cache = {}
def scale(W):
    if W not in cache:
        cache[W] = seasonal(R, W)
    return cache[W]

seas20, pct20 = scale(20)
direction = np.sign(c - o)
base_ok = (R > 0) & (direction != 0) & np.isfinite(pct20) & np.isfinite(seas20) & (seas20 > 0)


def r1_cell(cut, H, W, verbose=False):
    seas, pct = scale(W)
    rng10, valid = fwd_range(H)
    y = rng10 / (H * seas)
    ok = (R > 0) & (direction != 0) & np.isfinite(pct) & np.isfinite(y) & valid & (seas > 0)
    top = pct >= cut
    # slot x year fixed effects (within transformation) instead of matched controls
    cell = bars["slot"].to_numpy() * 10000 + year
    df = pd.DataFrame({"y": y, "cell": cell})[ok]
    yw = np.full(N, np.nan)
    yw[ok] = (df["y"] - df.groupby("cell")["y"].transform("mean")).to_numpy()
    res = {}
    for p in ("DISC", "CONF", "ROB"):
        m = ok & (per == p)
        b, se, t = cluster_diff(yw[m], top[m], tday[m])
        res[p] = (b, se, t, int((top & m).sum()))
    if verbose:
        return res, y, ok, top, yw, rng10, seas
    return res


res, y, ok, top, yw, rng10, seas = r1_cell(0.9, 10, 20, verbose=True)
for p in ("DISC", "CONF", "ROB"):
    m = ok & (per == p)
    b, se, t, n = res[p]
    ci = day_bootstrap(yw[m], top[m], tday[m])
    ev = np.flatnonzero(top & m)
    keep, last = 0, -10**9
    for i in ev:
        if i - last >= 10:
            keep += 1; last = i
    q = lambda a: np.percentile(a[np.isfinite(a)], [10, 25, 50, 75, 90])
    pts_top, pts_all = rng10[top & m], rng10[m]
    say(f"{p}: n events {n:,} | non-overlapping (>=10 bars apart) {keep:,} | distinct days {len(np.unique(tday[top & m])):,}")
    say(f"   effect (slot x year FE, ratio units) {b:+.4f}  SE {se:.4f}  t {t:+.2f}  p {2 * norm.sf(abs(t)):.1e}  bootstrap 95% CI [{ci[0]:+.4f}, {ci[1]:+.4f}]")
    say(f"   distribution of 10-bar range / (10 x seasonal): all bars p10..p90 {np.round(q(y[m]), 3)} | fast bars {np.round(q(y[top & m]), 3)}")
    say(f"   in price points: median 10-bar range all bars {np.median(pts_all[np.isfinite(pts_all)]):.2f} | fast bars {np.median(pts_top[np.isfinite(pts_top)]):.2f}"
        f" | effect x median(10 x seasonal) = {b * np.nanmedian(10 * seas[m]):+.2f} pts")

say("\nR1 sensitivity (effect, t) DISC | CONF | ROB")
rows = []
for W in (10, 20, 40):
    for H in (5, 10, 20):
        for cut in (0.8, 0.9, 0.95):
            r = r1_cell(cut, H, W)
            rows.append(dict(W=W, H=H, cut=cut, **{f"{p}_eff": r[p][0] for p in r}, **{f"{p}_t": r[p][2] for p in r}))
SR1 = pd.DataFrame(rows)
say(SR1.round(3).to_string(index=False))
say(f"cells with positive effect and t>=3 in all three periods: {int(((SR1[['DISC_eff','CONF_eff','ROB_eff']] > 0).all(axis=1) & (SR1[['DISC_t','CONF_t','ROB_t']] >= 3).all(axis=1)).sum())} of {len(SR1)}")
SR1.to_csv(OUT / "p2_r1_sensitivity.csv", index=False)

# ---- practical value: does speed add to a range forecast beyond known volatility? (fit DISC, test CONF/ROB)
say("\nR1 practical value: forecasting log(10-bar range / seasonal)")
ly = np.log(np.clip(y, 0.02, None))
pc = np.r_[np.nan, c[:-1]]
tr = np.fmax(R, np.fmax(np.abs(h - pc), np.abs(l - pc)))
atr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
act = pd.Series(R).rolling(12, min_periods=6).mean().to_numpy() / pd.Series(seas).rolling(12, min_periods=6).mean().to_numpy()
f_act = np.log(np.clip(act, 0.02, None))
f_atr = np.log(np.clip(atr / seas, 0.02, None))
f_bar = np.log(np.clip(R / seas, 0.02, None))
use = ok & np.isfinite(f_act) & np.isfinite(f_atr) & np.isfinite(f_bar)
slot = bars["slot"].to_numpy()
disc = use & (per == "DISC")
slot_mean = pd.Series(ly[disc]).groupby(slot[disc]).mean()
f_slot = slot_mean.reindex(slot).to_numpy()
models = {"M0 slot mean": [f_slot], "M1 +recent activity": [f_slot, f_act], "M1b +ATR/seasonal": [f_slot, f_atr],
          "M2 +this bar's speed": [f_slot, f_act, f_bar], "M3 +top-decile dummy": [f_slot, f_act, f_bar, top.astype(float)]}
pred = {}
for nm, cols in models.items():
    X = np.c_[np.ones(N), np.column_stack(cols)]
    beta = np.linalg.lstsq(X[disc], ly[disc], rcond=None)[0]
    pred[nm] = X @ beta
var_rows = []
for p in ("CONF", "ROB"):
    m = use & (per == p) & np.isfinite(f_slot)
    for nm in models:
        e = (ly[m] - pred[nm][m]) ** 2
        var_rows.append(dict(period=p, model=nm, MSE=e.mean(), R2=1 - e.mean() / np.var(ly[m])))
    for a, b_ in (("M1 +recent activity", "M2 +this bar's speed"), ("M1b +ATR/seasonal", "M2 +this bar's speed")):
        gain = (ly[m] - pred[a][m]) ** 2 - (ly[m] - pred[b_][m]) ** 2
        codes, uniq = pd.factorize(tday[m]); G = len(uniq)
        sums = np.zeros(G); cnts = np.zeros(G)
        np.add.at(sums, codes, gain); np.add.at(cnts, codes, 1)
        bs = [sums[k].sum() / cnts[k].sum() for k in (RNG.integers(0, G, G) for _ in range(1000))]
        lo, hi = np.percentile(bs, [2.5, 97.5])
        say(f"   {p}: MSE gain of '{b_}' over '{a}': {gain.mean():+.5f} (95% CI [{lo:+.5f}, {hi:+.5f}]); "
            f"relative {gain.mean() / ((ly[m] - pred[a][m]) ** 2).mean():+.2%}")
VR = pd.DataFrame(var_rows)
say(VR.round(4).to_string(index=False))
VR.to_csv(OUT / "p2_r1_forecast.csv", index=False)

# ---- agreement with phase-1 values on identical bars
f1 = pd.read_parquet(PROC / "features.parquet", columns=["rr_pct", "seas_r"])
o1 = pd.read_parquet(PROC / "outcomes.parquet", columns=["frange_10", "valid_20"])
j = pd.DataFrame({"pct": pct20, "seas": seas20, "y": y}, index=bars.index).join(f1).join(o1)
jm = j.dropna()
say(f"\nagreement with phase-1 on {len(jm):,} common bars: speed pct identical {np.mean(np.isclose(jm.pct, jm.rr_pct)):.4f}; "
    f"seasonal identical {np.mean(np.isclose(jm.seas, jm.seas_r)):.4f}; 10-bar range ratio identical {np.mean(np.isclose(jm.y, jm.frange_10)):.4f}")

# ================================================================ R2 swing-low breaks vs outward placebo
say("\n================ R2: swing-level breaks, real vs outward placebo (spot XAU/USD 5m)")
atr_prev = np.r_[np.nan, atr[:-1]]
h1 = bars[["open", "high", "low", "close"]].resample("60min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
pc1 = h1["close"].shift(1).to_numpy()
tr1 = np.fmax(h1["high"] - h1["low"], np.fmax(np.abs(h1["high"] - pc1), np.abs(h1["low"] - pc1)))
h1["atr"] = pd.Series(tr1).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
h1["closes_at"] = h1.index + pd.Timedelta(minutes=60)
bar_close = bars.index + pd.Timedelta(minutes=5)
h1atr = pd.merge_asof(pd.DataFrame({"t": bar_close.tz_convert("UTC")}), pd.DataFrame({"t": h1["closes_at"].dt.tz_convert("UTC"), "a": h1["atr"].to_numpy()}).sort_values("t"),
                      on="t", direction="backward")["a"].to_numpy()
gap_before = np.r_[False, np.diff(tmin) > 5]


def swings(k, low_side):
    src = l if low_side else h
    s = pd.Series(src)
    if low_side:
        lft = s.shift(1).rolling(k).min().to_numpy(); rgt = s[::-1].shift(1).rolling(k).min()[::-1].to_numpy()
        piv = np.flatnonzero((src < lft) & (src <= rgt))
    else:
        lft = s.shift(1).rolling(k).max().to_numpy(); rgt = s[::-1].shift(1).rolling(k).max()[::-1].to_numpy()
        piv = np.flatnonzero((src > lft) & (src >= rgt))
    known = np.full(N, np.nan)
    kk = piv + k
    keep = kk < N
    known[kk[keep]] = src[piv[keep]]
    lv = pd.Series(known).ffill().to_numpy()
    return np.r_[np.nan, lv[:-1]]                      # known before the bar opens


def attempts(lv, up, W=3, T=3, acc_atr=0.5):
    inst = np.cumsum(np.r_[True, (lv[1:] != lv[:-1]) & ~(np.isnan(lv[1:]) & np.isnan(lv[:-1]))])
    through = np.isfinite(lv) & np.isfinite(atr_prev) & ((h > lv) if up else (l < lv))
    out = []
    used, free = -1, -1
    for i in np.flatnonzero(through):
        if inst[i] == used or i < free:
            continue
        L, a = lv[i], atr_prev[i]
        if (o[i] > L) if up else (o[i] < L):          # opened beyond: excluded (as pre-registered)
            free = i + 1
            continue
        res, jr, cb, ext = "unresolved", min(i + 11, N - 1), 0, 0.0
        for j in range(i, min(i + 12, N)):
            if j > i and gap_before[j]:                 # v0.2 gap policy (independent re-implementation): censor
                res, jr = "censored", j - 1
                break
            ext = max(ext, (h[j] - L) if up else (L - l[j]))
            if (c[j] <= L) if up else (c[j] >= L):
                res = "wick" if j == i else ("failed" if j - i <= W else "late")
                jr = j; break
            cb += 1
            if cb >= 2 and (j - i + 1) >= T and ext >= acc_atr * a:
                res, jr = "accepted", j; break
        out.append((i, res))
        if res in ("accepted", "unresolved"):
            used = inst[i]
        free = jr + 1
    df = pd.DataFrame(out, columns=["pos", "res"])
    return df[df["res"] != "censored"]          # censored attempts are excluded from the comparison (reported count below)


def placebo(lv, up, lo, hi):
    inst = np.cumsum(np.r_[True, (lv[1:] != lv[:-1]) & ~(np.isnan(lv[1:]) & np.isnan(lv[:-1]))])
    first = np.r_[0, np.flatnonzero(np.diff(inst)) + 1]
    a = h1atr[first]; a = np.where(np.isfinite(a), a, np.nanmedian(h1atr))
    d = RNG.uniform(lo, hi, len(first)) * a * (1 if up else -1)
    return lv + d[inst - 1]


def compare(k=5, band=(0.5, 1.5), W=3, up=False, by_year=False):
    lv = swings(k, not up)
    E = {"real": attempts(lv, up, W), "plac": attempts(placebo(lv, up, *band), up, W)}
    rows = {}
    for p in ("DISC", "CONF", "ROB"):
        cell = {}
        for metric in ("wick", "accepted"):
            ys, gs, ds = [], [], []
            for g, nm in ((1, "real"), (0, "plac")):
                e = E[nm]; m = per[e["pos"]] == p
                ys.append((e.loc[m, "res"] == metric).to_numpy(float)); gs.append(np.full(m.sum(), g)); ds.append(tday[e.loc[m, "pos"]])
            b, se, t = cluster_diff(np.concatenate(ys), np.concatenate(gs).astype(bool), np.concatenate(ds))
            cell[metric] = (b, t)
        rows[p] = cell
    yearly = None
    if by_year:
        yearly = {}
        for yy in range(2012, 2027):
            vals = []
            for nm in ("real", "plac"):
                e = E[nm]; m = year[e["pos"]] == yy
                vals.append((e.loc[m, "res"] == "accepted").mean())
            yearly[yy] = vals[0] - vals[1]
    return rows, yearly, len(E["real"]), len(E["plac"])


for up in (False, True):
    nm = "swing HIGHS (mirror)" if up else "swing LOWS"
    rows, yearly, nr, npl = compare(up=up, by_year=True)
    say(f"{nm}: real attempts {nr:,}, placebo {npl:,}")
    for p, cell in rows.items():
        say(f"   {p}: P(wick) real-placebo {cell['wick'][0]:+.4f} (t {cell['wick'][1]:+.2f}) | P(accepted) {cell['accepted'][0]:+.4f} (t {cell['accepted'][1]:+.2f})")
    say("   P(accepted) real-placebo by year: " + " ".join(f"{k}:{v:+.3f}" for k, v in yearly.items())
        + f"  -> positive {sum(v > 0 for v in yearly.values())}/{len(yearly)}")
say("\nR2 sensitivity, one factor at a time (P(accepted) real-placebo, t) for DISC | CONF | ROB")
for up in (False, True):
    for lab, kw in (("k=3", dict(k=3)), ("k=8", dict(k=8)), ("band 0.25-0.75", dict(band=(0.25, 0.75))),
                    ("band 1.5-3.0", dict(band=(1.5, 3.0))), ("W=2", dict(W=2)), ("W=5", dict(W=5))):
        rows, _, _, _ = compare(up=up, **kw)
        say(f"   {'highs' if up else 'lows '} {lab:15s} " + " | ".join(f"{p} {rows[p]['accepted'][0]:+.4f} ({rows[p]['accepted'][1]:+.2f})" for p in rows))

(OUT / "p2_reproduction.txt").write_text("\n".join(log))
