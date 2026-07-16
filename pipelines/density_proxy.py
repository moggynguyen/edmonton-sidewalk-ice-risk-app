"""Fixed pipeline — CLAUDE.md §6 verb 7.

Rooftop-area density proxy, exactly the §2 formula:
  per neighbourhood: sum of rooflines `area` (m2) for buildings whose
  CENTROID falls inside the neighbourhood polygon, divided by the
  neighbourhood polygon's own area (m2), both in NAD83 / UTM 12N
  (EPSG:26912).

Computed once from two static files; cached in
Knowledge/Dataset/derived/neighbourhood_density.csv.
"""
import os
import sys

import geopandas as gpd
import pandas as pd
from shapely import from_wkt

DS = os.path.join("Knowledge", "Dataset")
OUT = os.path.join(DS, "derived", "neighbourhood_density.csv")
METRIC_CRS = "EPSG:26912"  # NAD83 / UTM zone 12N


def norm(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def run(force=False):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if not force and os.path.exists(OUT):
        print("Loaded from cache (use --force to recompute).")
        return pd.read_csv(OUT)

    # Rooflines: normalize export display-headers to working names
    r = pd.read_csv(os.path.join(DS, "rooflines.csv"))
    cols = {norm(c): c for c in r.columns}
    area_col = cols["area"]
    geom_col = cols["geometrymultipolygon"]
    roofs = gpd.GeoDataFrame(
        {"roof_area_m2": pd.to_numeric(r[area_col], errors="coerce")},
        geometry=from_wkt(r[geom_col].values), crs="EPSG:4326",
    ).to_crs(METRIC_CRS)
    cent = roofs.copy()
    cent["geometry"] = roofs.geometry.centroid

    # Boundaries
    b = pd.read_csv(os.path.join(DS, "neighbourhood_boundaries.csv"), dtype=str)
    nbhd = gpd.GeoDataFrame(
        b[["name", "neighbourhood_number"]],
        geometry=from_wkt(b["geometry_multipolygon"].values), crs="EPSG:4326",
    ).to_crs(METRIC_CRS)
    nbhd["nbhd_area_m2"] = nbhd.geometry.area

    # Centroid-in-polygon assignment, then the formula
    joined = gpd.sjoin(cent, nbhd, how="inner", predicate="within")
    agg = joined.groupby("name").agg(
        sum_roof_area_m2=("roof_area_m2", "sum"),
        n_buildings=("roof_area_m2", "size"),
    )
    out = nbhd[["name", "neighbourhood_number", "nbhd_area_m2"]].merge(
        agg, on="name", how="left")
    out[["sum_roof_area_m2", "n_buildings"]] = (
        out[["sum_roof_area_m2", "n_buildings"]].fillna(0))
    out["density"] = out["sum_roof_area_m2"] / out["nbhd_area_m2"]
    out = out.sort_values("density", ascending=False)
    out.to_csv(OUT, index=False)
    print(f"Computed density for {len(out)} neighbourhoods; "
          f"{int(out['n_buildings'].sum()):,} buildings assigned; cached to {OUT}")
    return out


if __name__ == "__main__":
    df = run(force="--force" in sys.argv)
    pd.set_option("display.width", 140)
    print("\nTop 10 by density:")
    print(df.head(10).to_string(index=False))
    print("\nBottom 5:")
    print(df.tail(5).to_string(index=False))
    print("\nSanity comparison (dense core vs suburban vs river valley):")
    picks = ["ALBERTA AVENUE", "GARNEAU", "DOWNTOWN", "CHAPPELLE",
             "TERWILLEGAR TOWNE", "RIVER VALLEY TERWILLEGAR"]
    sel = df[df["name"].isin(picks)]
    print(sel.to_string(index=False))
