"""Build the M2 processed datasets.  Usage: python scripts/build_datasets.py [spot|gc|all]"""
import gc
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import os  # noqa: E402
from ci import build, data  # noqa: E402
POL = os.environ.get("CI_COVERAGE_POLICY", "1.0")
POL = POL if POL == "run3" else float(POL)

which = sys.argv[1] if len(sys.argv) > 1 else "all"
print("coverage policy", POL, "data root", build.OUT)

if which in ("gc", "all"):
    g1 = data.load_gc("1m")
    for m in (5, 15):
        b = data.resample(g1, m, coverage_policy=POL)
        print(build.build(f"gc_{m}m", g1, b, {"source": "research/gold101/data/gc1m.csv", "rolls": "back-adjusted (difference)",
                                               "volume": "real"})["level_attempts"], "attempts", f"gc_{m}m")
    del g1; gc.collect()

if which in ("spot", "all"):
    s1 = data.load_spot_1m("XAUUSD")
    for m in (5, 15):
        b = data.resample(s1, m, coverage_policy=POL)
        print(build.build(f"spot_xau_{m}m", s1, b, {"source": "lake XAUUSD 1m (HistData)", "volume": "none - VWAP is equal-weight (TWAP)"})["level_attempts"],
              "attempts", f"spot_xau_{m}m")
        gc.collect()

if which in ("xag", "all"):
    x1 = data.load_spot_1m("XAGUSD")
    b = data.resample(x1, 5, coverage_policy=POL)
    print(build.build("spot_xag_5m", x1, b, {"source": "lake XAGUSD 1m (HistData)", "volume": "none"})["level_attempts"], "attempts spot_xag_5m")
