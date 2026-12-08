"""P0b shim (since integration, 2026-12-02): the reviewed revision-2 code now lives in src/ci. This module re-exports
the INTEGRATED implementations so the 46 proposal tests run against the code actually used. The standalone revision-2
module is preserved verbatim in p0b_rev2_standalone.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from ci import logit as _logit_module  # noqa: E402,F401
from ci.anatomy import wilder_atr  # noqa: E402,F401
from ci.controls import control_diagnostics  # noqa: E402,F401
from ci.decide import Rules, TestRecord, decide  # noqa: E402,F401
from ci.logit import LogitResult, logit_fit  # noqa: E402,F401
from ci.paths import path_table as path_features_v2  # noqa: E402,F401
from ci.stats import block_bootstrap  # noqa: E402,F401
