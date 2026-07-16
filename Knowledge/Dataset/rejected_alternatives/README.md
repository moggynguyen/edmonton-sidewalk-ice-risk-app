# Rejected alternatives — building-form source

**Status: replaced, kept deliberately as documented judgment (not clutter).**

These two files were the workspace's original building-form source:

- `Alberta.geojson` — Microsoft Canadian Building Footprints, Alberta release
  (1,777,439 polygons, ~389 MB, EPSG:4326).
- `edmonton_buildings.gpkg` — the 289,836 of those footprints whose centroid
  falls inside Edmonton's neighbourhood boundaries (our clip, ~49 s to compute,
  saved as GeoPackage so the provincial file never needed reloading).

**Replaced by:** `../rooflines.csv` — City of Edmonton "Rooflines (as of 2019)"
(Socrata dataset `jpxi-a9a5`), on 2026-07-09.

**Why replaced:**

1. **Attributes.** The Microsoft footprints carry no attributes at all — bare
   polygon geometry, empty `properties:{}` on every feature. No height, no
   area, no type. Rooflines has `building_height`, `area`, and ground/rooftop
   elevations on all 384,228 rows (0% null).
2. **No clipping needed.** Rooflines is Edmonton-native; the Microsoft file
   covers all of Alberta and required a bbox scan + centroid-in-boundary clip.
3. **Same platform.** Rooflines lives on the same Socrata API
   (data.edmonton.ca) as the 311 complaints, weather, and neighbourhood
   boundaries — one consistent fetch path in `Knowledge/fetch_data.py`.

The discovery that the Microsoft footprints had no height attribute is also
what forced the project's reframe: directional shading ("north-facing sidewalks
stay icy") is out of scope; building form is used only as a density /
built-up-ness proxy. See `Knowledge/data-dictionary.md`.
