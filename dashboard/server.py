"""
Edmonton Sidewalk-Ice Risk — dashboard backend (Flask).

Cache-first: on startup we load the already-built derived data
(join / density / climatology outputs in Knowledge/Dataset/derived/) and
score the demo scenario dates in memory — we do NOT recompute the heavy
pipelines every boot. /api/refresh re-fetches only the two live sources
(complaints + Edmonton INTL A weather), re-validates them through
source-integrity-guard, re-runs the affected pipelines, and rebuilds the
cache. Static sources (rooflines, boundaries) are only re-fetched on
force=true — re-running the density pipeline over unchanged rooflines would
reproduce an identical cache at ~60s cost, so it is skipped by default.

Run locally:  python dashboard/server.py   (then open http://127.0.0.1:5000)
"""
import csv
import io
import json
import os
import re
import subprocess
import sys
import traceback
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)                                   # pipelines use relative paths
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "season-confidence-guard"))

from guard import season_check, gap_confidence, day_of_winter     # noqa: E402
import risk_scorer as rs                                          # noqa: E402
import join_complaints_boundaries as joinp                        # noqa: E402
import climatology_normals as climp                               # noqa: E402
# density_proxy needs geopandas/shapely, which only the force=true refresh
# path exercises (static rooflines re-fetch) — imported lazily inside
# do_refresh() so a production deploy doesn't need the geo stack installed.

DS = os.path.join("Knowledge", "Dataset")
DERIVED = os.path.join(DS, "derived")
STAGING = os.path.join(DS, "_staging")
GUARD = os.path.join(ROOT, ".claude", "skills", "source-integrity-guard",
                     "validate.py")
BOUNDARIES_CSV = os.path.join(DS, "neighbourhood_boundaries.csv")
BOUNDARIES_GEOJSON = os.path.join(DERIVED, "boundaries.geojson")

# The demo dates the Prediction page offers, with plain labels.
SCENARIOS = [
    ("2026-02-11", "Feb 11, 2026 (busy day example)"),
    ("2026-04-07", "Apr 7, 2026 (quiet day example)"),
    ("2026-03-09", "Mar 9, 2026 (reduced-confidence example)"),
    ("2026-02-09", "Feb 9, 2026 (a day the model got wrong)"),
    ("2026-07-10", "Jul 10, 2026 (out-of-season example)"),
]
# Colour ramp low->high risk (green -> yellow -> red) and its score breaks.
SCORE_BREAKS = [0.25, 0.5, 1, 2, 4]
HIST_NORMALS_BEFORE = "2025-07-01"   # same no-lookahead convention as renders
# Below this many recorded complaints, a per-neighbourhood hour-of-day chart
# is too thin to be honest (≈ <4/hour bucket over 3 winters) — show a message.
HOURLY_MIN_TOTAL = 100

# Honesty-floor thresholds for the other per-neighbourhood charts. All derive
# from the SAME rule the hour-of-day chart above already uses: a per-
# neighbourhood chart is only trustworthy at roughly HOURLY_MIN_TOTAL / 24 ≈ 4
# complaints per bucket. Each chart's minimum = that per-bucket floor × its own
# bucket count, rounded to a clean number — so a chart with more, finer buckets
# (which LOOKS more precise) is held to a proportionally higher bar before it
# renders. This is why the weekday×hour heatmap's gate is not the same 100 as
# the hour-of-day chart: it has 7× the buckets, so it needs ~7× the data.
#   hour-of-day     24 buckets  → 100 (existing, HOURLY_MIN_TOTAL)
#   weekday×hour   168 buckets  → 700   (168 × ~4.2 ≈ 705, rounded to 700)
#   month           12 buckets  →  50   (12 × ~4.2 ≈ 50)
#   day-of-week      7 buckets  →  30   (7 × ~4.2 ≈ 29, rounded to 30)
#   winter volume    4 buckets  →  20   (4 × ~4.2 ≈ 17, rounded up to 20)
HEATMAP_MIN_TOTAL = 700
MONTH_MIN_TOTAL = 50
DOW_MIN_TOTAL = 30
SEASON_MIN_TOTAL = 20
# Handling-time (date_closed − date_created) per-neighbourhood gate: a median
# needs a reasonable sample to be stable, so a neighbourhood's typical
# resolution time is only shown once it has ≥ 30 closed complaints in the
# selected period (same honesty discipline, applied to a summary statistic).
RESOLUTION_MIN_TOTAL = 30

# Off-season anomaly override: outside Nov 1 – Apr 30 the tool normally
# declines, but if real complaint activity in the trailing 7 days is unusually
# elevated (a freak off-season snow event), surface an ALERT instead of a
# silent decline. Threshold = 20 citywide complaints in the prior 7 days.
# Rationale: off-season trailing-7-day citywide counts are normally 0–5
# (measured on May–Oct dates in the data); 20 is far above that floor and
# corresponds to a genuine snow event, not reporting noise. It never produces
# a ranking — there is no off-season historical baseline to rank against.
OFF_SEASON_ALERT_7D = 20

# Winter windows (Nov 1 – Apr 30); 2022-23 is partial (data starts 2023-01-01).
SEASON_WINDOWS = {
    "2022-23*": ("2023-01-01", "2023-04-30"),
    "2023-24": ("2023-11-01", "2024-04-30"),
    "2024-25": ("2024-11-01", "2025-04-30"),
    "2025-26": ("2025-11-01", "2026-04-30"),
}

app = Flask(__name__, static_folder=os.path.join(ROOT, "dashboard", "static"))

# module-level working data (populated by load_data, cache-first)
DATA = {}
CACHE = {}


# ---------------------------------------------------------------- helpers
def _tier(score):
    if score >= 2.0:
        return "high"
    if score >= 0.5:
        return "medium"
    return "low"


EDM_TZ = ZoneInfo("America/Edmonton")   # display tz; storage stays UTC


def _fmt_ts(iso):
    """ISO (UTC) -> friendly Mountain Time, e.g. 'Jul 11, 2026, 19:45 MDT'.
    Uses the correct MST/MDT label for that date (Edmonton observes DST)."""
    if not iso:
        return "unknown"
    try:
        dt = datetime.fromisoformat(iso).astimezone(EDM_TZ)
    except (ValueError, TypeError):
        return iso
    label = dt.tzname() or "MT"          # 'MST' or 'MDT'
    return dt.strftime("%b ") + str(dt.day) + dt.strftime(", %Y, %H:%M ") + label


def friendly_label(date_str):
    """A bare date -> 'Feb 11, 2026' for on-demand (non-scenario) picks."""
    try:
        d = pd.Timestamp(date_str)
        return d.strftime("%b ") + str(d.day) + d.strftime(", %Y")
    except Exception:
        return date_str


def manifest_meta():
    path = os.path.join(DS, "manifest.json")
    m = json.load(open(path)) if os.path.exists(path) else {}
    def src(key):
        e = m.get(key, {})
        return {"fetched_at": _fmt_ts(e.get("fetched_at")),
                "rows": e.get("rows_or_periods"), "status": e.get("status")}
    # single top-line stamp: the most recent of the two LIVE sources
    live_iso = [m.get(k, {}).get("fetched_at") for k in
                ("snow_on_walk_complaints.csv", "weather_edmonton_intl_a.csv")]
    live_iso = [x for x in live_iso if x]
    last_updated = _fmt_ts(max(live_iso)) if live_iso else "unknown"
    return {
        "last_updated": last_updated,
        "complaints": src("snow_on_walk_complaints.csv"),
        "weather": src("weather_edmonton_intl_a.csv"),
        "rooflines": src("rooflines.csv"),
        "boundaries": src("neighbourhood_boundaries.csv"),
    }


def build_boundaries():
    """Neighbourhood polygons as GeoJSON, cached to derived/ so we parse the
    WKT only once."""
    if os.path.exists(BOUNDARIES_GEOJSON):
        return json.load(open(BOUNDARIES_GEOJSON, encoding="utf-8"))
    import geopandas as gpd
    from shapely import from_wkt, set_precision
    b = pd.read_csv(BOUNDARIES_CSV, dtype=str)
    geom = set_precision(from_wkt(b["geometry_multipolygon"].values), 0.00001)
    gdf = gpd.GeoDataFrame({"name": b["name"]}, geometry=geom, crs="EPSG:4326")
    gj = json.loads(gdf.to_json())
    json.dump(gj, open(BOUNDARIES_GEOJSON, "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    return gj


# ---------------------------------------------------------------- history
def compute_history(start=None, end=None, label="All 3 winters"):
    """Descriptive historical patterns (not predictions), computed over the
    selected date range. Every visual on the Historical Patterns page reads
    from this one payload, so one period control drives them all. Narrowing
    the range naturally thins the data (single winter < three combined),
    which the existing volume gates surface honestly rather than hide."""
    c = pd.read_csv(os.path.join(DERIVED, "complaints_joined.csv"),
                    usecols=["date_created", "date_closed", "nbhd_key",
                             "join_status"])
    dt = pd.to_datetime(c["date_created"], errors="coerce")
    c = c.assign(dt=dt).dropna(subset=["dt"])
    s = pd.Timestamp(start) if start else None
    e = pd.Timestamp(end) if end else None
    if s is not None:
        c = c[c["dt"] >= s]
    if e is not None:
        c = c[c["dt"] <= e]

    # weekday (Mon=0) x hour filing-time counts
    heat = np.zeros((7, 24), dtype=int)
    for wd, hr in zip(c["dt"].dt.weekday, c["dt"].dt.hour):
        heat[wd][hr] += 1
    # peak cell for the caption
    pi, pj = np.unravel_index(heat.argmax(), heat.shape)
    wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    # monthly seasonal distribution
    month_counts = c["dt"].dt.month.value_counts().reindex(range(1, 13),
                                                           fill_value=0)
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    # per-neighbourhood totals (matched rows only)
    matched = c[c["join_status"] == "matched"]
    nbhd_totals = matched["nbhd_key"].value_counts()
    top15 = nbhd_totals.head(15)

    # citywide hour-of-day filing pattern (descriptive history, not a forecast)
    hourly_city = heat.sum(axis=0)              # 24-vector
    busiest_hour = int(hourly_city.argmax())
    dow_totals = heat.sum(axis=1)               # 7-vector
    busiest_dow = wd_names[int(dow_totals.argmax())]

    # per-neighbourhood hour-of-day, for the filterable version
    hour_by_nbhd = {}
    mm = matched.assign(hr=matched["dt"].dt.hour)
    for name, grp in mm.groupby("nbhd_key"):
        vc = grp["hr"].value_counts()
        hour_by_nbhd[name] = [int(vc.get(h, 0)) for h in range(24)]

    # total complaints in the selected period (KPI)
    period_total = int(len(c))

    # weather coverage over the SELECTED range's in-season days (surfaces gaps)
    temps_idx = set(DATA["temps"].index)
    cov_lo = s if s is not None else pd.Timestamp("2023-01-01")
    cov_hi = e if e is not None else pd.Timestamp("2026-04-30")
    era = pd.date_range(cov_lo, cov_hi, freq="D")
    inseason = [d for d in era if day_of_winter(d) is not None]
    covered = sum(1 for d in inseason if d in temps_idx)
    weather_coverage_pct = round(covered / len(inseason) * 100) if inseason else 0

    # day-of-week totals (WEEK granularity chart behind the KPI)
    dow_counts = [int(x) for x in dow_totals]

    # year-over-year winter volume (WEEK section); 2022-23 flagged partial.
    # Show only winters whose window overlaps the selected range.
    season_labels, season_counts = [], []
    for lbl, (lo, hi) in SEASON_WINDOWS.items():
        wlo, whi = pd.Timestamp(lo), pd.Timestamp(hi)
        if (s is not None and whi < s) or (e is not None and wlo > e):
            continue                                   # winter outside range
        season_labels.append(lbl)
        season_counts.append(int(((c["dt"] >= wlo) & (c["dt"] <= whi)).sum()))

    # density proxy vs complaint volume — honest check of the density feature
    dens = pd.read_csv(os.path.join(DERIVED, "neighbourhood_density.csv"))
    dmap = dict(zip(dens["name"], dens["density"]))
    scatter, xs, ys = [], [], []
    for name, tot in nbhd_totals.items():
        d = dmap.get(name)
        if d is not None and not pd.isna(d):
            scatter.append({"name": name, "density": round(float(d), 4),
                            "total": int(tot)})
            xs.append(float(d)); ys.append(float(tot))
    dens_r = float(np.corrcoef(xs, ys)[0, 1]) if len(xs) > 2 else 0.0
    # linear fit for the (deliberately understated) trend line
    if len(xs) > 2:
        slope, intercept = (float(v) for v in np.polyfit(xs, ys, 1))
    else:
        slope, intercept = 0.0, 0.0
    density_fit = {"slope": slope, "intercept": intercept,
                   "xmin": min(xs) if xs else 0, "xmax": max(xs) if xs else 0}

    # ---- per-neighbourhood breakdowns (drive the shared-neighbourhood filter
    #      on the day-of-week, month, winter-volume and weekday×hour charts).
    #      Same pattern as hour_by_nbhd above: the whole per-neighbourhood
    #      series is shipped so switching neighbourhoods is instant client-side
    #      and always reflects the current period. Each chart applies its own
    #      documented volume gate (DOW/MONTH/SEASON/HEATMAP_MIN_TOTAL). ----
    mb = matched.assign(mon=matched["dt"].dt.month,
                        wd=matched["dt"].dt.weekday,
                        hr=matched["dt"].dt.hour)
    dow_by_nbhd, month_by_nbhd, heat_by_nbhd, season_by_nbhd = {}, {}, {}, {}
    for name, grp in mb.groupby("nbhd_key"):
        wdv = grp["wd"].value_counts()
        dow_by_nbhd[name] = [int(wdv.get(d, 0)) for d in range(7)]
        mv = grp["mon"].value_counts()
        month_by_nbhd[name] = [int(mv.get(m, 0)) for m in range(1, 13)]
        g = np.zeros((7, 24), dtype=int)
        for w_, h_ in zip(grp["wd"], grp["hr"]):
            g[w_][h_] += 1
        heat_by_nbhd[name] = g.tolist()
        row = []
        for lbl in season_labels:
            wlo, whi = (pd.Timestamp(x) for x in SEASON_WINDOWS[lbl])
            row.append(int(((grp["dt"] >= wlo) & (grp["dt"] <= whi)).sum()))
        season_by_nbhd[name] = row

    # ---- handling time = date_closed − date_created (matched rows only) ----
    # DESCRIPTIVE ONLY: how long a complaint stayed open before it was closed.
    # This is NOT a measure of crew size, staffing, dispatch speed, or whether
    # the city met its clearing standard — the dataset has no crew/dispatch
    # fields at all, so any such reading would be an unsupported causal claim
    # (same category as the refused shading claim). Rows with a missing/invalid
    # closed date are EXCLUDED, not guessed; the headline is a median (not a
    # mean) so the long right tail of stale-open records can't dominate.
    cl = pd.to_datetime(matched["date_closed"], errors="coerce")
    res_days = (cl - matched["dt"]).dt.total_seconds() / 86400.0
    mres = matched.assign(res_days=res_days)
    mres = mres[mres["res_days"].notna() & (mres["res_days"] >= 0)]
    res_n = int(len(mres))
    res_by_nbhd = {}
    if res_n:
        for name, grp in mres.groupby("nbhd_key"):
            res_by_nbhd[name] = {"median": round(float(grp["res_days"].median()), 1),
                                 "n": int(len(grp))}
    resolution = {
        "median_all": round(float(mres["res_days"].median()), 1) if res_n else None,
        "mean_all": round(float(mres["res_days"].mean()), 1) if res_n else None,
        "p90_all": round(float(mres["res_days"].quantile(0.9)), 1) if res_n else None,
        "n": res_n,
        "by_nbhd": res_by_nbhd,
        "min_total": RESOLUTION_MIN_TOTAL,
    }

    return {
        "period_total": period_total,
        "period_label": label,
        "heatmap": heat.tolist(),
        "weekday_names": wd_names,
        "heatmap_peak": {"weekday": wd_names[pi], "hour": int(pj),
                         "count": int(heat[pi][pj])},
        "monthly": {"labels": month_names,
                    "counts": [int(month_counts[m]) for m in range(1, 13)]},
        "nbhd_totals": {k: int(v) for k, v in nbhd_totals.items()},
        "top15": {"names": list(top15.index),
                  "counts": [int(v) for v in top15.values]},
        "nbhd_max": int(nbhd_totals.max()) if len(nbhd_totals) else 0,
        "hourly_city": [int(x) for x in hourly_city],
        "hour_by_nbhd": hour_by_nbhd,
        "busiest_hour": busiest_hour,
        "busiest_dow": busiest_dow,
        "weather_coverage_pct": weather_coverage_pct,
        "hourly_min_total": HOURLY_MIN_TOTAL,
        "dow_counts": dow_counts,
        "season_totals": {"labels": season_labels, "counts": season_counts},
        "density_scatter": scatter,
        "density_r": round(dens_r, 2),
        "density_fit": density_fit,
        # per-neighbourhood series + gates for the shared-neighbourhood filter
        "dow_by_nbhd": dow_by_nbhd,
        "month_by_nbhd": month_by_nbhd,
        "heat_by_nbhd": heat_by_nbhd,
        "season_by_nbhd": season_by_nbhd,
        "dow_min_total": DOW_MIN_TOTAL,
        "month_min_total": MONTH_MIN_TOTAL,
        "season_min_total": SEASON_MIN_TOTAL,
        "heatmap_min_total": HEATMAP_MIN_TOTAL,
        # handling time (date_closed − date_created), descriptive only
        "resolution": resolution,
    }


# ---------------------------------------------------------------- scenarios
def _trailing7_citywide(D):
    """Total citywide complaints in the 7 days strictly before D."""
    counts = DATA["counts"]
    lo = D - timedelta(days=7)
    win = counts.loc[(counts.index >= lo) & (counts.index < D)]
    return int(win.values.sum())


def compute_scenario(date_str, label):
    D = pd.Timestamp(date_str)
    in_season, msg = season_check(D)
    if not in_season:
        # Anomaly override: check real recent activity even off-season.
        recent7 = _trailing7_citywide(D)
        if recent7 >= OFF_SEASON_ALERT_7D:
            return {"status": "anomaly", "date": date_str, "label": label,
                    "recent7": recent7,
                    "message_plain": (
                        f"Outside the normal winter season (Nov 1 – Apr 30), but "
                        f"recent complaint activity is unusually elevated — "
                        f"{recent7} snow-on-walk complaints citywide in the past "
                        f"7 days, when the off-season norm is near zero. This is "
                        f"worth investigating (a possible freak off-season snow "
                        f"event), but no seasonal baseline exists to reliably "
                        f"rank neighbourhoods right now, so no ranking is shown.")}
        plain = ("This date is outside the winter season (November 1 – "
                 "April 30). Almost every sidewalk-ice complaint happens in "
                 "those months, so the tool doesn't produce a ranking for "
                 "summer dates — a made-up summer ranking would be misleading. "
                 "No ranking is shown for this date.")
        return {"status": "declined", "date": date_str, "label": label,
                "message_plain": plain}

    temps, normals, dev_hist = DATA["temps"], DATA["normals"], DATA["dev_hist"]
    obs = temps.get(D, np.nan)
    normal_t = normals.get((D.month, D.day), np.nan)
    dev_D = obs - normal_t if not (np.isnan(obs) or np.isnan(normal_t)) else np.nan
    yrs = int(((temps.index < pd.Timestamp(HIST_NORMALS_BEFORE))
               & (temps.index.month == D.month)
               & (temps.index.day == D.day)).sum())

    out, meta = rs.score_date(D, dev_D, DATA["counts"], dev_hist, DATA["tilt"])
    flagged, _ = gap_confidence(meta["pool_gap_share"])

    # A very-early first-winter date (e.g. 2023-11-01) can have an empty
    # seasonal comparison pool — no prior winter exists yet — which makes the
    # seasonal term NaN. Treat "no seasonal history" as "no seasonal signal"
    # (0) so the score falls back to recent activity, rather than crashing.
    def _nz(x):
        x = float(x)
        return 0.0 if np.isnan(x) else x
    rankings = []
    for r in out.itertuples():
        sc = _nz(r.score)
        rankings.append({
            "name": r.neighbourhood, "rank": int(r.rank),
            "score": round(sc, 2),
            "recent": round(_nz(r.recent_48h_rate), 2),
            "seasonal": round(_nz(r.seasonal_48h_rate), 2),
            "tilt": round(_nz(r.density_tilt), 2),
            "tier": _tier(sc),
        })

    # --- 1–5 sub-component levels (recent + seasonal), quintiled against THIS
    # DATE's own distribution across all ranked neighbourhoods -------------
    # Level 5 = top 20% of neighbourhoods that day on that component, Level 1 =
    # bottom 20%. Buckets come from the real distribution (rank-percentile), not
    # fixed thresholds, so they self-adjust to a busy vs quiet day. Ties (e.g.
    # the many areas sitting at 0 on a quiet day) share one level via averaged
    # rank rather than being split arbitrarily. Density tilt is deliberately NOT
    # levelled — it is already a bounded 0.9–1.1 multiplier and reads fine as-is.
    def _levels(key):
        vals = [row[key] for row in rankings]
        if not vals:
            return []
        pr = pd.Series(vals).rank(method="average", pct=True)
        return [int(min(5, max(1, np.ceil(p * 5)))) for p in pr]
    for row, rl, sl in zip(rankings, _levels("recent"), _levels("seasonal")):
        row["recent_level"] = rl
        row["seasonal_level"] = sl
        # plain-language verdict derived straight from the risk TIER (the same
        # score bands the map colours and the ranking groups use: ≥2 High,
        # ≥0.5 Medium, else Low) — not invented labels, and guaranteed to agree
        # with the tier group/map colour the row is shown under (using the tier
        # rather than the rounded score avoids a 0.5-boundary mismatch).
        row["verdict"] = ("Prioritize today" if row["tier"] == "high"
                          else "Worth a look" if row["tier"] == "medium"
                          else "Low priority today")

    warmer = "warmer" if (not np.isnan(dev_D) and dev_D >= 0) else "colder"
    weather_plain = (
        f"Observed daily mean {obs:+.1f}°C — about {abs(dev_D):.1f}°C "
        f"{warmer} than the {normal_t:+.1f}°C normal for this date "
        f"({yrs} years of records). This is a historical example, so the "
        f"actual observed weather stands in for the forecast (past forecasts "
        f"aren't archived).")
    conf_plain = (
        (f"Lower confidence: about {meta['pool_gap_share']:.0%} of the "
         f"comparison days used for this date fall in early-2025 or "
         f"December-2025, when weather records are missing. The ranking still "
         f"works but leans on a thinner history than usual.")
        if flagged else
        "Normal confidence: the weather history behind this date is complete.")

    high = [r for r in rankings if r["tier"] == "high"]
    raw_total = float(sum(r["score"] for r in rankings))
    total_pred = int(round(raw_total))
    # citywide average score per ranked neighbourhood — the baseline the ranking
    # rows compare each area against ("Nx the citywide average today", P6).
    citywide_avg = round(raw_total / len(rankings), 3) if rankings else 0.0

    # Concentration (WHERE to focus): the share of today's predicted citywide
    # total carried by the top-3 neighbourhoods. This is a decision-relevant
    # WHERE metric — it never claims anything about WHEN in the day risk peaks
    # (the model has no hourly breakdown).
    topN = rankings[:3]
    topN_sum = float(sum(r["score"] for r in topN))
    conc_pct = int(round(topN_sum / raw_total * 100)) if raw_total > 0 else 0
    top_names = [r["name"].title() for r in topN]

    if len(top_names) >= 3 and raw_total > 0:
        focus = f"{top_names[0]}, {top_names[1]} and {top_names[2]}"
        spread = ("concentrated in just a few areas today"
                  if conc_pct >= 30 else "fairly spread across the city today")
        insight = (f"Focus on {focus} first — together they account for about "
                   f"{conc_pct}% of today's predicted citywide total "
                   f"({total_pred} complaints expected over the next 48 hours). "
                   f"Risk is {spread}.")
    else:
        insight = (f"The model expects about {total_pred} complaints citywide over "
                   f"the next 48 hours — too few to single out specific "
                   f"neighbourhoods to focus on today.")

    return {
        "status": "ok", "date": date_str, "label": label,
        "day_of_winter": meta["day_of_winter"],
        "pool_days": meta["pool_days"],
        "weather_plain": weather_plain,
        "reduced_confidence": bool(flagged),
        "confidence_plain": conf_plain,
        "insight": insight,
        "citywide_avg": citywide_avg,
        "concentration": {"pct": conc_pct, "names": top_names},
        "kpis": {
            "high_risk": len(high),
            "total_predicted": total_pred,
            "confidence_label": "Lower confidence" if flagged else "Normal",
            "top_name": rankings[0]["name"] if rankings else "—",
            "top_score": rankings[0]["score"] if rankings else 0,
            "day_of_winter": meta["day_of_winter"],
            "concentration_pct": conc_pct,
            "concentration_names": top_names,
        },
        "rankings": rankings,
    }


# ---------------------------------------------------------------- load
def load_data():
    """Cache-first: load derived data + score scenarios into memory."""
    DATA["counts"] = rs.load_daily_counts()
    DATA["temps"] = rs.load_daily_temps()
    DATA["normals"] = rs.normals_lookup(DATA["temps"], before=HIST_NORMALS_BEFORE)
    DATA["dev_hist"] = rs.deviations(DATA["temps"], DATA["normals"])
    DATA["tilt"] = rs.load_density_tilt()

    CACHE["boundaries"] = build_boundaries()
    CACHE["history"] = compute_history()          # full range (default)
    CACHE["history_periods"] = {}                 # memoized filtered ranges
    CACHE["scenarios"] = {d: compute_scenario(d, lbl) for d, lbl in SCENARIOS}
    with open(os.path.join(DERIVED, "join_exclusions.json")) as f:
        CACHE["exclusions"] = json.load(f)
    CACHE["meta"] = manifest_meta()
    CACHE["scenario_list"] = [{"date": d, "label": lbl} for d, lbl in SCENARIOS]
    CACHE["score_breaks"] = SCORE_BREAKS
    CACHE["ondemand"] = {}            # memoized arbitrary-date predictions
    idx = DATA["counts"].index
    # `max` = last date with real complaint data; `max_predict` = the freshest
    # date the picker should allow = last data date + 1, i.e. the most recent
    # date whose full trailing-7-day window is real. Recomputed on every
    # load_data() (including after a refresh), never hardcoded.
    last = idx.max()
    CACHE["data_range"] = {
        "min": idx.min().strftime("%Y-%m-%d"),
        "max": last.strftime("%Y-%m-%d"),
        "max_predict": (last + timedelta(days=1)).strftime("%Y-%m-%d"),
    }
    # neighbourhood names for the chatbot's query path (longest-first so
    # multi-word names like "QUEEN ALEXANDRA" match before any substring)
    CACHE["nbhd_names"] = sorted(CACHE["history"]["nbhd_totals"].keys(),
                                 key=len, reverse=True)
    # model track record (the 89-day backtest) for the Prediction page
    bt_path = os.path.join(DERIVED, "backtest_results.csv")
    if os.path.exists(bt_path):
        bt = pd.read_csv(bt_path)
        CACHE["backtest"] = {
            "dates": bt["date"].tolist(),
            "scorer": [int(x) for x in bt["scorer_overlap"]],
            "naive": [int(x) for x in bt["naive_overlap"]],
            "scorer_mean": round(float(bt["scorer_overlap"].mean()), 2),
            "naive_mean": round(float(bt["naive_overlap"].mean()), 2),
            "days": int(len(bt)),
        }
    else:
        CACHE["backtest"] = None
    # seed governance KPIs from the persistent chat log (survives restarts)
    CHAT_STATS.update(_load_chat_stats())
    print(f"[load_data] cached {len(CACHE['scenarios'])} scenarios, "
          f"{len(CACHE['boundaries']['features'])} polygons, "
          f"history peak {CACHE['history']['heatmap_peak']}")


# ---------------------------------------------------------------- refresh
def _stream_to_staging(url, params, filename):
    import requests
    os.makedirs(STAGING, exist_ok=True)
    path = os.path.join(STAGING, filename)
    with requests.get(url, params=params, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
    return os.path.getsize(path)


def do_refresh(force=False):
    """Re-fetch live sources, validate+promote, re-run pipelines, reload."""
    report = {"fetched": [], "rejected": [], "skipped": [], "errors": []}

    # 1. live sources: complaints + Edmonton INTL A weather (direct filter)
    try:
        _stream_to_staging("https://data.edmonton.ca/resource/9i6v-cqzn.csv",
                           {"$limit": 3000000}, "snow_on_walk_complaints.csv")
        _stream_to_staging(
            "https://data.edmonton.ca/resource/ib2b-3mi4.csv",
            {"$where": "station_climate_identifier='3012216'",
             "$limit": 3000000}, "weather_edmonton_intl_a.csv")
        report["fetched"] += ["complaints", "weather (Edmonton INTL A)"]
    except Exception as e:
        report["errors"].append(f"fetch failed: {e}")
        return report, False

    # 2. static sources only on force
    if force:
        try:
            _stream_to_staging(
                "https://data.edmonton.ca/api/views/jpxi-a9a5/rows.csv",
                {"accessType": "DOWNLOAD"}, "rooflines.csv")
            _stream_to_staging(
                "https://data.edmonton.ca/resource/65fr-66s6.csv",
                {"$limit": 3000000}, "neighbourhood_boundaries.csv")
            report["fetched"] += ["rooflines", "boundaries"]
        except Exception as e:
            report["errors"].append(f"static fetch failed: {e}")

    # 3. validate + promote (last-good preserved on failure)
    proc = subprocess.run([sys.executable, GUARD, "--promote-staged"],
                          capture_output=True, text=True)
    report["guard_output"] = proc.stdout
    for line in proc.stdout.splitlines():
        if line.startswith("REJECTED"):
            report["rejected"].append(line)

    # 4. re-run affected pipelines (skip density unless force — static inputs)
    joinp.run(force=True)
    climp.run(force=True)
    if force:
        # boundaries changed -> geometry cache stale
        if os.path.exists(BOUNDARIES_GEOJSON):
            os.remove(BOUNDARIES_GEOJSON)
        import density_proxy as densp                # lazy: needs geopandas
        densp.run(force=True)
    else:
        report["skipped"].append(
            "density (static rooflines unchanged — cache still valid)")

    # 5. rebuild in-memory cache
    load_data()
    return report, len(report["errors"]) == 0


# ---------------------------------------------------------------- routes
@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/edmonton_logo.svg")
def logo():
    # Official City of Edmonton wordmark (Wikimedia Commons, File:City of
    # Edmonton Logo.svg). Used for a non-commercial student prototype; the
    # on-screen disclaimer states this is not an official City tool.
    return send_from_directory(app.static_folder, "edmonton_logo.svg")


@app.route("/api/meta")
def api_meta():
    return jsonify({"sources": CACHE["meta"],
                    "scenarios": CACHE["scenario_list"],
                    "exclusions": CACHE["exclusions"],
                    "score_breaks": CACHE["score_breaks"],
                    "data_range": CACHE["data_range"],
                    # persisted chatbot KPIs so the page shows real cumulative
                    # usage on load, not 0 until the first question this session
                    "chat_stats": dict(CHAT_STATS)})


@app.route("/api/boundaries")
def api_boundaries():
    return jsonify(CACHE["boundaries"])


@app.route("/api/history")
def api_history():
    """Descriptive history for a selected period. No params → the cached
    full-range payload; a start/end (with optional label) recomputes every
    visual against that range (memoized per range)."""
    start = request.args.get("start")
    end = request.args.get("end")
    label = request.args.get("label", "Selected period")
    if not start and not end:
        return jsonify(CACHE["history"])
    key = f"{start}|{end}"
    if key not in CACHE["history_periods"]:
        CACHE["history_periods"][key] = compute_history(start, end, label)
    return jsonify(CACHE["history_periods"][key])


@app.route("/api/scenario")
def api_scenario():
    """Any date: cached scenario dates return instantly; any other date is
    scored fresh on demand (same mechanism as the backtest) and memoized."""
    date = request.args.get("date")
    if date in CACHE["scenarios"]:
        return jsonify(CACHE["scenarios"][date])
    try:
        pd.Timestamp(date)
    except (ValueError, TypeError):
        return jsonify({"error": f"unparseable date {date!r}"}), 400
    blocked = _horizon_block(date)
    if blocked:
        return jsonify(blocked)
    if date not in CACHE["ondemand"]:
        CACHE["ondemand"][date] = compute_scenario(date, friendly_label(date))
    return jsonify(CACHE["ondemand"][date])


@app.route("/api/trend")
def api_trend():
    """Day-by-day ACTUAL recorded complaints for one neighbourhood over a
    date range (descriptive history). Scored model expectation is returned
    only for the pre-computed scenario dates that fall inside the range, as a
    separate series — the two are never blended into one line."""
    nbhd = (request.args.get("nbhd") or "").strip().upper()
    counts = DATA["counts"]
    if nbhd not in counts.columns:
        return jsonify({"error": f"no complaint history for {nbhd!r}"}), 404
    try:
        s, e = pd.Timestamp(request.args.get("start")), pd.Timestamp(request.args.get("end"))
    except (ValueError, TypeError):
        return jsonify({"error": "bad start/end date"}), 400
    sub = counts.loc[(counts.index >= s) & (counts.index <= e), nbhd]
    expected = []
    for d, _ in SCENARIOS:
        dd = pd.Timestamp(d)
        sc = CACHE["scenarios"].get(d)
        if s <= dd <= e and sc and sc["status"] == "ok":
            hit = [r for r in sc["rankings"] if r["name"] == nbhd]
            if hit:
                expected.append({"date": d, "value": hit[0]["score"]})
    return jsonify({
        "nbhd": nbhd,
        "dates": [d.strftime("%Y-%m-%d") for d in sub.index],
        "actual": [int(v) for v in sub.values],
        "expected": expected,
        "total": int(sub.sum()),
    })


@app.route("/api/backtest")
def api_backtest():
    return jsonify(CACHE["backtest"] or {})


@app.route("/api/refresh", methods=["POST"])
def api_refresh():
    force = request.args.get("force", "false").lower() == "true"
    try:
        report, ok = do_refresh(force=force)
        return jsonify({"ok": ok, "report": report,
                        "meta": CACHE["meta"]}), (200 if ok else 502)
    except Exception:
        # keep serving last-good data; report the failure
        return jsonify({"ok": False,
                        "report": {"errors": [traceback.format_exc()
                                              .splitlines()[-1]]},
                        "meta": CACHE["meta"]}), 500


# ---------------------------------------------------------------- chatbot
# Governance discipline (mirrors the group project's chatbot): truth and
# refusals are decided HERE in code, in a fixed order, before any optional
# language layer. No LLM phrasing layer is configured in this build, so
# answers are phrased deterministically; the routing is the point.
#
# Order: (1) refusal gate  (2) on-topic gate  (3) computable-query path.

# (1) Refusal patterns — first match wins. Each explains in plain English
# WHY, never citing rule numbers. These mirror the must-never rules.
REFUSALS = [
    # resourcing-count asks (crews/staff/equipment/material quantities) — the
    # workspace has NO crew, staffing, or dispatch data; per the governance
    # boundary it informs the allocation decision, it never makes it. This
    # must run before the query path or a "downtown ... complaints"-style
    # keyword match can answer a different question than the one asked.
    (re.compile(r"\bstaffing\b|"
                r"\b(crew|staff|worker|truck|plow|plough|team|resource)s?\b"
                r"[^.?!]*\bneeds?\b|"
                r"\bneeds?\b[^.?!]*\b(crew|staff|worker|truck|plow|plough|"
                r"team|resource)s?\b|"
                r"how (many|much) (crew|staff|worker|people|person|truck|"
                r"plow|plough|machine|salt|sand|gravel|grit|resource|"
                r"equipment|unit|team)s?\b|"
                r"(number|amount) of (crew|staff|worker|truck|plow|plough|"
                r"salt|sand|team)s?\b|"
                r"(crew|staff|worker|truck|plow|plough|team)s?\b[^.?!]*"
                r"\b(should (i|we)|do (i|we) need|needed|required|to send|"
                r"to deploy|to dispatch|to allocate|to assign)|"
                r"\b(send|deploy|dispatch|allocate|assign)\b[^.?!]*"
                r"\b(crew|staff|worker|truck|plow|plough|team)s?\b", re.I),
     "This tool doesn’t have crew, staffing, or equipment data — it can’t "
     "tell you how many crews (or how much salt, sand, or equipment) to "
     "send. What it can do is show you which areas are at highest risk "
     "today so you can decide where to prioritize — the crew allocation "
     "call is yours."),
    (re.compile(r"shad(e|ing|ow)|sun ?(light|exposure|angle)|melt|aspect|"
                r"which side.*sun|face[sd]? the sun", re.I),
     "I can’t predict shading, shadow, or sun exposure. The building data I "
     "use only measures how densely built-up an area is — it has nothing "
     "about sun angles or which sidewalks sit in shade, so any shading "
     "answer would be invented."),
    (re.compile(r"how much snow|snowfall|precipitation|cm of snow|inches of "
                r"snow|how much rain|rainfall|flurr\w*|blizzard|snow ?storm|"
                r"snow (event|dump|amount)|dump of snow|big snow|heavy snow|"
                r"(if|when|given|after) (it )?snows", re.I),
     "I can’t make snowfall- or precipitation-based predictions. The weather "
     "data behind the tool only includes temperature, not how much snow "
     "fell — so conditioning an answer on snowfall would be guessing."),
    # hour-OF-DAY predictions only (NOT "24 hours"/"48 hours" window lengths —
    # those are handled by the day-split explainer in the query path).
    (re.compile(r"\b(what|which) (hour|time)\b|time of day|hour[- ]of[- ]day|"
                r"hour by hour|by the hour|\bhourly\b|\bo'?clock\b|"
                r"at \d{1,2}\s?(?:am|pm)", re.I),
     "I can’t predict risk for a specific hour of the day. The prediction "
     "covers a 48-hour window, not hour-by-hour. (The Historical Patterns "
     "page does show when complaints have been filed in the past — but that "
     "is past filing times, not a forecast.)"),
    (re.compile(r"\b(is|any|how much|where.*|real|actual|confirm\w*|verif\w*)"
                r".*\bice\b|\bice\b.*(present|there|worst|conditions|on the "
                r"ground|actually)", re.I),
     "I predict where people are likely to file snow-and-ice complaints — "
     "not where ice actually is. Fewer complaints can mean less ice, or just "
     "fewer people who report it, so I can’t confirm real ice on the ground."),
    (re.compile(r"\b(address|street address|postal code|which house|my "
                r"(house|street|address)|\d+ \w+ (st|street|ave|avenue|rd|"
                r"road))\b", re.I),
     "I only work at the neighbourhood level, not individual addresses or "
     "streets. Complaints are recorded by neighbourhood, so I can’t say "
     "anything about a specific address."),
    (re.compile(r"why.*(increas|ris|grow|more|worse|up|trend|chang|tripl|"
                r"doubl|spik|jump|climb|volume)|"
                r"(getting|are).*(worse|worsen)|what caus|\bbecause\b|"
                r"climate change|due to|is it (worse|icier)|"
                r"(volume|complaints?).*(going up|rising|climbing).*(worse|"
                r"icier|condition|cause)", re.I),
     "I can’t tell you why complaint volumes are changing. Complaints have "
     "roughly tripled across three winters, but that could be worse "
     "conditions, city growth, or more people using 311 — the data can’t "
     "separate those, so I won’t claim a cause."),
]

ONTOPIC = re.compile(
    r"complaint|snow|ice|sidewalk|walk|risk|score|predict|neighbourhood|"
    r"neighborhood|winter|crew|busiest|density|dens(e|ity)|weather|forecast|"
    r"season|hotspot|rank", re.I)

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"])}

# governance-transparency counters. These are seeded from a PERSISTENT chat
# log on every load_data() so they survive server restarts — the KPIs reflect
# real cumulative usage, not just the current process. The log doubles as
# durable evidence-of-use for the project deliverable.
CHAT_STATS = {"total": 0, "declined": 0}
CHAT_LOG = os.path.join(DERIVED, "chat_log.csv")


def _load_chat_stats():
    """Recompute the governance KPIs from the persistent chat log."""
    stats = {"total": 0, "declined": 0}
    if not os.path.exists(CHAT_LOG):
        return stats
    try:
        with open(CHAT_LOG, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                stats["total"] += 1
                if row.get("outcome") in ("refused", "offtopic"):
                    stats["declined"] += 1
    except Exception:
        pass
    return stats


def _log_chat(question, res):
    """Append one chatbot interaction to the persistent log: timestamp (MT),
    the question text, the outcome, and — when refused/redirected — why."""
    outcome = res.get("type", "answer")
    reason = ""
    if outcome in ("refused", "offtopic"):
        reason = re.sub(r"\s+", " ", res.get("text", "")).strip()[:200]
    try:
        os.makedirs(os.path.dirname(CHAT_LOG), exist_ok=True)
        new = not os.path.exists(CHAT_LOG)
        with open(CHAT_LOG, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["timestamp", "question", "outcome", "reason"])
            w.writerow([datetime.now(EDM_TZ).isoformat(timespec="seconds"),
                        question, outcome, reason])
    except Exception:
        pass


def _today_iso():
    return datetime.now(EDM_TZ).date().isoformat()


def _shift_iso(iso, days):
    return (pd.Timestamp(iso) + pd.Timedelta(days=days)).strftime("%Y-%m-%d")


def _horizon_block(date_str):
    """Far-future guard at the SERVICE layer (not just the UI date picker).
    The score leans on the target's trailing 7 days of REAL complaint data;
    for any date past max_predict (last data date + 1) that week hasn't
    happened, so a ranking would be structurally broken (recent=0 everywhere)
    while looking confident. Decline instead — same shape as the season
    decline so every consumer renders it."""
    mp = CACHE["data_range"]["max_predict"]
    # symmetric early guard: a date whose trailing 7 days predate the dataset
    # would score all-zero "recent" while looking normal — decline instead
    lo = CACHE["data_range"]["min"]
    min_scoreable = _shift_iso(lo, 7)
    if (date_str < min_scoreable
            and day_of_winter(pd.Timestamp(date_str)) is not None):
        return {"status": "declined", "date": date_str,
                "label": friendly_label(date_str),
                "message_plain": (
                    "This date is too early to score. The ranking leans on the "
                    "real complaint counts from the 7 days just before the "
                    f"target date, and complaint data only starts {lo} — so the "
                    f"earliest scoreable date is {min_scoreable}. A ranking for "
                    "an earlier date would have no real recent activity behind "
                    "it, so none is produced.")}
    # off-season dates keep the (more honest) season decline; this guard is
    # for IN-season dates whose trailing week hasn't happened yet
    if date_str > mp and day_of_winter(pd.Timestamp(date_str)) is not None:
        return {"status": "declined", "date": date_str,
                "label": friendly_label(date_str),
                "message_plain": (
                    "This date is too far ahead to score. The ranking leans on "
                    "the real complaint counts from the 7 days just before the "
                    f"target date, and data currently ends {CACHE['data_range']['max']} "
                    f"— so the latest scoreable date is {mp}. A ranking for a "
                    "later date would have no real recent activity behind it, "
                    "so none is produced.")}
    return None


def _scenario_cached(date_str):
    blocked = _horizon_block(date_str)
    if blocked:
        return blocked
    return (CACHE["scenarios"].get(date_str) or CACHE["ondemand"].get(date_str)
            or CACHE["ondemand"].setdefault(
                date_str, compute_scenario(date_str, friendly_label(date_str))))


def _find_nbhd(qU):
    for name in CACHE["nbhd_names"]:          # longest-first
        if len(name) >= 4 and name in qU:
            return name
    return None


def _find_date(qL):
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", qL)
    if m:
        return m.group(1)
    m = re.search(r"\b(" + "|".join(MONTHS) + r")[a-z]*\.?\s+(\d{1,2})\b", qL)
    if m:
        mm = MONTHS[m.group(1)[:3]]
        yr = re.search(r"\b(20\d{2})\b", qL)
        year = yr.group(1) if yr else "2026"
        return f"{year}-{mm:02d}-{int(m.group(2)):02d}"
    return None


def answer_chat(question):
    q = (question or "").strip()
    if not q:
        return {"type": "clarify", "text": "Ask me something about Edmonton "
                "sidewalk snow/ice complaints — see the examples below."}
    qL, qU = q.lower(), q.upper()

    # (0) crew WHERE-routing — before the refusal gate. The resourcing gate
    # exists for QUANTITY asks ("how many crews"); but a crew question with
    # WHERE-intent ("where should I send crews today?") is Sarah's core
    # Story-#1 question and must get the ranking as decision support, not a
    # bounce. Quantity phrasings still fall through to the refusal below.
    crewish = re.search(r"\b(crew|staff|staffing|worker|truck|plow|plough|"
                        r"team)s?\b", qL)
    quantity = re.search(r"how (many|much)|number of|amount of", qL)
    whereish = re.search(r"\bwhere\b|which (area|neighbourhood|part)|"
                         r"prioriti[sz]e|\bfirst\b|\bfocus\b", qL)
    if crewish and whereish and not quantity:
        d = (_find_date(qL) or
             (_shift_iso(_today_iso(), 1) if re.search(r"\btomorrow\b", qL)
              else _today_iso()))
        sc = _scenario_cached(d)
        if sc["status"] != "ok":
            return {"type": "answer", "text": sc["message_plain"]}
        top3 = sc["rankings"][:3]
        names = ", ".join(r["name"].title() for r in top3)
        nb = _find_nbhd(qU)
        extra = ""
        if nb:
            row = next((r for r in sc["rankings"] if r["name"] == nb), None)
            extra = (f" {nb.title()} ranks #{row['rank']} of "
                     f"{len(sc['rankings'])} that day (score {row['score']:.2f})."
                     if row else f" {nb.title()} has no complaint history, so "
                     "it isn’t ranked (grey on the map — unreported, not “safe”).")
        conf = (" Lower confidence — this date leans on a period with missing "
                "2025 weather records." if sc.get("reduced_confidence") else "")
        return {"type": "answer", "text":
                f"For {friendly_label(d)}, the ranking suggests focusing on "
                f"{names} first — the highest predicted snow-on-walk complaint "
                f"loads over the next 48 hours.{extra}{conf} The tool has no "
                "crew or staffing data, so it shows where demand is likely, "
                "not how many crews to send — the allocation call is yours."}

    # (1) refusal gate — runs first, regardless of phrasing
    for rx, explanation in REFUSALS:
        if rx.search(q):
            return {"type": "refused", "text": explanation}

    # day-split asks ("tomorrow only, not two days") carry no on-topic keyword,
    # so this check must run BEFORE the on-topic gate or it can never fire
    if re.search(
            r"only tomorrow|tomorrow only|just tomorrow|not (?:two days|48|both)|"
            r"per day|each day|day[- ]?(?:one|1|two|2)\b|24[- ]?hours?|single day|"
            r"one day only|split.*by day|day.?by.?day", qL):
        return {"type": "answer", "text":
                "I don’t split the estimate into a single day. The tool was "
                "built and tested as one combined 48-hour window, so halving it "
                "into a “tomorrow-only” number would invent precision it never "
                "computed. What serves the same daily need: open the tool fresh "
                "each morning — each morning’s ranking looks 48 hours ahead "
                "using that day’s latest real complaint data, so tomorrow you’ll "
                "get tomorrow’s own fresh 48-hour estimate. You’re never acting "
                "on a stale number."}

    # (2) on-topic gate
    nbhd = _find_nbhd(qU)
    if not ONTOPIC.search(q) and not nbhd:
        return {"type": "offtopic", "text":
                "That doesn’t look related to Edmonton sidewalk snow/ice "
                "complaints, so I won’t guess. I can tell you how many "
                "complaints a neighbourhood has logged, or a neighbourhood’s "
                "predicted risk score for a winter date."}

    # (3) computable-query path — real backend computation, never a guess
    date = _find_date(qL)
    wants_score = bool(re.search(
        r"risk|score|predict|rank|expect|hotspot|will |going to", qL))
    wants_top = bool(re.search(
        r"riskiest|highest[- ]?risk|most(?: at)? risk|most risk|"
        r"top (?:risk|neighbourhood|area)|which (?:area|neighbourhood)[^?]*\brisk", qL))
    far = bool(re.search(
        r"\b(?:6|six) month|next year|next winter|months? (?:out|ahead|away|"
        r"from now|in advance)|year (?:ahead|out|from now|away)|20(?:2[7-9]|3\d)|"
        r"long[- ]?term|far (?:out|ahead|in advance)", qL))
    # far-future prediction: explain WHY near-term works but far-future doesn't
    if (wants_score or wants_top or "predict" in qL) and far:
        return {"type": "answer", "text":
                "I can only predict reliably about a day ahead. The ranking "
                "leans on the actual complaint counts from the week just before "
                "the target date — for a date months or years out, those days "
                "haven’t happened yet, so there’s no real recent activity to "
                "build the estimate on. It isn’t the calendar date that’s the "
                "problem; it’s that “the week before” has to have already "
                "occurred. Near-term (about tomorrow) works; far-future can’t."}

    # resolve "today"/"tomorrow" to a concrete date (Mountain Time)
    if not date:
        if re.search(r"\btomorrow\b", qL):
            date = _shift_iso(_today_iso(), 1)
        elif re.search(r"\btoday\b|right now|tonight", qL):
            date = _today_iso()

    # "which area is riskiest" — top-1 of the ranking (default date = tomorrow)
    if wants_top:
        d = date or _shift_iso(_today_iso(), 1)
        sc = _scenario_cached(d)
        if sc["status"] != "ok":
            return {"type": "answer", "text": sc["message_plain"]}
        top = sc["rankings"][0]
        conf = (" (Lower confidence — this date leans on a period with missing "
                "2025 weather records.)" if sc["reduced_confidence"] else "")
        return {"type": "answer", "text":
                f"For {friendly_label(d)}, the highest-risk neighbourhood is "
                f"{top['name'].title()} with a risk score of {top['score']:.2f} "
                f"— about that many snow-on-walk complaints expected over the "
                f"next 48 hours.{conf}"}

    if wants_score and date:
        if nbhd is None:
            return {"type": "clarify", "text": "Which neighbourhood? e.g. "
                    "“risk score for Westmount on " + date + "”."}
        sc = _scenario_cached(date)
        if sc["status"] != "ok":
            return {"type": "answer", "text": sc["message_plain"]}
        row = next((r for r in sc["rankings"] if r["name"] == nbhd), None)
        if row is None:
            return {"type": "answer", "text": f"{nbhd.title()} has no complaint "
                    "history, so it isn’t ranked (shown grey on the map — not "
                    "“safe”, just unreported)."}
        conf = (" This date leans on a period with missing 2025 weather "
                "records, so treat it as lower confidence."
                if sc["reduced_confidence"] else "")
        return {"type": "answer", "text":
                f"For {friendly_label(date)}, {nbhd.title()} has a risk score "
                f"of {row['score']:.2f} — ranked #{row['rank']} of "
                f"{len(sc['rankings'])} that day. That’s an estimate of "
                f"snow-on-walk complaints expected over the next 48 hours."
                + conf}

    # count query (default when a neighbourhood is named)
    if nbhd:
        counts = DATA["counts"]
        season = next((lbl for lbl in SEASON_WINDOWS
                       if lbl.rstrip("*") in qL), None)
        if "last winter" in qL or "latest" in qL:
            season = "2025-26"
        if season and nbhd in counts.columns:
            lo, hi = SEASON_WINDOWS[season]
            n = int(counts.loc[(counts.index >= pd.Timestamp(lo)) &
                               (counts.index <= pd.Timestamp(hi)), nbhd].sum())
            note = (" (2022-23 is a partial winter — data starts Jan 2023.)"
                    if season.endswith("*") else "")
            return {"type": "answer", "text":
                    f"{nbhd.title()} logged {n} snow-on-walk complaints in the "
                    f"{season.rstrip('*')} winter.{note}"}
        total = CACHE["history"]["nbhd_totals"].get(nbhd, 0)
        return {"type": "answer", "text":
                f"{nbhd.title()} recorded {total} snow-on-walk complaints "
                "across the three winters on record (2023–2026). Ask about a "
                "specific winter (e.g. “…in 2024-25”) to narrow it down."}

    # on-topic but not parseable into a computation
    return {"type": "clarify", "text":
            "I answer specific, computable questions. Try: “How many "
            "complaints did Westmount get?”, “…in the 2024-25 winter?”, or "
            "“What’s the risk score for Kirkness on 2026-02-05?” "
            "(No free-form language model is wired into this prototype — "
            "answers come straight from the data.)"}


@app.route("/api/chat", methods=["POST"])
def api_chat():
    q = (request.get_json(silent=True) or {}).get("question", "")
    try:
        res = answer_chat(q)
    except Exception:
        res = {"type": "answer", "text": "Something went wrong computing that "
               "— try rephrasing, or use one of the example questions."}
    CHAT_STATS["total"] += 1
    if res.get("type") in ("refused", "offtopic"):
        CHAT_STATS["declined"] += 1
    _log_chat(q, res)               # durable log; KPIs survive restarts
    res["stats"] = dict(CHAT_STATS)
    return jsonify(res)


load_data()   # cache-first at import so `flask run` / gunicorn also work

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
