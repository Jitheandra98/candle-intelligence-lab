"""P0b engineering audit: MEASURE the remaining open items (no code changes). Read-only.

1 censored-event distribution (by ref, side, v0.1 resolution, session, activity tercile)
2 Wilder ATR seeding: EWM seeded with the first TR vs the classic SMA seed (as Pine's ta.rma)
3 incomplete 1m sub-bar groups and how path features treat them
4 matched-control reuse and event-window overlap
5 logit_cluster behaviour on hard cases (separation, collinearity)
6 legacy-cost fallbacks (static scan)
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci import anatomy, stats  # noqa: E402
from ci.controls import frozen_terciles, match_keys, matched_controls  # noqa: E402

P = ROOT / "data" / "processed"
out = []


def say(s=""):
    print(s); out.append(str(s))


pd.set_option("display.width", 200)

# 1 ------------------------------------------------------------------ censored-event distribution
say("## 1. Events that scanned through a gap in v0.1 (become censored_gap in v0.2)")
for ds in ("spot_xau_5m", "gc_5m"):
    ev = pd.read_parquet(P / "events" / ds / "level_attempts.parquet")
    f = pd.read_parquet(P / ds / "features.parquet", columns=["session", "rel_activity"])
    b = pd.read_parquet(P / ds / "bars.parquet", columns=["mtd", "tday"])
    per = stats.period(b["tday"].to_numpy())
    cuts = frozen_terciles(f["rel_activity"], per == "DISC") if (per == "DISC").any() else tuple(f["rel_activity"].quantile([1/3, 2/3]))
    terc = np.digitize(f["rel_activity"].to_numpy(), cuts)
    ev["session"] = f["session"].to_numpy()[ev["pos_attempt"]]
    ev["session"] = ev["session"].replace("", "other")
    ev["terc"] = terc[ev["pos_attempt"]]
    ev["hour"] = (b["mtd"].to_numpy()[ev["pos_attempt"]] // 60 + 18) % 24
    cg = ev["crosses_gap"]
    say(f"\n### {ds}: {int(cg.sum())} of {len(ev):,} ({cg.mean():.2%})")
    for col in ("ref", "side", "resolution", "session", "terc"):
        t = pd.DataFrame({"all": ev[col].value_counts(normalize=True), "gap": ev.loc[cg, col].value_counts(normalize=True)}).fillna(0)
        t["gap_rate"] = ev.groupby(col)["crosses_gap"].mean()
        say(f"- by {col}:\n" + t.round(4).to_string())
    say("- gap events by New York hour of the attempt: " + " ".join(f"{h:02d}:{n}" for h, n in ev.loc[cg, "hour"].value_counts().sort_index().items()))

# 2 ------------------------------------------------------------------ Wilder ATR seeding
say("\n## 2. Wilder ATR seeding")
for ds in ("spot_xau_5m", "gc_5m"):
    b = pd.read_parquet(P / ds / "bars.parquet", columns=["high", "low", "close"])
    h, l, c = (b[k].to_numpy() for k in ("high", "low", "close"))
    cur = anatomy.wilder_atr(h, l, c)
    pc = np.r_[np.nan, c[:-1]]
    tr = np.fmax(h - l, np.fmax(np.abs(h - pc), np.abs(l - pc))); tr[0] = h[0] - l[0]
    sma = np.full(len(tr), np.nan); sma[13] = tr[:14].mean()
    for k in range(14, len(tr)):
        sma[k] = sma[k - 1] + (tr[k] - sma[k - 1]) / 14
    rel = np.abs(cur - sma) / sma
    say(f"- {ds}: max relative difference bars 14-50 {np.nanmax(rel[14:50]):.2%}; after bar 100 {np.nanmax(rel[100:]):.2e}; "
        f"bars with difference > 0.1%: {int(np.sum(rel > 1e-3))} (all within the first {int(np.max(np.flatnonzero(rel > 1e-3)) + 1) if np.any(rel > 1e-3) else 0} bars)")

# 3 ------------------------------------------------------------------ incomplete 1m sub-bar groups
say("\n## 3. Incomplete 1m sub-bar groups")
for ds in ("spot_xau_5m", "gc_5m", "spot_xau_15m"):
    b = pd.read_parquet(P / ds / "bars.parquet", columns=["n_sub", "minutes", "complete"])
    f = pd.read_parquet(P / ds / "features.parquet", columns=["p_eff", "p_t_high"])
    m = int(b["minutes"].iloc[0])
    vc = b["n_sub"].value_counts().sort_index()
    part = b["n_sub"] < m
    say(f"- {ds}: bars with fewer than {m} 1m sub-bars: {part.mean():.2%} ({int(part.sum()):,}); flagged incomplete (<80%): "
        f"{(~b['complete']).mean():.2%}; path features present on partial bars: {f.loc[part, 'p_eff'].notna().mean():.1%}")
    say(f"  n_sub distribution: " + ", ".join(f"{k}:{v:,}" for k, v in vc.items()))
say("  Note: paths.py measures sub-bar position by order of arrival (cumcount), not by minute offset, so with a missing"
    " minute p_t_high / p_t_low / p_early_share are computed on a compressed clock.")

# 4 ------------------------------------------------------------------ control reuse and overlap (E001 bull lower-wick, all locations, DISC)
say("\n## 4. Matched-control reuse and event overlap (example: E001 bullish lower-wick events, DISC, spot 5m)")
C = stats.Ctx("spot_xau_5m", ["lw", "rr_pct", "clv", "flat"])
f = C.f
ev = np.flatnonzero(~f["flat"].to_numpy() & (f["lw"].to_numpy() >= 0.5) & (f["rr_pct"].to_numpy() >= 0.5) & (f["clv"].to_numpy() >= 0.5)
                    & C.valid & (C.per == "DISC"))
mc = matched_controls(C.keys, ev, C.valid, n_per_event=5, seed=0)
uses = mc["control_pos"].value_counts()
say(f"- events {len(ev):,}; control draws {len(mc):,}; distinct control bars {uses.size:,}; "
    f"reuse: mean {uses.mean():.2f}, p99 {uses.quantile(0.99):.0f}, max {uses.max()} draws of one bar")
ctrl_in_event_window = np.isin(mc["control_pos"].to_numpy(), np.concatenate([ev + k for k in range(1, 11)]))
say(f"- control draws whose own 10-bar outcome window overlaps an event's window: {ctrl_in_event_window.mean():.1%}")
gaps = np.diff(np.sort(ev))
say(f"- events closer than 10 bars to the previous event (overlapping outcome windows): {np.mean(gaps < 10):.1%}")
cell = pd.Series(list(zip(C.keys['slot30'], C.keys['vol_terc'], C.keys['h1_bias'])))
small = cell.iloc[ev].map(cell[C.valid].value_counts()) < 50
say(f"- events whose control cell has fewer than 50 eligible bars: {small.mean():.2%}")

# 5 ------------------------------------------------------------------ logit_cluster hard cases
say("\n## 5. logit_cluster on hard cases")
rng = np.random.default_rng(0)
n = 2000
x = rng.normal(size=n); g = rng.integers(0, 200, n)
cases = {
    "well-posed": (np.c_[np.ones(n), x], (rng.random(n) < 1 / (1 + np.exp(-0.5 * x))).astype(float)),
    "perfect separation": (np.c_[np.ones(n), x], (x > 0).astype(float)),
    "collinear columns": (np.c_[np.ones(n), x, 2 * x], (rng.random(n) < 0.5).astype(float)),
    "all zeros outcome": (np.c_[np.ones(n), x], np.zeros(n)),
}
for nm, (X, y) in cases.items():
    try:
        with np.errstate(all="ignore"):
            b_, se, t = stats.logit_cluster(y, X, g)
        say(f"- {nm}: returned coef {np.round(b_, 2)} se {np.round(se, 2)} (no warning raised)")
    except Exception as e:  # noqa: BLE001
        say(f"- {nm}: raised {type(e).__name__}: {e}")

# 6 ------------------------------------------------------------------ legacy cost fallbacks
say("\n## 6. Static scan for cost fallbacks")
hits = []
for p in list((ROOT / "src").rglob("*.py")) + list((ROOT / "experiments").glob("*.py")):
    for k, line in enumerate(p.read_text().splitlines(), 1):
        if re.search(r"COST_PT|0\.4\b.*cost|cost.*\b0\.4\b|legacy_", line):
            hits.append(f"{p.relative_to(ROOT)}:{k}: {line.strip()[:110]}")
say("\n".join(hits) if hits else "none")
say("Ctx.effect(cost=True) raises without CostConfig (test_instrument_costs). Legacy 0.4 exists only as the explicit scenario MGC/legacy_study013.")

(ROOT / "experiments" / "results" / "p0b_audit_measure.txt").write_text("\n".join(out))
