"""Volatility study (PREREGISTRATION_VOL_FINAL v2): exact, testable definitions of target, predictors, models, statistics
and decision rules. Pure functions on arrays; the experiment script (not written yet) only wires real data into these.
Machine-readable mirror: experiments/vol_spec_v2.json (tests check the two agree).

Conventions: arrays are aligned to the dataset's COMPLETE-bar series, in time order ("rows"). Decision time is the close
of row t. Every predictor at t uses rows <= t only (lagged ones rows <= t-1); the target uses rows t+1..t+H only."""
from __future__ import annotations

import math

import numpy as np

SPEC_VERSION = "vol-spec-v2.4"
FLOOR = 0.02                          # lower clip of every ratio before log (fixed; R1 convention)
HORIZONS = (5, 10, 20, 60)
PRIMARY_H = 10
SEED = 20261202
BOOT_REPS = 2000
SESSION_OPENS_MTD = (0, 480, 840)     # minutes since 18:00 New York: Asia, London, NY (ci.context.SESSIONS)
SESSIONS = {"asia": (0, 360), "london": (480, 660), "ny": (840, 1020)}
HAR_WINDOWS = {5: (1, 12, 288), 15: (1, 4, 96)}     # rows; all LAGGED (end at t-1)
SUBGROUP_MIN_ROWS, SUBGROUP_MIN_DAYS, YEAR_MIN_DAYS = 2000, 100, 50
MODELS = {
    "B0": ["f_slot"],
    "B1": ["f_slot", "f_act_lag", "f_atr_lag", "f_tod"],
    "S1": ["f_slot", "f_act_lag", "f_atr_lag", "f_tod", "f_spd"],
    "B2": ["f_slot", "f_har_a", "f_har_b", "f_har_c", "f_tod"],
    "S2": ["f_slot", "f_har_a", "f_har_b", "f_har_c", "f_tod", "f_spd"],
}


def lg(x):
    """ln(max(x, FLOOR)); NaN stays NaN."""
    x = np.asarray(x, float)
    with np.errstate(invalid="ignore"):
        return np.where(np.isfinite(x), np.log(np.maximum(x, FLOOR)), np.nan)


# ------------------------------------------------------------------ target
def target(high, low, open_ns, complete, period, bar_minutes, H, roll_ns=(), unknown_day=None):
    """range_H(t) = max(high[t+1..t+H]) - min(low[t+1..t+H])  (high-low ENVELOPE of the whole window).
    valid(t) iff: rows t..t+H are complete; row t+j opens exactly j*bar_minutes after row t for j=1..H (no missing bar,
    so no session break, maintenance halt, weekend or hole inside); t+H in the same period as t (split purge);
    no GC roll time in (open_t, close_{t+H}]; no unknown-calendar day among t..t+H."""
    high, low = np.asarray(high, float), np.asarray(low, float)
    t_ns = np.asarray(open_ns, np.int64); n = len(high)
    comp = np.asarray(complete, bool); per = np.asarray(period)
    step = np.int64(bar_minutes) * 60_000_000_000
    rng = np.full(n, np.nan); ok = np.zeros(n, bool)
    if n <= H:
        return rng, ok
    hi = np.full(n, -np.inf); lo = np.full(n, np.inf)
    good = comp.copy()
    for j in range(1, H + 1):
        hi[:n - j] = np.fmax(hi[:n - j], high[j:]); lo[:n - j] = np.fmin(lo[:n - j], low[j:])
        sh = np.zeros(n, bool)
        sh[:n - j] = comp[j:] & (t_ns[j:] - t_ns[:n - j] == j * step)
        good &= sh
    good[n - H:] = False
    endp = np.empty(n, dtype=per.dtype); endp[:n - H] = per[H:]; endp[n - H:] = per[n - H:]
    good &= endp == per
    if len(roll_ns):
        r = np.sort(np.asarray(roll_ns, np.int64))
        win_end = t_ns + (H + 1) * step
        a = np.searchsorted(r, t_ns, side="right"); b = np.searchsorted(r, win_end, side="right")
        good &= a == b
    if unknown_day is not None:
        u = np.asarray(unknown_day, bool).astype(int)
        cs = np.r_[0, np.cumsum(u)]
        idx = np.arange(n)
        cnt = np.where(idx + H < n, cs[np.minimum(idx + H + 1, n)] - cs[idx], 1)
        good &= cnt == 0
    rng[good] = hi[good] - lo[good]
    ok = good & np.isfinite(rng)
    return rng, ok


def y_target(rng, seas, H):
    """y_H = ln(max(range_H / (H * seas_t), FLOOR))."""
    return lg(np.asarray(rng, float) / (H * np.asarray(seas, float)))


# ------------------------------------------------------------------ predictors
def wilder_atr(high, low, close, n=14):
    """ATR_t: Wilder RMA of true range, SMA seed over the first n finite TRs (= ci.anatomy.wilder_atr)."""
    h, l, c = (np.asarray(a, float) for a in (high, low, close))
    pc = np.r_[np.nan, c[:-1]]
    tr = np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc)))
    tr[0] = h[0] - l[0]
    out = np.full(len(tr), np.nan)
    fin = np.flatnonzero(np.isfinite(tr))
    if len(fin) < n:
        return out
    s = fin[n - 1]
    out[s] = np.nanmean(tr[fin[:n]])
    for i in range(s + 1, len(tr)):
        out[i] = out[i - 1] + (tr[i] - out[i - 1]) / n if np.isfinite(tr[i]) else out[i - 1]
    return out


def lagged_mean(x, k, min_frac=0.5):
    """mean of x[t-k..t-1] (EXCLUDES row t); NaN if fewer than ceil(min_frac*k) finite."""
    x = np.asarray(x, float); n = len(x)
    f = np.isfinite(x); v = np.where(f, x, 0.0)
    cs = np.r_[0.0, np.cumsum(v)]; cf = np.r_[0, np.cumsum(f)]
    idx = np.arange(n); a = np.maximum(idx - k, 0)
    s = cs[idx] - cs[a]; c = cf[idx] - cf[a]
    need = math.ceil(min_frac * k)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where((c >= need) & (idx >= k), s / np.where(c > 0, c, 1), np.nan)
    return out


def minutes_to_open_bucket(mtd):
    m = np.asarray(mtd, int) % 1440
    d = np.min([(o - m) % 1440 for o in SESSION_OPENS_MTD], axis=0)
    return d // 30


def session_of(mtd):
    m = np.asarray(mtd, int) % 1440
    s = np.full(len(m), "other", dtype=object)
    for name, (a, b) in SESSIONS.items():
        s[(m >= a) & (m < b)] = name
    return s


def features(high, low, close, seas, mtd, bar_minutes):
    """Exact predictor formulas (all causal at the close of row t). R_t = high_t - low_t."""
    h, l, c, seas = (np.asarray(a, float) for a in (high, low, close, seas))
    R = h - l
    atr = wilder_atr(h, l, c)
    atr_lag = np.r_[np.nan, atr[:-1]]
    rs = R / seas
    a, b, cc = HAR_WINDOWS[bar_minutes]
    f = {
        "f_spd": lg(R / seas),                                   # candle speed: current range / seasonal
        "f_act_lag": lg(lagged_mean(R, 12) / lagged_mean(seas, 12)),   # rows t-12..t-1, >= 6 finite
        "f_atr_lag": lg(atr_lag / seas),                         # ATR14 through t-1, over seasonal of t
        "f_rng": lg(R / atr_lag),                                # NOT in any model (identity, see below)
        "f_har_a": lg(lagged_mean(rs, a)),
        "f_har_b": lg(lagged_mean(rs, b)),
        "f_har_c": lg(lagged_mean(rs, cc)),
        "session": session_of(mtd),
        "mto_bucket": minutes_to_open_bucket(mtd),
    }
    return f


def tod_dummies(session, mto_bucket):
    """f_tod: one-hot session (reference 'other') + one-hot minutes-to-next-open bucket (reference bucket 0)."""
    cols = [(np.asarray(session) == s).astype(float) for s in ("asia", "london", "ny")]
    mb = np.asarray(mto_bucket, int)
    for k in range(1, 20):
        cols.append((mb == k).astype(float))
    return np.column_stack(cols)


def slot_means(y, slot, fit_mask):
    """f_slot: DISC mean of y by slot; slots never seen in DISC -> NaN (row ineligible)."""
    y = np.asarray(y, float); slot = np.asarray(slot, int); m = np.asarray(fit_mask, bool) & np.isfinite(y)
    sums = np.bincount(slot[m], weights=y[m], minlength=slot.max() + 1)
    cnts = np.bincount(slot[m], minlength=slot.max() + 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        means = np.where(cnts > 0, sums / np.where(cnts > 0, cnts, 1), np.nan)
    return means[slot]


def design(model, F, f_slot):
    parts = [np.ones(len(f_slot)), f_slot]
    for name in MODELS[model][1:]:
        parts.append(tod_dummies(F["session"], F["mto_bucket"]) if name == "f_tod" else F[name])
    return np.column_stack(parts)


def fit_predict(X, y, fit_mask, eval_mask):
    """OLS with intercept, fitted on fit_mask rows only (DISC); returns predictions for all rows (NaN outside eval)."""
    beta = np.linalg.lstsq(X[fit_mask], y[fit_mask], rcond=None)[0]
    p = X @ beta
    return np.where(eval_mask, p, np.nan), beta


def common_rows(*arrays):
    """Rows where every model's inputs and the target are finite: all models are scored on the SAME rows."""
    m = np.ones(len(arrays[0]), bool)
    for a in arrays:
        a = np.asarray(a, float)
        m &= np.isfinite(a).all(axis=1) if a.ndim == 2 else np.isfinite(a)
    return m


# ------------------------------------------------------------------ statistics
def mse_gain(y, p_base, p_cand):
    """Absolute gain G = MSE_base - MSE_cand (> 0 = candidate better); relative RI = G / MSE_base."""
    eb, ec = (y - p_base) ** 2, (y - p_cand) ** 2
    g = eb.mean() - ec.mean()
    return g, g / eb.mean()


def nmae_reduction(range_true, pred_base, pred_cand, seas, H, D):
    """NR = (median AE_base - median AE_cand) / D, AE = |exp(yhat)*H*seas - range_H|, D = DISC median range_H (> 0 = better)."""
    rb = np.exp(pred_base) * H * seas; rc = np.exp(pred_cand) * H * seas
    return (np.median(np.abs(rb - range_true)) - np.median(np.abs(rc - range_true))) / D




def bh(p, q=0.10):
    p = np.asarray(p, float); n = len(p)
    order = np.argsort(p)
    thr = q * np.arange(1, n + 1) / n
    passed = p[order] <= thr
    k = np.max(np.flatnonzero(passed)) + 1 if passed.any() else 0
    out = np.zeros(n, bool); out[order[:k]] = True
    return out


# ------------------------------------------------------------------ decision rules


def practical_useful(ri_conf, ri_rob, nr_ci_conf, nr_ci_rob, ri_min=0.02, nr_min=0.01):
    return bool(ri_conf >= ri_min and ri_rob >= ri_min and nr_ci_conf[0] >= nr_min and nr_ci_rob[0] >= nr_min)


def bonferroni_level(k, alpha=0.05):
    return 1 - alpha / k


def subgroup_cell(n_rows, n_days, ci_adj, min_rows=SUBGROUP_MIN_ROWS, min_days=SUBGROUP_MIN_DAYS):
    """One subgroup cell, Bonferroni-adjusted CI: INCONCLUSIVE if underpowered; HARM if upper < 0; else OK."""
    if n_rows < min_rows or n_days < min_days:
        return "INCONCLUSIVE"
    return "HARM" if ci_adj[1] < 0 else "OK"


def subgroup_item(cells):
    """Item verdict: FAIL if any HARM; INCONCLUSIVE if any cell INCONCLUSIVE (never PASS by default); else PASS."""
    if "HARM" in cells:
        return "FAIL"
    if "INCONCLUSIVE" in cells:
        return "INCONCLUSIVE"
    return "PASS"


def overall(vp1, vp2, tier3):
    """Final classification. Tier 3 can block, never rescue."""
    if vp1 != "PASS":
        return "NOT VALIDATED (primary " + vp1 + ")"
    if any(v == "FAIL" for v in tier3.values()):
        return "PRIMARY PASS, ROBUSTNESS FAILED"
    if any(v == "INCONCLUSIVE" for v in tier3.values()):
        return "PRIMARY PASS, ROBUSTNESS INCOMPLETE"
    return "VALIDATED (incremental vs B1" + (" and B2" if vp2 == "PASS" else " only") + ")"


def forward_precision_rule(sessions, halfwidth, dev_gain, look):
    """Blind precision rule. look in {60, 120}. Returns 'NOT_ELIGIBLE' | 'EVALUATE' | 'EXTEND' | 'INCONCLUSIVE'.
    dev_gain = development GCONF absolute MSE gain (B1 - S1, y_10, gc_5m, GDISC-fitted). halfwidth never reveals the estimate."""
    if not (np.isfinite(dev_gain) and dev_gain > 0):
        return "NOT_ELIGIBLE"
    if look == 60:
        if sessions < 60:
            return "WAIT"
        return "EVALUATE" if halfwidth <= dev_gain else "EXTEND"
    if look == 120:
        if sessions < 120:
            return "WAIT"
        return "EVALUATE" if halfwidth <= dev_gain else "INCONCLUSIVE"
    raise ValueError("only looks 60 and 120 exist")


def warmup_mask(tday, days=20):
    """False for rows in the first `days` distinct trading days of the dataset (warm-up), True afterwards."""
    tday = np.asarray(tday)
    uniq = np.unique(tday)
    if len(uniq) <= days:
        return np.zeros(len(tday), bool)
    return tday >= uniq[days]




# ------------------------------------------------------------------ v2.1 (7C review): time, floor, dependence, inference
CANONICAL_TZ = "America/New_York"     # every dataset: bar-open timestamps converted to New York local wall time
BLOCK_LENGTHS = (1, 2, 5)             # consecutive scheduled trading sessions per bootstrap block (H < 20)
BLOCK_LENGTHS_LONG = (1, 2, 5, 10)    # H >= 20 (v2.4, reviewer option b): adds 10-session blocks
LONG_H_FROM = 20


def block_lengths_for(H):
    """Block lengths used in the conservative decision for horizon H (H = 10 unchanged)."""
    return BLOCK_LENGTHS if H < LONG_H_FROM else BLOCK_LENGTHS_LONG




def day_aggregates(values, day):
    """Per-day sums and counts (rows in time order). Returns (unique days, sums matrix [days x k], counts)."""
    day = np.asarray(day)
    uniq, inv = np.unique(day, return_inverse=True)
    V = np.atleast_2d(np.asarray(values, float).T).T if np.ndim(values) == 1 else np.asarray(values, float)
    S = np.zeros((len(uniq), V.shape[1]))
    np.add.at(S, inv, V)
    cnt = np.bincount(inv, minlength=len(uniq)).astype(float)
    return uniq, S, cnt


def moving_block_indices(n_sessions, L, rng):
    """Circular moving-block bootstrap over an ordered sequence of n scheduled sessions: draw ceil(n/L) block starts
    uniformly from 0..n-1, take L consecutive sessions (wrapping), truncate to n sessions."""
    k = math.ceil(n_sessions / L)
    starts = rng.integers(0, n_sessions, k)
    idx = (starts[:, None] + np.arange(L)[None, :]) % n_sessions
    return idx.ravel()[:n_sessions]




def primary_decision(results, q=0.10, min_rows=SUBGROUP_MIN_ROWS, min_days=SUBGROUP_MIN_DAYS):
    """results: {test: {period: paired_inference output}} for tests VP-1, VP-2 and periods CONF, ROB (or GCONF).
    BH (q) on p_max across the tests, separately within each period. A test PASSES iff in EVERY period:
    n rules met, ci_lower_min > 0 and BH-significant. Any period failing the n rule -> INCONCLUSIVE."""
    tests = list(results)
    periods = sorted({p for t in tests for p in results[t]})
    bh_ok = {}
    for p in periods:
        pv = [results[t][p]["p_max"] if np.isfinite(results[t][p]["p_max"]) else 1.0 for t in tests]
        for t, ok in zip(tests, bh(pv, q)):
            bh_ok[(t, p)] = bool(ok)
    verdict = {}
    for t in tests:
        if any(results[t][p].get("status", "OK") == "INVALID" or not np.isfinite(results[t][p]["p_max"]) for p in periods):
            verdict[t] = "INVALID"
        elif any(results[t][p]["n_rows"] < min_rows or results[t][p]["n_days"] < min_days for p in periods):
            verdict[t] = "INCONCLUSIVE"
        elif all(results[t][p]["ci_lower_min"] > 0 and bh_ok[(t, p)] for p in periods):
            verdict[t] = "PASS"
        else:
            verdict[t] = "FAIL"
    return verdict, bh_ok


def eligible_rows(complete_t, target_ok, model_inputs_finite, warm, dst_dup):
    """Row t eligible iff bar t complete, not a repeated DST hour, target valid, all model inputs finite, past warm-up."""
    return (np.asarray(complete_t, bool) & ~np.asarray(dst_dup, bool) & np.asarray(target_ok, bool)
            & np.asarray(model_inputs_finite, bool) & np.asarray(warm, bool))



# ------------------------------------------------------------------ v2.2 (7D review): valid null test, floor report, exclusions
MAX_INVALID_REPLICATE_SHARE = 0.01


def floor_report(ratio):
    """Floor transparency for one ratio before ln(): n finite; share below the floor; share actually clipped (value
    changed by max(., FLOOR)); share exactly zero (ln would be -inf). Under this floor rule below == clipped; both are
    reported so the identity is visible, not assumed."""
    r = np.asarray(ratio, float)
    f = np.isfinite(r)
    n = int(f.sum())
    if n == 0:
        return dict(n=0, below=float("nan"), clipped=float("nan"), zero=float("nan"))
    clipped = np.maximum(r[f], FLOOR) != r[f]
    return dict(n=n, below=float(np.mean(r[f] < FLOOR)), clipped=float(np.mean(clipped)), zero=float(np.mean(r[f] == 0)))


def centered_p(g_star, g_hat):
    """Two-sided p for H0: G = 0 from a centred bootstrap. The null distribution is G* - G_hat (bootstrap deviations
    re-centred at zero). p = (1 + #{|G* - G_hat| >= |G_hat|}) / (1 + B_valid), capped at 1. NaN replicates excluded."""
    g = np.asarray(g_star, float)
    g = g[np.isfinite(g)]
    if len(g) == 0 or not np.isfinite(g_hat):
        return float("nan")
    return float(min(1.0, (1 + np.sum(np.abs(g - g_hat) >= abs(g_hat))) / (1 + len(g))))


def paired_inference(y, p_base, p_cand, day, sessions, reps=BOOT_REPS, seed=SEED, block_lengths=BLOCK_LENGTHS, level=0.95):
    """VP-1/VP-2 inference on PAIRED predictions over identical rows.
    d_i = (y_i - yb_i)^2 - (y_i - yc_i)^2; G_hat = mean d (absolute MSE gain, squared-log units); RI = G_hat / mean (y-yb)^2.
    Dependence: circular moving-block bootstrap over the ORDERED scheduled sessions s_0..s_{S-1} of the scoring period.
      For block length L (seed SEED + L): draw K = ceil(S/L) starts uniformly on {0..S-1}; block k = (start_k + j) mod S,
      j = 0..L-1 (consecutive scheduled sessions, wrapping from the last to the first); concatenate the blocks in draw
      order and keep the FIRST S indices (the last block is truncated). Rows are resampled by session: a sampled session
      contributes all its rows with their d_i, so base and candidate are resampled together (pairing preserved).
      Sessions with no eligible rows stay in the sequence and contribute 0 rows. G* = sum d / sum n over the sample;
      a replicate with sum n = 0 is INVALID (NaN): excluded from quantiles and p, and counted.
    Per L: CI = basic (reverse-percentile) 95% interval [2 G_hat - q_.975, 2 G_hat - q_.025] of the valid G* (it inverts
      the same centred statistic as the test); the plain percentile interval is reported for reference;
      p_L = centered_p(G*, G_hat); half-width = (q_.975 - q_.025) / 2.
    Status INVALID if, for any L, the invalid-replicate share > 1% or fewer than 2 valid replicates.
    v2.3: per L the reported p = max(centred-bootstrap p, batch cluster-t p) and the CI = the union of the basic
      bootstrap CI and the batch cluster-t CI (batches of L consecutive sessions, CR1, t with B-1 df). These are two
      SEPARATE conservative safeguards (max of p-values; union of intervals), not an exact test/CI inversion pair.
      Both use the same paired d_i aggregated by session (same observations, same estimand G). Fewer than 3 non-empty
      batches -> INVALID. Callers pass block_lengths=block_lengths_for(H) (v2.4: adds L = 10 for H >= 20).
    Decision quantities (conservative across L): ci_lower_min, p_max, halfwidth_max."""
    y, pb, pc = (np.asarray(a, float) for a in (y, p_base, p_cand))
    lb, lc = (y - pb) ** 2, (y - pc) ** 2
    d = lb - lc
    G = float(d.mean())
    RI = G / float(lb.mean()) if lb.mean() > 0 else float("nan")
    uniq, S, cnt = day_aggregates(np.c_[d, lb], day)
    sess = np.asarray(sessions).astype("datetime64[D]")
    if len(sess) > 1 and (np.diff(sess.astype(np.int64)) <= 0).any():
        raise ValueError("sessions must be strictly increasing and unique")
    pos = {s_: i for i, s_ in enumerate(sess)}
    map_ = np.array([pos.get(u, -1) for u in np.asarray(uniq).astype("datetime64[D]")])
    if (map_ < 0).any():
        raise ValueError("rows on days outside the scheduled-session calendar")
    Ssess = np.zeros(len(sess)); Csess = np.zeros(len(sess))
    Ssess[map_] = S[:, 0]; Csess[map_] = cnt
    out = dict(G=G, RI=RI, n_rows=int(len(d)), n_days=int((cnt > 0).sum()), n_sessions=int(len(sess)), per_L={}, status="OK")
    a = (1 - level) / 2
    for L in block_lengths:
        rng = np.random.default_rng(seed + L)
        g = np.empty(reps)
        for r in range(reps):
            ix = moving_block_indices(len(sess), L, rng)
            n = Csess[ix].sum()
            g[r] = Ssess[ix].sum() / n if n > 0 else np.nan
        valid = np.isfinite(g)
        inv_share = float(1 - valid.mean())
        if valid.sum() >= 2:
            qlo, qhi = np.quantile(g[valid], [a, 1 - a])
            ci = (float(2 * G - qhi), float(2 * G - qlo)); pct = (float(qlo), float(qhi)); hw = float((qhi - qlo) / 2)
        else:
            ci = pct = (float("nan"), float("nan")); hw = float("nan")
        ct = batch_cluster_t(Ssess, Csess, L)
        p_boot = centered_p(g, G)
        p_comb = max(p_boot, ct["p"]) if np.isfinite(ct["p"]) else float("nan")
        ci_comb = (min(ci[0], ct["ci"][0]), max(ci[1], ct["ci"][1])) if np.isfinite(ct["p"]) else (float("nan"), float("nan"))
        hw_comb = max(hw, (ct["ci"][1] - ct["ci"][0]) / 2) if np.isfinite(ct["p"]) else float("nan")
        out["per_L"][L] = dict(ci=ci_comb, p=p_comb, halfwidth=hw_comb,
                               boot=dict(ci_basic=ci, ci_percentile=pct, p=p_boot, halfwidth=hw),
                               cluster_t=ct, invalid_replicates=int((~valid).sum()), invalid_share=inv_share)
        if not np.isfinite(ct["p"]):
            out["status"] = "INVALID"
        if inv_share > MAX_INVALID_REPLICATE_SHARE or valid.sum() < 2:
            out["status"] = "INVALID"
    out["ci_lower_min"] = min(v_["ci"][0] for v_ in out["per_L"].values())
    out["p_max"] = max(v_["p"] for v_ in out["per_L"].values())
    out["halfwidth_max"] = max(v_["halfwidth"] for v_ in out["per_L"].values())
    return out



def batch_cluster_t(Ssess, Csess, L, level=0.95):
    """Cluster-robust t for the ratio estimator G = sum d / sum n, clustering on NON-OVERLAPPING batches of L consecutive
    scheduled sessions (empty sessions included; empty batches dropped). Linearised scores z_b = sum_b d - G sum_b n;
    var(G) = B/(B-1) * sum z_b^2 / (sum n)^2 (CR1); t = G / se; two-sided p and CI from Student t with B-1 df."""
    from scipy.stats import t as tdist
    S = np.asarray(Ssess, float); C = np.asarray(Csess, float)
    nb = math.ceil(len(S) / L)
    sb = np.array([S[i * L:(i + 1) * L].sum() for i in range(nb)]); cb = np.array([C[i * L:(i + 1) * L].sum() for i in range(nb)])
    keep = cb > 0
    sb, cb = sb[keep], cb[keep]
    B = len(sb)
    if B < 3:
        return dict(p=float("nan"), ci=(float("nan"), float("nan")), se=float("nan"), batches=B)
    G = sb.sum() / cb.sum()
    z = sb - G * cb
    se = math.sqrt(B / (B - 1) * np.sum(z ** 2)) / cb.sum()
    if se == 0:
        return dict(p=1.0 if G == 0 else 0.0, ci=(G, G), se=0.0, batches=B)
    tq = tdist.ppf(1 - (1 - level) / 2, B - 1)
    p = float(min(1.0, 2 * tdist.sf(abs(G / se), B - 1)))
    return dict(p=p, ci=(float(G - tq * se), float(G + tq * se)), se=float(se), batches=B)


def exclusion_report(reasons, base_mask=None):
    """reasons: ordered dict {reason: bool array, True = row fails this reason}. For each reason: NON-EXCLUSIVE count and
    share (fails it), and FIRST-REASON attribution (fails it and none earlier). Last row: ELIGIBLE. Shares of base rows."""
    keys = list(reasons)
    n = len(next(iter(reasons.values())))
    base = np.ones(n, bool) if base_mask is None else np.asarray(base_mask, bool)
    tot = int(base.sum())
    sh = (lambda k: k / tot) if tot else (lambda k: float("nan"))
    already = np.zeros(n, bool)
    rows = []
    for k in keys:
        f = np.asarray(reasons[k], bool) & base
        first = f & ~already
        rows.append(dict(reason=k, fails=int(f.sum()), fails_share=sh(int(f.sum())), first_reason=int(first.sum()),
                         first_reason_share=sh(int(first.sum()))))
        already |= f
    e = int((base & ~already).sum())
    rows.append(dict(reason="ELIGIBLE", fails=e, fails_share=sh(e), first_reason=e, first_reason_share=sh(e)))
    return rows
