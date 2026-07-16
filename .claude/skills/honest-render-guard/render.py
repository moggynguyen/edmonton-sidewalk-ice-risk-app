"""honest-render-guard — assembles the daily user-facing ranking with every
required label (CLAUDE.md §6 verb 11). The numbers come from the fixed
pipelines; this skill's job is that the labelling discipline holds
identically on every output: baseline named, N shown, rule-#6 exclusion
breakdown, gap-confidence flag, forecast text verbatim (live) or the
observed-weather substitution note (historical), complaints-not-ice framing.

Usage:  python .claude/skills/honest-render-guard/render.py [--date YYYY-MM-DD]
Out-of-season dates are declined via season-confidence-guard (exit 4).
"""
import json
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(_ROOT, "pipelines"))
sys.path.insert(0, os.path.join(_ROOT, ".claude", "skills",
                                "season-confidence-guard"))

from guard import season_check, gap_confidence  # noqa: E402
from risk_scorer import (load_daily_counts, load_daily_temps,  # noqa: E402
                         normals_lookup, deviations, load_density_tilt,
                         score_date, forecast_dev, DS, DERIVED)

RULE = "=" * 72
LINE = "-" * 72


def weather_years(temps, month, day, before=None):
    t = temps if before is None else temps[temps.index < pd.Timestamp(before)]
    return int(((t.index.month == month) & (t.index.day == day)).sum())


def forecast_text(target):
    """Live mode: the official condition text, verbatim, + fetch timestamp."""
    path = os.path.join(DS, "forecast_edmonton_citypage.xml")
    root = ET.parse(path).getroot()
    issued = root.findtext("forecastGroup/dateTime[@zone='UTC']/timeStamp")
    lines = []
    for fc in root.findall("forecastGroup/forecast")[:3]:
        lines.append(f'"{fc.findtext("period")}: {fc.findtext("textSummary")}"')
    return issued, lines


def main():
    args = sys.argv[1:]
    if "--date" in args:
        target = pd.Timestamp(args[args.index("--date") + 1])
    else:
        target = pd.Timestamp.today().normalize() + pd.Timedelta(days=1)
    today = pd.Timestamp.today().normalize()
    historical = target < today

    print(RULE)
    print("EDMONTON SIDEWALK-ICE COMPLAINT RISK — DAILY NEIGHBOURHOOD RANKING")
    print(RULE)

    in_season, msg = season_check(target)
    if not in_season:
        print(f"Target        : {target.date()}")
        print(f"Status        : {msg}")
        print(RULE)
        sys.exit(4)

    counts = load_daily_counts()
    temps = load_daily_temps()
    if historical:
        # Same no-lookahead convention as the backtest
        normals = normals_lookup(temps, before="2025-07-01")
        yrs = weather_years(temps, target.month, target.day,
                            before="2025-07-01")
    else:
        normals = normals_lookup(temps)
        yrs = weather_years(temps, target.month, target.day)
    dev_hist = deviations(temps, normals)
    normal_t = normals.get((target.month, target.day), np.nan)

    if historical:
        obs = temps.get(target, np.nan)
        dev_D = obs - normal_t if not np.isnan(obs) else np.nan
        weather_lines = [
            "HISTORICAL RENDER — OBSERVED weather substituted for the",
            "forecast (no archive of past forecasts exists; per the §3",
            "honesty note this substitution must be stated).",
            f"Observed daily mean {obs:+.1f}°C vs the {normal_t:+.1f}°C normal "
            f"for this date ({yrs} yrs) -> {dev_D:+.1f}°C vs normal.",
        ]
    else:
        dev_D = forecast_dev(target, normals)
        issued, ftxt = forecast_text(target)
        weather_lines = [
            f"Official Environment Canada forecast (snapshot issued "
            f"{issued} UTC), condition text verbatim:",
            *[f"  {t}" for t in ftxt],
            f"Forecast (high+low)/2 vs the {normal_t:+.1f}°C normal for this "
            f"date ({yrs} yrs) -> {dev_D:+.1f}°C vs normal.",
            "Note: the condition text is displayed as issued; the risk score",
            "is NOT conditioned on precipitation (must-never rule #4).",
        ]

    out, meta = score_date(target, dev_D, counts, dev_hist,
                           load_density_tilt())
    flagged, gap_msg = gap_confidence(meta["pool_gap_share"])

    with open(os.path.join(DERIVED, "join_exclusions.json")) as f:
        ex = json.load(f)

    print(f"Target window : {target.date()} + next 48h "
          f"(day {meta['day_of_winter']} of winter)")
    print("Weather input :")
    for w in weather_lines:
        print(f"    {w}")
    print(f"Confidence    : {gap_msg}")
    print(LINE)
    print("Top 10 predicted complaint concentration "
          "(score = expected complaints per 48h):")
    top = out.head(10).copy()
    top = top.rename(columns={"recent_48h_rate": "recent",
                              "seasonal_48h_rate": "seasonal",
                              "density_tilt": "tilt"})
    print(top[["rank", "neighbourhood", "score", "recent", "seasonal",
               "tilt"]].round(2).to_string(index=False))
    print(LINE)
    print("Traceability  : score = (0.5*recent + 0.5*seasonal) * tilt — the")
    print("                frozen procedure in pipelines/SCORING.md; every row")
    print(f"                decomposes into its inputs. Seasonal pool: "
          f"{meta['pool_days']} comparable days.")
    print("Baseline      : 3 complete winters (2023-24, 2024-25, 2025-26) plus")
    print("                2022-23 Jan-Mar rows only (partial winter — never")
    print(f"                compared as a whole season). "
          f"n = {ex['matched']:,} joined complaints.")
    print(f"Exclusions    : {ex['excluded_total']} of {ex['total_rows']:,} "
          f"complaint rows ({ex['excluded_total_pct']}%) excluded from")
    print(f"                neighbourhood-level modelling — "
          f"{ex['excluded_known_mismatch']} "
          f"({ex['excluded_known_mismatch_pct']}%) renamed/mismatched")
    print("                (incl. Oliver -> Wîhkwêntôwin, Chappelle Area) + "
          f"{ex['excluded_no_neighbourhood']} "
          f"({ex['excluded_no_neighbourhood_pct']}%)")
    print("                blank neighbourhood. (must-never rule #6)")
    print("Density note  : built-density tilt uses 2019 rooflines — undercounts")
    print("                post-2019 growth areas (e.g. Chappelle). Density is a")
    print("                built-up-ness proxy, never a shading claim (rule #1).")
    print("Read it right : this ranks where 311 COMPLAINTS are likely to")
    print("                concentrate — NOT verified ice presence. Fewer")
    print("                complaints may mean less ice or fewer reporters. It")
    print("                informs the operations lead's crew plan; it does not")
    print("                dispatch crews (§7).")
    print(RULE)


if __name__ == "__main__":
    main()
