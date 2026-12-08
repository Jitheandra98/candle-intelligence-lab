"""vol-spec-v2.4 synthetic inference validation, driven ONLY by the frozen design VOL_VALIDATION_DESIGN_v24.json
(hash-checked before running). No market data. Writes VOL_INFERENCE_VALIDATION_v24.md and .json."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import beta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "tests"))
from ci import volspec as v  # noqa: E402
from test_volspec import _sim  # noqa: E402

DES = ROOT / "VOL_VALIDATION_DESIGN_v24.json"
want = (ROOT / "VOL_VALIDATION_DESIGN_v24.sha256").read_text().split()[0]
if hashlib.sha256(DES.read_bytes()).hexdigest() != want:
    sys.exit("STOP: validation design changed after freezing")
D = json.loads(DES.read_text())
TOL = D["tolerance"]


def cp(k, n, a=0.05):
    lo = 0.0 if k == 0 else beta.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - a / 2, k + 1, n - k)
    return float(lo), float(hi)


def one(kw, effect, seed, Ls):
    y, pb, pc, day, sess = _sim(effect=effect, seed=seed, **kw)
    r = v.paired_inference(y, pb, pc, day, sess, reps=D["bootstrap_reps"], block_lengths=tuple(Ls))
    upper = max(x["ci"][1] for x in r["per_L"].values())
    return dict(p=r["p_max"], lo=r["ci_lower_min"], hi=upper, G=r["G"], status=r["status"],
                inv=sum(x["invalid_replicates"] for x in r["per_L"].values()),
                batches=[x["cluster_t"]["batches"] for x in r["per_L"].values()],
                empty_batches=sum(int(np.ceil(r["n_sessions"] / L)) - x["cluster_t"]["batches"] for L, x in r["per_L"].items()))


t0 = time.time()
res = {"design_sha256": want, "spec_version": v.SPEC_VERSION, "scenarios": {}}
for sc in D["scenarios"]:
    Ls = D["procedures"][sc["procedure"]]["block_lengths"]
    rows = [one(sc["kw"], 0.0, sc["seed_base"] + k, Ls) for k in range(D["n_null"])]
    valid = [r for r in rows if r["status"] == "OK"]
    n = len(valid)
    rej = sum(r["p"] <= TOL["alpha"] for r in valid)
    cov = sum(r["lo"] <= 0 <= r["hi"] for r in valid)
    fpr, covr = rej / n, cov / n
    out = dict(label=sc["label"], procedure=sc["procedure"], block_lengths=Ls, governs=sc["governs"], n_datasets=len(rows),
               n_valid=n, invalid_status=len(rows) - n, rejected=int(rej), fpr=fpr, fpr_ci=cp(rej, n), coverage=covr, coverage_ci=cp(cov, n),
               sd_Ghat_null=float(np.std([r["G"] for r in valid])), invalid_bootstrap_replicates=int(sum(r["inv"] for r in rows)),
               min_batches=int(min(min(r["batches"]) for r in rows)), max_batches=int(max(max(r["batches"]) for r in rows)),
               empty_batches_dropped=int(sum(r["empty_batches"] for r in rows)),
               passes=bool(fpr <= TOL["fpr_point_max"] and covr >= TOL["coverage_point_min"]))
    pw = {}
    for eff in D["power_effects"]:
        pr = [one(sc["kw"], eff, sc["seed_base"] + 500_000 + int(eff * 1000) * 1000 + k, Ls) for k in range(D["n_power"])]
        pw[str(eff)] = float(np.mean([(r["p"] <= TOL["alpha"]) and r["lo"] > 0 for r in pr if r["status"] == "OK"]))
    out["power"] = pw
    res["scenarios"][sc["id"]] = out
    print(sc["id"], "done", round(time.time() - t0), "s", flush=True)

S = res["scenarios"]
res["consequences"] = {
    "H=5,H=10": "PASS - primary procedure validated" if all(S[k]["passes"] for k in ("A", "C", "D")) else "FAIL - STOP (primary procedure)",
    "H=20": "inferential" if S["E"]["passes"] else "DESCRIPTIVE ONLY",
    "H=60": "inferential" if all(S[k]["passes"] for k in ("B", "B-C", "B-D")) else "DESCRIPTIVE ONLY (excluded from inferential claims)"}
(ROOT / "VOL_INFERENCE_VALIDATION_v24.json").write_text(json.dumps(res, indent=2) + "\n")
L = ["# Volatility study: inference validation v2.4 (synthetic data only)", "",
     f"- Design: `VOL_VALIDATION_DESIGN_v24.json`, frozen and hashed **before** this run (sha256 `{want[:16]}…`; hash re-checked at start).",
     f"- Script: `scripts/vol_inference_validation_v24.py`. Spec {v.SPEC_VERSION}.",
     f"- Null datasets per scenario: {D['n_null']}; bootstrap replicates {D['bootstrap_reps']}; α = {TOL['alpha']}.",
     f"- **Tolerance (unchanged):** FPR ≤ {TOL['fpr_point_max']} and coverage ≥ {TOL['coverage_point_min']}, point estimates. CIs are Clopper–Pearson 95 %.", "",
     "## False-positive validation (exact population nulls)", "",
     "| ID | Scenario | Procedure (block lengths) | Governs | Rejected / valid | FPR [95 % CI] | Coverage of 0 [95 % CI] | sd Ĝ (null) | Invalid boot reps | INVALID datasets | Batches min–max | Empty batches dropped | Pass |",
     "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for k, o in S.items():
    L.append(f"| {k} | {o['label']} | {o['procedure']} {o['block_lengths']} | {o['governs']} | {o['rejected']} / {o['n_valid']} | "
             f"{o['fpr']:.3f} [{o['fpr_ci'][0]:.3f}, {o['fpr_ci'][1]:.3f}] | {o['coverage']:.3f} [{o['coverage_ci'][0]:.3f}, {o['coverage_ci'][1]:.3f}] | "
             f"{o['sd_Ghat_null']:.4f} | {o['invalid_bootstrap_replicates']} | {o['invalid_status']} | {o['min_batches']}–{o['max_batches']} | "
             f"{o['empty_batches_dropped']} | {'**PASS**' if o['passes'] else '**FAIL**'} |")
L += ["", "## Consequences (pre-declared in the design)", ""] + [f"- **{k}:** {c}" for k, c in res["consequences"].items()]
L += ["", "## Power (reported separately; share with p_max ≤ 0.05 and CI lower > 0)", "", "| ID | effect 0.1 | effect 0.25 | effect 0.5 |", "|---|---|---|---|"]
L += [f"| {k} | {o['power']['0.1']:.3f} | {o['power']['0.25']:.3f} | {o['power']['0.5']:.3f} |" for k, o in S.items()]
L += ["", "## Limits",
      "- A passing simulation shows control of false positives for these simulated dependence structures only. It is not proof for every market dependence structure.",
      f"- Runtime {round(time.time() - t0)} s; deterministic under the frozen seeds."]
(ROOT / "VOL_INFERENCE_VALIDATION_v24.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
