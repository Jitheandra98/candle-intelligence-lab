"""Read-only: HTF status distribution on the stored v0.1 bars under the v0.3 strict policy + calendar, and where the
calendar disagrees with real data (bars printed where no session is scheduled)."""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import calendar as cal, data  # noqa: E402
out = []
for ds, inst in (("gc_5m", "GC"), ("spot_xau_5m", "XAUUSD_CFD")):
    b = pd.read_parquet(Path(__file__).resolve().parents[1] / "data/processed" / ds / "bars.parquet")
    b = data.finish(b, 5)                                   # recompute coverage / complete under the strict policy
    for pol in (1.0, 0.8):
        bb = data.finish(b.copy(), 5, coverage_policy=pol)
        st = cal.classify_htf(bb, 60, inst)
        vc = st["status"].value_counts(normalize=True).round(4).to_dict()
        out.append(f"{ds} 1h statuses (base coverage policy {pol}): {vc}")
    st = cal.classify_htf(b, 60, inst)
    unk = st[st["status"] == "unknown_calendar"]
    days = sorted(set(unk["tday"]))
    out.append(f"{ds}: unknown_calendar 1h groups {len(unk):,} on {len(days)} trading days; first 12 days: {[str(d) for d in days[:12]]}")
    hs = st[st["status"] == "holiday_short"]
    out.append(f"{ds}: holiday_short groups {len(hs)} on {len(set(hs['tday']))} days")
print("\n".join(out))
(Path(__file__).resolve().parents[1] / "experiments/results/calendar_validation.txt").write_text("\n".join(out))
