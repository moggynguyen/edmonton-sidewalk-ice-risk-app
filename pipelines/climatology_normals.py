"""Fixed pipeline — CLAUDE.md §6 verb 8.

Day-of-winter climatological temperature normal from Edmonton INTL A
(2012 -> present): for each calendar (month, day), the mean of daily-mean
temperatures across all available years, plus how many years fed it.
Nov-Apr days also get a day_of_winter index (Nov 1 = day 1).

This is what puts a number behind "colder/warmer than normal for this
date" (CLAUDE.md §5). It is never used to infer complaint behaviour.

Cached in Knowledge/Dataset/derived/climatology_normals.csv.
"""
import os
import sys

import pandas as pd

DS = os.path.join("Knowledge", "Dataset")
OUT = os.path.join(DS, "derived", "climatology_normals.csv")


def run(force=False):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if not force and os.path.exists(OUT):
        print("Loaded from cache (use --force to recompute).")
        return pd.read_csv(OUT)

    w = pd.read_csv(os.path.join(DS, "weather_edmonton_intl_a.csv"),
                    usecols=["date_and_time", "temperature_degrees_c"])
    ts = pd.to_datetime(w["date_and_time"], errors="coerce")  # drops the
    temp = pd.to_numeric(w["temperature_degrees_c"], errors="coerce")
    ok = ts.notna() & temp.notna()          # 1,488 corrupt timestamps out
    df = pd.DataFrame({"date": ts[ok].dt.date, "temp": temp[ok]})

    # Hourly -> daily mean, but only days with reasonable hourly coverage
    # (>= 18 of 24 hours) so a 2-hour day can't masquerade as a daily mean.
    daily = df.groupby("date").agg(temp_mean=("temp", "mean"),
                                   n_hours=("temp", "size"))
    daily = daily[daily["n_hours"] >= 18].reset_index()
    daily["date"] = pd.to_datetime(daily["date"])
    daily["month"] = daily["date"].dt.month
    daily["day"] = daily["date"].dt.day

    normals = daily.groupby(["month", "day"]).agg(
        normal_temp_c=("temp_mean", "mean"),
        std_c=("temp_mean", "std"),
        years_n=("temp_mean", "size"),
    ).reset_index()

    # Day-of-winter index: Nov 1 = 1 ... Apr 30 = 181/182 (Feb 29 included)
    ref = {}
    idx = 0
    for m, dmax in [(11, 30), (12, 31), (1, 31), (2, 29), (3, 31), (4, 30)]:
        for d in range(1, dmax + 1):
            idx += 1
            ref[(m, d)] = idx
    normals["day_of_winter"] = [
        ref.get((m, d)) for m, d in zip(normals["month"], normals["day"])]

    normals = normals.round({"normal_temp_c": 2, "std_c": 2})
    normals.to_csv(OUT, index=False)
    print(f"Computed normals for {len(normals)} calendar days from "
          f"{len(daily):,} station-days; cached to {OUT}")
    return normals


if __name__ == "__main__":
    n = run(force="--force" in sys.argv)
    print("\nVerification — specific dates:")
    for m, d in [(12, 15), (1, 15), (7, 9)]:
        row = n[(n["month"] == m) & (n["day"] == d)].iloc[0]
        dow = row["day_of_winter"]
        dow_s = f"day {int(dow)} of winter" if pd.notna(dow) else "off-season"
        print(f"  {m:02d}-{d:02d} ({dow_s}): normal {row['normal_temp_c']}°C "
              f"(std {row['std_c']}, from {int(row['years_n'])} years)")
    print("\nMonthly means of the daily normals (believability check):")
    m = n.groupby("month")["normal_temp_c"].mean().round(1)
    print(m.to_string())
