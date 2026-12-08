"""One research-verdict function for every experiment (P0b item 2, reviewed). Statistics and verdict are separate.
PASS = every pre-registered condition met; FAIL = a required condition was tested and failed; INCONCLUSIVE = a required
test was not run or the sample is too small; INVALID = a malformed record or configuration. Historical verdicts are not
rewritten: every verdict carries `rules_version`."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

@dataclass(frozen=True)
class Rules:
    """Pre-registered decision rules (PREREGISTRATION.md 'Common rules'). Version is written into every verdict.
    Robustness is NOT a gate (it is not one in the preregistration); it is reported as evidence."""
    version: str = "prereg-2026-12-02-v1"
    sided: str = "one"                 # "one": hypothesis direction already signed into the test; or "two"
    disc_t: float = 3.0
    conf_t: float = 2.0
    bh_q: float = 0.10
    min_n: int = 30
    directional: bool = False
    needs_placebo: bool = False
    needs_adversarial: bool = True


@dataclass
class TestRecord:
    name: str
    family: str
    disc: dict | None = None           # {"effect","t","n","p_adj"}
    conf: dict | None = None           # {"effect","t","n"}
    rob: dict | None = None
    cost: dict | None = None           # {"config","net_disc","net_conf","net2_conf"}
    placebo: dict | None = None        # {"passed": bool, "detail"}
    adversarial: dict | None = None    # {"passed": bool, "detail"}
    deviations: list = field(default_factory=list)


def _finite(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool) and math.isfinite(float(x))


def _bad_stats(d, keys):
    if not isinstance(d, dict):
        return "not a dict"
    for k in keys:
        if k not in d:
            return f"missing {k}"
        if not _finite(d[k]):
            return f"{k} not finite"
    if "n" in keys and (float(d["n"]) < 0 or float(d["n"]) != int(d["n"])):
        return "n must be a non-negative integer"
    if "p_adj" in keys and not (0.0 <= float(d["p_adj"]) <= 1.0):
        return "p_adj outside [0,1]"
    return None


def decide(rec: TestRecord, rules: Rules) -> dict:
    """{'statistics', 'verdict' in PASS/FAIL/INCONCLUSIVE/INVALID, 'stage', 'reasons', 'rules_version', 'deviations'}.
    Malformed or missing required inputs give INVALID / INCONCLUSIVE; they never raise and never pass."""
    out = dict(name=rec.name, family=rec.family, rules_version=rules.version, deviations=list(rec.deviations),
               statistics={k: v for k, v in (("disc", rec.disc), ("conf", rec.conf), ("rob", rec.rob)) if v is not None})

    def res(v, stage, why):
        return {**out, "verdict": v, "stage": stage, "reasons": [why]}

    if rules.sided not in ("one", "two"):
        return res("INVALID", "rules", f"sided={rules.sided!r}")
    if rec.disc is None:
        return res("INVALID", "discovery", "discovery statistics missing")
    bad = _bad_stats(rec.disc, ("effect", "t", "n", "p_adj"))
    if bad:
        return res("INVALID", "discovery", bad)
    passes = (lambda d, thr: abs(d["t"]) >= thr) if rules.sided == "two" else (lambda d, thr: d["t"] >= thr)
    if rec.disc["n"] < rules.min_n:
        return res("INCONCLUSIVE", "discovery", f"n {rec.disc['n']} < {rules.min_n}")
    if not (passes(rec.disc, rules.disc_t) and rec.disc["p_adj"] <= rules.bh_q):
        return res("FAIL", "discovery", f"t {rec.disc['t']:.2f}, BH p {rec.disc['p_adj']:.3g}")
    if rec.conf is None:
        return res("INCONCLUSIVE", "confirmation", "confirmation not run")
    bad = _bad_stats(rec.conf, ("effect", "t", "n"))
    if bad:
        return res("INVALID", "confirmation", bad)
    if rec.conf["n"] < rules.min_n:
        return res("INCONCLUSIVE", "confirmation", f"n {rec.conf['n']} < {rules.min_n}")
    if np.sign(rec.conf["effect"]) != np.sign(rec.disc["effect"]) or rec.conf["effect"] == 0:
        return res("FAIL", "confirmation", "sign flipped or zero")
    if abs(rec.conf["t"]) < rules.conf_t or np.sign(rec.conf["t"]) != np.sign(rec.conf["effect"]):
        return res("FAIL", "confirmation", f"|t| {abs(rec.conf['t']):.2f} < {rules.conf_t} or t/effect sign mismatch")
    if rules.directional:
        if rec.cost is None:
            return res("INCONCLUSIVE", "cost", "directional test without a CostConfig")
        if not isinstance(rec.cost.get("config"), str) or not rec.cost["config"]:
            return res("INVALID", "cost", "cost config label missing")
        bad = _bad_stats(rec.cost, ("net_disc", "net_conf", "net2_conf"))
        if bad:
            return res("INVALID", "cost", bad)
        if not (rec.cost["net_disc"] > 0 and rec.cost["net_conf"] > 0 and rec.cost["net2_conf"] > 0):
            return res("FAIL", "cost", f"net of {rec.cost['config']} not positive")
    for stage, needed, obj in (("placebo", rules.needs_placebo, rec.placebo), ("adversarial", rules.needs_adversarial, rec.adversarial)):
        if not needed:
            continue
        if obj is None:
            return res("INCONCLUSIVE", stage, f"{stage} not run")
        if not isinstance(obj, dict) or not isinstance(obj.get("passed"), bool):
            return res("INVALID", stage, f"{stage} record malformed")
        if not obj["passed"]:
            return res("FAIL", stage, obj.get("detail", ""))
    return res("PASS", "complete", "all pre-registered conditions met")


