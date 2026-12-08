"""Instrument-specific execution costs (COSTS.md). Replaces the v0.1 global COST_PT = 0.4.

Every cost-aware calculation must name an instrument AND a scenario. Applying one instrument's cost to another
instrument's bars (e.g. MGC costs on spot XAU/USD quotes) is only allowed with proxy=True, and is labelled as such.
All values are ASSUMPTIONS (round trip, in price points) until replaced by the owner's broker statement.
"""
from __future__ import annotations

from dataclasses import dataclass

# round-trip cost in price points = fees+commission / point value + spread crossed + slippage
SCENARIOS: dict[str, dict[str, float]] = {
    "GC": {"low": 0.14, "base": 0.26, "high": 0.38},
    "MGC": {"low": 0.25, "base": 0.45, "high": 0.65,
            "legacy_study013": 0.40},          # the single figure used by phase 1 (MGC $4 RT / $10 per pt)
    "XAUUSD_CFD": {"low": 0.15, "base": 0.35, "high": 0.55},
    "XAGUSD_CFD": {"legacy_m5": 0.01},         # phase-1 M5 silver assumption (2 ticks of 0.005); not yet reviewed
}
POINT_VALUE = {"GC": 100.0, "MGC": 10.0}
DATASET_INSTRUMENT = {
    "gc_5m": "GC", "gc_15m": "GC",
    "spot_xau_5m": "XAUUSD_CFD", "spot_xau_15m": "XAUUSD_CFD",
    "spot_xag_5m": "XAGUSD_CFD",
}
# instruments whose price tracks the dataset closely enough to be used as a LABELLED proxy
PROXY_OK = {"gc_5m": {"MGC"}, "gc_15m": {"MGC"}, "spot_xau_5m": {"GC", "MGC"}, "spot_xau_15m": {"GC", "MGC"}}


@dataclass(frozen=True)
class CostConfig:
    instrument: str
    scenario: str
    dataset: str
    proxy: bool = False

    def __post_init__(self):
        if self.instrument not in SCENARIOS:
            raise ValueError(f"unknown instrument {self.instrument!r}; known: {sorted(SCENARIOS)}")
        if self.scenario not in SCENARIOS[self.instrument]:
            raise ValueError(f"unknown scenario {self.scenario!r} for {self.instrument}; known: {sorted(SCENARIOS[self.instrument])}")
        native = DATASET_INSTRUMENT.get(self.dataset)
        if native is None:
            raise ValueError(f"dataset {self.dataset!r} has no registered instrument")
        if self.instrument != native:
            if not self.proxy:
                raise ValueError(f"{self.instrument} costs on {self.dataset} ({native} bars) need proxy=True")
            if self.instrument not in PROXY_OK.get(self.dataset, set()):
                raise ValueError(f"{self.instrument} is not an allowed proxy for {self.dataset}")

    @property
    def points(self) -> float:
        return SCENARIOS[self.instrument][self.scenario]

    @property
    def label(self) -> str:
        return f"{self.instrument}/{self.scenario}" + (f" (proxy on {self.dataset})" if self.proxy else "")


def cost_points(instrument: str, scenario: str) -> float:
    """Round-trip cost (points) for an instrument and scenario; raises on anything unknown."""
    if instrument not in SCENARIOS or scenario not in SCENARIOS[instrument]:
        raise ValueError(f"no cost for {instrument}/{scenario}")
    return SCENARIOS[instrument][scenario]
