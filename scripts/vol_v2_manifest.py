"""Volatility spec v2 dependency manifest + independent verification (no market data analysed).
  build : hash every spec/code/test file -> experiments/VOL_V2_MANIFEST.json (status: DRAFT_FOR_REVIEW, not frozen)
  verify: recompute hashes; check JSON regenerates identically from code; check every documented formula name exists in
          volspec; check the docs name the same models/horizons/seed; run tests/test_volspec.py. Exit 1 on any failure."""
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import volspec as v  # noqa: E402

FILES = ["experiments/PREREGISTRATION_VOL_FINAL.md", "VOLATILITY_DATA_AND_LEAKAGE_SPEC.md", "VOLATILITY_STATISTICAL_ANALYSIS_PLAN.md",
         "VOLATILITY_PLAN_CHANGELOG.md", "experiments/vol_spec_v2.json", "src/ci/volspec.py", "src/ci/anatomy.py", "src/ci/records.py",
         "src/ci/holdout_guard.py", "tests/test_volspec.py", "scripts/write_vol_spec.py", "scripts/vol_v2_manifest.py",
         "scripts/vol_inference_validation.py", "VOL_INFERENCE_VALIDATION.md",
         "VOL_VALIDATION_DESIGN_v24.json", "VOL_VALIDATION_DESIGN_v24.sha256", "scripts/vol_inference_validation_v24.py",
         "VOL_INFERENCE_VALIDATION_v24.md", "VOL_INFERENCE_VALIDATION_v24.json"]
OUT = ROOT / "experiments/VOL_V2_MANIFEST.json"
sha = lambda p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()

if (sys.argv[1] if len(sys.argv) > 1 else "build") == "build":
    OUT.write_text(json.dumps(dict(spec_version=v.SPEC_VERSION, status="DRAFT_FOR_REVIEW (not frozen; VP-1..VP-8 not run)",
                                   created_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                   data_version="data/processed_v02 (verified against v02_manifest in 7A)",
                                   sha256={p: sha(p) for p in FILES}), indent=2) + "\n")
    print("manifest written:", len(FILES), "files")
    sys.exit(0)

fail = []
man = json.loads(OUT.read_text())
for p, h in man["sha256"].items():
    if p == "experiments/VOL_V2_MANIFEST.json":
        continue
    if sha(p) != h:
        fail.append(f"hash changed: {p}")
before = (ROOT / "experiments/vol_spec_v2.json").read_text()
subprocess.run([sys.executable, str(ROOT / "scripts/write_vol_spec.py")], check=True, capture_output=True)
if (ROOT / "experiments/vol_spec_v2.json").read_text() != before:
    fail.append("vol_spec_v2.json does not regenerate identically from code")
for fn in ("target", "y_target", "features", "wilder_atr", "lagged_mean", "tod_dummies", "slot_means", "design", "fit_predict",
           "common_rows", "mse_gain", "nmae_reduction", "bh", "centered_p", "exclusion_report", "batch_cluster_t", "block_lengths_for",
           "practical_useful", "subgroup_cell", "subgroup_item", "overall", "forward_precision_rule", "warmup_mask",
           "floor_report", "moving_block_indices", "paired_inference", "primary_decision", "eligible_rows"):
    if not callable(getattr(v, fn, None)):
        fail.append(f"volspec.{fn} missing")
docs = "".join((ROOT / p).read_text() for p in FILES[:4])  # protocol documents
for needle in ("f_act_lag", "f_atr_lag", "f_spd", "20261202", "H = 10", "k = 8", "k = 6", "2,000", "America/New_York", "1, 2", "halfwidth_max", "floor_report", "dst_dup", "centred", "exclusion_report", "cluster-t"):
    if needle not in docs:
        fail.append(f"docs do not mention {needle}")
if re.search(r"\bf_rng\b", json.dumps(v.MODELS)):
    fail.append("f_rng appears in a model")
t = subprocess.run([sys.executable, "-m", "pytest", "-q", str(ROOT / "tests/test_volspec.py")], capture_output=True, text=True, cwd=ROOT)
last = t.stdout.strip().splitlines()[-1] if t.stdout.strip() else t.stderr[-200:]
if t.returncode != 0:
    fail.append(f"tests failed: {last}")
print("tests:", last)
print("VERIFY:", "OK" if not fail else fail)
sys.exit(1 if fail else 0)
