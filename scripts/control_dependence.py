"""CONTROL_DEPENDENCE_REPORT inputs (v0.2 primary data): reuse / overlap diagnostics for the main event families, and
day-clustered SE next to 1-day and 2-session block-bootstrap SEs (over the calendar's scheduled sessions)."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import calendar as cal, stats  # noqa: E402
from ci.controls import control_diagnostics, matched_controls  # noqa: E402

OUT = Path(os.environ.get("CI_RESULTS_DIR", ROOT / "experiments/results_v02"))
C = stats.Ctx("spot_xau_5m", ["lw", "uw", "rr_pct", "clv", "flat", "dir", "br"])
f = C.f
nf = ~f["flat"].to_numpy()
rrp = f["rr_pct"].to_numpy(); d = f["dir"].to_numpy().astype(float)
fam = {
    "E001 bull lower-wick": (nf & (f["lw"].to_numpy() >= 0.5) & (rrp >= 0.5) & (f["clv"].to_numpy() >= 0.5), np.ones(C.n), "fwd_10"),
    "E001 bear upper-wick": (nf & (f["uw"].to_numpy() >= 0.5) & (rrp >= 0.5) & (f["clv"].to_numpy() <= 0.5), -np.ones(C.n), "fwd_10"),
    "E009 full-body expansion": (nf & (f["br"].to_numpy() >= 0.8) & (rrp >= 0.8), d, "fwd_10"),
    "R1/E003 fast candle (speed >= 0.9)": (nf & (rrp >= 0.9) & (d != 0), np.ones(C.n), "frange_10"),
}
tday = C.tday.astype("datetime64[D]")
sessions = np.array(cal.scheduled_sessions("XAUUSD_CFD", pd.Timestamp(tday.min()).date(), pd.Timestamp(tday.max()).date()), dtype="datetime64[D]")
rows, diag_rows = [], []
for nm, (ev, s, oc) in fam.items():
    for p in ("DISC", "CONF"):
        pos = np.flatnonzero(ev & (C.per == p) & C.valid)
        mc = matched_controls(C.keys, pos, C.valid, n_per_event=5, seed=0)
        dg = control_diagnostics(pos, mc["control_pos"].to_numpy(), tday, window=10)
        allev = np.flatnonzero(ev)
        excl = int(os.environ.get("CI_CONTROL_EXCLUDE_AFTER", 3))
        def pool(e_after):
            near = np.zeros(C.n, bool)
            for k in range(0, e_after + 1):
                q = allev + k; near[q[q < C.n]] = True
            return int((C.valid & ~near & (C.per == p)).sum())
        diag_rows.append(dict(family=nm, period=p, exclude_after=excl, pool_eligible_primary=pool(3), pool_eligible_this_rule=pool(excl),
                              pool_excluded_vs_primary=pool(3) - pool(excl),
                              **{k: v for k, v in dg.items() if k != "warnings"}, warnings="; ".join(dg["warnings"])))
        cy = pd.Series(stats.signed(C.o, oc, mc["control_pos"].to_numpy(), s[mc["event_pos"].to_numpy()])).groupby(mc["event_pos"].to_numpy()).mean()
        diff = stats.signed(C.o, oc, pos, s[pos]) - cy.reindex(pos).to_numpy()
        ok = np.isfinite(diff)
        cl = stats.mean_t(diff[ok], tday[pos][ok])
        sess_p = sessions[(sessions >= tday[pos].min()) & (sessions <= tday[pos].max())]
        b1 = stats.block_bootstrap(diff, tday[pos], block_days=1, reps=1000, sessions=sess_p)
        b2 = stats.block_bootstrap(diff, tday[pos], block_days=2, reps=1000, sessions=sess_p)
        rows.append(dict(family=nm, period=p, n=cl["n"], effect=cl["mean"], se_day_cluster=cl["se"], t_cluster=cl["t"],
                         se_boot_1day=b1.get("se_boot"), se_boot_2session=b2.get("se_boot"),
                         ci95_2session=b2.get("ci95"), boot_status=f"{b1['status']}/{b2['status']}",
                         empty_sessions=b2.get("empty_sessions")))
D = pd.DataFrame(diag_rows); R = pd.DataFrame(rows)
D.to_csv(OUT / "control_diagnostics_v02.csv", index=False); R.to_csv(OUT / "control_dependence_inference_v02.csv", index=False)
pd.set_option("display.width", 250)
print(D.round(4).to_string(index=False)); print(R.round(4).to_string(index=False))
