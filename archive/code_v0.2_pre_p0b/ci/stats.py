"""Shared statistics for the experiments (PREREGISTRATION.md 'Common rules')."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .controls import frozen_terciles, match_keys, matched_controls

P = Path(__file__).resolve().parents[2] / "data" / "processed"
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
    """Logistic regression (Newton) with day-clustered sandwich SE (statsmodels is broken against scipy 1.17 here).
    X must include the constant column. Returns params, se, t."""
    y = np.asarray(y, float); X = np.asarray(X, float)
    beta = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-(X @ beta)))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None])
        step = np.linalg.solve(H, X.T @ (y - p))
        beta += step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1 / (1 + np.exp(-(X @ beta)))
    bread = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    codes, uniq = pd.factorize(np.asarray(groups))
    S = np.zeros((len(uniq), X.shape[1]))
    np.add.at(S, codes, X * (y - p)[:, None])
    G = len(uniq)
    V = (G / (G - 1)) * bread @ (S.T @ S) @ bread
    se = np.sqrt(np.diag(V))
    return beta, se, beta / se
