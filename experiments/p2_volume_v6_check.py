"""Adversarial check (not pre-registered as a test; it can only weaken V6): is 'volume at the attempt bar -> acceptance'
just bar size? Logit acc ~ rv_pct + rr_pct + penetration (+ approach velocity), day-clustered."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import stats  # noqa: E402
b, f, o = stats.load("gc_5m", ["rv_pct", "rr_pct"], ["valid_20"])
t = b["tday"].to_numpy().astype("datetime64[D]")
per = np.where(t <= np.datetime64("2025-06-30"), "GDISC", np.where(t <= np.datetime64("2026-09-24"), "GCONF", "GSEEN"))
ev = pd.read_parquet(stats.P / "events/gc_5m/level_attempts.parquet")
ev = ev[~ev["open_beyond"] & (ev["resolution"] != "unresolved")].copy()
ev["rvp"] = f["rv_pct"].to_numpy()[ev.pos_attempt]; ev["rrp"] = f["rr_pct"].to_numpy()[ev.pos_attempt]
ev["acc"] = (ev.resolution == "accepted").astype(float); ev["per"] = per[ev.pos_attempt]; ev["day"] = b["tday"].to_numpy()[ev.pos_attempt]
ev["pen"] = ev["pen_attempt_atr"].clip(0, 3); ev["app"] = ev["approach_vel_atr"].clip(-3, 3)
for p in ("GDISC", "GCONF", "GSEEN"):
    D = ev[(ev.per == p)].dropna(subset=["rvp", "rrp", "pen", "app"])
    for lab, cols in (("rv only", ["rvp"]), ("rv + bar speed", ["rvp", "rrp"]), ("rv + speed + penetration + approach", ["rvp", "rrp", "pen", "app"])):
        X = np.c_[np.ones(len(D)), D[cols].to_numpy()]
        bb, se, tt = stats.logit_cluster(D["acc"].to_numpy(), X, D["day"].to_numpy())
        print(f"{p} n={len(D):6d} {lab:38s} rv_pct slope {bb[1]:+.3f} (t {tt[1]:+.2f})" + (f" | speed slope {bb[2]:+.3f} (t {tt[2]:+.2f})" if len(cols) > 1 else ""))
    hi = D[D.rvp >= 0.8]; lo = D[D.rvp <= 0.2]
    print(f"      P(accepted): rv_pct>=0.8 {hi.acc.mean():.3f} (n {len(hi)}) vs <=0.2 {lo.acc.mean():.3f} (n {len(lo)})")
