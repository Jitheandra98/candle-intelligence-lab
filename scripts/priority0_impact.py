"""Priority-0 impact: how much would the v0.2 fixes change the STORED v0.1 datasets? Read-only: nothing is overwritten."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import anatomy, context, data, events  # noqa: E402

P = ROOT / "data" / "processed"
out = []


def say(s):
    print(s); out.append(s)


for ds, loader in (("spot_xau_5m", lambda: data.load_spot_1m("XAUUSD")), ("gc_5m", lambda: data.load_gc("1m"))):
    say(f"\n## {ds}")
    old_b = pd.read_parquet(P / ds / "bars.parquet")
    m1 = loader()
    new_b = data.resample(m1, 5)
    del m1
    same_idx = old_b.index.equals(new_b.index)
    diff = {c: float(np.nanmax(np.abs(old_b[c].to_numpy() - new_b[c].to_numpy()))) if same_idx else np.nan for c in ("open", "high", "low", "close")}
    say(f"- B (DST): v0.2 bar index identical to stored v0.1: {same_idx}; max OHLC difference {diff}; "
        f"DST-duplicated bars in v0.2: {int(new_b['dst_dup'].sum())}; duplicate UTC stamps: {int(new_b.index.tz_convert('UTC').duplicated().sum())}")
    # C: gap events
    ev = pd.read_parquet(P / "events" / ds / "level_attempts.parquet")
    cg = ev["crosses_gap"]
    by_res = ev.loc[cg, "resolution"].value_counts().to_dict()
    say(f"- C (gaps): stored v0.1 events {len(ev):,}; scanned through a gap {int(cg.sum()):,} ({cg.mean():.2%}); "
        f"their v0.1 resolutions {by_res}. These become 'censored_gap' in v0.2.")
    # D: HTF completeness and effect on the stored HTF columns
    new_b = new_b if same_idx else old_b
    for m in (15, 60):
        h = context.aggregate(new_b, m)
        say(f"- D (HTF): {m}m bars {len(h):,}, incomplete {int((~h['complete']).sum()):,} ({(~h['complete']).mean():.2%})")
    an = anatomy.compute_anatomy(new_b)
    cx = context.compute_context(new_b, an["atr_prev"].to_numpy())
    old_f = pd.read_parquet(P / ds / "features.parquet", columns=["adx15", "h1_ema50", "h1_bias", "rr_pct", "seas_r"])
    for col in ("adx15", "h1_ema50", "h1_bias"):
        a, b_ = old_f[col].to_numpy(float), cx[col].to_numpy(float)
        changed = ~np.isclose(a, b_, rtol=1e-9, atol=1e-9, equal_nan=True)
        say(f"  {col}: bars changed by excluding incomplete HTF bars: {changed.mean():.2%}"
            + (f"; median |change| {np.nanmedian(np.abs(a - b_)[changed]):.4f}" if changed.any() else ""))
    flips = (old_f["h1_bias"].to_numpy() != cx["h1_bias"].to_numpy())
    say(f"  h1_bias sign changed on {flips.mean():.2%} of bars (this column is a matched-control key)")
    for col in ("rr_pct", "seas_r"):
        a, b_ = old_f[col].to_numpy(float), an[col].to_numpy(float)
        say(f"  {col} (DST-safe seasonal stats): identical on {np.mean(np.isclose(a, b_, equal_nan=True)):.4%} of bars")

(ROOT / "experiments" / "results" / "priority0_impact.txt").write_text("\n".join(out))
