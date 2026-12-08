"""Stage 8 interpretation engine: a structured, evidence-backed reading of one closed bar (STAGE1 plan section C).

It answers A-J of the master prompt for a bar using ONLY information available at that bar's close.

Priority-0 A (v0.2): v0.1 selected events by pos_attempt/pos_confirm but then read each event's EVENTUAL resolution,
even when that resolution was only known after the interpreted bar (participant hypotheses, expectations and the
"needs N more bars" text leaked it). v0.2 works from an AS-OF event state (`event_state_asof`): an event's resolution
is visible only from its pos_confirm bar on; quantities measured during the resolution window are never shown before
it. Historical expectations come only from events whose 10-bar outcome had finished before the interpreted bar
(and before 2023-07-01, so the robustness period never sets expectations), and are shown only for events
confirmed at this bar.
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


HIST_END = pd.Timestamp("2023-07-01", tz="America/New_York")
OUT_H = 10                                                     # outcome horizon of the expectation tables (bars)
ATTEMPT_COLS = ["event_id", "ref", "side", "level", "atr", "attempt_no", "pen_attempt_atr", "open_beyond",
                "approach_vel_atr", "pos_attempt", "t_attempt"]   # all known at the attempt bar's close
FAILURES = ("wick_sweep", "failed_break", "late_failure")


@lru_cache(maxsize=4)
def _load(ds: str):
    b, f, o = stats.load(ds, FEAT, ["fwd_10", "frange_10", "fp11_up", "fp11_dn", "valid_20"])
    ev = pd.read_parquet(stats.P / "events" / ds / "level_attempts.parquet")
    return b, f, o, ev


def active_events(ev: pd.DataFrame, i: int) -> pd.DataFrame:
    """Attempts started at or before bar i that are NOT resolved by bar i's close. Attempt-time facts only."""
    e = ev[(ev["pos_attempt"] <= i) & (ev["pos_confirm"] > i)]
    st = e[ATTEMPT_COLS].copy()
    st["status"] = "unconfirmed"
    st["pos_confirm_known"] = np.nan
    st["bars_open"] = i - st["pos_attempt"]
    return st.reset_index(drop=True)


def resolutions_at(ev: pd.DataFrame, i: int) -> pd.DataFrame:
    """Attempts whose resolution becomes known exactly at bar i's close (a one-bar event)."""
    e = ev[(ev["pos_attempt"] <= i) & (ev["pos_confirm"] == i)]
    st = e[ATTEMPT_COLS].copy()
    st["status"] = e["resolution"].to_numpy()
    st["pos_confirm_known"] = e["pos_confirm"].to_numpy().astype(float)
    st["bars_open"] = i - st["pos_attempt"]
    return st.reset_index(drop=True)


def resolved_history(ev: pd.DataFrame, i: int) -> pd.DataFrame:
    """Attempts resolved BEFORE bar i (pos_confirm < i): attempt-time facts + resolution + confirmation bar.
    Window quantities (max extension, closes beyond, ...) are excluded here too; they are outcome-window measurements."""
    e = ev[ev["pos_confirm"] < i]
    st = e[ATTEMPT_COLS].copy()
    st["status"] = e["resolution"].to_numpy()
    st["pos_confirm_known"] = e["pos_confirm"].to_numpy().astype(float)
    return st.reset_index(drop=True)


def event_state_asof(ev: pd.DataFrame, i: int) -> pd.DataFrame:
    """The interpreter's view at bar i = active_events(i) + resolutions_at(i). Resolved history is a separate view."""
    return pd.concat([active_events(ev, i), resolutions_at(ev, i)], ignore_index=True).sort_values(
        ["pos_attempt", "ref"], kind="mergesort").reset_index(drop=True)


def history_done_mask(hb: pd.DataFrame, ho: pd.DataFrame, cutoff: pd.Timestamp) -> np.ndarray:
    """True for decision bars whose OUT_H-bar outcome window CLOSED at or before `cutoff` (and is valid).
    Bar timestamps are bar OPEN times; outcome bars are t+1..t+OUT_H, so the last closes at t + (OUT_H+1) * minutes."""
    minutes = int(hb["minutes"].iloc[0])
    t_out = hb.index + pd.Timedelta(minutes=minutes * (OUT_H + 1))
    return np.asarray(t_out <= cutoff) & ho["valid_20"].to_numpy()


def _tables(hist_data, cutoff: pd.Timestamp):
    """Expectation tables from history whose outcome window CLOSED at or before `cutoff`."""
    hb, hf, ho, hev = hist_data
    done = history_done_mask(hb, ho, cutoff)
    out = {}
    pdc = hev["pos_decision"].to_numpy()
    inside = (pdc >= 0) & (pdc < len(done))
    e = hev[inside & (hev["resolution"] != "censored_gap").to_numpy() & done[np.clip(pdc, 0, len(done) - 1)]].copy()
    s_break = np.where(e["side"] == "up", 1.0, -1.0)
    s_dir = np.where(e["resolution"] == "accepted", s_break, -s_break)
    e["fwd_away"] = ho["fwd_10"].to_numpy()[e["pos_decision"]] * s_dir
    e["day"] = hb["tday"].to_numpy()[e["pos_decision"]]
    rows = []
    for (ref, side, res), g in e.groupby(["ref", "side", "resolution"]):
        if len(g) < 30:
            continue
        r = stats.mean_t(g["fwd_away"].to_numpy(), g["day"].to_numpy())
        rows.append(dict(ref=ref, side=side, resolution=res, n=r["n"], fwd10_away=r["mean"], ci95=1.96 * r["se"],
                         share=len(g) / len(e[(e.ref == ref) & (e.side == side)])))
    out["levels"] = (pd.DataFrame(rows).set_index(["ref", "side", "resolution"]) if rows else
                     pd.DataFrame(columns=["n", "fwd10_away", "ci95", "share"],
                                  index=pd.MultiIndex.from_tuples([], names=["ref", "side", "resolution"])))
    dec = np.clip(hf["rr_pct"].to_numpy() * 10, 0, 9.999)
    ok = done & np.isfinite(dec) & np.isfinite(ho["frange_10"].to_numpy())
    g = pd.DataFrame({"dec": np.floor(dec[ok]).astype(int), "fr": ho["frange_10"].to_numpy()[ok]}).groupby("dec")["fr"]
    out["range_by_speed"] = pd.DataFrame({"n": g.size(), "mean_frange10": g.mean(), "median_frange10": g.median()})
    out["base_frange10"] = float(np.nanmean(ho["frange_10"].to_numpy()[ok])) if ok.any() else np.nan
    out["cutoff"] = str(cutoff)
    return out


_TABLE_CACHE: dict = {}


def _tables_cached(hist: str, hist_data, cutoff):
    key = (hist, str(cutoff))
    if hist_data is not None:                          # injected data (tests): never cached
        return _tables(hist_data, cutoff)
    if key not in _TABLE_CACHE:
        _TABLE_CACHE[key] = _tables(_load(hist), cutoff)
    return _TABLE_CACHE[key]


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


def interpret(ds: str, when, data=None, hist_data=None) -> dict:
    """data / hist_data: optional (bars, features, outcomes, events) tuples to use instead of the stored datasets
    (used by the causality tests). Everything shown is known at the close of the interpreted bar."""
    b, f, o, ev = data if data is not None else _load(ds)
    hist = HISTORY.get(ds, ds)              # GC has no pre-2023 history: expectations come from spot gold
    if hist_data is None and hist == ds and data is not None:
        hist_data = data
    ts = pd.Timestamp(when)
    if ts.tzinfo is None:
        ts = ts.tz_localize("America/New_York")
    i = int(b.index.get_indexer([ts], method="pad")[0])
    if i < 0:
        raise ValueError("time before the dataset")
    minutes = int(b["minutes"].iloc[0])
    bar_close = b.index[i] + pd.Timedelta(minutes=minutes)
    cutoff = min(bar_close, HIST_END)
    T = _tables_cached(hist, hist_data, cutoff)
    r = f.iloc[i]
    bar = b.iloc[i]
    A = r["atr_prev"]
    out = {"bar": str(b.index[i]), "dataset": ds, "history": hist, "history_cutoff": T["cutoff"],
           "ohlc": [float(bar[k]) for k in ("open", "high", "low", "close")]}
    # A. observation (bar i only)
    rng_pts = bar["high"] - bar["low"]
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

    # B/C. as-of event state
    st = event_state_asof(ev, i)
    out["event_state"] = st.drop(columns=["t_attempt"]).to_dict("records")
    attempts, status = [], []
    for _, e in st.iterrows():
        nm = LEVEL_NAMES[e["ref"]]
        where = "on this bar" if e["bars_open"] == 0 else f"{int(e['bars_open'])} bars ago"
        attempts.append(f"Traded {'above' if e['side'] == 'up' else 'below'} the {nm} at {e['level']:.2f} {where} "
                        f"(attempt #{int(e['attempt_no'])}, penetration {e['pen_attempt_atr']:.2f} ATR on the attempt bar).")
        if e["status"] == "unconfirmed":
            status.append(f"{nm}: UNCONFIRMED at this close (open for {int(e['bars_open'])} bars).")
        elif e["status"] == "censored_gap":
            status.append(f"{nm}: CENSORED - a data gap follows this bar; the outcome is not observable.")
        else:
            status.append(f"{nm}: {e['status'].replace('_', ' ')} - confirmed at this close.")
    out["B_attempt"] = attempts or ["No open or just-resolved attempt through a Desk Context level."]
    out["C_status"] = status or ["Nothing to resolve."]

    # D. participant hypotheses: only for attempts CONFIRMED at this bar
    conf = st[st["status"].isin(FAILURES + ("accepted",))]
    parts = []
    for _, e in conf.iterrows():
        if e["status"] in FAILURES:
            parts.append(f"HYPOTHESIS: breakout {'buyers' if e['side'] == 'up' else 'sellers'} at the {LEVEL_NAMES[e['ref']]} may be trapped; "
                         "stops beyond it may have been filled. Not observable without order-flow data.")
        else:
            parts.append(f"HYPOTHESIS: traders fading the {LEVEL_NAMES[e['ref']]} may be wrong-footed. Not observable.")
    out["D_participants"] = parts or ["No participant hypothesis (no attempt confirmed at this close)."]

    # E/F/I. evidence and expectations: confirmed events only
    evidence, against, expect = [], [], []
    for _, e in conf.iterrows():
        key = (e["ref"], e["side"], e["status"])
        if key in T["levels"].index:
            t = T["levels"].loc[key]
            expect.append(f"{LEVEL_NAMES[e['ref']]} {e['status'].replace('_', ' ')}: history to {T['cutoff'][:10]}, n={int(t['n'])}, "
                          f"the next 10 bars moved {t['fwd10_away']:+.3f} ATR "
                          f"{'further beyond the level' if e['status'] == 'accepted' else 'back away from the level'} on average "
                          f"(95% CI +-{t['ci95']:.3f}); this outcome happens in {t['share']:.0%} of attempts.")
        if e["status"] in ("wick_sweep", "failed_break"):
            against.append("E000b: after sweeps, price reverses no more often at real levels than at unmarked prices just beyond them.")
    dec = int(min(9, max(0, np.floor(r["rr_pct"] * 10)))) if np.isfinite(r["rr_pct"]) else None
    ratio = np.nan
    if dec is not None and dec in T["range_by_speed"].index and np.isfinite(T["base_frange10"]):
        rs = T["range_by_speed"].loc[dec]
        ratio = rs["mean_frange10"] / T["base_frange10"]
        expect.append(f"Expected range over the next 10 bars: {ratio:.2f}x the average for any bar (speed decile {dec}, "
                      f"n={int(rs['n']):,}, history to {T['cutoff'][:10]}). Validated: fast bars are followed by bigger "
                      "ranges in gold 5m/15m, GC and silver, every year.")
        if dec >= 9:
            evidence.append("Fast bar: expect larger movement in BOTH directions (validated magnitude finding, not direction).")
    against.append("No candle shape, location or 3-4 bar sequence tested here predicted direction after costs (E001-E009).")
    out["E_evidence"] = evidence or ["No validated evidence for a directional reading."]
    out["F_contradicting"] = list(dict.fromkeys(against))

    # G/H. what would confirm open attempts / invalidate confirmed failures (as-of quantities only)
    conf_rules, inval = [], []
    for _, e in st[st["status"] == "unconfirmed"].iterrows():
        L, a = e["level"], e["atr"]
        if e["side"] == "up":
            conf_rules.append(f"Acceptance above {L:.2f}: 2 closes above within the attempt, 3 bars, high >= {L + 0.5 * a:.2f}. Failure: a close <= {L:.2f}.")
        else:
            conf_rules.append(f"Acceptance below {L:.2f}: 2 closes below within the attempt, 3 bars, low <= {L - 0.5 * a:.2f}. Failure: a close >= {L:.2f}.")
    for _, e in st[st["status"].isin(FAILURES)].iterrows():
        seg = b.iloc[int(e["pos_attempt"]): i + 1]                     # bars up to the interpreted close only
        if e["side"] == "up":
            inval.append(f"The trap reading is void if price later closes above the attempt high {seg['high'].max():.2f}.")
        else:
            inval.append(f"The trap reading is void if price later closes below the attempt low {seg['low'].min():.2f}.")
    out["G_confirmation_needed"] = list(dict.fromkeys(conf_rules)) or ["No open attempt."]
    out["H_invalidation"] = list(dict.fromkeys(inval)) or ["Not applicable."]
    out["I_historical_expectation"] = expect or ["No confirmed event with a historical table at this close."]
    vol = ""
    if np.isfinite(ratio):
        vol = ("Volatility note: expect a LARGER than average range." if ratio > 1.1 else
               "Volatility note: expect a SMALLER than average range." if ratio < 0.9 else
               "Volatility note: about an average range expected.")
    out["J_opportunity"] = "Insufficient evidence: no directional finding has passed validation. " + vol
    out["evidence_class"] = {"A_what_happened": "observation", "B_attempt": "observation", "C_status": "observation",
                             "D_participants": "hypothesis", "E_evidence": "validated evidence", "F_contradicting": "validated evidence",
                             "G_confirmation_needed": "rule", "H_invalidation": "rule", "I_historical_expectation": "historical statistic",
                             "J_opportunity": "validated evidence"}
    return out


def to_markdown(d: dict) -> str:
    lines = [f"### {d['bar']} ({d['dataset']}; expectations from {d['history']} up to {d['history_cutoff'][:16]})  O {d['ohlc'][0]:.2f} H {d['ohlc'][1]:.2f} L {d['ohlc'][2]:.2f} C {d['ohlc'][3]:.2f}"]
    titles = {"A_what_happened": "A. What happened (observation)", "B_attempt": "B. What price attempted",
              "C_status": "C. Status of the attempt", "D_participants": "D. Who may be affected (hypothesis)",
              "E_evidence": "E. Evidence for", "F_contradicting": "F. Evidence against",
              "G_confirmation_needed": "G. What confirms it", "H_invalidation": "H. What invalidates it",
              "I_historical_expectation": "I. Historical expectation", "J_opportunity": "J. Opportunity"}
    for k, t in titles.items():
        v = d[k]
        lines.append(f"**{t}** _({d['evidence_class'][k]})_")
        lines += [f"- {x}" for x in (v if isinstance(v, list) else [v])]
    return "\n".join(lines)
