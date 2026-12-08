"""Safeguarded unpenalised logistic regression with trading-day clustered standard errors (P0b item 1, reviewed).

Covariance: CR1 sandwich V = G/(G-1) * B^-1 M B^-1, with B = X'WX (Fisher information) and M = sum over clusters of
s_g s_g', s_g = X_g'(y_g - p_g). Only the G/(G-1) small-sample factor is applied (no (n-1)/(n-k) factor, which is the
Stata convention for LINEAR models; ci.stats.ols_cluster uses that one). Inferential statistics are returned only with
status "ok". Missing cluster identifiers are rejected (pd.factorize would code them as -1).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.special import expit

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
    if pd.isna(pd.Series(g)).any():
        return LogitResult("invalid_input", detail="missing cluster identifiers")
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
    note = f"few clusters (G={G}): CR1 inference unreliable" if G < 30 else ""
    return LogitResult("ok", beta, se, beta / se, it, ll, detail=note)


