"""M7A: assemble complete v0.3.3 official records from experiments/results_v033 (primary) and results_v033/ctrl10
(sensitivity), apply the frozen decide() (prereg-2026-12-02-v1, thresholds unchanged), and compare with v0.2 and the
Milestone-5 audit. Read-only on every older output. Writes:
  V033_VERDICT_COMPARISON.csv, experiments/results_v033/dual_control_<exp>.csv, experiments/results_v033/records_v033.csv

Derived fields (documented, not fabricated):
  - se = |effect / t| (exact identity of the stored t), CI95 = effect +/- 1.96 se (normal approximation)
  - raw p from the stored p column, or from t (normal; one- or two-sided per the pre-registration) where absent
  - adjusted p = Benjamini-Hochberg within the frozen family (as in the M5 audit)
  - sample sizes are NEVER inferred: if a script did not store one, the field stays empty and decide() sees it missing
Adversarial records: absent for every test (experiments/M7A_ADVERSARIAL_MAP.md, written before the rerun)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci.decide import Rules, TestRecord, decide  # noqa: E402
from ci.records import check_dual_control  # noqa: E402

P = ROOT / "experiments/results_v033"; S = P / "ctrl10"; V02 = ROOT / "experiments/results_v02"
MAN = json.loads((ROOT / "V033_REBUILD_MANIFEST.json").read_text())
SCRIPT = {"E000": "e000_levels.py", "E000b": "e000b_levels.py", "E001": "m3_e001_e009_e002.py", "E002": "m3_e001_e009_e002.py",
          "E009": "m3_e001_e009_e002.py", "E003": "m4_experiments.py", "E004": "m4_experiments.py", "E005": "m4_experiments.py",
          "E006": "m4_experiments.py", "E007": "m4_experiments.py", "E010": "m4_experiments.py", "E008": "e008_sequences.py",
          "GC volume V2-V6": "p2_volume.py"}
FILES = [("E000", "e000_spot_xau_5m.csv", "e000"), ("E000b", "e000b_spot_xau_5m.csv", "e000b"), ("E001", "e001_spot_xau_5m.csv", "gen"),
         ("E002", "e002_spot_xau_5m.csv", "e002"), ("E003", "e003_spot_xau_5m.csv", "gen"), ("E004", "e004_spot_xau_5m.csv", "gen"),
         ("E005", "e005_spot_xau_5m.csv", "gen"), ("E006", "e006_spot_xau_5m.csv", "gen"), ("E007", "e007_spot_xau_5m.csv", "gen"),
         ("E008", "e008_all_spot_xau_5m.csv", "e008"), ("E009", "e009_spot_xau_5m.csv", "e009"), ("E010", "e010_spot_xau_5m.csv", "e010"),
         ("GC volume V2-V6", "p2_volume_tests.csv", "vol")]
CONTROL_BASED = {"E001", "E003", "E004", "E006", "E009", "GC volume V2-V6"}


def bh_adjust(p):
    p = np.asarray(p, float); n = np.isfinite(p).sum(); out = np.full(len(p), np.nan)
    idx = np.flatnonzero(np.isfinite(p))
    if not len(idx):
        return out
    order = idx[np.argsort(p[idx])]
    adj = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    out[order] = np.minimum(adj, 1.0)
    return out


def num(x):
    try:
        x = float(x)
        return x if np.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def sd(effect, t, n, p_adj=None):
    d = {k: (int(num(v)) if k == "n" else num(v)) for k, v in (("effect", effect), ("t", t), ("n", n)) if num(v) is not None}
    if p_adj is not None and num(p_adj) is not None:
        d["p_adj"] = num(p_adj)
    return d


def ci(effect, t):
    e, tt = num(effect), num(t)
    if e is None or tt is None or tt == 0:
        return None, None
    se = abs(e / tt)
    return e - 1.96 * se, e + 1.96 * se


def rows_for(exp, df, kind, rule_name):
    """Yield dict rows with a TestRecord + Rules for one result table."""
    out = []
    df = df.copy()
    if kind in ("e000", "e000b"):
        df["p_adj"] = bh_adjust(df["p"])
        for _, r in df.iterrows():
            sided = "one" if bool(r["onesided"]) else "two"
            conf = sd(r.get("conf_diff"), r.get("conf_t"), r.get("conf_n")) if num(r.get("conf_t")) is not None else None
            out.append(dict(test=f"{r['side']}|{r['group']}|{r['test']}", sided=sided, directional=r["test"].startswith("c_"),
                            disc=sd(r["diff"], r["t"], r["n_real"], r["p_adj"]), conf=conf, p_raw=r["p"], p_adj=r["p_adj"],
                            family_size=len(df), rob_effect=r.get("rob_diff"), rob_t=r.get("rob_t"), rob_n=r.get("rob_n"),
                            cost=None, original=r["verdict"] if isinstance(r["verdict"], str) else "NO EFFECT"))
    elif kind in ("gen", "e009", "vol"):
        if kind == "e009":
            inter = pd.read_csv((P if rule_name == "primary" else S) / "e009_interaction_spot_xau_5m.csv")
            df["p_adj"] = bh_adjust(np.r_[df["p"].to_numpy(), inter["p"].to_numpy()])[: len(df)]
            fam = len(df) + len(inter)
        else:
            df["p_adj"] = bh_adjust(df["p"]); fam = len(df)
        for _, r in df.iterrows():
            sided = "one" if bool(r.get("onesided", False)) else "two"
            outcome = str(r.get("outcome", "")) + str(r["test"])
            directional = ("fwd_10" in outcome) or exp == "E006" or (kind == "vol" and r.get("kind") == "dir")
            conf = sd(r.get("conf_effect"), r.get("conf_t"), r.get("conf_n")) if num(r.get("conf_t")) is not None else None
            cost = None
            if directional and num(r.get("net_event_mean")) is not None:
                cost = {"config": str(r.get("cost_config", "")) or "MGC/legacy_study013 (proxy)", "net_disc": num(r["net_event_mean"])}
                if num(r.get("conf_net")) is not None:
                    cost["net_conf"] = num(r["conf_net"])
            out.append(dict(test=str(r["test"]), sided=sided, directional=directional, disc=sd(r["effect"], r["t"], r["n"], r["p_adj"]),
                            conf=conf, p_raw=r["p"], p_adj=r["p_adj"], family_size=fam, rob_effect=r.get("rob_effect", r.get("seen_effect")),
                            rob_t=r.get("rob_t", r.get("seen_t")), rob_n=r.get("rob_n"), cost=cost, original=r.get("verdict", "")))
    elif kind == "e002":
        d = df[df.period == "DISC"].copy(); c = df[df.period == "CONF"].set_index("side")
        rb = df[df.period == "ROB"].set_index("side") if (df.period == "ROB").any() else None
        d["p_raw"] = norm.sf(d["t_interaction"]); d["p_adj"] = bh_adjust(d["p_raw"])
        for _, r in d.iterrows():
            cr = c.loc[r["side"]]
            out.append(dict(test=f"{r['side']} interaction", sided="one", directional=True,
                            disc=sd(r["interaction"], r["t_interaction"], r["n_SD"], r["p_adj"]),
                            conf=sd(cr["interaction"], cr["t_interaction"], cr["n_SD"]), p_raw=r["p_raw"], p_adj=r["p_adj"], family_size=len(d),
                            rob_effect=None if rb is None else rb.loc[r["side"], "interaction"],
                            rob_t=None if rb is None else rb.loc[r["side"], "t_interaction"],
                            rob_n=None if rb is None else rb.loc[r["side"], "n_SD"], cost=None, original="NO EFFECT"))
    elif kind == "e008":
        df["p_adj"] = bh_adjust(df["p"])
        for _, r in df.iterrows():
            out.append(dict(test=str(r["seq"]), sided="two", directional=True, disc=sd(r["effect"], r["t"], r["n"], r["p_adj"]),
                            conf=None, p_raw=r["p"], p_adj=r["p_adj"], family_size=len(df), rob_effect=None, rob_t=None, rob_n=None,
                            cost=None, original="NO EFFECT" if not r["disc_pass"] else "discovery pass"))
    elif kind == "e010":
        for _, r in df.iterrows():
            out.append(dict(test=f"{r['period']}|{r['test']}", e010=r, original=r["verdict"]))
    return out


m5 = pd.read_csv(ROOT / "MILESTONE_5_VERDICT_COMPARISON.csv").set_index(["experiment", "test"])
recs, dual_tables = [], {}
for exp, fn, kind in FILES:
    for rule_name, base in (("primary", P), ("ctrl10", S)):
        if rule_name == "ctrl10" and exp not in CONTROL_BASED:
            continue
        p = base / fn
        if not p.exists():
            recs.append(dict(experiment=exp, test="(result file missing)", control_rule=rule_name, central_verdict="INVALID",
                             stage="input", reason=f"{p.relative_to(ROOT)} missing")); continue
        df = pd.read_csv(p)
        if exp in CONTROL_BASED:
            dual_tables.setdefault(exp, []).append(df.assign(control_rule=rule_name,
                                                             control_role="primary analysis" if rule_name == "primary" else "sensitivity"))
        for r in rows_for(exp, df, kind, rule_name):
            base_row = dict(experiment=exp, test=r["test"], control_rule=rule_name if exp in CONTROL_BASED else "n/a (no matched controls)",
                            config_script=SCRIPT[exp], config_sha256=MAN["experiment_scripts_sha256"][SCRIPT[exp]][:16],
                            data_version=MAN["data_version"], events_version=MAN["events_version"], code_version="v0.3.3",
                            rules_version=Rules().version, original_verdict_v033_script=r["original"])
            if kind == "e010":
                e = r["e010"]
                recs.append(dict(**base_row, effect=e["mean_gain"], t=e["t"], ci_lo=e["ci_lo"], ci_hi=e["ci_hi"],
                                 central_verdict="OUTSIDE decide(): " + str(e["verdict"]), stage="E010 own pre-registered rule",
                                 reason="out-of-sample model comparison; its own rule = CI of the gain > 0 (exception, not forced through decide())",
                                 missing_fields=""))
                continue
            disc, conf = r["disc"], r["conf"]
            rules = Rules(sided=r["sided"], directional=r["directional"])
            rec = TestRecord(r["test"], exp, disc=disc, conf=conf, cost=r["cost"], adversarial=None)
            dres = decide(rec, rules)
            lo, hi = ci(disc.get("effect"), disc.get("t"))
            miss = [f"disc.{k}" for k in ("effect", "t", "n", "p_adj") if k not in disc]
            if conf is not None:
                miss += [f"conf.{k}" for k in ("effect", "t", "n") if k not in conf]
                if num(r["rob_t"]) is not None and num(r["rob_n"]) is None:
                    miss.append("rob.n (not decision-relevant)")
            if r["directional"] and conf is not None:
                miss += [f"cost.{k}" for k in ("config", "net_disc", "net_conf", "net2_conf") if not r["cost"] or k not in r["cost"]]
            cost_status = ("not required (magnitude)" if not r["directional"] else
                           "no CostConfig stored" if r["cost"] is None else f"{r['cost']['config']} (ASSUMED costs)")
            recs.append(dict(**base_row, sided=r["sided"], directional=r["directional"], disc_n=disc.get("n"),
                             conf_n=(conf or {}).get("n"), rob_n=num(r["rob_n"]), effect=disc.get("effect"), ci_lo=lo, ci_hi=hi,
                             t=disc.get("t"), p_raw=num(r["p_raw"]), p_adj=num(r["p_adj"]), family_size=r["family_size"],
                             conf_effect=(conf or {}).get("effect"), conf_t=(conf or {}).get("t"),
                             rob_effect=num(r["rob_effect"]), rob_t=num(r["rob_t"]), cost_status=cost_status,
                             central_verdict=dres["verdict"], stage=dres["stage"], reason="; ".join(dres["reasons"]),
                             missing_fields=", ".join(miss)))
R = pd.DataFrame(recs)
R.to_csv(P / "records_v033.csv", index=False)

# dual-control validation before writing the combined tables
for exp, parts in dual_tables.items():
    D = pd.concat(parts, ignore_index=True)
    if exp == "E001":
        D["test"] = D["test"].astype(str) + " | " + D.get("period", "").astype(str)
    check_dual_control(D)
    D.to_csv(P / f"dual_control_{exp.replace(' ', '_')}.csv", index=False)

# comparison: v0.3.3 primary vs M5 audit (v0.2 records) vs v0.3.3 ctrl10
prim = R[R.control_rule != "ctrl10"].copy()
sen = R[R.control_rule == "ctrl10"].set_index(["experiment", "test"])
cmp_rows = []
for _, r in prim.iterrows():
    k = (r["experiment"], r["test"])
    m = m5.loc[k] if k in m5.index else None
    s = sen.loc[k] if k in sen.index else None
    if isinstance(m, pd.DataFrame):
        m = m.iloc[0]
    if isinstance(s, pd.DataFrame):
        s = s.iloc[0]
    cmp_rows.append({**r.to_dict(),
                     "M5_central_verdict_v02_record": None if m is None else m["central_verdict"],
                     "M5_supplementary_verdict": None if m is None else m.get("supplementary_central_verdict"),
                     "M5_disc_t_v02": None if m is None else m["disc_t"], "M5_disc_p_adj_v02": None if m is None else m["disc_p_adj"],
                     "M5_conf_t_v02": None if m is None else m["conf_t"],
                     "ctrl10_central_verdict_v033": None if s is None else s["central_verdict"],
                     "ctrl10_effect_v033": None if s is None else s.get("effect"), "ctrl10_t_v033": None if s is None else s.get("t")})
C = pd.DataFrame(cmp_rows)
for a, b, nm in (("t", "M5_disc_t_v02", "disc_t_changed"), ("p_adj", "M5_disc_p_adj_v02", "p_adj_changed"), ("conf_t", "M5_conf_t_v02", "conf_t_changed")):
    x = pd.to_numeric(C[a], errors="coerce"); y = pd.to_numeric(C[b], errors="coerce")
    C[nm] = ~(((x - y).abs() < 1e-9) | (x.isna() & y.isna()))
C["verdict_changed_vs_M5"] = C["central_verdict"].astype(str) != C["M5_central_verdict_v02_record"].astype(str)
C.to_csv(ROOT / "V033_VERDICT_COMPARISON.csv", index=False)

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print("rows:", len(C), "| central verdicts (primary):", C["central_verdict"].value_counts().to_dict())
print("ctrl10 verdicts:", R[R.control_rule == "ctrl10"]["central_verdict"].value_counts().to_dict())
print("missing conf.n rows:", int(C["missing_fields"].fillna("").str.contains("conf.n").sum()))
print("disc_t changed:", int(C.disc_t_changed.sum()), "| p_adj changed:", int(C.p_adj_changed.sum()),
      "| conf_t changed:", int(C.conf_t_changed.sum()), "| verdict changed vs M5:", int(C.verdict_changed_vs_M5.sum()))
ch = C[C.verdict_changed_vs_M5 & (C.experiment != "E008")]
print(ch[["experiment", "test", "M5_central_verdict_v02_record", "central_verdict", "stage", "reason", "M5_supplementary_verdict"]].to_string(index=False))
print(C.groupby(["experiment", "central_verdict"]).size().unstack(fill_value=0).to_string())
