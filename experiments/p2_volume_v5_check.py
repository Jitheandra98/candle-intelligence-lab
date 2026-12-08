"""Adversarial check for V5 (late volume -> bigger future range): does it survive controlling for bar speed,
recent activity and time slot? OLS of log future range, day-clustered."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import data, stats  # noqa: E402
b, f, o = stats.load("gc_5m", ["rr", "rel_activity", "flat", "p_hl_order", "p_early_share"], ["frange_10", "valid_20"])
t = b["tday"].to_numpy().astype("datetime64[D]")
per = np.where(t <= np.datetime64("2025-06-30"), "GDISC", np.where(t <= np.datetime64("2026-09-24"), "GCONF", "GSEEN"))
g1 = data.load_gc("1m"); td1, mtd1 = data.tday_keys(g1.index); off = mtd1 % 5; v = g1["volume"].to_numpy()
key = pd.MultiIndex.from_arrays([td1, mtd1 // 5])
a1 = pd.Series(np.where(off <= 1, v, 0.0), index=key).groupby(level=[0, 1]).sum(); a2 = pd.Series(np.where(off >= 3, v, 0.0), index=key).groupby(level=[0, 1]).sum()
vol2 = (a2 / (a1 + a2)).reindex(pd.MultiIndex.from_arrays([b["tday"].to_numpy(), b["slot"].to_numpy()])).to_numpy()
ly = np.log(np.clip(o["frange_10"].to_numpy(), 0.02, None))
X = pd.DataFrame({"vol2": vol2, "lspeed": np.log(np.clip(f["rr"].to_numpy(), 0.02, None)),
                  "lact": np.log(np.clip(f["rel_activity"].to_numpy(), 0.02, None)), "early": f["p_early_share"].clip(-3, 3).to_numpy()})
slot = b["slot"].to_numpy()
for p in ("GDISC", "GCONF", "GSEEN"):
    m = (per == p) & o["valid_20"].to_numpy() & ~f["flat"].to_numpy() & X.notna().all(axis=1).to_numpy() & np.isfinite(ly)
    yy = ly[m] - pd.Series(ly[m]).groupby(slot[m]).transform("mean").to_numpy()
    for lab, cols in (("vol2 only", ["vol2"]), ("vol2 + speed + activity", ["vol2", "lspeed", "lact"]), ("+ price early share", ["vol2", "lspeed", "lact", "early"])):
        Z = X.loc[m, cols].to_numpy(); Z = Z - Z.mean(axis=0)
        bb, se, tt, nn, G = stats.ols_cluster(yy, np.c_[np.ones(m.sum()), Z], b["tday"].to_numpy()[m])
        print(f"{p} {lab:28s} vol2 coef {bb[1]:+.4f} (t {tt[1]:+.2f})  n {nn}")
