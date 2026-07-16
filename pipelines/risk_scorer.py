"""Fixed pipeline — CLAUDE.md §6 verb 9. The frozen procedure is documented
in pipelines/SCORING.md; constants here must match that document.

Runs fresh each day (no cache): score(n, D) =
  [0.5*recent + 0.5*seasonal(weather-similarity-weighted)] * densityTilt.

CLI (live mode):  python pipelines/risk_scorer.py [--date YYYY-MM-DD]
Declines out-of-season dates (Nov 1 - Apr 30 only). Uses the forecast
snapshot for the weather deviation.
"""
import os
import sys
import xml.etree.ElementTree as ET
from datetime import date, timedelta

import numpy as np
import pandas as pd

DS = os.path.join("Knowledge", "Dataset")
DERIVED = os.path.join(DS, "derived")

# Season window + gap-confidence rules live in the season-confidence-guard
# skill (canonical implementation) — imported, not re-implemented.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, ".claude", "skills",
                                "season-confidence-guard"))
from guard import day_of_winter, season_check, gap_confidence, GAP_FLAG_SHARE  # noqa: E402

# Frozen constants (SCORING.md)
DOW_WINDOW = 7          # +/- days of day-of-winter for the seasonal pool
KERNEL_C = 5.0          # deg C temperature-similarity kernel scale
MISSING_DEV_W = 0.5     # neutral weight when a pooled day has no temperature
BLEND_RECENT = 0.5      # recent vs seasonal blend
TILT_LO, TILT_SPAN = 0.9, 0.2   # density tilt = 0.9 + 0.2*pct_rank
MIN_HOURS_PER_DAY = 18  # daily mean needs >= 18 of 24 hourly readings


def load_daily_counts():
    """Daily complaint counts per neighbourhood — matched rows ONLY (rule #6)."""
    c = pd.read_csv(os.path.join(DERIVED, "complaints_joined.csv"),
                    usecols=["date_created", "nbhd_key", "join_status"])
    c = c[c["join_status"] == "matched"]
    d = pd.to_datetime(c["date_created"]).dt.normalize()
    counts = (pd.DataFrame({"date": d, "nbhd": c["nbhd_key"]})
              .groupby(["date", "nbhd"]).size().unstack(fill_value=0))
    full = pd.date_range(counts.index.min(), counts.index.max(), freq="D")
    return counts.reindex(full, fill_value=0)


def load_daily_temps():
    w = pd.read_csv(os.path.join(DS, "weather_edmonton_intl_a.csv"),
                    usecols=["date_and_time", "temperature_degrees_c"])
    ts = pd.to_datetime(w["date_and_time"], errors="coerce")
    temp = pd.to_numeric(w["temperature_degrees_c"], errors="coerce")
    ok = ts.notna() & temp.notna()
    df = pd.DataFrame({"date": ts[ok].dt.normalize(), "temp": temp[ok]})
    g = df.groupby("date")["temp"].agg(["mean", "size"])
    return g.loc[g["size"] >= MIN_HOURS_PER_DAY, "mean"]


def normals_lookup(daily_temps, before=None):
    """(month, day) -> normal daily-mean temp. `before` limits the years used
    (the backtest passes 2025-07-01 to avoid test-winter leakage)."""
    t = daily_temps if before is None else daily_temps[
        daily_temps.index < pd.Timestamp(before)]
    df = t.to_frame("temp")
    return df.groupby([df.index.month, df.index.day])["temp"].mean().to_dict()


def deviations(daily_temps, normals):
    keys = list(zip(daily_temps.index.month, daily_temps.index.day))
    norm = pd.Series([normals.get(k, np.nan) for k in keys],
                     index=daily_temps.index)
    return daily_temps - norm


def load_density_tilt():
    dd = pd.read_csv(os.path.join(DERIVED, "neighbourhood_density.csv"))
    pct = dd["density"].rank(pct=True)
    return dict(zip(dd["name"], TILT_LO + TILT_SPAN * pct))


def score_date(D, dev_D, counts, dev_hist, tilt):
    """The frozen formula. D: pd.Timestamp; dev_D: target deviation (or NaN).
    Uses only data strictly before D. Returns (DataFrame, meta)."""
    dow_D = day_of_winter(D)
    if dow_D is None:
        raise ValueError(f"{D.date()} is out of season (Nov 1 - Apr 30)")

    fwd48 = counts.rolling(2).sum().shift(-1)  # c48(d) = counts[d] + counts[d+1]

    # Seasonal pool: same day-of-winter window, outcome fully observed pre-D
    pool_dates = [d for d in counts.index
                  if d <= D - timedelta(days=2)
                  and (dw := day_of_winter(d)) is not None
                  and abs(dw - dow_D) <= DOW_WINDOW]
    pool = pd.DatetimeIndex(pool_dates)
    devs = dev_hist.reindex(pool)
    if np.isnan(dev_D):
        w = pd.Series(MISSING_DEV_W, index=pool)
    else:
        w = 1.0 / (1.0 + (devs - dev_D).abs() / KERNEL_C)
        w = w.fillna(MISSING_DEV_W)
    seasonal = fwd48.reindex(pool).mul(w, axis=0).sum() / w.sum()

    recent_win = counts.loc[D - timedelta(days=7): D - timedelta(days=1)]
    recent = recent_win.sum() / 7.0 * 2.0

    base = BLEND_RECENT * recent + (1 - BLEND_RECENT) * seasonal
    tilt_s = pd.Series({n: tilt.get(n, 1.0) for n in base.index})
    score = base * tilt_s

    out = pd.DataFrame({
        "score": score, "recent_48h_rate": recent,
        "seasonal_48h_rate": seasonal, "density_tilt": tilt_s,
    })
    out.index.name = "neighbourhood"
    out = out.reset_index()
    # Deterministic ranking: score desc, then name asc (SCORING.md)
    out = out.sort_values(["score", "neighbourhood"],
                          ascending=[False, True]).reset_index(drop=True)
    out.insert(0, "rank", out.index + 1)

    gap_share = float(dev_hist.reindex(pool).isna().mean())
    meta = {"target_date": str(D.date()), "day_of_winter": dow_D,
            "dev_target_c": None if np.isnan(dev_D) else round(float(dev_D), 2),
            "pool_days": len(pool), "pool_gap_share": round(gap_share, 3),
            "reduced_confidence": gap_share > GAP_FLAG_SHARE}
    return out, meta


def forecast_dev(target, normals):
    """Live mode: next-day (high+low)/2 from the snapshot vs the normal."""
    root = ET.parse(os.path.join(DS, "forecast_edmonton_citypage.xml")).getroot()
    hi = lo = None
    for fc in root.findall("forecastGroup/forecast"):
        t = fc.find(".//temperatures/temperature")
        if t is None or t.text is None:
            continue
        if t.get("class") == "high" and hi is None:
            hi = float(t.text)
        if t.get("class") == "low" and lo is None:
            lo = float(t.text)
        if hi is not None and lo is not None:
            break
    if hi is None or lo is None:
        return float("nan")
    normal = normals.get((target.month, target.day), np.nan)
    return (hi + lo) / 2.0 - normal


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--date" in args:
        target = pd.Timestamp(args[args.index("--date") + 1])
    else:
        target = pd.Timestamp(date.today() + timedelta(days=1))

    in_season, msg = season_check(target)
    if not in_season:
        print(msg)
        sys.exit(4)

    counts = load_daily_counts()
    temps = load_daily_temps()
    normals = normals_lookup(temps)
    dev_hist = deviations(temps, normals)
    tilt = load_density_tilt()
    dev_D = forecast_dev(target, normals)

    out, meta = score_date(target, dev_D, counts, dev_hist, tilt)
    print(f"Risk ranking for {meta['target_date']} "
          f"(day {meta['day_of_winter']} of winter; forecast deviation "
          f"{meta['dev_target_c']}°C vs normal; pool {meta['pool_days']} days"
          f"{'; REDUCED CONFIDENCE - baseline overlaps 2025 weather gaps' if meta['reduced_confidence'] else ''})")
    print(out.head(10).to_string(index=False))
