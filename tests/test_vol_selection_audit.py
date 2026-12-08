"""Milestone 7F audit: diagnostic helpers are correct, the audit uses no target values, and it cannot trigger VP runs."""
import hashlib
import importlib.util
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("vol_selection_audit", ROOT / "experiments/vol_selection_audit.py")
A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)


def test_smd_and_overlap():
    rng = np.random.default_rng(0)
    a, b = rng.normal(1, 1, 5000), rng.normal(0, 1, 5000)
    assert A.smd(a, b) == pytest.approx(1.0, abs=0.05) and A.smd(a, a) == 0
    assert A.overlap_coef(a, a) == pytest.approx(1.0) and A.overlap_coef(a, b) < 0.75


def test_standardise_separates_composition_from_within_cell():
    d = pd.DataFrame({"period": ["F"] * 4 + ["O"] * 4, "cell": [0, 0, 0, 1, 0, 1, 1, 1],
                      "flag": [1, 1, 1, 0, 0, 0, 0, 0]})
    adj, cover = A.standardise(d, "flag", "O", "F", ["cell"])
    # F cell shares: cell0 = 1.0, cell1 = 0.0; O weights: cell0 .25, cell1 .75 -> 0.25
    assert adj == pytest.approx(0.25) and cover == pytest.approx(1.0)


def test_audit_uses_no_target_values():
    src = (ROOT / "experiments/vol_selection_audit.py").read_text()
    code = re.sub(r'""".*?"""', "", src, flags=re.S)
    for pat in (r'P\["y"\]', r'P\["rng"\]', r"y_target", r"frange", r"outcomes\.parquet"):
        assert not re.search(pat, code), pat


def test_audit_refuses_when_gate_exists_and_never_calls_vp():
    src = (ROOT / "experiments/vol_selection_audit.py").read_text()
    assert "run_vp" not in src and "GATE.exists()" in src
    assert not (ROOT / "experiments/VOL_V24_GATE_APPROVED").exists()


def test_runner_unchanged_since_record():
    rec = json.loads((ROOT / "experiments/VOL_V24_RUNNER_RECORD.json").read_text())
    for p, h in rec["runner"].items():
        assert hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h, p


def test_frozen_protocol_unchanged():
    fr = json.loads((ROOT / "experiments/VOL_V24_FREEZE.json").read_text())
    for p, h in fr["sha256"].items():
        assert hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h, p
