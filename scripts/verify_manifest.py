"""Milestone 5 step 1: verify every hash recorded in data/metadata/v02_manifest.json against the files on disk.
Exit code 1 (and a mismatch list) if anything differs. Read-only."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEY = ROOT.parent
sys.path.insert(0, str(ROOT / "src"))
from ci import calendar as cal  # noqa: E402


def sha(p, n=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(n), b""):
            h.update(ch)
    return h.hexdigest()


man = json.loads((ROOT / "data/metadata/v02_manifest.json").read_text())
inputs = {"lake XAUUSD 1m": HEY / "trading-video-intel/data/market/XAUUSD/1m.parquet",
          "lake XAGUSD 1m": HEY / "trading-video-intel/data/market/XAGUSD/1m.parquet",
          "GC 1m (TradingView export)": HEY / "research/gold101/data/gc1m.csv",
          "GC 5m (vendor, parity check only)": HEY / "research/gold101/data/gc5m.csv",
          "GC roll table": ROOT / "data/metadata/gc_rolls.csv"}
rows, bad = [], []
for k, v in man["code_sha256"].items():
    got = sha(ROOT / "src" / k); ok = got == v; rows.append(("code", k, v[:16], got[:16], ok)); bad += [] if ok else [k]
for k, v in man["inputs_sha256"].items():
    got = sha(inputs[k]); ok = got == v; rows.append(("input", k, v[:16], got[:16], ok)); bad += [] if ok else [k]
for k, v in man["experiment_specs_sha256"].items():
    got = sha(ROOT / "experiments" / k); ok = got == v; rows.append(("spec", k, v[:16], got[:16], ok)); bad += [] if ok else [k]
for inst, v in man["calendar"].items():
    got = cal.calendar_hash(inst); ok = got == v["sha256"]; rows.append(("calendar", inst, v["sha256"][:16], got[:16], ok)); bad += [] if ok else [inst]
for k, v in man["outputs"].items():
    meta = json.loads((ROOT / k / "meta.json").read_text())
    ok = all(meta.get(f) == v.get(f) for f in ("bars", "level_attempts", "calendar_sha256", "events_version"))
    rows.append(("output", k, f"{v['bars']} bars", f"{meta['bars']} bars", ok)); bad += [] if ok else [k]
lines = ["| kind | item | recorded | on disk | match |", "|---|---|---|---|---|"] + [f"| {a} | {b} | `{c}` | `{d}` | {'yes' if e else '**NO**'} |" for a, b, c, d, e in rows]
out = ROOT / "experiments/results_v02/manifest_verification.md"
out.write_text("# v0.2 manifest verification\n\n" + "\n".join(lines) + f"\n\nMismatches: {bad or 'none'}\n")
print("\n".join(lines)); print("MISMATCHES:", bad or "none")
sys.exit(1 if bad else 0)
