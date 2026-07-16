# Data dictionary — Edmonton sidewalk snow/ice complaints workspace

All figures below were verified against the actual files on **2026-07-09**
(not copied from portal descriptions). Fetch mechanism: `Knowledge/fetch_data.py`.
All spatial data is lon/lat WGS84 (EPSG:4326); project to a metric CRS
(e.g. NAD83 / UTM 12N) before any area or distance math.

---

## 1. snow_on_walk_complaints.csv — the labels dataset

- **Source:** City of Edmonton Open Data, 311 Snow on Walk Complaints
  (`9i6v-cqzn`), refreshed daily ~2am.
- **One row =** one 311 complaint about an uncleared sidewalk.
- **Rows:** 34,119 (verified equal to live `count(*)` at fetch time).
- **Date range:** `date_created` 2023-01-01 01:29 → 2026-07-02 09:27.
- **THE caveat: rolling window.** The live API's own min date is
  2023-01-01 — the source retains ~3.5 years only. Pre-2023 history does
  not exist upstream and cannot be re-downloaded. Winter 2022-23 is
  therefore **half-missing** (its Nov–Dec 2022 portion is gone).
- **Key columns:** `date_created`, `date_closed` (0.4% null),
  `neighbourhood` (UPPERCASE name, 2.3% null),
  `neighbourhood_id` (4-digit code, 2.8% null), `ward`, `request_status`,
  `nbhd_latitude`/`nbhd_longitude` (neighbourhood centroid, NOT the
  complaint address — location is neighbourhood-granular only).
- **Seasonality (all years pooled):** Dec–Mar = 98.1% of rows; Nov–Apr =
  99.96%. The 12 rows outside Nov–Apr are stray/late filings, not signal.

## 2. weather_edmonton_intl_a.csv — the weather driver

- **Source:** filtered from Edmonton's hosted Environment Canada hourly
  dataset (`ib2b-3mi4`), station **Edmonton INTL A, Climate ID 3012216**
  (station_id 50149). The unfiltered 13-station pull is kept as
  `weather_hourly.csv` (2,000,948 rows; raw source, not the working file).
- **One row =** one hourly observation at Edmonton INTL A.
- **Rows:** 123,387.
- **Date range:** 2012-04-10 → 2026-07-08 (present), ~97.6% of expected
  hours; every year 2013–2024 is essentially complete (~8,750–8,780 rows
  vs 8,760 hours).
- **THE caveat: 2025 has real gaps.** March, October, and December 2025
  are missing entirely; February 2025 has only 96 of ~672 hours. This sits
  inside the 2024-25 and 2025-26 analysis winters — handle explicitly.
  Also: 1,488 rows carry corrupt timestamps (years like "57719") — drop
  on parse (`errors="coerce"`); there are zero duplicate timestamps after
  that.
- **Key columns:** `date_and_time`, `temperature_degrees_c` (~0% null in
  this station's extract, measured 2026-07-09; the raw 13-station file is
  7.1% null — an earlier 3.7% figure came from the truncated sample and is
  superseded). Sparse columns (`wind_speed_km_h`, `visibility_km`,
  `air_pressure_kpa` — 37–79% null in the 13-station sample) — treat as
  unreliable. **No snowfall/precipitation column** in this hourly feed.

## 3. rooflines.csv — PRIMARY building-form source

- **Source:** City of Edmonton "Rooflines (as of 2019)" (`jpxi-a9a5`).
  Fetched via the **full-export endpoint**
  (`/api/views/jpxi-a9a5/rows.csv?accessType=DOWNLOAD`) — the SODA
  `/resource/…?$limit=` endpoint silently truncated this geometry-heavy
  dataset at ~235K of 384K rows. Always verify downloaded row count
  against live `$select=count(*)`.
- **One row =** one building roofline polygon as captured in the city's
  2019 imagery/LiDAR — a roof outline, with height and area.
- **Rows:** 384,228 (verified equal to live `count(*)`).
- **Static — no date field.**
- **THE caveat: 2019 vintage.** Anything built after 2019 is absent. This
  matters most in fast-growing neighbourhoods (e.g. Chappelle, Heritage
  Valley area) — the same areas that already show join mismatches in the
  complaints data. Density proxies there will understate true built form.
- **Column rename (do this on load, and don't confuse the two forms):**
  the raw export headers are display names; working code uses snake_case:

  | Raw export header       | Working name        | Notes                          |
  |-------------------------|---------------------|--------------------------------|
  | `Layer`                 | `layer`             | see undocumented split below   |
  | `Elevation: Rooftop`    | `elevation_rooftop` | metres ASL                     |
  | `Elevation: Ground`     | `elevation_ground`  | metres ASL                     |
  | `Building Height`       | `building_height`   | metres; 0% null; 1.02–146.84   |
  | `Area`                  | `area`              | m² footprint; 0% null          |
  | `Geometry Multipolygon` | `geometry`          | WKT MULTIPOLYGON, EPSG:4326    |

  (The SODA JSON endpoint returns `the_geom` etc. — a third naming variant.
  The table above is the canonical mapping for this workspace.)
- **Undocumented `Layer` split:** values are `Building` (343,169) and
  `Building_2019` (41,059). The source metadata does not explain the
  distinction. **We treat both as buildings and do not guess at what the
  split means.** If the distinction ever matters, it must be resolved with
  the city, not inferred.
- **USE RULE (load-bearing, matches CLAUDE.md §2):** `building_height` and
  `area` exist but are **NOT used for shading, shadow direction, or sun
  exposure**. The only building-derived feature is the **rooftop-area
  density proxy**: per neighbourhood, Σ rooflines `area` (m²) for buildings
  whose centroid falls inside the neighbourhood polygon ÷ the neighbourhood
  polygon's own area (m²), both after projecting to a metric CRS. There is
  **no distance-to-nearest-building feature** — complaints join at
  neighbourhood grain only, so a within-neighbourhood distance has no valid
  anchor point. Real shadow modelling from heights is a documented stretch
  possibility, not core, and is further limited by the 2019 vintage.

## 4. neighbourhood_boundaries.csv — the geographic frame

- **Source:** City of Edmonton Neighbourhood Boundaries (`65fr-66s6`).
- **One row =** one current neighbourhood polygon.
- **Rows:** 407. **Static** (`effective_end_date` 100% null — all current;
  `effective_start_date` spans 1981 → 2026).
- **THE caveat: name/code drift vs complaints.** ~0.6% of complaint rows
  will not join: `OLIVER` (renamed → Wîhkwêntôwin, 93 rows),
  `CHAPPELLE AREA` (101 rows, and code 5462 disagrees between files),
  `HERITAGE VALLEY TOWN CENTRE` (code 5464 missing), and
  `LEWIS FARMS INDUSTRIAL` (1 row). Join by **name** (99.4% match of
  non-null) or by code (98.4%); handle these four explicitly.
- **Key columns:** `name` (UPPERCASE, matches complaints `neighbourhood`),
  `neighbourhood_number` (matches complaints `neighbourhood_id`),
  `descriptive_name`, `civic_ward_name`, `district`,
  `geometry_multipolygon` (WKT, EPSG:4326).

## 5. forecast_edmonton_citypage.xml — the forward-looking weather input

- **Source:** Environment Canada MSC Datamart citypage forecast, Edmonton
  site `s0000045` (English), fetched from
  `https://dd.weather.gc.ca/today/citypage_weather/AB/<HH>/…_MSC_CitypageWeather_s0000045_en.xml`
  by `fetch_edmonton_forecast()` in `Knowledge/fetch_data.py` (walks hour
  folders newest-first, takes the newest file). Checked 2026-07-09:
  data.edmonton.ca hosts **no** forecast dataset, so this comes straight
  from the federal source.
- **One file =** one snapshot of the official public forecast for the City
  of Edmonton (region "City of Edmonton - St. Albert - Sherwood Park") at
  fetch time. **This is the same single citywide forecast the city already
  operates on** — the workspace downscales it, it does not improve it.
- **Contents (verified on the saved snapshot):** 12 forecast periods
  (day/night out ~6-7 days), each with high/low `temperature`, condition
  `textSummary`/`abbreviatedForecast` (in winter: "Flurries", "Snow",
  "Light snow" wording), `pop` (probability of precipitation, often blank),
  plus current conditions, an `hourlyForecastGroup`, `regionalNormals`,
  `windChill`, and `warnings` blocks. 0 of 12 periods missing temperature
  or condition in the verified snapshot.
- **Refresh cadence:** forecasts issued ~5am/11am/4pm local with hourly
  file updates; Datamart retains only ~30 days of files. Re-fetch daily
  (in season) — the saved file is always a point-in-time snapshot.
- **THE caveat: ephemeral, citywide, text-based.** (1) No archive: past
  forecast snapshots cannot be recovered, so any forecast-vs-actual
  evaluation must start accumulating snapshots from now. (2) One value for
  the whole city — all neighbourhood differentiation comes from our
  history/density layers, never from this file. (3) Precipitation comes as
  condition *text* ("Chance of flurries"), not a numeric snowfall amount —
  treat as categorical.

---

## Usable analysis window (all files together)

- **Three complete winters:** 2023-24 (n=4,616), 2024-25 (n=10,435),
  2025-26 (n=13,920). One **partial**: 2022-23 (n=5,147, Jan-onward only —
  usable for Jan–Mar comparisons, never whole-season totals).
- Weather covers all of these; note the 2025 gaps (Feb/Mar and Dec 2025)
  inside the last two winters.
- Complaint volume roughly tripled across the three complete winters —
  do not read raw growth as behaviour change without weather context.

## Rejected alternatives

`Dataset/rejected_alternatives/` holds the original building-form source
(Microsoft Canadian Building Footprints: `Alberta.geojson` + our Edmonton
clip `edmonton_buildings.gpkg`) with a README explaining the replacement:
no attributes at all vs Rooflines' populated height/area, and no clipping
needed. Kept as documented judgment for the write-up.
