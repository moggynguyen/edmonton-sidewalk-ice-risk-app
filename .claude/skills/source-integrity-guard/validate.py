#!/usr/bin/env python
"""source-integrity-guard — validates the workspace's data sources.

Checks (see SKILL.md):
  1. Row count vs a live count(*) on the same Socrata API (catches silent
     truncation — has happened twice: weather at 200K, rooflines at 235K).
  2. Forecast XML completeness: >= 12 periods, each with a temperature and
     condition text; staleness warning if issued > 36h ago.
  3. Null rates on the columns the workspace depends on, against thresholds
     set from documented-normal levels.
  4. Staging/promotion: with --promote-staged, files in _staging/ that pass
     replace the live file (manifest updated); files that fail are renamed
     *.rejected and the last known-good file is left untouched.

Usage:
  python validate.py                      # audit live files in Knowledge/Dataset
  python validate.py --dir <path>         # audit files in another directory
  python validate.py --promote-staged     # validate staged fetches, promote passes

Exit codes: 0 = all checks pass (warnings allowed); 1 = any FAIL; 2 = error.
"""
import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import pandas as pd
import requests

CHUNK_ROWS = 200_000
SODA = "https://data.edmonton.ca/resource/{}.json"
FORECAST_FILE = "forecast_edmonton_citypage.xml"
FORECAST_MIN_PERIODS = 12
FORECAST_STALE_HOURS = 36

# Null-rate limits = documented-normal (Knowledge/data-dictionary.md) + margin.
SPECS = {
    "snow_on_walk_complaints.csv": dict(
        dataset="9i6v-cqzn", where=None, count_tolerance=0.01,
        null_limits={"date_created": 0.02,      # normal 0.0%
                     "neighbourhood": 0.10}),   # normal 2.3%
    "weather_hourly.csv": dict(
        dataset="ib2b-3mi4", where=None, count_tolerance=0.01,
        null_limits={"temperature_degrees_c": 0.20}),  # raw 13-station file
    "weather_edmonton_intl_a.csv": dict(
        dataset="ib2b-3mi4", where="station_climate_identifier='3012216'",
        count_tolerance=0.02,                   # live source accrues ~24 rows/day
        null_limits={"temperature_degrees_c": 0.15,    # normal 3.7%
                     "date_and_time": 0.01}),
    "rooflines.csv": dict(
        dataset="jpxi-a9a5", where=None, count_tolerance=0.001,  # static
        null_limits={"building_height": 0.02,  # normal 0.0%
                     "area": 0.02}),            # normal 0.0%
    "neighbourhood_boundaries.csv": dict(
        dataset="65fr-66s6", where=None, count_tolerance=0.02,
        null_limits={"name": 0.01,
                     "neighbourhood_number": 0.01}),
}


def norm(name):
    """Normalize a header so 'Building Height' == 'building_height'."""
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def live_count(dataset, where):
    params = {"$select": "count(*)"}
    if where:
        params["$where"] = where
    r = requests.get(SODA.format(dataset), params=params, timeout=60)
    r.raise_for_status()
    # Key name varies by Socrata backend: "count" on some datasets,
    # "count_1" on others — take the single aggregate value either way.
    row = r.json()[0]
    return int(next(iter(row.values())))


def check_csv(path, spec, results):
    fname = os.path.basename(path)

    # Resolve the columns we need from whatever header style the file has
    # (SODA snake_case vs full-export display names).
    header = pd.read_csv(path, nrows=0)
    by_norm = {norm(c): c for c in header.columns}
    colmap = {}
    for want in spec["null_limits"]:
        actual = by_norm.get(norm(want))
        if actual is None:
            results.append((fname, "FAIL", "column-present",
                            f"required column '{want}' not found in header"))
        else:
            colmap[want] = actual
    usecols = list(colmap.values())

    rows = 0
    nulls = {w: 0 for w in colmap}
    for chunk in pd.read_csv(path, usecols=usecols or None, dtype=str,
                             chunksize=CHUNK_ROWS):
        rows += len(chunk)
        for want, actual in colmap.items():
            nulls[want] += int(chunk[actual].isna().sum())

    # 1. Row count vs live count(*)
    try:
        live = live_count(spec["dataset"], spec["where"])
        tol = spec["count_tolerance"]
        if rows < live * (1 - tol) or rows > live * (1 + tol):
            results.append((fname, "FAIL", "row-count",
                            f"local {rows:,} vs live count(*) {live:,} "
                            f"(beyond ±{tol:.1%}) — silent truncation or "
                            f"over-fetch; do not use this file"))
        else:
            results.append((fname, "PASS", "row-count",
                            f"local {rows:,} vs live {live:,} (±{tol:.1%})"))
    except Exception as e:
        results.append((fname, "WARN", "row-count",
                        f"live count(*) unavailable ({e}); count not verified"))

    # 3. Null rates vs documented-normal thresholds
    for want, limit in spec["null_limits"].items():
        if want not in colmap:
            continue
        rate = nulls[want] / rows if rows else 1.0
        if rate > limit:
            results.append((fname, "FAIL", f"null-rate:{want}",
                            f"{rate:.1%} null exceeds limit {limit:.0%} "
                            f"(documented normal is well below this)"))
        else:
            results.append((fname, "PASS", f"null-rate:{want}",
                            f"{rate:.2%} null (limit {limit:.0%})"))
    return rows


def check_forecast(path, results):
    fname = os.path.basename(path)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        results.append((fname, "FAIL", "xml-parse", f"unparseable XML: {e}"))
        return 0

    periods = root.findall("forecastGroup/forecast")
    if len(periods) < FORECAST_MIN_PERIODS:
        results.append((fname, "FAIL", "period-count",
                        f"only {len(periods)} forecast periods present "
                        f"(need >= {FORECAST_MIN_PERIODS}) — incomplete snapshot"))
    else:
        results.append((fname, "PASS", "period-count",
                        f"{len(periods)} periods present"))

    bad = []
    for fc in periods:
        pname = fc.findtext("period") or "?"
        temp = fc.findtext(".//temperatures/temperature")
        cond = fc.findtext("abbreviatedForecast/textSummary")
        if temp is None or str(temp).strip() == "" or not (cond or "").strip():
            bad.append(pname)
    if bad:
        results.append((fname, "FAIL", "period-fields",
                        f"periods missing temperature/condition: {bad}"))
    elif periods:
        results.append((fname, "PASS", "period-fields",
                        "every period has temperature + condition text"))

    ts = root.findtext("forecastGroup/dateTime[@zone='UTC']/timeStamp")
    if ts:
        issued = datetime.strptime(ts, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
        age_h = (datetime.now(timezone.utc) - issued).total_seconds() / 3600
        if age_h > FORECAST_STALE_HOURS:
            results.append((fname, "WARN", "staleness",
                            f"issued {age_h:.0f}h ago (> {FORECAST_STALE_HOURS}h) — "
                            f"downstream output must show this fetch date"))
        else:
            results.append((fname, "PASS", "staleness",
                            f"issued {age_h:.1f}h ago"))
    else:
        results.append((fname, "WARN", "staleness", "no UTC timeStamp found"))
    return len(periods)


def load_manifest(dataset_dir):
    p = os.path.join(dataset_dir, "manifest.json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return {}


def save_manifest(dataset_dir, manifest):
    with open(os.path.join(dataset_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)


def validate_dir(target_dir, results):
    """Validate every known file present in target_dir. Returns {file: rows}."""
    rows_by_file = {}
    for fname, spec in SPECS.items():
        path = os.path.join(target_dir, fname)
        if os.path.exists(path):
            rows_by_file[fname] = check_csv(path, spec, results)
        else:
            results.append((fname, "SKIP", "-", "not present in target dir"))
    fpath = os.path.join(target_dir, FORECAST_FILE)
    if os.path.exists(fpath):
        rows_by_file[FORECAST_FILE] = check_forecast(fpath, results)
    else:
        results.append((FORECAST_FILE, "SKIP", "-", "not present in target dir"))
    return rows_by_file


def report(results):
    width = max(len(f) for f, *_ in results) if results else 10
    fails = 0
    for fname, status, check, detail in results:
        if status == "FAIL":
            fails += 1
        print(f"[{status:<4}] {fname:<{width}}  {check:<22} {detail}")
    print()
    n_fail = sum(1 for r in results if r[1] == "FAIL")
    n_warn = sum(1 for r in results if r[1] == "WARN")
    n_pass = sum(1 for r in results if r[1] == "PASS")
    verdict = "FAILED" if n_fail else "PASSED"
    print(f"source-integrity-guard: {verdict} — "
          f"{n_pass} pass, {n_fail} fail, {n_warn} warn")
    return 1 if n_fail else 0


def main():
    ap = argparse.ArgumentParser(description="source-integrity-guard")
    ap.add_argument("--dir", default=os.path.join("Knowledge", "Dataset"),
                    help="directory of files to validate")
    ap.add_argument("--promote-staged", action="store_true",
                    help="validate files in <dir>/_staging; promote passes, "
                         "reject failures (last known-good preserved)")
    args = ap.parse_args()

    results = []
    if args.promote_staged:
        staging = os.path.join(args.dir, "_staging")
        if not os.path.isdir(staging):
            print(f"No staging directory at {staging}; nothing to promote.")
            return 0
        rows_by_file = validate_dir(staging, results)
        rc = report(results)
        manifest = load_manifest(args.dir)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        failed_files = {f for f, s, *_ in results if s == "FAIL"}
        for fname in list(rows_by_file):
            staged = os.path.join(staging, fname)
            if fname in failed_files:
                rejected = staged + ".rejected"
                os.replace(staged, rejected)
                print(f"REJECTED (kept last known-good): {fname} -> {rejected}")
            else:
                os.replace(staged, os.path.join(args.dir, fname))
                manifest[fname] = {"fetched_at": now, "status": "pass",
                                   "rows_or_periods": rows_by_file[fname]}
                print(f"PROMOTED: {fname} (fetched_at {now})")
        # anything else staged (no checks defined) is promoted as-is, loudly
        for other in os.listdir(staging):
            if other.endswith(".rejected"):
                continue
            src = os.path.join(staging, other)
            if os.path.isfile(src):
                os.replace(src, os.path.join(args.dir, other))
                print(f"PROMOTED WITHOUT CHECKS (none defined): {other}")
        save_manifest(args.dir, manifest)
        return rc
    else:
        rows_by_file = validate_dir(args.dir, results)
        rc = report(results)
        # Record the audit in the manifest (fetched_at from file mtime if new)
        if os.path.isdir(args.dir):
            manifest = load_manifest(args.dir)
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            statuses = {}
            for fname, status, *_ in results:
                if status == "FAIL":
                    statuses[fname] = "fail"
                elif status != "SKIP":
                    statuses.setdefault(fname, "pass")
            for fname, st in statuses.items():
                entry = manifest.get(fname, {})
                if "fetched_at" not in entry:
                    mtime = os.path.getmtime(os.path.join(args.dir, fname))
                    entry["fetched_at"] = datetime.fromtimestamp(
                        mtime, tz=timezone.utc).isoformat(timespec="seconds")
                entry["status"] = st
                entry["validated_at"] = now
                if fname in rows_by_file:
                    entry["rows_or_periods"] = rows_by_file[fname]
                manifest[fname] = entry
            save_manifest(args.dir, manifest)
        return rc


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"source-integrity-guard: execution error: {e}")
        sys.exit(2)
