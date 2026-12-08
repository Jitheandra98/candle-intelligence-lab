"""v0.1 vs v0.2 comparison of every experiment result table (read-only). Usage:
python scripts/compare_v01_v02.py <v01_results_dir> <v02_results_dir> <out.md> [label]"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

old_dir, new_dir, out_md = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
label = sys.argv[4] if len(sys.argv) > 4 else "v0.2"
FILES = ["e000_spot_xau_5m.csv", "e000b_spot_xau_5m.csv", "e001_spot_xau_5m.csv", "e009_spot_xau_5m.csv",
         "e009_interaction_spot_xau_5m.csv", "e002_spot_xau_5m.csv", "e006_spot_xau_5m.csv", "e005_spot_xau_5m.csv",
         "e007_spot_xau_5m.csv", "e004_spot_xau_5m.csv", "e003_spot_xau_5m.csv", "e010_spot_xau_5m.csv",
         "p2_volume_tests.csv", "p2_volume_incremental.csv", "p2_r1_sensitivity.csv", "p2_r1_forecast.csv", "p2_costs.csv"]
KEYS = ["side", "group", "test", "outcome", "period", "family", "W", "H", "cut", "model", "data", "instrument", "years"]
VALS = ["n", "n_real", "n_plac", "effect", "diff", "interaction", "t_interaction", "mean_gain", "gain", "t", "conf_n",
        "conf_effect", "conf_t", "conf_diff", "rob_effect", "rob_t", "DISC_eff", "CONF_eff", "ROB_eff", "DISC_t", "CONF_t",
        "ROB_t", "R2", "MSE", "rel_gain", "cost_share_ATR_base", "median_ATR_pts", "verdict", "disc_pass", "bh"]
lines = [f"# v0.1 vs {label}: experiment-by-experiment comparison", "",
         f"Old: `{old_dir}`  New: `{new_dir}`. Rows matched on their identifying columns. **Changed verdicts are marked ⚠.**", ""]
summary = []
for fn in FILES:
    po, pn = old_dir / fn, new_dir / fn
    if not pn.exists():
        lines += [f"## {fn}", "", f"- new result missing (not re-run in this mode)", ""]
        continue
    if not po.exists():
        lines += [f"## {fn}", "", "- no v0.1 file to compare", ""]
        continue
    o, n = pd.read_csv(po), pd.read_csv(pn)
    keys = [k for k in KEYS if k in o.columns and k in n.columns]
    vals = [v for v in VALS if v in o.columns and v in n.columns]
    if not keys:
        o["row"] = range(len(o)); n["row"] = range(len(n)); keys = ["row"]
    m = o[keys + vals].merge(n[keys + vals], on=keys, how="outer", suffixes=("_v01", "_v02"))
    changed = []
    if "verdict" in vals:
        vo, vn = m["verdict_v01"].astype(str), m["verdict_v02"].astype(str)
        changed = list(m.index[(vo != vn) & ~(vo.isin(["nan"]) & vn.isin(["nan"]))])
    tcol = "t" if "t" in vals else ("DISC_t" if "DISC_t" in vals else None)
    dt = (m[f"{tcol}_v02"] - m[f"{tcol}_v01"]).abs() if tcol else pd.Series(dtype=float)
    summary.append((fn, len(m), len(changed), float(dt.max()) if len(dt) and dt.notna().any() else np.nan))
    show = m.copy()
    if len(changed):
        show.insert(0, "flag", np.where(show.index.isin(changed), "⚠", ""))
    lines += [f"## {fn}", "", f"- rows {len(m)}; verdict changes {len(changed)}; max |Δt| {summary[-1][3]:.2f}" if tcol else f"- rows {len(m)}", ""]
    lines += [show.round(4).to_markdown(index=False), ""]
head = ["## Summary", "", "| result file | rows | verdict changes | max abs change in t |", "|---|---|---|---|"]
head += [f"| {a} | {b} | {c} | {d:.2f} |" for a, b, c, d in summary]
out_md.write_text("\n".join(lines[:4] + head + [""] + lines[4:]) + "\n")
print("\n".join(head))
