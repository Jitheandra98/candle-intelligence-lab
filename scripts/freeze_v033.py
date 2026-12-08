"""M7A freeze record for the v0.3.3 official-record rebuild.
  pre  : verify every frozen input against data/metadata/v02_manifest.json (inputs, specs, calendars, processed data,
         costs, events version); record v0.3.3 code + experiment-script hashes and the hashes of the original v0.2 and
         Milestone-5 outputs. Exit 1 (STOP) on any unexpected mismatch. Code is EXPECTED to differ from v0.3.1.
  post : record result hashes of experiments/results_v033 and re-check that v0.2 / M5 outputs are byte-identical.
Writes V033_REBUILD_MANIFEST.json (and the .md is written by hand from it)."""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEY = ROOT.parent
sys.path.insert(0, str(ROOT / "src"))
from ci import calendar as cal, costs, events  # noqa: E402
from ci.decide import Rules  # noqa: E402

OUT = ROOT / "V033_REBUILD_MANIFEST.json"


def sha(p: Path, n=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(n), b""):
            h.update(ch)
    return h.hexdigest()


def tree(d: Path):
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(d.rglob("*")) if p.is_file()}


v02 = json.loads((ROOT / "data/metadata/v02_manifest.json").read_text())
INPUTS = {"lake XAUUSD 1m": HEY / "trading-video-intel/data/market/XAUUSD/1m.parquet",
          "lake XAGUSD 1m": HEY / "trading-video-intel/data/market/XAGUSD/1m.parquet",
          "GC 1m (TradingView export)": HEY / "research/gold101/data/gc1m.csv",
          "GC 5m (vendor, parity check only)": HEY / "research/gold101/data/gc5m.csv",
          "GC roll table": ROOT / "data/metadata/gc_rolls.csv"}
mode = sys.argv[1] if len(sys.argv) > 1 else "pre"

if mode == "pre":
    bad, checks = [], []

    def chk(kind, name, want, got):
        ok = want == got
        checks.append(dict(kind=kind, item=name, match=ok))
        if not ok:
            bad.append(f"{kind}:{name}")

    for k, v in v02["inputs_sha256"].items():
        chk("input", k, v, sha(INPUTS[k]))
    for k, v in v02["experiment_specs_sha256"].items():
        chk("spec", k, v, sha(ROOT / "experiments" / k))
    for inst, v in v02["calendar"].items():
        chk("calendar", inst, v["sha256"], cal.calendar_hash(inst))
    chk("events_version", "EVENTS_VERSION", v02["events_version"], events.EVENTS_VERSION)
    chk("costs", "SCENARIOS (assumed)", json.dumps(v02["cost_scenarios_assumed_not_measured"], sort_keys=True, default=str),
        json.dumps(json.loads(json.dumps(costs.SCENARIOS, default=str)), sort_keys=True, default=str))
    processed = {}
    for k, v in v02["outputs"].items():
        meta = json.loads((ROOT / k / "meta.json").read_text())
        chk("processed", k, {f: v.get(f) for f in ("bars", "level_attempts", "calendar_sha256", "events_version")},
            {f: meta.get(f) for f in ("bars", "level_attempts", "calendar_sha256", "events_version")})
        processed[k] = {p.name: sha(p) for p in sorted((ROOT / k).glob("*")) if p.is_file()}
    for ds in ("spot_xau_5m", "spot_xau_15m", "gc_5m", "gc_15m", "spot_xag_5m"):
        p = ROOT / "data/processed_v02/events" / ds / "level_attempts.parquet"
        if p.exists():
            processed[f"data/processed_v02/events/{ds}"] = {"level_attempts.parquet": sha(p)}
    code = {p.relative_to(ROOT / "src").as_posix(): sha(p) for p in sorted((ROOT / "src/ci").glob("*.py"))}
    code_changed_vs_v031 = sorted(k for k in set(code) | set(v02["code_sha256"]) if code.get(k) != v02["code_sha256"].get(k))
    man = dict(
        created_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        purpose="M7A versioned v0.3.3 official-record rebuild (complete records; no new hypotheses; v0.2 data)",
        code_version="v0.3.3", code_sha256=code, code_changed_vs_v031_manifest=code_changed_vs_v031,
        experiment_scripts_sha256={p.name: sha(p) for p in sorted((ROOT / "experiments").glob("*.py"))},
        run_scripts_sha256={p.name: sha(p) for p in sorted((ROOT / "scripts").glob("*")) if p.is_file()},
        rule_docs_sha256={p: sha(ROOT / p) for p in ("experiments/M5_CONTROL_RULE.md", "experiments/M7A_ADVERSARIAL_MAP.md")},
        rules_version=Rules().version, frozen_checks=checks, mismatches=bad,
        data_version="data/processed_v02 (v0.2 strict build)", events_version=events.EVENTS_VERSION,
        processed_sha256=processed,
        original_outputs_sha256={**tree(ROOT / "experiments/results_v02"), **tree(ROOT / "experiments/results_v02_ctrl10"),
                                 **{p.name: sha(p) for p in sorted(ROOT.glob("MILESTONE_5_*"))}},
        control_rules={"primary": "exclude event bar + 3 after (pre-registered, A2)", "ctrl10": "sensitivity, M5_CONTROL_RULE.md"},
        forward_holdout="not accessed (ci.holdout_guard active; dev data truncated at 2026-12-03T00:00Z, 0 rows dropped)",
    )
    OUT.write_text(json.dumps(man, indent=2, default=str) + "\n")
    print("frozen checks:", len(checks), "mismatches:", bad or "none")
    print("code changed vs v0.3.1 manifest (expected):", code_changed_vs_v031)
    sys.exit(1 if bad else 0)

man = json.loads(OUT.read_text())
now = {**tree(ROOT / "experiments/results_v02"), **tree(ROOT / "experiments/results_v02_ctrl10"),
       **{p.name: sha(p) for p in sorted(ROOT.glob("MILESTONE_5_*"))}}
changed = sorted(k for k in set(now) | set(man["original_outputs_sha256"]) if now.get(k) != man["original_outputs_sha256"].get(k))
man["post"] = dict(finished_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   results_v033_sha256=tree(ROOT / "experiments/results_v033"),
                   original_outputs_changed=changed)
OUT.write_text(json.dumps(man, indent=2, default=str) + "\n")
print("results_v033 files:", len(man["post"]["results_v033_sha256"]), "| original outputs changed:", changed or "none")
sys.exit(1 if changed else 0)
