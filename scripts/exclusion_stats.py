"""Selection-bias report: which base bars and 1h HTF bars each coverage policy excludes, by year, session, New York
hour and volume regime (GC only). Read-only on the v0.2 primary bars."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import calendar as cal, data  # noqa: E402

P = Path(os.environ.get("CI_DATA_ROOT", ROOT / "data/processed_v02"))
OUT = Path(os.environ.get("CI_RESULTS_DIR", ROOT / "experiments/results_v02"))
SESS = {"asia": (0, 360), "london": (480, 660), "ny": (840, 1020)}
lines = ["# Exclusion statistics by coverage policy (v0.2)", ""]
for ds, inst in (("gc_5m", "GC"), ("spot_xau_5m", "XAUUSD_CFD")):
    b = pd.read_parquet(P / ds / "bars.parquet")
    year = b.index.year
    hr = (b["mtd"] // 60 + 18) % 24
    sess = np.full(len(b), "other", dtype=object)
    for k, (a, z) in SESS.items():
        sess[(b["mtd"] >= a) & (b["mtd"] < z)] = k
    res = {}
    for pol in (1.0, 0.9, 0.8, "run3"):
        bb = data.finish(b.copy(), 5, coverage_policy=pol)
        res[pol] = ~bb["complete"].to_numpy()
        st = cal.classify_htf(bb, 60, inst)
        lines.append(f"- {ds} policy {pol}: base 5m bars excluded {res[pol].mean():.2%}; 1h HTF statuses "
                     + ", ".join(f"{k} {v:.2%}" for k, v in st['status'].value_counts(normalize=True).items()))
    T = pd.DataFrame({f"excl_{p}": v for p, v in res.items()}, index=b.index)
    T["year"], T["hour"], T["session"] = year, hr.to_numpy(), sess
    lines += ["", f"## {ds}: share of base bars excluded", "", "### by year", T.groupby("year")[[c for c in T if c.startswith('excl')]].mean().round(4).to_markdown(),
              "", "### by session", T.groupby("session")[[c for c in T if c.startswith('excl')]].mean().round(4).to_markdown(),
              "", "### by New York hour", T.groupby("hour")[[c for c in T if c.startswith('excl')]].mean().round(4).to_markdown()]
    if b["volume"].notna().any():
        v = b["volume"].to_numpy(float)
        q = pd.qcut(pd.Series(v).rank(method="first"), 5, labels=["v1 lowest", "v2", "v3", "v4", "v5 highest"])
        T["volume_quintile"] = q.to_numpy()
        lines += ["", "### by volume quintile (5m bar volume)", T.groupby("volume_quintile")[[c for c in T if c.startswith('excl')]].mean().round(4).to_markdown()]
    lines.append("")
(OUT / "EXCLUSION_STATS.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines[:12]))
