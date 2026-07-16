# XGBoost experiment — feature set, sources, and reliability status

Rebuild on **verified data only** (nothing from Microsoft footprints;
nothing before the confirmed 2023-01-01 rolling-window start). Every
feature is backward-looking from the target date D except the target-day
weather itself, which follows the existing backtest convention (observed
weather substitutes for the forecast — stated with all results).

Target: `y(n, D)` = complaint count of neighbourhood n over [D, D+1]
(48h), the same quantity the hand-fit scorer outputs. Rows are in-season
(Nov 1 – Apr 30) date × neighbourhood pairs.

## Per-neighbourhood, time-varying (source: complaints_joined.csv, matched rows only)

| Feature | Definition | Reliability |
|---|---|---|
| `recent7` | complaints over [D−7, D−1] ÷ 7 × 2 | verified; identical to scorer's recent term |
| `recent3` | complaints over [D−3, D−1] ÷ 3 × 2 | verified |
| `recent14` | complaints over [D−14, D−1] ÷ 14 × 2 | verified |
| `seasonal_w` | the scorer's weather-similarity-weighted seasonal rate (±7 day-of-winter pool, ≤ D−2, 5 °C kernel) | verified; identical to scorer's seasonal term |
| `hist_mean` | expanding mean of daily complaints up to D−2 | verified; no lookahead |

## Per-neighbourhood, static (source: rooflines.csv via the density pipeline — NOT Microsoft)

| Feature | Definition | Reliability |
|---|---|---|
| `density` | rooftop-area density (§2 formula, cached pipeline output) | verified; 2019 vintage caveat applies |
| `n_buildings` | building count assigned by the same centroid-in-polygon step | verified; same caveat |
| `roof_area` | Σ roofline area (m²) per neighbourhood | verified; same caveat |

## Day-level weather (source: weather_edmonton_intl_a.csv hourly — temperature ONLY)

`wind_speed_km_h`, `visibility_km`, `air_pressure_kpa` are **excluded**:
documented 37–79% null in the data dictionary. Not engineered around —
excluded outright and stated here, per the experiment brief.

| Feature | Definition | Reliability |
|---|---|---|
| `tmean, tmin, tmax` | day D hourly aggregates | verified; NaN on 2025 gap days, XGBoost handles natively (imputed + flagged for Poisson) |
| `t_morning / t_afternoon / t_night` | mean of hours 06–11 / 12–17 / rest | verified, same gap handling |
| `tmean_lag1..3`, `tmean_7d` | prior days' means, 7-day rolling mean | verified |
| `dev_normal` | tmean − climatological normal (normals from pre-2025-07 data, the backtest convention) | verified |
| `thaw_hrs_48, freeze_hrs_48` | hours > 0 °C / ≤ 0 °C over [D−2, D−1] | verified — freeze–thaw state derived purely from temperature crossing 0 °C |
| `cross0_48` | count of 0 °C crossings in hourly series over [D−2, D−1] | verified |
| `thaw_hrs_D, cross0_D` | same for day D itself | observed-substitution convention |
| `n_hours_D` + `temp_missing` | hourly coverage of day D + missingness flag | explicit missingness-awareness for the 2025 gaps |

## Astronomical (no data source — computed from date + Edmonton lat/lon)

| Feature | Definition | Reliability |
|---|---|---|
| `daylight_hrs` | day length from solar declination at 53.55°N | exact; zero data-quality risk |
| `noon_elev_deg` | solar elevation at solar noon | exact |

## Calendar / citywide

| Feature | Definition | Reliability |
|---|---|---|
| `day_of_winter` | Nov 1 = 1 (guard's canonical index) | exact |
| `weekday`, `month` | reporting behaviour varies by weekday | exact |
| `city_recent7` | citywide complaints over [D−7, D−1] | verified |

## Split (time-respecting, no leakage)

- **Train:** in-season dates 2023-01-15 → 2025-11-30
- **Validation (XGBoost early stopping only):** 2025-12-01 → 2026-01-30 —
  after early stopping selects the tree count, the model is refit on
  train+validation (everything ≤ 2026-01-30, so every target window ends
  ≤ 2026-01-31) and frozen. The Poisson baseline trains once on the same
  combined window (it has no early stopping).
- **Test:** 2026-02-01 → 2026-04-30 — the exact held-out window and the
  exact mean top-10 overlap metric from `pipelines/backtest_harness.py`.
  No retuning after seeing test numbers.
