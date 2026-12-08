"""Data-quality report for the M2 datasets. Descriptive checks only: it never relates a feature to an outcome,
so it cannot leak research results before an experiment is pre-registered."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
out = []


def say(s=""):
    print(s); out.append(s)


for d in sorted(x for x in P.iterdir() if x.is_dir() and (x / "meta.json").exists()):
    meta = json.loads((d / "meta.json").read_text())
    b = pd.read_parquet(d / "bars.parquet")
    f = pd.read_parquet(d / "features.parquet")
    o = pd.read_parquet(d / "outcomes.parquet")
    ev = pd.read_parquet(P / "events" / d.name / "level_attempts.parquet")
    say(f"## {d.name}")
    say(f"- bars {len(b):,}  {meta['first'][:16]} -> {meta['last'][:16]}  ({meta['minutes']}m)  VWAP weighting: {meta['vwap_weighting']}")
    say(f"- complete bars (>=80% of 1m sub-bars, no DST double hour): {b['complete'].mean():.2%}")
    if "roll_day" in b:
        say(f"- roll-day bars: {int(b['roll_day'].sum()):,}")
    chk = {
        "br in [0,1]": f["br"].dropna().between(0, 1).all(),
        "clv in [0,1]": f["clv"].dropna().between(0, 1).all(),
        "uw+lw+br = 1": np.allclose((f["uw"] + f["lw"] + f["br"]).dropna(), 1.0),
        "atr_prev > 0": (f["atr_prev"].dropna() > 0).all(),
    }
    say("- invariants: " + ", ".join(f"{k} {'OK' if v else 'FAIL'}" for k, v in chk.items()))
    miss = f[["atr_prev", "seas_r", "rr_pct", "vwap", "h1_ema50", "adx15", "lvl_pdh", "lvl_pwh", "lvl_asia_h", "p_eff"]].isna().mean()
    say("- missing share: " + ", ".join(f"{k} {v:.1%}" for k, v in miss.items()))
    say(f"- outcome windows valid (20 bars, no >1h gap): {o['valid_20'].mean():.1%}; first-passage ambiguous bars: {o['fp_ambiguous'].mean():.2%}")
    say(f"- path: high came first {np.mean(f['p_hl_order'] == 1):.1%}, low first {np.mean(f['p_hl_order'] == -1):.1%}, same 1m bar {np.mean(f['p_hl_order'] == 0):.1%}")
    rc = ev.groupby("ref")["resolution"].value_counts(normalize=True).unstack().fillna(0)
    rc["n"] = ev.groupby("ref").size()
    say(f"- level attempts: {len(ev):,} (frequency of each resolution, descriptive only)")
    say("")
    say(rc.reindex(columns=["n", "wick_sweep", "failed_break", "late_failure", "accepted", "unresolved"], fill_value=0).to_markdown(floatfmt=".2f"))
    say("")

(ROOT / "data" / "SANITY_REPORT.md").write_text("# M2 data sanity report\n\n" + "\n".join(out) + "\n")
