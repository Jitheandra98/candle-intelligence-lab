"""Result-record discipline (v0.3.3, Milestone 6 development patch).

1. Every result table that carries a confirmation statistic must also carry its sample size (conf_n). A table that
   does not is rejected before it is written (check_result_table), and a record built from it can never PASS
   decide() (record_from_row leaves `n` out, so decide() returns INVALID).
2. Every new control-based experiment reports BOTH control rules: "primary" (exclude event bar + 3 after; the
   pre-registered analysis) and "ctrl10" (causal after-event sensitivity, M5_CONTROL_RULE.md). Primary stays primary;
   ctrl10 is labelled a sensitivity and is never substituted for it.

Old result records are not rewritten by this module.
"""
from __future__ import annotations

import math
import os
from contextlib import contextmanager

import numpy as np
import pandas as pd

from .decide import TestRecord

CONTROL_RULES = {"primary": 3, "ctrl10": 10}          # name -> bars excluded after each event (offsets 0..k)
CONTROL_ROLE = {"primary": "primary analysis", "ctrl10": "sensitivity"}


class ResultRecordError(ValueError):
    pass


def _fin(x) -> bool:
    try:
        return x is not None and math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


def check_result_table(df: pd.DataFrame, stages=("conf", "rob")) -> pd.DataFrame:
    """Raise if any row has a finite <stage>_t / <stage>_effect but no valid <stage>_n. Returns df unchanged."""
    for st in stages:
        stat_cols = [c for c in (f"{st}_t", f"{st}_effect", f"{st}_diff") if c in df.columns]
        if not stat_cols:
            continue
        ran = np.zeros(len(df), bool)
        for c in stat_cols:
            ran |= pd.to_numeric(df[c], errors="coerce").notna().to_numpy()
        if not ran.any():
            continue
        ncol = f"{st}_n"
        if ncol not in df.columns:
            raise ResultRecordError(f"{st} statistics present but column {ncol!r} missing")
        n = pd.to_numeric(df[ncol], errors="coerce").to_numpy()
        bad = ran & ~(np.isfinite(n) & (n >= 0) & (np.mod(np.nan_to_num(n, nan=0.5), 1) == 0))
        if bad.any():
            raise ResultRecordError(f"{int(bad.sum())} row(s) with {st} statistics but no valid {ncol}")
    return df


def record_from_row(row, family: str, name: str | None = None, adversarial=None, placebo=None, cost=None) -> TestRecord:
    """Build a decide() TestRecord from a result-table row. Missing n is left out, so decide() gives INVALID."""
    g = (row.get if hasattr(row, "get") else (lambda k, d=None: d))

    def stage(prefix, eff_keys):
        eff = next((g(k) for k in eff_keys if _fin(g(k))), None)
        t = g(f"{prefix}_t")
        if eff is None and not _fin(t):
            return None
        d = {"effect": float(eff) if eff is not None else float("nan"), "t": float(t) if _fin(t) else float("nan")}
        if _fin(g(f"{prefix}_n")):
            d["n"] = int(g(f"{prefix}_n"))
        return d

    disc = None
    if _fin(g("t")):
        disc = {"effect": float(next((g(k) for k in ("effect", "diff") if _fin(g(k))), float("nan"))), "t": float(g("t"))}
        if _fin(g("n")):
            disc["n"] = int(g("n"))
        if _fin(g("p_adj")):
            disc["p_adj"] = float(g("p_adj"))
    return TestRecord(name=name or str(g("test", "?")), family=family, disc=disc,
                      conf=stage("conf", ("conf_effect", "conf_diff")), rob=stage("rob", ("rob_effect", "rob_diff")),
                      adversarial=adversarial, placebo=placebo, cost=cost)


@contextmanager
def control_rule(name: str):
    """Run a block under one named control rule (sets CI_CONTROL_EXCLUDE_AFTER, restored afterwards)."""
    if name not in CONTROL_RULES:
        raise KeyError(name)
    old = os.environ.get("CI_CONTROL_EXCLUDE_AFTER")
    os.environ["CI_CONTROL_EXCLUDE_AFTER"] = str(CONTROL_RULES[name])
    try:
        yield CONTROL_RULES[name]
    finally:
        if old is None:
            os.environ.pop("CI_CONTROL_EXCLUDE_AFTER", None)
        else:
            os.environ["CI_CONTROL_EXCLUDE_AFTER"] = old


def run_dual_control(fn) -> pd.DataFrame:
    """fn() -> DataFrame of results (one row per test, column 'test'). Runs it under both rules and returns one table,
    primary rows first, with columns control_rule and control_role."""
    out = []
    for nm in ("primary", "ctrl10"):
        with control_rule(nm):
            r = fn().copy()
        r.insert(0, "control_role", CONTROL_ROLE[nm])
        r.insert(0, "control_rule", nm)
        out.append(r)
    return check_dual_control(pd.concat(out, ignore_index=True))


def check_dual_control(df: pd.DataFrame) -> pd.DataFrame:
    """Raise unless every test appears under both 'primary' and 'ctrl10', with primary labelled the primary analysis."""
    if "control_rule" not in df.columns or "test" not in df.columns:
        raise ResultRecordError("control-based result table needs 'test' and 'control_rule' columns")
    have = df.groupby("test")["control_rule"].agg(set)
    missing = [t for t, s in have.items() if not {"primary", "ctrl10"} <= s]
    if missing:
        raise ResultRecordError(f"tests missing a control rule: {missing[:5]}")
    if "control_role" in df.columns:
        roles = df.drop_duplicates("control_rule").set_index("control_rule")["control_role"].to_dict()
        if roles.get("primary") != CONTROL_ROLE["primary"] or roles.get("ctrl10") != CONTROL_ROLE["ctrl10"]:
            raise ResultRecordError("ctrl10 may not be labelled the primary analysis")
    return df
