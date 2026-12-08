"""Cost share per instrument, on each instrument's own bars (PREREGISTRATION_P2 cost model)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import stats  # noqa: E402

SCEN = {"GC": (0.14, 0.26, 0.38), "MGC": (0.25, 0.45, 0.65), "XAU/USD CFD": (0.15, 0.35, 0.55)}
rows = []
for ds, insts in (("gc_5m", ("GC", "MGC")), ("spot_xau_5m", ("XAU/USD CFD",)), ("gc_15m", ("GC", "MGC")), ("spot_xau_15m", ("XAU/USD CFD",))):
    b, f, o = stats.load(ds, ["atr_prev", "seas_r"], ["valid_20"])
    t = b["tday"].to_numpy().astype("datetime64[D]")
    yr = pd.DatetimeIndex(t.astype("datetime64[ns]")).year
    grp = np.where(yr <= 2019, "2012-19", np.where(yr <= 2022, "2020-22", np.where(yr <= 2024, "2023-24", "2025-26")))
    A = f["atr_prev"].to_numpy(); S10 = 10 * f["seas_r"].to_numpy()
    for inst in insts:
        for g in sorted(set(grp)):
            m = (grp == g) & np.isfinite(A) & (A > 0)
            lo, base, hi = SCEN[inst]
            rows.append(dict(data=ds, instrument=inst, years=g, median_ATR_pts=np.median(A[m]),
                             cost_base_pts=base, cost_share_ATR_low=lo / np.median(A[m]), cost_share_ATR_base=base / np.median(A[m]),
                             cost_share_ATR_high=hi / np.median(A[m]), cost_share_typical_10bar_range=base / np.nanmedian(S10[m])))
T = pd.DataFrame(rows)
pd.set_option("display.width", 220)
print(T.round(3).to_string(index=False))
import os  # noqa: E402
T.to_csv(Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).parent / "results")) / "p2_costs.csv", index=False)
