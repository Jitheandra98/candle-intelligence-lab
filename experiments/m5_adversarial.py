"""M5 adversarial checks on everything that passed DISCOVERY + CONFIRMATION (PREREGISTRATION.md item 4).

Directional candidate: E006 'simple break' (attempt bar closes beyond a level -> continuation over 10 bars).
Magnitude candidates: E009 NR7 -> smaller future range; E003 fast candles -> larger future range.
Checks: costs (x1, x2), one-bar-late entry, every year, sessions, level groups, best year removed,
other datasets (spot 15m, GC 5m with volume, silver 5m) and the clean forward GC window (after 2026-09-24).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ci import stats  # noqa: E402

import os  # noqa: E402
OUT = Path(os.environ.get("CI_RESULTS_DIR", Path(__file__).resolve().parent / "results")); OUT.mkdir(parents=True, exist_ok=True)
from ci.costs import CostConfig  # noqa: E402
# phase-1 assumptions, made explicit (Priority-0 D)
COST = {"spot_xau_5m": CostConfig("MGC", "legacy_study013", "spot_xau_5m", proxy=True).points,
        "spot_xau_15m": CostConfig("MGC", "legacy_study013", "spot_xau_15m", proxy=True).points,
        "gc_5m": CostConfig("MGC", "legacy_study013", "gc_5m", proxy=True).points,
        "spot_xag_5m": CostConfig("XAGUSD_CFD", "legacy_m5", "spot_xag_5m").points}
GROUP = {"pdh": "day_week", "pdl": "day_week", "pwh": "day_week", "pwl": "day_week", "asia_h": "session",
         "asia_l": "session", "london_h": "session", "london_l": "session", "ny_h": "session", "ny_l": "session",
         "swing_ext_h": "swing", "swing_ext_l": "swing"}
pd.set_option("display.width", 260)
lines = []


def say(s):
    print(s); lines.append(s)


def by(mask_fn, C, pos, s, oc="fwd_10"):
    """Effect vs matched controls for a subset of events (all periods pooled)."""
    m = mask_fn(pos)
    if m.sum() < 50:
        return dict(n=int(m.sum()), effect=np.nan, t=np.nan)
    p, ss = pos[m], s[m]
    mc = stats.matched_controls(C.keys, pos, C.valid, seed=3)
    mc = mc[np.isin(mc["event_pos"], p)]
    smap = pd.Series(ss, index=p); smap = smap[~smap.index.duplicated()]
    cy = pd.Series(stats.signed(C.o, oc, mc["control_pos"].to_numpy(), smap.loc[mc["event_pos"]].to_numpy())).groupby(mc["event_pos"].to_numpy()).mean()
    d = stats.signed(C.o, oc, p, ss) - cy.reindex(p).to_numpy()
    ok = np.isfinite(d)
    r = stats.mean_t(d[ok], C.tday[p][ok])
    return dict(n=r["n"], effect=r["mean"], t=r["t"])


for DS in ("spot_xau_5m", "spot_xau_15m", "gc_5m", "spot_xag_5m"):
    C = stats.Ctx(DS, ["session", "nr7", "flat", "dir", "rr_pct"])
    b = C.b
    o_, c_ = b["open"].to_numpy(), b["close"].to_numpy()
    A = C.atr
    yr = pd.DatetimeIndex(C.tday.astype("datetime64[ns]")).year.to_numpy()
    ev = pd.read_parquet(stats.P / "events" / DS / "level_attempts.parquet")
    ev = ev[(ev["resolution"] != "wick_sweep") & ~ev["open_beyond"]]
    say(f"\n################ {DS}")
    for side, sg in (("up", 1.0), ("down", -1.0)):
        pos = ev.loc[ev["side"] == side, "pos_attempt"].to_numpy()
        pos = np.unique(pos[C.valid[pos]])
        s = np.full(len(pos), sg)
        grp = ev.loc[ev["side"] == side].drop_duplicates("pos_attempt").set_index("pos_attempt")["ref"].map(GROUP)
        y = stats.signed(C.o, "fwd_10", pos, s)
        cost = COST[DS] / A[pos]
        e_all = C.effect(pos, s, "fwd_10", periods=tuple(sorted(set(C.per[pos]))))
        say(f"-- break continuation, {side} side: n={len(pos)}")
        say(e_all[["period", "n", "event_mean", "control_mean", "effect", "t"]].round(4).to_string())
        for p in sorted(set(C.per[pos])):
            m = C.per[pos] == p
            say(f"   {p}: event mean {np.nanmean(y[m]):+.4f} ATR | net of cost {np.nanmean(y[m] - cost[m]):+.4f} | net of 2x cost {np.nanmean(y[m] - 2 * cost[m]):+.4f} | median cost {np.median(cost[m]):.3f} ATR")
        # one bar late: enter at the open of t+2, exit at the close of t+11
        i2, i11 = pos + 2, pos + 11
        okd = i11 < C.n
        late = np.full(len(pos), np.nan)
        late[okd] = (c_[i11[okd]] - o_[i2[okd]]) / A[pos[okd]] * sg
        say(f"   one-bar-late raw event mean {np.nanmean(late):+.4f} ATR vs on-time {np.nanmean(y):+.4f}")
        yrs = sorted(set(yr[pos]))
        eff_y = {y_: by(lambda p, y_=y_: yr[p] == y_, C, pos, s)["effect"] for y_ in yrs}
        pos_years = sum(1 for v in eff_y.values() if v > 0)
        say(f"   effect by year: " + " ".join(f"{k}:{v:+.2f}" for k, v in eff_y.items()) + f"  -> positive {pos_years}/{len(yrs)}")
        best = max(eff_y, key=lambda k: eff_y[k])
        r = by(lambda p: yr[p] != best, C, pos, s)
        say(f"   without best year {best}: effect {r['effect']:+.4f} t {r['t']:+.2f}")
        for ses in ("asia", "london", "ny", ""):
            r = by(lambda p, ses=ses: C.f["session"].to_numpy()[p] == ses, C, pos, s)
            say(f"   session {ses or 'other'}: n {r['n']} effect {r['effect']:+.4f} t {r['t']:+.2f}")
        for g in ("day_week", "session", "swing"):
            gm = grp.reindex(pos).to_numpy() == g
            r = by(lambda p, gm=gm: np.isin(p, pos[gm]), C, pos, s)
            say(f"   level group {g}: n {r['n']} effect {r['effect']:+.4f} t {r['t']:+.2f}")
        if DS == "gc_5m":
            fw = C.tday[pos] >= np.datetime64("2026-09-25")
            r = by(lambda p: C.tday[p] >= np.datetime64("2026-09-25"), C, pos, s)
            say(f"   CLEAN FORWARD (after 2026-09-24): n {int(fw.sum())} effect {r['effect']:+.4f} t {r['t']:+.2f} raw {np.nanmean(y[fw]):+.4f} net {np.nanmean((y - cost)[fw]):+.4f}")
    # magnitude candidates
    nr7 = np.flatnonzero(C.f["nr7"].to_numpy() & ~C.f["flat"].to_numpy() & C.valid)
    fast = np.flatnonzero((C.f["rr_pct"].to_numpy() >= 0.9) & (C.f["dir"].to_numpy() != 0) & C.valid)
    for nm, pos in (("NR7 -> frange_10", nr7), ("fast candle (rr_pct>=0.9) -> frange_10", fast)):
        s = np.ones(len(pos))
        yrs = sorted(set(yr[pos]))
        eff_y = {y_: by(lambda p, y_=y_: yr[p] == y_, C, pos, s, "frange_10")["effect"] for y_ in yrs}
        r = by(lambda p: np.ones(len(p), bool), C, pos, s, "frange_10")
        say(f"-- {nm}: pooled effect {r['effect']:+.4f} t {r['t']:+.2f}; years with the pre-registered sign "
            f"{sum(1 for v in eff_y.values() if (v < 0 if 'NR7' in nm else v > 0))}/{len(yrs)}")

(OUT / "m5_adversarial.txt").write_text("\n".join(lines))
