"""Shared statistics for the experiments (PREREGISTRATION.md 'Common rules')."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .controls import frozen_terciles, match_keys, matched_controls

import os
# CI_DATA_ROOT selects the processed-data version (default v0.1 data/processed; v0.2 = data/processed_v02)
from .holdout_guard import assert_dev_path  # noqa: E402
P = assert_dev_path(Path(os.environ.get("CI_DATA_ROOT", Path(__file__).resolve().parents[2] / "data" / "processed")))
DISC_END = np.datetime64("2020-01-01")
CONF_END = np.datetime64("2023-07-01")
# v0.1 had COST_PT = 0.4 for every instrument; removed (Priority-0 D). Use ci.costs.CostConfig.


def load(ds: str, feat=None, outc=None):
    b = pd.read_parquet(P / ds / "bars.parquet")
    f = pd.read_parquet(P / ds / "features.parquet", columns=feat)
    o = pd.read_parquet(P / ds / "outcomes.parquet", columns=outc)
    return b, f, o


def period(tday: np.ndarray) -> np.ndarray:
    t = np.asarray(tday).astype("datetime64[D]")
    return np.where(t < DISC_END, "DISC", np.where(t < CONF_END, "CONF", "ROB"))


# ------------------------------------------------------------------ clustered inference
def ols_cluster(y: np.ndarray, X: np.ndarray, groups: np.ndarray):
    """OLS with standard errors clustered on `groups` (CR1). Returns coef, se, t."""
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    y, X, g = y[ok], X[ok], np.asarray(groups)[ok]
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    u = y - X @ beta
    codes, uniq = pd.factorize(g)
    G = len(uniq)
    S = np.zeros((G, k))
    np.add.at(S, codes, X * u[:, None])
    meat = S.T @ S
    c = (G / max(G - 1, 1)) * ((n - 1) / max(n - k, 1))
    V = c * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.diag(V))
    return beta, se, beta / se, n, G


def mean_t(x: np.ndarray, groups: np.ndarray):
    b, se, t, n, G = ols_cluster(np.asarray(x, float), np.ones((len(x), 1)), groups)
    return dict(mean=float(b[0]), se=float(se[0]), t=float(t[0]), n=int(n), days=int(G))


def diff_t(xa, ga, xb, gb):
    """Difference of means a - b with day-clustered SE (days may appear in both groups)."""
    y = np.r_[np.asarray(xa, float), np.asarray(xb, float)]
    X = np.c_[np.ones(len(y)), np.r_[np.ones(len(xa)), np.zeros(len(xb))]]
    b, se, t, n, G = ols_cluster(y, X, np.r_[np.asarray(ga), np.asarray(gb)])
    return dict(diff=float(b[1]), se=float(se[1]), t=float(t[1]), n_a=int(np.isfinite(xa).sum()),
                n_b=int(np.isfinite(xb).sum()), days=int(G))


def bh(pvals: np.ndarray, q: float = 0.10) -> np.ndarray:
    p = np.asarray(pvals, float)
    n = np.isfinite(p).sum()
    order = np.argsort(np.where(np.isfinite(p), p, np.inf))
    thresh = q * (np.arange(1, len(p) + 1)) / max(n, 1)
    passed = np.zeros(len(p), bool)
    ok = np.where(p[order] <= thresh)[0]
    if len(ok):
        passed[order[: ok.max() + 1]] = True
    passed &= np.isfinite(p)
    return passed


def p_two(t):
    from scipy.stats import norm
    return 2 * norm.sf(np.abs(t))


# ------------------------------------------------------------------ outcomes
def signed(o: pd.DataFrame, name: str, pos: np.ndarray, s: np.ndarray) -> np.ndarray:
    """Outcome `name` at bar positions `pos`, signed in direction s (+1/-1)."""
    s = np.asarray(s)
    if name.startswith("fwd_"):
        return o[name].to_numpy()[pos] * s
    if name == "fp11":
        return np.where(s > 0, o["fp11_up"].to_numpy()[pos], o["fp11_dn"].to_numpy()[pos])
    if name.startswith("mfe_") or name.startswith("mae_"):
        h = name.split("_")[1]
        up_m, dn_m = o[f"mfe_{h}"].to_numpy()[pos], o[f"mae_{h}"].to_numpy()[pos]
        if name.startswith("mfe_"):
            return np.where(s > 0, up_m, dn_m)
        return np.where(s > 0, dn_m, up_m)
    return o[name].to_numpy()[pos]          # unsigned (magnitude) outcomes, e.g. frange_10


class Ctx:
    """Per-dataset context: outcomes, validity, match keys with DISCOVERY-frozen terciles."""

    def __init__(self, ds: str, feat_cols=None, cost=None):
        """cost: a ci.costs.CostConfig, required for any net-of-cost figure."""
        self.cost = cost
        base = ["rel_activity", "h1_bias", "atr_prev"]
        cols = sorted(set(base + (feat_cols or [])))
        self.b, self.f, self.o = load(ds, cols)
        self.tday = self.b["tday"].to_numpy()
        self.per = period(self.tday)
        f2 = self.f.copy()
        f2["mtd"] = self.b["mtd"].to_numpy()
        self.cuts = frozen_terciles(f2["rel_activity"], self.per == "DISC")
        self.keys = match_keys(f2, self.cuts)
        self.valid = self.o["valid_20"].to_numpy() & self.b["complete"].to_numpy()
        self.atr = self.f["atr_prev"].to_numpy()
        self.n = len(self.b)

    def effect(self, pos, s, outcome="fwd_10", n_ctrl=5, seed=0, exclude_pos=None, cost=False, periods=("DISC",)):
        """Event minus matched-control effect, by period. CONF/ROB are only computed when asked (pre-registration:
        CONFIRMATION is opened only for tests that pass DISCOVERY)."""
        pos = np.asarray(pos); s = np.asarray(s)
        keep = self.valid[pos]
        pos, s = pos[keep], s[keep]
        excl = pos if exclude_pos is None else np.asarray(exclude_pos)
        mc = matched_controls(self.keys, excl, self.valid, n_per_event=n_ctrl, seed=seed)
        mc = mc[np.isin(mc["event_pos"], pos)]
        smap = pd.Series(s, index=pos)
        smap = smap[~smap.index.duplicated()]
        ctrl_y = signed(self.o, outcome, mc["control_pos"].to_numpy(), smap.loc[mc["event_pos"]].to_numpy())
        cm = pd.Series(ctrl_y).groupby(mc["event_pos"].to_numpy()).mean()
        ev_y = signed(self.o, outcome, pos, s)
        cmean = cm.reindex(pos).to_numpy()
        d = ev_y - cmean
        rows = []
        for p in periods:
            m = (self.per[pos] == p) & np.isfinite(d)
            if m.sum() < 30:
                rows.append(dict(period=p, n=int(m.sum())))
                continue
            r = mean_t(d[m], self.tday[pos][m])
            row = dict(period=p, n=r["n"], days=r["days"], event_mean=float(np.nanmean(ev_y[m])),
                       control_mean=float(np.nanmean(cmean[m])), effect=r["mean"], t=r["t"])
            if cost and outcome.startswith("fwd_"):
                if self.cost is None:
                    raise ValueError("net-of-cost figures need Ctx(..., cost=CostConfig(instrument, scenario, dataset))")
                cp = self.cost.points
                net1 = ev_y[m] - cp / self.atr[pos][m]
                net2 = ev_y[m] - 2 * cp / self.atr[pos][m]
                row["cost_config"] = self.cost.label
                row["net_event_mean"] = float(np.nanmean(net1))
                row["net_event_t"] = mean_t(net1, self.tday[pos][m])["t"]
                row["net2_event_mean"] = float(np.nanmean(net2))
            rows.append(row)
        return pd.DataFrame(rows)


def verdict(disc_t, disc_bh, conf_effect_sign_ok, conf_t, cost_ok=True):
    if not (disc_t >= 3 and disc_bh):
        return "NO EFFECT" if abs(disc_t) < 3 or not disc_bh else "NO EFFECT"
    if conf_t is None or not np.isfinite(conf_t):
        return "OBSERVED, NOT VALIDATED"
    if not conf_effect_sign_ok:
        return "REJECTED (sign flipped)"
    if conf_t >= 2 and cost_ok:
        return "PASSES DISC+CONF (adversarial pending)"
    if conf_t >= 2 and not cost_ok:
        return "REAL BUT BELOW COSTS"
    return "OBSERVED, NOT VALIDATED"


def logit_cluster(y: np.ndarray, X: np.ndarray, groups: np.ndarray):
    """Back-compatible wrapper around ci.logit.logit_fit (P0b item 1). Returns (params, se, t) ONLY when the fit is
    valid; any other status (separation, rank deficiency, failed line search, ...) raises, so no experiment can
    silently use a non-existent MLE. v0.2's unguarded Newton solver is archived in archive/code_v0.2_pre_p0b."""
    from .logit import logit_fit
    r = logit_fit(y, X, groups)
    if r.status != "ok":
        raise RuntimeError(f"logistic fit not valid: {r.status} ({r.detail})")
    return r.params, r.se, r.t


def block_bootstrap(diff, tday, block_days: int = 1, reps: int = 2000, seed: int = 0, sessions=None) -> dict:
    """Sensitivity inference for a mean of per-event differences, reported BESIDE day-clustered SEs.

    Day sequence: if `sessions` (the calendar's scheduled exchange sessions covering the sample, see ci.calendar) is
    given, blocks run over CONSECUTIVE SCHEDULED SESSIONS, and a session with no data (a data hole) stays in the
    sequence as an empty day, so it can never make two non-adjacent sessions look adjacent. Without `sessions`, the
    distinct days present are used and the result is flagged calendar_supplied=False. Blocks are runs of
    `block_days` consecutive PRESENT days, drawn non-circularly from the start positions 0..G-block_days; enough blocks
    are drawn to cover G days and the last block is truncated so each replicate has exactly G days. The statistic is
    observation-weighted (sum of differences / number of events in the resampled days), the same as the point
    estimate. Needs at least 2 * block_days distinct days."""
    def _days(x):
        """Day labels -> datetime64[D] when they are dates (numpy, pandas or datetime.date); other labels unchanged."""
        a = np.asarray(x)
        if a.dtype.kind == "M" or (a.dtype == object and len(a) and hasattr(a.flat[0], "year")):
            return pd.to_datetime(a).to_numpy().astype("datetime64[D]")
        return a

    diff = np.asarray(diff, float); tday = _days(tday)
    ok = np.isfinite(diff)
    if ok.sum() == 0:
        return dict(status="no_data")
    present = np.unique(tday[ok])
    if sessions is not None:
        order_days = np.unique(_days(sessions))
        unknown = set(present.tolist()) - set(order_days.tolist())       # both datetime64[D] (or both raw labels)
        if unknown:
            return dict(status="data_outside_calendar", n_days=len(unknown))
    else:
        order_days = present
    G = len(order_days)
    if G < 2 * block_days:
        return dict(status="too_few_days", days=int(G), block_days=block_days)
    pos = pd.Series(np.arange(G), index=order_days)
    codes = pos.reindex(tday[ok]).to_numpy()
    s = np.zeros(G); c = np.zeros(G)
    np.add.at(s, codes, diff[ok]); np.add.at(c, codes, 1)
    rng = np.random.default_rng(seed)
    empty_days = int((c == 0).sum())
    nb = -(-G // block_days)
    est = np.empty(reps)
    for r in range(reps):
        starts = rng.integers(0, G - block_days + 1, nb)
        idx = (starts[:, None] + np.arange(block_days)[None, :]).ravel()[:G]
        cs = c[idx].sum()
        est[r] = s[idx].sum() / cs if cs > 0 else np.nan
    est = est[np.isfinite(est)]
    return dict(status="ok", mean=float(s.sum() / c.sum()), se_boot=float(est.std(ddof=1)),
                ci95=(float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))), days=int(G),
                block_days=block_days, reps=int(len(est)), weighting="observation",
                calendar_supplied=sessions is not None, empty_sessions=empty_days)
