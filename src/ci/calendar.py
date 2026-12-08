"""Versioned trading calendars and higher-timeframe (HTF) completeness classification (P0b, reviewed design).

CALENDARS (instrument-specific, never interchangeable):
  CME_METALS  "cme_metals_rules_v1" for GC / MGC. Regular trading day (on our 18:00-anchored clock): previous day
              18:00 -> 17:00 New York time, Monday-Friday; daily maintenance 17:00-18:00; weekend closed.
              Closed trading days: New Year's Day, Good Friday, Christmas (observed dates).
              Early halt 13:30 ET: MLK Day, Presidents Day, Memorial Day, Juneteenth (from 2022), Independence Day,
              Labor Day, Thanksgiving. Early close 13:45 ET: day after Thanksgiving, Dec 24, Dec 31 (weekdays).
  XAUUSD_CFD  "fx_spot_xau_v2": continuous weekday session 18:00 -> 18:00 (the HistData spot feed prints bars
              during CME's 17:00-18:00 break; v1 assumed the CME break and mislabelled 3.8 % of spot hours on 877
              ordinary weekdays as unknown_calendar - see experiments/results/calendar_validation.txt). Holiday hours
              are broker-specific, so holiday dates are `unknown_calendar`, never holiday_short.

KNOWN CONTRADICTION (v1 CME rules vs data): on all 22 US-holiday trading days in the GC file, trades print after the
assumed 13:30 ET early halt, so those hours classify as unknown_calendar. The true halt time is probably later
(13:30 Central = 14:30 ET?) but it is NOT changed by guess: it needs CME's published holiday notices.

v2 (FROZEN 2026-12-02, reviewer ruling): every date that the v1 holiday rules would treat as closed / early-halt /
early-close is classified `unknown` for GC/MGC: hours are NOT asserted until checked against CME's product-specific
COMEX Gold holiday notices (source URL, publication date, effective date, timezone, SHA-256). The v1 rule table is
kept only to identify WHICH dates are holiday-affected. Regular weekday sessions are unchanged.

PROVENANCE AND STATUS: the CME rules above are Claude's statement of CME's usual holiday pattern. They have NOT been
checked against CME's published per-year holiday notices. Treat as v1, unverified. The classification only LABELS
incomplete HTF bars (holiday_short / maintenance_short / data_hole / unknown_calendar); which bars are excluded does
not depend on it, because only `complete` HTF bars are ever used.

HTF statuses: complete | holiday_short | maintenance_short | data_hole | unknown_calendar
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from functools import lru_cache

import numpy as np
import pandas as pd

CALENDAR_VERSIONS = {"GC": "cme_metals_rules_v2", "MGC": "cme_metals_rules_v2", "XAUUSD_CFD": "fx_spot_xau_v2"}
HOLIDAY_POLICY = "unknown"     # reviewed ruling: holiday hours stay unknown_calendar until verified against official CME notices
SPOT_CLOSE_MTD = 24 * 60          # spot: continuous weekday session 18:00 -> 18:00 (no 17:00-18:00 break)
EARLY_HALT_MTD = 19 * 60 + 30          # 13:30 local = minutes since 18:00 of the previous day
EARLY_CLOSE_MTD = 19 * 60 + 45         # 13:45
REGULAR_CLOSE_MTD = 23 * 60            # 17:00


def _nth_weekday(year, month, weekday, n):
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _last_weekday(year, month, weekday):
    d = dt.date(year, month + 1, 1) - dt.timedelta(days=1) if month < 12 else dt.date(year, 12, 31)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def _easter(year):
    a = year % 19; b, c = divmod(year, 100); d, e = divmod(b, 4); f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = divmod(c, 4); l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451; month = (h + l - 7 * m + 114) // 31; day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(year, month, day)


def _observed(d):
    return d + dt.timedelta(days=1) if d.weekday() == 6 else (d - dt.timedelta(days=1) if d.weekday() == 5 else d)


@lru_cache(maxsize=64)
def cme_holidays(year: int) -> dict[dt.date, str]:
    """date -> kind ('closed' | 'early_halt' | 'early_close') for trading days (our clock) in `year`."""
    out: dict[dt.date, str] = {}
    for d in (_observed(dt.date(year, 1, 1)), _easter(year) - dt.timedelta(days=2), _observed(dt.date(year, 12, 25))):
        out[d] = "closed"
    halts = [_nth_weekday(year, 1, 0, 3), _nth_weekday(year, 2, 0, 3), _last_weekday(year, 5, 0),
             _observed(dt.date(year, 7, 4)), _nth_weekday(year, 9, 0, 1), _nth_weekday(year, 11, 3, 4)]
    if year >= 2022:
        halts.append(_observed(dt.date(year, 6, 19)))
    for d in halts:
        out.setdefault(d, "early_halt")
    for d in (_nth_weekday(year, 11, 3, 4) + dt.timedelta(days=1), dt.date(year, 12, 24), dt.date(year, 12, 31)):
        if d.weekday() < 5:
            out.setdefault(d, "early_close")
    return out


def session_for(instrument: str, tday: dt.date) -> dict:
    """Scheduled session of one trading day on the 18:00-anchored clock: open/close in minutes since 18:00.
    kind: regular | early_halt | early_close | closed | weekend | unknown (spot holidays)."""
    if instrument not in CALENDAR_VERSIONS:
        raise ValueError(f"no calendar for {instrument!r}")
    if tday.weekday() >= 5:
        return dict(kind="weekend", open=0, close=0)
    hol = cme_holidays(tday.year).get(tday)
    if hol and instrument in ("GC", "MGC") and HOLIDAY_POLICY == "unknown":
        return dict(kind="unknown", open=0, close=REGULAR_CLOSE_MTD, holiday_rule_v1=hol)
    if instrument == "XAUUSD_CFD":
        return dict(kind="unknown", open=0, close=SPOT_CLOSE_MTD) if hol else dict(kind="regular", open=0, close=SPOT_CLOSE_MTD)
    if hol == "closed":
        return dict(kind="closed", open=0, close=0)
    if hol == "early_halt":
        return dict(kind="early_halt", open=0, close=EARLY_HALT_MTD)
    if hol == "early_close":
        return dict(kind="early_close", open=0, close=EARLY_CLOSE_MTD)
    return dict(kind="regular", open=0, close=REGULAR_CLOSE_MTD)


def scheduled_sessions(instrument: str, start: dt.date, end: dt.date) -> list[dt.date]:
    """Trading days with a scheduled session (for block bootstraps over consecutive exchange sessions)."""
    days = pd.date_range(start, end, freq="D").date
    return [d for d in days if session_for(instrument, d)["kind"] in ("regular", "early_halt", "early_close", "unknown")]


def calendar_hash(instrument: str, start_year=2010, end_year=2027) -> str:
    rows = {str(y): {str(k): v for k, v in sorted(cme_holidays(y).items())} for y in range(start_year, end_year + 1)}
    blob = json.dumps({"version": CALENDAR_VERSIONS[instrument], "instrument": instrument, "holidays": rows,
                       "holiday_policy": HOLIDAY_POLICY, "spot_close_mtd": SPOT_CLOSE_MTD,
                       "close_mtd": [REGULAR_CLOSE_MTD, EARLY_HALT_MTD, EARLY_CLOSE_MTD]}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def classify_htf(bars: pd.DataFrame, minutes: int, instrument: str | None) -> pd.DataFrame:
    """One row per (tday, HTF bin, UTC offset) group of base bars with its status.

    Timestamp-set check: within a group every base bar has a distinct slot (data.finish flags any duplicated
    (tday, slot) as dst_dup and incomplete), so 'every EXPECTED slot is present and complete' is decided by comparing
    the set of present complete slots with the set of expected slots of the window inside the scheduled session."""
    base_min = int(bars["minutes"].iloc[0])
    if minutes % base_min:
        raise ValueError("HTF minutes must be a multiple of the base bar length")
    tday = pd.DatetimeIndex(bars["tday"].to_numpy().astype("datetime64[ns]")).date
    mtd = bars["mtd"].to_numpy()
    k = mtd // minutes
    from .data import utc_offset_minutes
    off = utc_offset_minutes(bars.index)
    comp = bars["complete"].to_numpy() if "complete" in bars.columns else np.ones(len(bars), bool)
    df = pd.DataFrame({"tday": tday, "k": k, "off": off, "slot": mtd // base_min, "ok": comp})
    rows = []
    for (d, kk, of), g in df.groupby(["tday", "k", "off"], sort=True):
        ws, we = kk * minutes, kk * minutes + minutes
        if instrument is None:
            o_, c_, kind = 0, REGULAR_CLOSE_MTD, "none"
        else:
            s = session_for(instrument, d); o_, c_, kind = s["open"], s["close"], s["kind"]
        exp_lo, exp_hi = max(ws, o_), min(we, c_)
        expected = set(range(exp_lo // base_min, exp_hi // base_min)) if exp_hi > exp_lo else set()
        present = set(g["slot"]); present_ok = set(g.loc[g["ok"], "slot"])
        outside = present - expected
        full = minutes // base_min
        if kind in ("weekend", "closed") or (outside and instrument is not None) or kind == "unknown":
            status = "unknown_calendar"
        elif len(expected) < full:
            status = "maintenance_short" if we > REGULAR_CLOSE_MTD and c_ == REGULAR_CLOSE_MTD else "holiday_short"
        elif expected <= present_ok and not (present - present_ok) and not outside:
            status = "complete"
        else:
            status = "data_hole"
        rows.append((d, kk, of, len(expected), len(present), len(present_ok), sorted(expected - present_ok)[:5], status))
    return pd.DataFrame(rows, columns=["tday", "k", "off", "n_expected", "n_present", "n_present_complete",
                                       "missing_slots_head", "status"])
