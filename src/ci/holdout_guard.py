"""Forward-holdout guard (Milestone 6). Keeps development code away from the sealed GC/MGC forward holdout.

Two rules, enforced in every development loader in ci.data:
1. No development loader may read a file inside HOLDOUT_DIR (raises HoldoutAccessError).
2. Development data is truncated to bars whose OPENING timestamp (UTC) is before HOLDOUT_CUTOFF_UTC, so later
   updates of the development sources (the spot lake, a fresh TradingView export) cannot leak forward data into
   research. The number of dropped rows is recorded in df.attrs["holdout_rows_dropped"]; values are never looked at.

This guard is a code-level control, not a security boundary: the same OS user can still read the files with other
tools. See FORWARD_HOLDOUT_SPEC.md "Access restriction".
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

HOLDOUT_CUTOFF_UTC = pd.Timestamp("2026-12-03T00:00:00Z")      # frozen 2026-12-02; never moved after seeing data
HOLDOUT_DIR = (Path(__file__).resolve().parents[3] / "forward_holdout").resolve()


class HoldoutAccessError(PermissionError):
    pass


def assert_dev_path(path) -> Path:
    p = Path(path).resolve()
    if p == HOLDOUT_DIR or HOLDOUT_DIR in p.parents:
        raise HoldoutAccessError(f"development code may not read the sealed forward holdout: {p}")
    return p


def truncate_dev(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only rows whose bar-open timestamp is strictly before the cutoff (index must be tz-aware)."""
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is None:
        raise ValueError("truncate_dev needs a tz-aware index (bar-open times)")
    keep = idx.tz_convert("UTC") < HOLDOUT_CUTOFF_UTC
    out = df.loc[keep]
    out.attrs = dict(df.attrs, holdout_rows_dropped=int((~keep).sum()))
    return out
