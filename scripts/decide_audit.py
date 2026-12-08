"""Milestone 5 step 3-4: apply the frozen decide() (rules prereg-2026-12-02-v1, thresholds unchanged) to every v0.2
result table; keep the original script verdict beside the central one; explain every disagreement.

Inputs are read-only: experiments/results_v02 (primary) and experiments/results_v02_ctrl10 (control sensitivity).
Missing required fields are REPORTED (INVALID / INCONCLUSIVE per the frozen rules), never filled silently. For the two
findings that survive, a SUPPLEMENTARY record recomputes the missing confirmation n directly from v0.2 data and is
shown in a separate column; it never replaces the central verdict on the stored record."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci.decide import Rules, TestRecord, decide  # noqa: E402

PRI, SEN = ROOT / "experiments/results_v02", ROOT / "experiments/results_v02_ctrl10"
RULES_VERSION = Rules().version


def bh_adjust(p):
    p = np.asarray(p, float); n = np.isfinite(p).sum(); out = np.full(len(p), np.nan)
    idx = np.flatnonzero(np.isfinite(p))
    if not len(idx):
        return out
    order = idx[np.argsort(p[idx])]
    adj = p[order] * n / np.arange(1, n + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    out[order] = np.minimum(adj, 1.0)
    return out


def num(x):
    try:
        x = float(x)
        return x if np.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def stats_dict(effect, t, n, p_adj=None):
    d = {}
    for k, v in (("effect", effect), ("t", t), ("n", n)):
        if num(v) is not None:
            d[k] = int(num(v)) if k == "n" else num(v)
    if p_adj is not None and num(p_adj) is not None:
        d["p_adj"] = num(p_adj)
    return d


def missing(d, keys):
    return [k for k in keys if d is None or k not in d]


def original_category(v):
    v = str(v)
    if v.startswith("PASSES") or v == "CONFIRMED":
        return "pass-like"
    if v in ("nan", "None", ""):
        return "none"
    return "fail-like"


ADVERSARIAL = {
    ("e003", "rr_pct top - bottom decile, frange_10"): dict(passed=True, detail="M5: 15/15 years spot 5m/15m/silver, 4/4 GC; "
                                                            "independent R1 reproduction; 27/27 sensitivity cells; block bootstraps"),
}


def records(tag, df, kind):
    """kind -> how to read the table; yields (row_id, TestRecord, Rules, original_verdict, missing_list)."""
    out = []
    if kind in ("e000", "e000b"):
        df = df.copy(); df["p_adj"] = bh_adjust(df["p"])
        for _, r in df.iterrows():
            sided = "one" if bool(r["onesided"]) else "two"
            disc = stats_dict(r["diff"], r["t"], r["n_real"], r["p_adj"])
            conf = stats_dict(r.get("conf_diff"), r.get("conf_t"), None) if num(r.get("conf_t")) is not None else None
            directional = r["test"].startswith("c_")
            rid = f"{r['side']}|{r['group']}|{r['test']}"
            rec = TestRecord(rid, tag, disc=disc, conf=conf, cost=None, adversarial=ADVERSARIAL.get((kind, rid)))
            ov = r["verdict"] if isinstance(r["verdict"], str) else ("NO EFFECT" if not r["disc_pass"] else "")
            out.append((rid, rec, Rules(sided=sided, directional=directional), ov,
                        missing(disc, ("effect", "t", "n", "p_adj")) + (["conf.n"] if conf is not None else [])))
    elif kind in ("e001", "e009", "e003", "e004", "e005", "e006", "e007", "vol"):
        df = df.copy()
        if kind == "e009":
            inter = pd.read_csv(PRI / "e009_interaction_spot_xau_5m.csv")
            allp = np.r_[df["p"].to_numpy(), inter["p"].to_numpy()]
            df["p_adj"] = bh_adjust(allp)[: len(df)]
        else:
            df["p_adj"] = bh_adjust(df["p"])
        for _, r in df.iterrows():
            sided = "one" if bool(r.get("onesided", False)) else "two"
            disc = stats_dict(r["effect"], r["t"], r["n"], r["p_adj"])
            conf = None
            if num(r.get("conf_t")) is not None:
                conf = stats_dict(r.get("conf_effect"), r.get("conf_t"), r.get("conf_n"))
            outcome = str(r.get("outcome", "")) + str(r["test"])
            directional = ("fwd_10" in outcome) or (kind == "e006") or (kind == "vol" and r.get("kind") == "dir")
            cost = None
            if directional and num(r.get("net_event_mean")) is not None:
                cost = {"config": str(r.get("cost_config", "")) or "MGC/legacy_study013 (proxy)", "net_disc": num(r["net_event_mean"])}
                if num(r.get("conf_net")) is not None:
                    cost["net_conf"] = num(r["conf_net"])
            rid = str(r["test"])
            rec = TestRecord(rid, tag, disc=disc, conf=conf, cost=cost, adversarial=ADVERSARIAL.get((kind, rid)))
            ov = r.get("verdict", "")
            miss = missing(disc, ("effect", "t", "n", "p_adj"))
            if conf is not None:
                miss += [f"conf.{k}" for k in ("effect", "t", "n") if k not in conf]
            if directional and conf is not None:
                miss += [f"cost.{k}" for k in ("config", "net_disc", "net_conf", "net2_conf") if not cost or k not in cost]
            out.append((rid, rec, Rules(sided=sided, directional=directional), ov, miss))
    elif kind == "e002":
        d = df[df.period == "DISC"].copy(); c = df[df.period == "CONF"].set_index("side")
        from scipy.stats import norm
        d["p_adj"] = bh_adjust(norm.sf(d["t_interaction"]))
        for _, r in d.iterrows():
            disc = stats_dict(r["interaction"], r["t_interaction"], r["n_SD"], r["p_adj"])
            cr = c.loc[r["side"]]
            conf = stats_dict(cr["interaction"], cr["t_interaction"], cr["n_SD"])
            rec = TestRecord(f"{r['side']} interaction", tag, disc=disc, conf=conf)
            out.append((f"{r['side']} interaction", rec, Rules(sided="one", directional=True), "NO EFFECT", []))
    elif kind == "e008":
        df = df.copy(); df["p_adj"] = bh_adjust(df["p"])
        for _, r in df.iterrows():
            disc = stats_dict(r["effect"], r["t"], r["n"], r["p_adj"])
            out.append((str(r["seq"]), TestRecord(str(r["seq"]), tag, disc=disc), Rules(sided="two", directional=True),
                        "NO EFFECT" if not r["disc_pass"] else "discovery pass", []))
    elif kind == "e010":
        for _, r in df.iterrows():
            rid = f"{r['period']}|{r['test']}"
            out.append((rid, TestRecord(rid, tag), Rules(), r["verdict"], ["disc (out-of-sample model comparison, not a discovery/confirmation test)"]))
    return out


FILES = [("E000", "e000_spot_xau_5m.csv", "e000"), ("E000b", "e000b_spot_xau_5m.csv", "e000b"), ("E001", "e001_spot_xau_5m.csv", "e001"),
         ("E002", "e002_spot_xau_5m.csv", "e002"), ("E003", "e003_spot_xau_5m.csv", "e003"), ("E004", "e004_spot_xau_5m.csv", "e004"),
         ("E005", "e005_spot_xau_5m.csv", "e005"), ("E006", "e006_spot_xau_5m.csv", "e006"), ("E007", "e007_spot_xau_5m.csv", "e007"),
         ("E008", "e008_all_spot_xau_5m.csv", "e008"), ("E009", "e009_spot_xau_5m.csv", "e009"), ("E010", "e010_spot_xau_5m.csv", "e010"),
         ("GC volume V2-V6", "p2_volume_tests.csv", "vol")]
CONTROL_BASED = {"e001", "e009", "e003", "e004", "e006", "vol"}

# supplementary confirmation n for the surviving findings (recomputed from v0.2 data; separate column)
SUPP = {}
try:
    sys.path.insert(0, str(ROOT / "src"))
    from ci import stats as S
    import os
    os.environ.setdefault("CI_DATA_ROOT", str(ROOT / "data/processed_v02"))
    C = S.Ctx("spot_xau_5m", ["rr_pct", "dir", "flat"])
    v = C.f["rr_pct"].to_numpy(); d = C.f["dir"].to_numpy(); dirbar = (d != 0) & ~C.f["flat"].to_numpy()
    cuts = np.nanquantile(v[(C.per == "DISC") & dirbar], np.linspace(0.1, 0.9, 9)); dec = np.digitize(v, cuts)
    nconf = int((dirbar & ((dec == 0) | (dec == 9)) & (C.per == "CONF") & C.valid).sum())
    SUPP[("E003", "rr_pct top - bottom decile, frange_10")] = nconf
    ev = pd.read_parquet(Path(os.environ["CI_DATA_ROOT"]) / "events/spot_xau_5m/level_attempts.parquet")
    ev = ev[~ev["open_beyond"] & (ev["resolution"] != "censored_gap")]
    pl = pd.read_parquet(PRI / "e000b_placebo_attempts_spot_xau_5m.parquet")
    pl = pl[~pl["open_beyond"] & (pl["resolution"] != "censored_gap")]
    for side in ("up", "down"):
        for E in (ev, pl):
            pass
        m_r = (ev["side"] == side) & ev["ref"].str.startswith("swing") & (C.per[ev["pos_attempt"]] == "CONF")
        m_p = (pl["side"] == side) & pl["ref"].str.startswith("swing") & (C.per[pl["pos_attempt"]] == "CONF")
        for test in ("a_P(wick)", "b_P(accepted)"):
            SUPP[("E000b", f"{side}|swing|{test}")] = int(m_r.sum() + m_p.sum())
except Exception as e:  # noqa: BLE001
    SUPP["error"] = str(e)

rows = []
for name, fn, kind in FILES:
    p = PRI / fn
    if not p.exists():
        rows.append(dict(experiment=name, test="(file missing)", original_verdict="", central_verdict="INVALID", stage="input",
                         required_fields_missing="result file missing")); continue
    sens = {}
    if kind in CONTROL_BASED and (SEN / fn).exists():
        for rid, rec, rules, ov, miss in records(name, pd.read_csv(SEN / fn), kind):
            sens[rid] = (decide(rec, rules)["verdict"], ov)
    for rid, rec, rules, ov, miss in records(name, pd.read_csv(p), kind):
        dres = decide(rec, rules)
        supp = ""
        key = (name, rid)
        if key in SUPP and rec.conf is not None and "n" not in rec.conf:
            rec2 = TestRecord(rec.name, rec.family, disc=rec.disc, conf={**rec.conf, "n": SUPP[key]}, cost=rec.cost,
                              adversarial=rec.adversarial)
            supp = f"{decide(rec2, rules)['verdict']} (conf n recomputed = {SUPP[key]})"
        oc = original_category(ov)
        cv = dres["verdict"]
        agree = (oc == "pass-like" and cv == "PASS") or (oc in ("fail-like", "none") and cv == "FAIL")
        cost_status = ("not required" if not rules.directional else
                       ("no CostConfig" if rec.cost is None else f"{rec.cost.get('config')} (assumed)"))
        rows.append(dict(experiment=name, test=rid, original_verdict=ov, central_verdict=cv, stage=dres["stage"],
                         reason="; ".join(dres["reasons"]), required_fields_missing=", ".join(miss),
                         cost_status=cost_status, sided=rules.sided, disc_t=(rec.disc or {}).get("t"), disc_p_adj=(rec.disc or {}).get("p_adj"),
                         conf_t=(rec.conf or {}).get("t"), supplementary_central_verdict=supp,
                         sensitivity_ctrl10_central_verdict=sens.get(rid, ("n/a (no matched controls)" if kind not in CONTROL_BASED else "missing", ""))[0],
                         sensitivity_ctrl10_original_verdict=sens.get(rid, ("", ""))[1],
                         agree="yes" if agree else "NO", rules_version=RULES_VERSION))
T = pd.DataFrame(rows)
T.to_csv(ROOT / "MILESTONE_5_VERDICT_COMPARISON.csv", index=False)
summ = T.groupby(["experiment", "central_verdict"]).size().unstack(fill_value=0)
print(summ.to_string())
print("\nDISAGREEMENTS (excluding E008 and fail/fail):")
dis = T[(T.agree == "NO") & (T.experiment != "E008")]
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
print(dis[["experiment", "test", "original_verdict", "central_verdict", "stage", "reason", "required_fields_missing", "supplementary_central_verdict"]].to_string(index=False))
print("\nSUPP:", json.dumps({str(k): v for k, v in SUPP.items()}))
print("\nE008 central verdicts:", T[T.experiment == "E008"].central_verdict.value_counts().to_dict())
