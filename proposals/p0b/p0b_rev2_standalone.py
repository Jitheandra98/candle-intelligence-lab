"""P0b PROPOSALS, revision 2 (after reviewer's Part-2 code review). Not wired into src/ci until approved.

1 logit_fit            - safeguarded unpenalised logistic MLE, explicit statuses, day-clustered SE
2 decide               - one verdict function; statistics and research verdict kept separate; hardened inputs
3 wilder_atr           - Wilder ATR seeded with the SMA of the first n true ranges (as Pine ta.rma)
4 path_features_v2     - intrabar path features by MINUTE OFFSET, many parent bars per call, strict validity
5 control_diagnostics  - reuse / overlap / boundary diagnostics with precise labels
6 block_bootstrap      - trading-day (1-day) and moving 2-day block bootstrap, sensitivity inference only

Revision 2 changes (reviewer findings): failed line search can no longer update beta; input/cluster/Hessian/covariance
validation; stable sigmoid; separation distinguished from optimizer failure; decide() validates every field (malformed
-> INVALID, never an exception or a pass); path rows sorted by (parent, minute offset) and parent keys are per row;
diagnostics handle empty / out-of-range / boundary cases and use precise metric names; moving-block bootstrap defined.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.special import expit


# =====================================================================================================  1 logit
@dataclass
class LogitResult:
    # "ok" | "separation_detected" | "rank_deficient" | "single_class" | "not_converged" | "line_search_failed"
    # | "singular_hessian" | "invalid_covariance" | "insufficient_clusters" | "invalid_input"
    status: str
    params: np.ndarray | None = None
    se: np.ndarray | None = None
    t: np.ndarray | None = None
    iterations: int = 0
    loglik: float = float("nan")
    detail: str = ""


def _loglik(y, eta):
    return float(np.sum(y * eta - np.logaddexp(0.0, eta)))


def logit_fit(y, X, groups, names=None, max_iter=200, tol=1e-10, sep_eta=25.0) -> LogitResult:
    """Unpenalised logistic MLE by Newton with step-halving; CR1 day-clustered covariance.

    Inferential statistics are returned ONLY with status "ok". Separation is declared when the optimisation shows the
    signature of a non-existent MLE (coefficients keep growing while the log-likelihood only creeps up, with linear
    predictors beyond +-sep_eta), which is distinct from an optimiser failure (line search / singular Hessian /
    iteration limit without that signature)."""
    try:
        y = np.asarray(y, float); X = np.asarray(X, float); g = np.asarray(groups)
    except (TypeError, ValueError) as e:
        return LogitResult("invalid_input", detail=str(e))
    if X.ndim != 2 or y.ndim != 1 or len(y) == 0 or X.shape[0] != len(y) or len(g) != len(y):
        return LogitResult("invalid_input", detail=f"shapes y{y.shape} X{X.shape} groups{g.shape}")
    if not (np.isfinite(X).all() and np.isfinite(y).all()):
        return LogitResult("invalid_input", detail="non-finite values")
    if not np.isin(y, (0.0, 1.0)).all():
        return LogitResult("invalid_input", detail="y must be 0/1")
    names = names or [f"x{k}" for k in range(X.shape[1])]
    if y.min() == y.max():
        return LogitResult("single_class", detail=f"all outcomes = {y[0]:.0f}")
    G = len(pd.unique(g))
    if G < 2:
        return LogitResult("insufficient_clusters", detail=f"{G} cluster(s)")
    rank = np.linalg.matrix_rank(X)
    if rank < X.shape[1]:
        bad = [names[k] for k in range(X.shape[1]) if np.linalg.matrix_rank(np.delete(X, k, axis=1)) == rank]
        return LogitResult("rank_deficient", detail=f"rank {rank} < {X.shape[1]}; dependent set involves {bad}")

    beta = np.zeros(X.shape[1]); ll = _loglik(y, X @ beta)
    norms, lls = [0.0], [ll]
    converged = False
    it = 0
    for it in range(1, max_iter + 1):
        p = expit(X @ beta)
        H = X.T @ (X * (p * (1 - p))[:, None])
        try:
            step = np.linalg.solve(H, X.T @ (y - p))
        except np.linalg.LinAlgError:
            # an ill-conditioned Hessian is typical of separation; decided below from the path, else a failure
            if np.max(np.abs(X @ beta)) > sep_eta:
                return LogitResult("separation_detected", iterations=it, loglik=ll, detail="Hessian singular at extreme linear predictor")
            return LogitResult("singular_hessian", iterations=it, loglik=ll)
        accepted, s = False, 1.0
        while s >= 1e-10:
            cand = beta + s * step
            ll_c = _loglik(y, X @ cand)
            if np.isfinite(ll_c) and ll_c >= ll - 1e-12:
                accepted = True
                break
            s /= 2
        if not accepted:
            return LogitResult("line_search_failed", iterations=it, loglik=ll, detail="no step increased the likelihood")
        beta, ll_old, ll = cand, ll, ll_c                   # beta changes ONLY after an accepted step
        norms.append(float(np.linalg.norm(beta))); lls.append(ll)
        if abs(ll - ll_old) < tol and np.max(np.abs(s * step)) < 1e-8 * (1 + np.max(np.abs(beta))):
            converged = True
            break
        # separation signature: |eta| beyond sep_eta and the coefficient norm still growing while the loglik barely moves
        if it >= 8 and np.max(np.abs(X @ beta)) > sep_eta:
            grow = norms[-1] > 1.05 * norms[-5]
            creep = abs(lls[-1] - lls[-5]) < 1e-3 * max(1.0, abs(lls[-1]))
            if grow and creep:
                return LogitResult("separation_detected", iterations=it, loglik=ll, detail="coefficients diverge, loglik flat")
    if not converged:
        return LogitResult("not_converged", iterations=it, loglik=ll)
    p = expit(X @ beta)
    try:
        bread = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    except np.linalg.LinAlgError:
        return LogitResult("singular_hessian", iterations=it, loglik=ll, detail="at the optimum")
    codes, _ = pd.factorize(g)
    S = np.zeros((G, X.shape[1])); np.add.at(S, codes, X * (y - p)[:, None])
    V = (G / (G - 1)) * bread @ (S.T @ S) @ bread
    d = np.diag(V)
    if not np.isfinite(V).all() or (d < -1e-12).any():
        return LogitResult("invalid_covariance", iterations=it, loglik=ll)
    se = np.sqrt(np.clip(d, 0, None))
    if (se == 0).any():
        return LogitResult("invalid_covariance", iterations=it, loglik=ll, detail="zero standard error")
    return LogitResult("ok", beta, se, beta / se, it, ll)


# =====================================================================================================  2 decide
@dataclass(frozen=True)
class Rules:
    """Pre-registered decision rules (PREREGISTRATION.md 'Common rules'). Version is written into every verdict.
    Robustness is NOT a gate (it is not one in the preregistration); it is reported as evidence."""
    version: str = "prereg-2026-12-02-v1"
    sided: str = "one"                 # "one": hypothesis direction already signed into the test; or "two"
    disc_t: float = 3.0
    conf_t: float = 2.0
    bh_q: float = 0.10
    min_n: int = 30
    directional: bool = False
    needs_placebo: bool = False
    needs_adversarial: bool = True


@dataclass
class TestRecord:
    name: str
    family: str
    disc: dict | None = None           # {"effect","t","n","p_adj"}
    conf: dict | None = None           # {"effect","t","n"}
    rob: dict | None = None
    cost: dict | None = None           # {"config","net_disc","net_conf","net2_conf"}
    placebo: dict | None = None        # {"passed": bool, "detail"}
    adversarial: dict | None = None    # {"passed": bool, "detail"}
    deviations: list = field(default_factory=list)


def _finite(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool) and math.isfinite(float(x))


def _bad_stats(d, keys):
    if not isinstance(d, dict):
        return "not a dict"
    for k in keys:
        if k not in d:
            return f"missing {k}"
        if not _finite(d[k]):
            return f"{k} not finite"
    if "n" in keys and (float(d["n"]) < 0 or float(d["n"]) != int(d["n"])):
        return "n must be a non-negative integer"
    if "p_adj" in keys and not (0.0 <= float(d["p_adj"]) <= 1.0):
        return "p_adj outside [0,1]"
    return None


def decide(rec: TestRecord, rules: Rules) -> dict:
    """{'statistics', 'verdict' in PASS/FAIL/INCONCLUSIVE/INVALID, 'stage', 'reasons', 'rules_version', 'deviations'}.
    Malformed or missing required inputs give INVALID / INCONCLUSIVE; they never raise and never pass."""
    out = dict(name=rec.name, family=rec.family, rules_version=rules.version, deviations=list(rec.deviations),
               statistics={k: v for k, v in (("disc", rec.disc), ("conf", rec.conf), ("rob", rec.rob)) if v is not None})

    def res(v, stage, why):
        return {**out, "verdict": v, "stage": stage, "reasons": [why]}

    if rules.sided not in ("one", "two"):
        return res("INVALID", "rules", f"sided={rules.sided!r}")
    if rec.disc is None:
        return res("INVALID", "discovery", "discovery statistics missing")
    bad = _bad_stats(rec.disc, ("effect", "t", "n", "p_adj"))
    if bad:
        return res("INVALID", "discovery", bad)
    passes = (lambda d, thr: abs(d["t"]) >= thr) if rules.sided == "two" else (lambda d, thr: d["t"] >= thr)
    if rec.disc["n"] < rules.min_n:
        return res("INCONCLUSIVE", "discovery", f"n {rec.disc['n']} < {rules.min_n}")
    if not (passes(rec.disc, rules.disc_t) and rec.disc["p_adj"] <= rules.bh_q):
        return res("FAIL", "discovery", f"t {rec.disc['t']:.2f}, BH p {rec.disc['p_adj']:.3g}")
    if rec.conf is None:
        return res("INCONCLUSIVE", "confirmation", "confirmation not run")
    bad = _bad_stats(rec.conf, ("effect", "t", "n"))
    if bad:
        return res("INVALID", "confirmation", bad)
    if rec.conf["n"] < rules.min_n:
        return res("INCONCLUSIVE", "confirmation", f"n {rec.conf['n']} < {rules.min_n}")
    if np.sign(rec.conf["effect"]) != np.sign(rec.disc["effect"]) or rec.conf["effect"] == 0:
        return res("FAIL", "confirmation", "sign flipped or zero")
    if abs(rec.conf["t"]) < rules.conf_t or np.sign(rec.conf["t"]) != np.sign(rec.conf["effect"]):
        return res("FAIL", "confirmation", f"|t| {abs(rec.conf['t']):.2f} < {rules.conf_t} or t/effect sign mismatch")
    if rules.directional:
        if rec.cost is None:
            return res("INCONCLUSIVE", "cost", "directional test without a CostConfig")
        if not isinstance(rec.cost.get("config"), str) or not rec.cost["config"]:
            return res("INVALID", "cost", "cost config label missing")
        bad = _bad_stats(rec.cost, ("net_disc", "net_conf", "net2_conf"))
        if bad:
            return res("INVALID", "cost", bad)
        if not (rec.cost["net_disc"] > 0 and rec.cost["net_conf"] > 0 and rec.cost["net2_conf"] > 0):
            return res("FAIL", "cost", f"net of {rec.cost['config']} not positive")
    for stage, needed, obj in (("placebo", rules.needs_placebo, rec.placebo), ("adversarial", rules.needs_adversarial, rec.adversarial)):
        if not needed:
            continue
        if obj is None:
            return res("INCONCLUSIVE", stage, f"{stage} not run")
        if not isinstance(obj, dict) or not isinstance(obj.get("passed"), bool):
            return res("INVALID", stage, f"{stage} record malformed")
        if not obj["passed"]:
            return res("FAIL", stage, obj.get("detail", ""))
    return res("PASS", "complete", "all pre-registered conditions met")


# =====================================================================================================  3 ATR
def wilder_atr(h, l, c, n: int = 14) -> np.ndarray:
    """Seed = mean of the first n true ranges (index n-1), then ATR_t = ATR_{t-1} + (TR_t - ATR_{t-1}) / n. NaN before.
    Matches Pine ta.atr / ta.rma."""
    h, l, c = (np.asarray(x, float) for x in (h, l, c))
    pc = np.r_[np.nan, c[:-1]]
    tr = np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc)))
    tr[0] = h[0] - l[0]
    out = np.full(len(tr), np.nan)
    if len(tr) < n:
        return out
    out[n - 1] = tr[:n].mean()
    for k in range(n, len(tr)):
        out[k] = out[k - 1] + (tr[k] - out[k - 1]) / n
    return out


# =====================================================================================================  4 paths
def path_features_v2(df1m: pd.DataFrame, parent_start_utc_ns: np.ndarray, minutes: int) -> pd.DataFrame:
    """CONTRACT: one call may contain many parent bars. `parent_start_utc_ns` has one entry PER 1m ROW: the true UTC
    start (ns) of that row's parent bar (ci.data.bin_start_utc). Rows may arrive in any order; they are sorted by
    (parent, minute offset) before anything order-dependent is computed. Output: one row per parent (index = parent
    start ns) with coverage diagnostics; features are NaN unless coverage == 100 % and there are no duplicate minutes."""
    key = np.asarray(parent_start_utc_ns, dtype=np.int64)
    if len(key) != len(df1m):
        raise ValueError("one parent key per 1m row is required")
    t = df1m.index.tz_convert("UTC").tz_localize(None).asi8
    off = (t - key) // 60_000_000_000
    if (t < key).any() or (off >= minutes).any():
        raise ValueError("1m row outside its parent bar")
    g = pd.DataFrame({"key": key, "off": off.astype(np.int64), "o": df1m["open"].to_numpy(), "h": df1m["high"].to_numpy(),
                      "l": df1m["low"].to_numpy(), "c": df1m["close"].to_numpy()})
    g = g.sort_values(["key", "off"], kind="mergesort").reset_index(drop=True)
    dup = g.duplicated(["key", "off"])
    res = pd.DataFrame({"p_expected": minutes, "p_actual": g.groupby("key").size(),
                        "p_duplicates": dup.groupby(g["key"]).sum().astype(int)})
    res["p_missing_minutes"] = g.groupby("key")["off"].apply(lambda s: ",".join(str(m) for m in range(minutes) if m not in set(s)))
    res["p_coverage"] = g[~dup].groupby("key").size().reindex(res.index).fillna(0) / minutes
    res["p_valid"] = (res["p_coverage"] == 1.0) & (res["p_duplicates"] == 0)
    g = g[~dup]
    grp = g.groupby("key")
    hmax = grp["h"].transform("max"); lmin = grp["l"].transform("min")
    t_high = g["off"].where(g["h"] == hmax).groupby(g["key"]).min()
    t_low = g["off"].where(g["l"] == lmin).groupby(g["key"]).min()
    first_o = grp["o"].first(); last_c = grp["c"].last()
    prev_c = grp["c"].shift(1)
    step = g["c"] - prev_c.fillna(g["key"].map(first_o))
    path_len = step.abs().groupby(g["key"]).sum()
    c_mid = g["c"].where(g["off"] == minutes // 2 - 1).groupby(g["key"]).max()
    net = last_c - first_o
    res["p_t_high"] = t_high / (minutes - 1)
    res["p_t_low"] = t_low / (minutes - 1)
    res["p_hl_order"] = np.sign(t_low - t_high)
    with np.errstate(all="ignore"):
        res["p_eff"] = net.abs() / path_len.where(path_len > 0)
        res["p_early_share"] = ((c_mid - first_o) / net).where(net.abs() > 0)
    res.loc[~res["p_valid"], ["p_t_high", "p_t_low", "p_hl_order", "p_eff", "p_early_share"]] = np.nan
    return res


# =====================================================================================================  5 controls
def control_diagnostics(event_pos, control_pos, tday, window: int = 10) -> dict:
    """Diagnostics for one matched-control draw. Positions are row positions into `tday` (length = dataset size).
    Labels are deliberate: `consecutive_gap_overlap_rate` = share of gaps between consecutive events that are shorter
    than `window` (not the share of all events whose windows overlap); `greedy_nonoverlap_events` is a greedy count,
    NOT an effective independent sample size."""
    tday = np.asarray(tday); N = len(tday)
    ev = np.unique(np.asarray(event_pos, dtype=np.int64)); cp = np.asarray(control_pos, dtype=np.int64)
    if ((ev < 0) | (ev >= N)).any() or ((cp < 0) | (cp >= N)).any():
        raise ValueError("event or control position out of range")
    out = dict(events=int(len(ev)), control_draws=int(len(cp)), window=window, dataset_bars=int(N), warnings=[])
    if len(ev) == 0:
        out["warnings"].append("no events")
        return out
    uses = pd.Series(cp).value_counts() if len(cp) else pd.Series(dtype=int)
    covered = np.zeros(N, dtype=bool)
    for k in range(1, window + 1):
        p = ev + k
        covered[p[p < N]] = True
    gaps = np.diff(ev)
    ov = gaps < window
    keep, last = 0, -10 ** 12
    for p in ev:
        if p - last >= window:
            keep += 1; last = p
    days = np.unique(tday[ev])
    out.update(
        unique_controls=int(uses.size), reuse_mean=float(uses.mean()) if len(uses) else 0.0,
        reuse_p99=float(uses.quantile(0.99)) if len(uses) else 0.0, reuse_max=int(uses.max()) if len(uses) else 0,
        consecutive_gap_overlap_rate=float(ov.mean()) if len(gaps) else 0.0,
        consecutive_gap_overlap_cross_day_rate=float((ov & (tday[ev[1:]] != tday[ev[:-1]])).mean()) if len(gaps) else 0.0,
        control_in_event_window_rate=float(covered[cp].mean()) if len(cp) else 0.0,
        events_window_truncated_at_end=int((ev + window >= N).sum()),
        greedy_nonoverlap_events=int(keep), distinct_event_days=int(len(days)))
    if len(cp) == 0:
        out["warnings"].append("no control draws")
    if len(days) < 2:
        out["warnings"].append("fewer than two trading days: clustered inference unavailable")
    return out


# =====================================================================================================  6 bootstrap
def block_bootstrap(diff, tday, block_days: int = 1, reps: int = 2000, seed: int = 0) -> dict:
    """Sensitivity inference for a mean of per-event differences, reported BESIDE day-clustered SEs.

    Days are the distinct trading days present, in time order (calendar gaps are not filled). Blocks are runs of
    `block_days` consecutive PRESENT days, drawn non-circularly from the start positions 0..G-block_days; enough blocks
    are drawn to cover G days and the last block is truncated so each replicate has exactly G days. The statistic is
    observation-weighted (sum of differences / number of events in the resampled days), the same as the point
    estimate. Needs at least 2 * block_days distinct days."""
    diff = np.asarray(diff, float); tday = np.asarray(tday)
    ok = np.isfinite(diff)
    if ok.sum() == 0:
        return dict(status="no_data")
    order_days = pd.unique(pd.Series(tday[ok]).sort_values())
    G = len(order_days)
    if G < 2 * block_days:
        return dict(status="too_few_days", days=int(G), block_days=block_days)
    pos = pd.Series(np.arange(G), index=order_days)
    codes = pos.reindex(tday[ok]).to_numpy()
    s = np.zeros(G); c = np.zeros(G)
    np.add.at(s, codes, diff[ok]); np.add.at(c, codes, 1)
    rng = np.random.default_rng(seed)
    nb = -(-G // block_days)
    est = np.empty(reps)
    for r in range(reps):
        starts = rng.integers(0, G - block_days + 1, nb)
        idx = (starts[:, None] + np.arange(block_days)[None, :]).ravel()[:G]
        est[r] = s[idx].sum() / c[idx].sum()
    return dict(status="ok", mean=float(s.sum() / c.sum()), se_boot=float(est.std(ddof=1)),
                ci95=(float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))), days=int(G),
                block_days=block_days, reps=reps, weighting="observation")
