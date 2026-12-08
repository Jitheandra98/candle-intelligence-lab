"""Forward-holdout seal + integrity validator (Milestone 6). The ONLY code allowed to open files in forward_holdout/.

Integrity checks only. It never computes returns, ranges, volatility, candle features, event or pattern counts, or
any performance statistic. Every run is appended to forward_holdout/FORWARD_HOLDOUT_ACCESS_LOG.md.

Usage (after the cutoff has passed and a raw vendor export exists):
  python holdout_tools/holdout_seal.py seal --file <export.csv> --instrument GC|MGC --contract <symbol, e.g. COMEX:GCG2027>
         --source "<vendor / tool>" --ts-col <column> --ts-kind unix_s|iso_offset|naive_local --tz <IANA tz if naive>
  python holdout_tools/holdout_seal.py verify      # recompute every hash in the manifest
  python holdout_tools/holdout_seal.py status
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ci.holdout_guard import HOLDOUT_CUTOFF_UTC, HOLDOUT_DIR  # noqa: E402

MANIFEST = HOLDOUT_DIR / "FORWARD_HOLDOUT_MANIFEST.json"
LOG = HOLDOUT_DIR / "FORWARD_HOLDOUT_ACCESS_LOG.md"
RAW = HOLDOUT_DIR / "raw"
OHLC = ["open", "high", "low", "close"]
TOOL_VERSION = "holdout_seal v1 (code v0.3.3)"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(action: str, detail: str, opened_values: bool):
    with open(LOG, "a") as f:
        f.write(f"| {now_utc()} | {TOOL_VERSION} | {action} | {detail} | "
                f"{'integrity fields only' if opened_values else 'no file contents read'} |\n")


def to_utc(raw: pd.DataFrame, ts_col: str, kind: str, tz: str | None) -> pd.DatetimeIndex:
    s = raw[ts_col]
    if kind == "unix_s":
        return pd.DatetimeIndex(pd.to_datetime(s.astype("int64"), unit="s", utc=True))
    if kind == "iso_offset":
        return pd.DatetimeIndex(pd.to_datetime(s, utc=True))
    if kind == "naive_local":
        if not tz:
            raise ValueError("naive_local timestamps need --tz")
        # ambiguous / non-existent local times raise: they are reported, never guessed
        return pd.DatetimeIndex(pd.to_datetime(s)).tz_localize(tz, ambiguous="raise", nonexistent="raise").tz_convert("UTC")
    raise ValueError(kind)


def validate(path: Path, ts_col: str, kind: str, tz: str | None) -> dict:
    """Integrity-only checks. Returns counts and booleans; no market statistic is computed."""
    out: dict = {"file": path.name}
    try:
        raw = pd.read_csv(path)
    except Exception as e:                                       # noqa: BLE001
        return {**out, "readable": False, "error": repr(e)}
    cols = [c.lower() for c in raw.columns]
    raw.columns = cols
    out["readable"] = True
    out["columns"] = cols
    missing = [c for c in [ts_col.lower(), *OHLC] if c not in cols]
    out["schema_ok"] = not missing
    out["schema_missing"] = missing
    out["rows_total"] = int(len(raw))
    if missing:
        return out
    try:
        ts = to_utc(raw, ts_col.lower(), kind, tz)
        out["timestamps_parsed"] = True
    except Exception as e:                                       # noqa: BLE001
        return {**out, "timestamps_parsed": False, "error": repr(e)}
    elig = ts >= HOLDOUT_CUTOFF_UTC                                # bar OPEN time >= cutoff; earlier opens excluded
    out["rows_before_cutoff_excluded"] = int((~elig).sum())
    out["rows_eligible"] = int(elig.sum())
    out["holdout_available"] = bool(elig.any())
    e_ts = ts[elig]
    num = raw.loc[elig, OHLC].apply(pd.to_numeric, errors="coerce")
    out["duplicate_timestamps_eligible"] = int(e_ts.duplicated().sum())
    out["non_monotonic_steps_eligible"] = int((np.diff(e_ts.asi8) < 0).sum()) if len(e_ts) > 1 else 0
    out["off_minute_grid_eligible"] = int(((e_ts.second != 0) | (e_ts.microsecond != 0)).sum())
    out["nonnumeric_or_nan_ohlc_eligible"] = int(num.isna().any(axis=1).sum())
    o, h, l, c = (num[k].to_numpy() for k in OHLC)
    with np.errstate(invalid="ignore"):
        bad = (h < np.maximum.reduce([o, c, l])) | (l > np.minimum.reduce([o, c, h])) | (np.minimum.reduce([o, h, l, c]) <= 0)
    out["invalid_ohlc_relationship_eligible"] = int(np.nansum(bad))
    if "volume" in cols:
        v = pd.to_numeric(raw.loc[elig, "volume"], errors="coerce")
        out["volume_nan_eligible"] = int(v.isna().sum())
        out["volume_negative_eligible"] = int((v < 0).sum())
    else:
        out["volume_column"] = False
    if len(e_ts):
        u = e_ts.unique().sort_values()
        span = int((u[-1] - u[0]) / pd.Timedelta(minutes=1)) + 1
        out["first_eligible_open_utc"] = u[0].strftime("%Y-%m-%dT%H:%M:%SZ")
        out["last_eligible_open_utc"] = u[-1].strftime("%Y-%m-%dT%H:%M:%SZ")
        out["clock_minutes_in_span"] = span
        out["minutes_absent_in_span"] = span - len(u)   # includes scheduled closes; NOT classified as no-trade
    return out


def manifest() -> dict:
    return json.loads(MANIFEST.read_text())


def write_manifest(m: dict):
    if MANIFEST.exists():
        MANIFEST.chmod(0o644)
    MANIFEST.write_text(json.dumps(m, indent=2) + "\n")
    MANIFEST.chmod(0o444)


def cmd_seal(a):
    if datetime.now(timezone.utc) < HOLDOUT_CUTOFF_UTC.to_pydatetime():
        sys.exit(f"refused: the cutoff {HOLDOUT_CUTOFF_UTC} has not passed; no eligible bar can exist yet")
    src = Path(a.file).resolve()
    if HOLDOUT_DIR in src.parents:
        sys.exit("refused: source must be the vendor export outside forward_holdout/")
    m = manifest()
    RAW.chmod(0o755)
    dst = RAW / f"{a.instrument}__{a.contract.replace(':', '_')}__{src.name}"
    if dst.exists():
        sys.exit(f"refused: {dst.name} already sealed; raw files are never overwritten")
    shutil.copy2(src, dst)                                       # byte-for-byte; no stitching / repair / resampling
    h_src, h_dst = sha256(src), sha256(dst)
    if h_src != h_dst:
        dst.unlink()
        sys.exit("refused: copy hash mismatch")
    dst.chmod(0o444)
    v = validate(dst, a.ts_col, a.ts_kind, a.tz)
    entry = dict(file=dst.name, instrument=a.instrument, contract=a.contract, source=a.source,
                 source_timezone=a.tz or ("UTC (unix seconds)" if a.ts_kind == "unix_s" else "offset in each timestamp"),
                 timestamp_column=a.ts_col, timestamp_kind=a.ts_kind, timestamp_convention="bar OPEN time",
                 utc_conversion=f"{a.ts_kind} -> UTC via pandas; ambiguous/non-existent local times raise",
                 export_timestamp_utc=a.export_time or "not recorded by vendor", sealed_at_utc=now_utc(),
                 size_bytes=dst.stat().st_size, rows_total=v.get("rows_total"), sha256=h_dst, validation=v)
    m["files"].append(entry)
    ok = all([v.get("readable"), v.get("schema_ok"), v.get("timestamps_parsed")])
    m["status"] = "SEALED_NOT_ANALYZED" if any(f["validation"].get("holdout_available") for f in m["files"]) else "EXPORTED_NO_ELIGIBLE_DATA"
    m["last_change_utc"] = now_utc()
    write_manifest(m)
    RAW.chmod(0o555)
    log("seal", f"{dst.name} sha256 {h_dst[:16]}... validation {'ok' if ok else 'FAILED'}", True)
    print(json.dumps({k: v[k] for k in v if k != "columns"}, indent=2))


def cmd_verify(a):
    m = manifest()
    bad = [f["file"] for f in m["files"] if sha256(RAW / f["file"]) != f["sha256"]]
    log("verify", f"{len(m['files'])} file(s), mismatches: {bad or 'none'}", False)
    print("files", len(m["files"]), "mismatches", bad or "none")
    sys.exit(1 if bad else 0)


def cmd_status(a):
    m = manifest()
    print(m["status"], "| files:", len(m["files"]), "| cutoff:", m["cutoff_utc"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seal")
    for k in ("--file", "--instrument", "--contract", "--source", "--ts-col", "--ts-kind"):
        s.add_argument(k, required=True)
    s.add_argument("--tz")
    s.add_argument("--export-time")
    sub.add_parser("verify")
    sub.add_parser("status")
    a = ap.parse_args()
    if getattr(a, "instrument", None) not in (None, "GC", "MGC"):
        sys.exit("instrument must be GC or MGC (kept separate, never interchangeable)")
    {"seal": cmd_seal, "verify": cmd_verify, "status": cmd_status}[a.cmd](a)
