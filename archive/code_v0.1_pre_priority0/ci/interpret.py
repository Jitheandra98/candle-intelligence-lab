"""Stage 8 interpretation engine: a structured, evidence-backed reading of one closed bar (STAGE1 plan section C).

It answers A-J of the master prompt for a bar, using only information available at that bar's close for the
description, and historical tables (DISCOVERY + CONFIRMATION periods only, 2012-01 -> 2023-06) for the expectation.
The opportunity field can only report a direction if a directional finding is VALIDATED. None is (FINDINGS_REPORT.md),
so it always answers with a volatility note or "insufficient evidence".
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from . import stats

HISTORY = {"gc_5m": "spot_xau_5m", "gc_15m": "spot_xau_15m"}
VALIDATED_DIRECTIONAL: dict = {}          # filled only by a finding that passes every bar; empty on 2026-12-02
LEVEL_NAMES = {"pdh": "previous-day high", "pdl": "previous-day low", "pwh": "previous-week high",
               "pwl": "previous-week low", "asia_h": "Asia high", "asia_l": "Asia low", "london_h": "London high",
               "london_l": "London low", "ny_h": "NY high", "ny_l": "NY low", "swing_ext_h": "swing high",
               "swing_ext_l": "swing low"}
FEAT = ["br", "uw", "lw", "clv", "dir", "rr", "rr_pct", "flat", "inside", "outside", "nr7", "engulf_body", "atr_prev",
        "session", "vwap", "vwap_sd", "vwap_z", "vwap_warm", "h1_bias", "adx15", "dmi15_pdi", "dmi15_mdi", "struct_ext",
        "p_hl_order", "p_eff"] + [f"lvl_{k}" for k in LEVEL_NAMES]


@lru_cache(maxsize=4)
def _load(ds: str):
    b, f, o = stats.load(ds, FEAT, ["fwd_10", "frange_10", "fp11_up", "fp11_dn", "valid_20"])
    ev = pd.read_parquet(stats.P / "events" / ds / "level_attempts.parquet")
    return b, f, o, ev


@lru_cache(maxsize=4)
def _tables(ds: str):
    """Historical expectations from DISC + CONF only (the robustness period is never used to set expectations)."""
    b, f, o, ev = _load(ds)
    per = stats.period(b["tday"].to_numpy())
    use = o["valid_20"].to_numpy() & (per != "ROB")
    tday = b["tday"].to_numpy()
    out = {}
    # level attempts by reference, side and resolution: what happened next, from the confirmation bar
    e = ev[use[ev["pos_decision"].to_numpy()]].copy()
    s_break = np.where(e["side"] == "up", 1.0, -1.0)
    s_dir = np.where(e["resolution"] == "accepted", s_break, -s_break)   # accepted: beyond the level; else: back away
    e["fwd_away"] = o["fwd_10"].to_numpy()[e["pos_decision"]] * s_dir
    e["day"] = tday[e["pos_decision"]]
    rows = []
    for (ref, side, res), g in e.groupby(["ref", "side", "resolution"]):
        if len(g) < 30:
            continue
        r = stats.mean_t(g["fwd_away"].to_numpy(), g["day"].to_numpy())
        rows.append(dict(ref=ref, side=side, resolution=res, n=r["n"], fwd10_away=r["mean"],
                         ci95=1.96 * r["se"], share=len(g) / len(e[(e.ref == ref) & (e.side == side)])))
    out["levels"] = pd.DataFrame(rows).set_index(["ref", "side", "resolution"])
    # range expectation by speed decile (the one validated magnitude finding)
    dec = np.clip((f["rr_pct"].to_numpy() * 10).astype("float"), 0, 9.999)
    ok = use & np.isfinite(dec) & np.isfinite(o["frange_10"].to_numpy())
    g = pd.DataFrame({"dec": np.floor(dec[ok]).astype(int), "fr": o["frange_10"].to_numpy()[ok]}).groupby("dec")["fr"]
    out["range_by_speed"] = pd.DataFrame({"n": g.size(), "mean_frange10": g.mean(), "median_frange10": g.median()})
    out["base_frange10"] = float(np.nanmean(o["frange_10"].to_numpy()[use]))
    return out


def _shape(r) -> list[str]:
    tags = []
    if r["flat"]:
        return ["flat bar (no range)"]
    side = "bullish" if r["dir"] > 0 else "bearish" if r["dir"] < 0 else "doji"
    if r["br"] >= 0.8 and r["rr_pct"] >= 0.8:
        tags.append(f"{side} full-body expansion (taxonomy A1/A2)")
    elif r["br"] >= 0.5 and r["rr_pct"] >= 0.8:
        tags.append(f"{side} partial-body expansion (A3/A4)")
    if r["lw"] >= 0.5 and r["rr_pct"] >= 0.5 and r["clv"] >= 0.5:
        tags.append("lower-wick rejection (B17)")
    if r["uw"] >= 0.5 and r["rr_pct"] >= 0.5 and r["clv"] <= 0.5:
        tags.append("upper-wick rejection (B16)")
    if r["uw"] >= 0.3 and r["lw"] >= 0.3 and r["br"] <= 0.3 and r["rr_pct"] >= 0.5:
        tags.append("double-sided rejection (B18)")
    if r["inside"]:
        tags.append("inside bar (C31)")
    if r["outside"]:
        tags.append("outside bar (D45)")
    if r["nr7"]:
        tags.append("narrowest of 7 bars, NR7 (C34)")
    if r["engulf_body"] != 0:
        tags.append(("bullish" if r["engulf_body"] > 0 else "bearish") + " body engulfing")
    return tags or [f"{side} bar, ordinary size"]


def interpret(ds: str, when) -> dict:
    b, f, o, ev = _load(ds)
    hist = HISTORY.get(ds, ds)              # GC has no pre-2023 history: expectations come from spot gold 2012..2023-06
    T = _tables(hist)
    ts = pd.Timestamp(when)
    if ts.tzinfo is None:
        ts = ts.tz_localize("America/New_York")
    i = int(b.index.get_indexer([ts], method="pad")[0])
    if i < 0:
        raise ValueError("time before the dataset")
    r = f.iloc[i]
    bar = b.iloc[i]
    A = r["atr_prev"]
    out = {"bar": str(b.index[i]), "dataset": ds, "history": hist,
           "ohlc": [float(bar[k]) for k in ("open", "high", "low", "close")]}
    # A. what happened (observation)
    rng_pts = bar['high'] - bar['low']
    obs = [f"Range {rng_pts:.2f} pts = {rng_pts / A:.2f} ATR; "
           f"speed percentile {r['rr_pct']:.0%} of this time slot's last 20 days; body {r['br']:.0%}, "
           f"upper wick {r['uw']:.0%}, lower wick {r['lw']:.0%}, close at {r['clv']:.0%} of the range."]
    obs += _shape(r)
    if np.isfinite(r.get("p_hl_order", np.nan)):
        obs.append("1m path: " + ({1: "the high came before the low", -1: "the low came before the high",
                                     0: "high and low in the same minute (order unknown)"}[int(r["p_hl_order"])])
                   + f", path efficiency {r['p_eff']:.0%} (1m resolution, not tick).")
    if r["vwap_warm"]:
        obs.append(f"Close is {r['vwap_z']:+.2f} SD from the session {'VWAP' if ds.startswith('gc') else 'TWAP (no volume on spot)'}.")
    obs.append(f"Session: {r['session'] or 'outside Asia/London/NY windows'}; 1H bias {int(r['h1_bias']):+d}; "
               f"15m ADX {r['adx15']:.0f} (+DI {r['dmi15_pdi']:.0f} / -DI {r['dmi15_mdi']:.0f}); structure {int(r['struct_ext']):+d}.")
    out["A_what_happened"] = obs
    # B/C. attempts through levels on this bar, and resolutions confirmed on this bar
    att = ev[ev["pos_attempt"] == i]
    conf = ev[ev["pos_confirm"] == i]
    attempts, status = [], []
    for _, e in att.iterrows():
        nm = LEVEL_NAMES[e["ref"]]
        attempts.append(f"Traded {'above' if e['side'] == 'up' else 'below'} the {nm} at {e['level']:.2f} "
                        f"(attempt #{int(e['attempt_no'])}, penetration {e['pen_attempt_atr']:.2f} ATR).")
        if e["pos_confirm"] == i:
            status.append(f"{nm}: {e['resolution'].replace('_', ' ')} - known at this close.")
        else:
            status.append(f"{nm}: UNCONFIRMED at this close (resolution needs up to {3 if e['resolution'] != 'accepted' else 2} more bars).")
    for _, e in conf[conf["pos_attempt"] != i].iterrows():
        status.append(f"{LEVEL_NAMES[e['ref']]}: {e['resolution'].replace('_', ' ')} confirmed now "
                      f"(attempt began {int(e['bars_to_resolve'])} bars ago).")
    out["B_attempt"] = attempts or ["No attempt through a Desk Context level on this bar."]
    out["C_status"] = status or ["Nothing to resolve."]
    # D. participants (hypotheses only)
    parts = []
    for _, e in pd.concat([att, conf]).drop_duplicates("event_id").iterrows():
        if e["resolution"] in ("wick_sweep", "failed_break", "late_failure"):
            parts.append(f"HYPOTHESIS: breakout {'buyers' if e['side'] == 'up' else 'sellers'} at the {LEVEL_NAMES[e['ref']]} may be trapped; "
                         "stops beyond it may have been filled. Not observable without order-flow data.")
        elif e["resolution"] == "accepted":
            parts.append(f"HYPOTHESIS: traders fading the {LEVEL_NAMES[e['ref']]} may be wrong-footed. Not observable.")
    out["D_participants"] = parts or ["No participant hypothesis."]
    # E/F evidence for and against, I expectation
    evidence, against, expect = [], [], []
    for _, e in pd.concat([att, conf]).drop_duplicates("event_id").iterrows():
        key = (e["ref"], e["side"], e["resolution"])
        if key in T["levels"].index:
            t = T["levels"].loc[key]
            expect.append(f"{LEVEL_NAMES[e['ref']]} {e['resolution'].replace('_', ' ')}: in 2012-01..2023-06, n={int(t['n'])}, "
                          f"the next 10 bars moved {t['fwd10_away']:+.3f} ATR "
                          f"{'further beyond the level' if e['resolution'] == 'accepted' else 'back away from the level'} on average "
                          f"(95% CI +-{t['ci95']:.3f}); this outcome happens in {t['share']:.0%} of attempts.")
        if e["resolution"] in ("wick_sweep", "failed_break"):
            against.append("E000b: after sweeps, price reverses no more often at real levels than at unmarked prices just beyond them.")
    dec = int(min(9, max(0, np.floor(r["rr_pct"] * 10)))) if np.isfinite(r["rr_pct"]) else None
    if dec is not None:
        rs = T["range_by_speed"].loc[dec]
        ratio = rs['mean_frange10'] / T['base_frange10']
        expect.append(f"Expected range over the next 10 bars: {ratio:.2f}x the average for any bar (speed decile {dec}, "
                      f"n={int(rs['n']):,}). Validated: fast bars are followed by bigger ranges in gold 5m/15m, GC and "
                      "silver, every year.")
        if dec >= 9:
            evidence.append("Fast bar: expect larger movement in BOTH directions (validated magnitude finding, not direction).")
    against.append("No candle shape, location or 3-4 bar sequence tested here predicted direction after costs (E001-E009).")
    against = list(dict.fromkeys(against))
    out["E_evidence"] = evidence or ["No validated evidence for a directional reading."]
    out["F_contradicting"] = against
    # G/H confirmation and invalidation (taxonomy rules)
    conf_rules, inval = [], []
    for _, e in att.iterrows():
        L = e["level"]
        if e["side"] == "up":
            conf_rules.append(f"Acceptance above {L:.2f}: 2 closes above, 3 bars, high >= {L + 0.5 * A:.2f}. Failure: a close <= {L:.2f}.")
            inval.append(f"A 'trap' reading is void if price closes above the attempt high {bar['high']:.2f} after a failure.")
        else:
            conf_rules.append(f"Acceptance below {L:.2f}: 2 closes below, 3 bars, low <= {L - 0.5 * A:.2f}. Failure: a close >= {L:.2f}.")
            inval.append(f"A 'trap' reading is void if price closes below the attempt low {bar['low']:.2f} after a failure.")
    out["G_confirmation_needed"] = list(dict.fromkeys(conf_rules)) or ["No open attempt."]
    out["H_invalidation"] = list(dict.fromkeys(inval)) or ["Not applicable."]
    out["I_historical_expectation"] = expect
    # J. opportunity
    vol = ""
    if dec is not None:
        vol = ("Volatility note: expect a LARGER than average range." if ratio > 1.1 else
               "Volatility note: expect a SMALLER than average range." if ratio < 0.9 else
               "Volatility note: about an average range expected.")
    out["J_opportunity"] = "Insufficient evidence: no directional finding has passed validation. " + vol
    return out


def to_markdown(d: dict) -> str:
    lines = [f"### {d['bar']} ({d['dataset']}; expectations from {d['history']} 2012-01..2023-06)  O {d['ohlc'][0]:.2f} H {d['ohlc'][1]:.2f} L {d['ohlc'][2]:.2f} C {d['ohlc'][3]:.2f}"]
    titles = {"A_what_happened": "A. What happened (observation)", "B_attempt": "B. What price attempted",
              "C_status": "C. Status of the attempt", "D_participants": "D. Who may be affected (hypothesis)",
              "E_evidence": "E. Evidence for", "F_contradicting": "F. Evidence against",
              "G_confirmation_needed": "G. What confirms it", "H_invalidation": "H. What invalidates it",
              "I_historical_expectation": "I. Historical expectation", "J_opportunity": "J. Opportunity"}
    for k, t in titles.items():
        v = d[k]
        lines.append(f"**{t}**")
        lines += [f"- {x}" for x in (v if isinstance(v, list) else [v])]
    return "\n".join(lines)
