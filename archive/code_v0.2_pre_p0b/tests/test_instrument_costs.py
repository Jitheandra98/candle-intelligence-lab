"""Priority-0 D (part 1): instrument-specific costs.  Run: python -m pytest tests/test_instrument_costs.py -q"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import costs, stats  # noqa: E402
from ci.costs import CostConfig  # noqa: E402


def test_no_global_cost_constant():
    assert not hasattr(stats, "COST_PT"), "the single global cost must not come back"


def test_values_per_instrument_and_scenario():
    assert CostConfig("GC", "base", "gc_5m").points == 0.26
    assert CostConfig("MGC", "high", "gc_5m", proxy=True).points == 0.65
    assert CostConfig("XAUUSD_CFD", "low", "spot_xau_5m").points == 0.15
    assert CostConfig("MGC", "legacy_study013", "spot_xau_5m", proxy=True).points == 0.40
    # GC fees: $6 / $100 per point = 0.06 pt of the 0.26 base; MGC fees $2.5 / $10 = 0.25 pt of 0.45
    assert costs.POINT_VALUE == {"GC": 100.0, "MGC": 10.0}


@pytest.mark.parametrize("args", [("GC", "base", "spot_xau_5m"),          # GC cost on spot quotes without proxy flag
                                  ("XAUUSD_CFD", "base", "gc_5m"),        # CFD cost on futures bars
                                  ("GC", "medium", "gc_5m"),              # unknown scenario
                                  ("ZZ", "base", "gc_5m"),                # unknown instrument
                                  ("GC", "base", "unknown_ds")])
def test_invalid_configs_raise(args):
    with pytest.raises(ValueError):
        CostConfig(*args)


def test_disallowed_proxy_raises():
    with pytest.raises(ValueError):
        CostConfig("XAGUSD_CFD", "legacy_m5", "gc_5m", proxy=True)


def test_effect_with_cost_requires_config():
    C = stats.Ctx("gc_5m", ["dir"])
    pos = np.flatnonzero(C.valid)[:3000]
    with pytest.raises(ValueError):
        C.effect(pos, np.ones(len(pos)), "fwd_10", cost=True, periods=("ROB",))
    C.cost = CostConfig("GC", "base", "gc_5m")
    r = C.effect(pos, np.ones(len(pos)), "fwd_10", cost=True, periods=("ROB",)).iloc[0]
    assert r["cost_config"] == "GC/base"
    # net = event mean - cost / ATR, so a larger cost must lower it
    C.cost = CostConfig("MGC", "high", "gc_5m", proxy=True)
    r2 = C.effect(pos, np.ones(len(pos)), "fwd_10", cost=True, periods=("ROB",)).iloc[0]
    assert r2["net_event_mean"] < r["net_event_mean"]
    assert r2["cost_config"].startswith("MGC/high (proxy")
