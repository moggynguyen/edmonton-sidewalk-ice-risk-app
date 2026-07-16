"""Fixed pipeline — CLAUDE.md §6 verb 13. The §3 accuracy bar, executed
exactly: walk Feb 1 - Apr 30, 2026, no lookahead, scorer top-10 vs the
naive baseline (prior-7-day raw counts) on mean top-10 overlap with the
actual next-48h top-10.

HONESTY NOTES (printed with every result):
- No archive of past forecasts exists, so OBSERVED daily-mean temperature
  of the target date substitutes for the forecast input.
- Climatological normals are recomputed from data before 2025-07-01 only,
  so the test winter cannot leak into its own normals.
"""
import os
import sys
from datetime import timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from risk_scorer import (load_daily_counts, load_daily_temps, normals_lookup,
                         deviations, load_density_tilt, score_date)

BT_START = pd.Timestamp("2026-02-01")
BT_END = pd.Timestamp("2026-04-30")
TOP_N = 10


def top_n_names(series, n=TOP_N):
    """Deterministic top-N: value desc, name asc."""
    df = series.to_frame("v").reset_index()
    df.columns = ["name", "v"]
    df = df.sort_values(["v", "name"], ascending=[False, True])
    return list(df.head(n)["name"])


def main():
    counts = load_daily_counts()
    temps = load_daily_temps()
    # No-lookahead normals: exclude the test winter entirely
    normals_bt = normals_lookup(temps, before="2025-07-01")
    dev_hist = deviations(temps, normals_bt)
    tilt = load_density_tilt()

    fwd48 = counts.rolling(2).sum().shift(-1)

    rows = []
    for D in pd.date_range(BT_START, BT_END, freq="D"):
        # (a) scorer top-10 — observed weather substitutes for the forecast
        t = temps.get(D, np.nan)
        norm = normals_bt.get((D.month, D.day), np.nan)
        dev_D = t - norm if not (np.isnan(t) or np.isnan(norm)) else np.nan
        scored, meta = score_date(D, dev_D, counts, dev_hist, tilt)
        pred = list(scored.head(TOP_N)["neighbourhood"])

        # (b) naive baseline: raw counts over the prior 7 days
        naive = top_n_names(
            counts.loc[D - timedelta(days=7): D - timedelta(days=1)].sum())

        # (c) actual top-10 by complaints in the following 48h [D, D+1]
        actual_counts = fwd48.loc[D]
        actual = top_n_names(actual_counts)

        rows.append({
            "date": D.date(),
            "scorer_overlap": len(set(pred) & set(actual)),
            "naive_overlap": len(set(naive) & set(actual)),
            "actual_48h_total": int(actual_counts.sum()),
            "dev_c": None if np.isnan(dev_D) else round(float(dev_D), 1),
            "reduced_confidence": meta["reduced_confidence"],
        })

    r = pd.DataFrame(rows)
    n_days = len(r)
    s_mean, n_mean = r["scorer_overlap"].mean(), r["naive_overlap"].mean()

    print("=" * 74)
    print(f"BACKTEST — {BT_START.date()} to {BT_END.date()} "
          f"({n_days} days, all scored)")
    print("=" * 74)
    print(f"Scorer  mean top-10 overlap with actual next-48h top-10: "
          f"{s_mean:.2f} / 10")
    print(f"Naive   mean top-10 overlap (prior-7-day raw counts):    "
          f"{n_mean:.2f} / 10")
    diff = s_mean - n_mean
    wins = int((r.scorer_overlap > r.naive_overlap).sum())
    ties = int((r.scorer_overlap == r.naive_overlap).sum())
    losses = int((r.scorer_overlap < r.naive_overlap).sum())
    print(f"Per-day: scorer better {wins}, tied {ties}, worse {losses}")
    verdict = ("SCORER BEATS NAIVE" if diff > 0 else
               "NAIVE BEATS SCORER — per the accuracy bar, ship the naive "
               "baseline and say so (escalate per §7)" if diff < 0 else
               "EXACT TIE")
    print(f"Verdict: {verdict} (margin {diff:+.2f})")

    # Context splits
    busy = r[r["actual_48h_total"] >= 20]
    print(f"\nOn busier days (actual 48h total >= 20 complaints, "
          f"n={len(busy)}): scorer {busy['scorer_overlap'].mean():.2f} vs "
          f"naive {busy['naive_overlap'].mean():.2f}")
    quiet = r[r["actual_48h_total"] < 20]
    print(f"On quiet days (n={len(quiet)}): "
          f"scorer {quiet['scorer_overlap'].mean():.2f} vs "
          f"naive {quiet['naive_overlap'].mean():.2f}")

    print("\nHONESTY NOTES (accuracy bar, CLAUDE.md §3):")
    print("- Observed daily-mean temperature substituted for the forecast "
          "input (no forecast archive exists).")
    print("- Climatological normals recomputed from pre-2025-07-01 data "
          "only (no test-winter leakage).")
    if r["reduced_confidence"].any():
        print(f"- {int(r['reduced_confidence'].sum())} of {n_days} days "
              f"carried a reduced-confidence flag (seasonal pool overlaps "
              f"the 2025 weather gaps).")

    out = os.path.join("Knowledge", "Dataset", "derived", "backtest_results.csv")
    r.to_csv(out, index=False)
    print(f"\nPer-day results saved to {out}")


if __name__ == "__main__":
    main()
