"""XGBoost (Poisson) + Poisson-regression baseline vs the hand-fit scorer.

Feature set, sources, and split documented in FEATURES.md. Decisive metric:
mean top-10 overlap on Feb 1 - Apr 30, 2026 (89 days), identical to
pipelines/backtest_harness.py. Comparators: hand-fit scorer 2.44/10,
naive prior-7-day baseline 2.42/10.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "pipelines"))
sys.path.insert(0, os.path.join(ROOT, ".claude", "skills", "season-confidence-guard"))

from guard import day_of_winter
from risk_scorer import (load_daily_counts, load_daily_temps, normals_lookup,
                         deviations, DOW_WINDOW, KERNEL_C, MISSING_DEV_W, DS,
                         DERIVED)

LAT = 53.5461
TRAIN_END = pd.Timestamp("2025-11-30")
VAL_END = pd.Timestamp("2026-01-30")     # target [D, D+1] ends <= Jan 31
TEST_START = pd.Timestamp("2026-02-01")
TEST_END = pd.Timestamp("2026-04-30")
TOP_N = 10

print("=== building panel ===")
counts = load_daily_counts()
fwd48 = counts.rolling(2).sum().shift(-1)

# ---- hourly weather -> day-level features (temperature only) ----
w = pd.read_csv(os.path.join(DS, "weather_edmonton_intl_a.csv"),
                usecols=["date_and_time", "temperature_degrees_c"])
ts = pd.to_datetime(w["date_and_time"], errors="coerce")
temp = pd.to_numeric(w["temperature_degrees_c"], errors="coerce")
ok = ts.notna() & temp.notna()
h = pd.DataFrame({"ts": ts[ok], "temp": temp[ok]}).sort_values("ts")
h["date"] = h["ts"].dt.normalize()
h["hour"] = h["ts"].dt.hour

day = h.groupby("date")["temp"].agg(tmean="mean", tmin="min", tmax="max",
                                    n_hours="size")
day["t_morning"] = h[h.hour.between(6, 11)].groupby("date")["temp"].mean()
day["t_afternoon"] = h[h.hour.between(12, 17)].groupby("date")["temp"].mean()
day["t_night"] = h[(h.hour < 6) | (h.hour >= 18)].groupby("date")["temp"].mean()
day["thaw_hrs"] = h.assign(x=h.temp > 0).groupby("date")["x"].sum()
day["freeze_hrs"] = h.assign(x=h.temp <= 0).groupby("date")["x"].sum()
sign = (h["temp"] > 0).astype(int)
h["cross"] = sign.diff().abs().fillna(0)
h.loc[h["date"] != h["date"].shift(), "cross"] = 0   # no cross at day joins
day["cross0"] = h.groupby("date")["cross"].sum()

full_idx = pd.date_range(day.index.min(), pd.Timestamp("2026-07-08"), freq="D")
day = day.reindex(full_idx)
day["tmean_lag1"] = day["tmean"].shift(1)
day["tmean_lag2"] = day["tmean"].shift(2)
day["tmean_lag3"] = day["tmean"].shift(3)
day["tmean_7d"] = day["tmean"].rolling(7, min_periods=3).mean().shift(1)
day["thaw_hrs_48"] = day["thaw_hrs"].shift(1) + day["thaw_hrs"].shift(2)
day["freeze_hrs_48"] = day["freeze_hrs"].shift(1) + day["freeze_hrs"].shift(2)
day["cross0_48"] = day["cross0"].shift(1) + day["cross0"].shift(2)
day["temp_missing"] = (day["n_hours"].fillna(0) < 18).astype(int)

daily_means = load_daily_temps()
normals = normals_lookup(daily_means, before="2025-07-01")
dev_hist = deviations(daily_means, normals)
day["dev_normal"] = dev_hist.reindex(day.index)

# astronomical (NOAA approximation)
doy = day.index.dayofyear.values
g = 2 * np.pi / 365.0 * (doy - 1)
decl = (0.006918 - 0.399912*np.cos(g) + 0.070257*np.sin(g)
        - 0.006758*np.cos(2*g) + 0.000907*np.sin(2*g)
        - 0.002697*np.cos(3*g) + 0.00148*np.sin(3*g))
lat_r = np.radians(LAT)
cosH0 = np.clip(-np.tan(lat_r) * np.tan(decl), -1, 1)
day["daylight_hrs"] = 2 * np.degrees(np.arccos(cosH0)) / 15.0
day["noon_elev_deg"] = 90 - np.abs(LAT - np.degrees(decl))
day["weekday"] = day.index.weekday
day["month"] = day.index.month
day["day_of_winter"] = [day_of_winter(d) or 0 for d in day.index]
day["city_recent7"] = counts.sum(axis=1).rolling(7).sum().shift(1)\
    .reindex(day.index)

# ---- per-neighbourhood matrices ----
recent7 = counts.rolling(7).sum().shift(1) / 7 * 2
recent3 = counts.rolling(3).sum().shift(1) / 3 * 2
recent14 = counts.rolling(14).sum().shift(1) / 14 * 2
hist_mean = counts.expanding().mean().shift(2)

# static morphology from the density pipeline cache (rooflines, not Microsoft)
dens = pd.read_csv(os.path.join(DERIVED, "neighbourhood_density.csv"))
dens = dens.set_index("name")[["density", "n_buildings", "sum_roof_area_m2"]]
dens.columns = ["density", "n_buildings", "roof_area"]

# scorer-style weather-weighted seasonal rate per (D, n)
def seasonal_for(D):
    dow_D = day_of_winter(D)
    pool = [d for d in counts.index
            if d <= D - pd.Timedelta(days=2)
            and (dw := day_of_winter(d)) is not None
            and abs(dw - dow_D) <= DOW_WINDOW]
    pool = pd.DatetimeIndex(pool)
    dev_D = dev_hist.get(D, np.nan)
    devs = dev_hist.reindex(pool)
    if np.isnan(dev_D):
        wts = pd.Series(MISSING_DEV_W, index=pool)
    else:
        wts = (1.0 / (1.0 + (devs - dev_D).abs() / KERNEL_C)).fillna(MISSING_DEV_W)
    return fwd48.reindex(pool).mul(wts, axis=0).sum() / wts.sum()

# panel dates: in-season, enough history, target observable
all_dates = [d for d in counts.index
             if day_of_winter(d) is not None
             and d >= pd.Timestamp("2023-01-15")
             and d <= TEST_END]
print(f"panel dates: {len(all_dates)} ({all_dates[0].date()} -> {all_dates[-1].date()})")

seasonal = pd.DataFrame({D: seasonal_for(D) for D in all_dates}).T
seasonal.index.name = None

def stack(mat, name):
    s = mat.loc[all_dates].stack()
    s.name = name
    return s

panel = pd.concat([stack(fwd48, "y"), stack(recent7, "recent7"),
                   stack(recent3, "recent3"), stack(recent14, "recent14"),
                   stack(seasonal, "seasonal_w"), stack(hist_mean, "hist_mean")],
                  axis=1).reset_index()
panel.columns = ["date", "nbhd"] + list(panel.columns[2:])
panel = panel.merge(day, left_on="date", right_index=True, how="left")
panel = panel.merge(dens, left_on="nbhd", right_index=True, how="left")

FEATS = ["recent7", "recent3", "recent14", "seasonal_w", "hist_mean",
         "density", "n_buildings", "roof_area",
         "tmean", "tmin", "tmax", "t_morning", "t_afternoon", "t_night",
         "tmean_lag1", "tmean_lag2", "tmean_lag3", "tmean_7d",
         "dev_normal", "thaw_hrs_48", "freeze_hrs_48", "cross0_48",
         "thaw_hrs", "cross0", "n_hours", "temp_missing",
         "daylight_hrs", "noon_elev_deg",
         "day_of_winter", "weekday", "month", "city_recent7"]

train = panel[panel.date <= TRAIN_END]
val = panel[(panel.date > TRAIN_END) & (panel.date <= VAL_END)]
test = panel[(panel.date >= TEST_START) & (panel.date <= TEST_END)]
print(f"rows: train {len(train):,} | val {len(val):,} | test {len(test):,}")

# ---- models ----
import xgboost as xgb
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

print("\n=== XGBoost (count:poisson) ===")
m = xgb.XGBRegressor(objective="count:poisson", n_estimators=2000,
                     learning_rate=0.05, max_depth=6, min_child_weight=5,
                     subsample=0.8, colsample_bytree=0.8,
                     eval_metric="poisson-nloglik",
                     early_stopping_rounds=50, random_state=42, n_jobs=-1)
m.fit(train[FEATS], train["y"], eval_set=[(val[FEATS], val["y"])], verbose=False)
best_n = m.best_iteration + 1
print(f"early stopping picked {best_n} trees; refitting on train+val (frozen)")
m2 = xgb.XGBRegressor(objective="count:poisson", n_estimators=best_n,
                      learning_rate=0.05, max_depth=6, min_child_weight=5,
                      subsample=0.8, colsample_bytree=0.8,
                      random_state=42, n_jobs=-1)
trval = panel[panel.date <= VAL_END]
m2.fit(trval[FEATS], trval["y"])
test_pred_xgb = m2.predict(test[FEATS])

print("\n=== Poisson regression baseline (same features, same split) ===")
pois = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                     PoissonRegressor(alpha=1e-4, max_iter=2000))
pois.fit(trval[FEATS], trval["y"])
test_pred_pois = pois.predict(test[FEATS])

# ---- evaluation: exact backtest metric ----
def top10_overlap(pred_col):
    t = test[["date", "nbhd", "y"]].copy()
    t["pred"] = pred_col
    overlaps = []
    for D, gdf in t.groupby("date"):
        p = gdf.sort_values(["pred", "nbhd"], ascending=[False, True]).head(TOP_N)
        a = gdf.sort_values(["y", "nbhd"], ascending=[False, True]).head(TOP_N)
        overlaps.append(len(set(p.nbhd) & set(a.nbhd)))
    return float(np.mean(overlaps)), overlaps

xgb_mean, xgb_daily = top10_overlap(test_pred_xgb)
pois_mean, pois_daily = top10_overlap(test_pred_pois)

mae_xgb = float(np.mean(np.abs(test_pred_xgb - test["y"])))
rmse_xgb = float(np.sqrt(np.mean((test_pred_xgb - test["y"])**2)))
mae_pois = float(np.mean(np.abs(test_pred_pois - test["y"])))
rmse_pois = float(np.sqrt(np.mean((test_pred_pois - test["y"])**2)))

print("\n" + "=" * 70)
print("RESULTS — mean top-10 overlap, Feb 1 – Apr 30 2026 (89 days)")
print("=" * 70)
print(f"XGBoost (Poisson objective):   {xgb_mean:.2f} / 10")
print(f"Poisson regression baseline:   {pois_mean:.2f} / 10")
print(f"Hand-fit scorer (shipped):     2.44 / 10")
print(f"Naive prior-7-day baseline:    2.42 / 10")
print(f"\nRegression fit (transparency, not decisive):")
print(f"  XGBoost:  MAE {mae_xgb:.3f}  RMSE {rmse_xgb:.3f}")
print(f"  Poisson:  MAE {mae_pois:.3f}  RMSE {rmse_pois:.3f}")

# per-day comparison vs the shipped scorer
bt = pd.read_csv(os.path.join(DERIVED, "backtest_results.csv"))
comp = pd.DataFrame({"date": sorted(test["date"].unique())})
comp["xgb"] = xgb_daily
comp["pois"] = pois_daily
comp["scorer"] = bt["scorer_overlap"].values
w_ = int((comp.xgb > comp.scorer).sum()); t_ = int((comp.xgb == comp.scorer).sum())
l_ = int((comp.xgb < comp.scorer).sum())
print(f"\nXGB vs shipped scorer, per day: better {w_}, tied {t_}, worse {l_}")

# busy-day split (>= 20 actual complaints in 48h), matching harness context
busy_mask = test.groupby("date")["y"].sum() >= 20
comp["busy"] = comp["date"].map(busy_mask)
print(f"Busy days (n={int(comp.busy.sum())}): "
      f"XGB {comp[comp.busy].xgb.mean():.2f} vs scorer {comp[comp.busy].scorer.mean():.2f}")
print(f"Quiet days (n={int((~comp.busy).sum())}): "
      f"XGB {comp[~comp.busy].xgb.mean():.2f} vs scorer {comp[~comp.busy].scorer.mean():.2f}")

print("\nTop 12 XGBoost feature importances (gain):")
imp = pd.Series(m2.feature_importances_, index=FEATS).sort_values(ascending=False)
print(imp.head(12).to_string())

json.dump({"xgb_top10": xgb_mean, "poisson_top10": pois_mean,
           "scorer_top10": 2.44, "naive_top10": 2.42,
           "xgb_mae": mae_xgb, "xgb_rmse": rmse_xgb,
           "pois_mae": mae_pois, "pois_rmse": rmse_pois,
           "xgb_trees": int(best_n),
           "xgb_vs_scorer_daily": {"better": w_, "tied": t_, "worse": l_},
           "note": ("observed weather substituted for forecast (no archive); "
                    "train <= 2026-01-30, test 2026-02-01..04-30; "
                    "sparse wind/visibility/pressure columns excluded")},
          open(os.path.join(ROOT, "experiments", "xgb_scorer", "results.json"),
               "w"), indent=2)
print("\nSaved experiments/xgb_scorer/results.json")
