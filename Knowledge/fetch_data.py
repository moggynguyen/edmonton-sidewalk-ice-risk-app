"""
fetch_data.py

Downloads the source datasets for the Edmonton ice-complaints workspace
into Knowledge/Dataset/, alongside your data dictionary and domain notes.
Primary building-form source is City of Edmonton Rooflines (jpxi-a9a5);
the Microsoft building footprints (step 5) are a rejected alternative kept
under Dataset/rejected_alternatives/ — see the README there.
This script IS the refresh mechanism — re-run it any time you want fresh
311 / weather / forecast data.

Downloads land in Knowledge/Dataset/_staging/ first; after all fetches the
source-integrity-guard skill (.claude/skills/source-integrity-guard/) runs
automatically: staged files that pass its checks replace the live files,
staged files that fail are renamed *.rejected and the last known-good live
file is left untouched. This script exits with the guard's exit code.

Usage:
    pip install requests pandas    # if not installed
    python Knowledge/fetch_data.py     (run from the project root)
"""

import os
import re
import subprocess
import sys
import zipfile
import requests

# Live files live in OUT_DIR; fetches land in STAGING_DIR until they pass
# the source-integrity-guard checks.
OUT_DIR = os.path.join("Knowledge", "Dataset")
STAGING_DIR = os.path.join(OUT_DIR, "_staging")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(STAGING_DIR, exist_ok=True)

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir,
                     ".claude", "skills", "source-integrity-guard",
                     "validate.py")

# The Microsoft footprints are a REJECTED alternative (see
# Dataset/rejected_alternatives/README.md); not re-fetched by default.
FETCH_REJECTED_ALTERNATIVES = False


def download(url, filename, params=None):
    """Stream a file to _staging/<filename>, with basic size reporting."""
    path = os.path.join(STAGING_DIR, filename)
    print(f"Downloading {filename} ...")
    with requests.get(url, params=params, stream=True, timeout=120) as r:
        r.raise_for_status()
        total = 0
        with open(path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
                total += len(chunk)
    print(f"  -> saved {path} ({total / 1_000_000:.1f} MB)")
    return path


def fetch_socrata_csv(base_url, filename, limit=200000):
    """
    Edmonton's open data portal runs on Socrata (SODA API). Appending
    .csv and a $limit query param returns the full dataset as CSV instead
    of the default 1000-row JSON preview.
    """
    url = f"{base_url}.csv"
    return download(url, filename, params={"$limit": limit})


def fetch_edmonton_forecast():
    """
    Latest Environment Canada citypage forecast for Edmonton (site s0000045)
    from MSC Datamart. Files land in hourly folders under
    /today/citypage_weather/AB/HH/ with timestamped names, so we walk the
    hour folders newest-first and take the newest English file for the site.
    This is a SNAPSHOT — Datamart keeps only ~30 days; re-run to refresh
    (forecasts are issued ~5am/11am/4pm local, files updated hourly).
    """
    base = "https://dd.weather.gc.ca/today/citypage_weather/AB/"
    site = "s0000045"
    r = requests.get(base, timeout=30)
    r.raise_for_status()
    for h in sorted(re.findall(r'href="(\d\d)/"', r.text), reverse=True):
        r2 = requests.get(f"{base}{h}/", timeout=30)
        files = sorted(re.findall(rf'href="([^"]+_{site}_en\.xml)"', r2.text),
                       reverse=True)
        if files:
            return download(f"{base}{h}/{files[0]}",
                            "forecast_edmonton_citypage.xml")
    raise RuntimeError(f"No citypage XML found for site {site}")


def fetch_and_unzip(url, zip_name):
    """Download a .zip and extract it into Dataset/, then remove the zip."""
    zip_path = download(url, zip_name)
    print(f"  Extracting {zip_name} ...")
    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(OUT_DIR)
    os.remove(zip_path)
    print(f"  -> extracted into {OUT_DIR}/")


if __name__ == "__main__":
    # 1. 311 Snow on Walk Complaints (City of Edmonton, dataset 9i6v-cqzn)
    #    Refreshed daily ~2am by the city. This is your labels dataset.
    fetch_socrata_csv(
        "https://data.edmonton.ca/resource/9i6v-cqzn",
        "snow_on_walk_complaints.csv",
    )

    # 2. Weather data — using Edmonton's own hosted Environment Canada copy
    #    (dataset ib2b-3mi4), same Socrata platform as #1 and #4.
    #    If you instead decide to pull straight from the federal source
    #    (climate.weather.gc.ca, StationID=50149, Climate ID 3012216),
    #    swap this call out — ask me and I'll give you that URL pattern.
    fetch_socrata_csv(
        "https://data.edmonton.ca/resource/ib2b-3mi4",
        "weather_hourly.csv",
        limit=3000000,  # dataset holds ~13 stations of hourly rows; the default
                        # 200000 truncated it to an arbitrary slice
    )

    # 2b. Filter the raw 13-station pull down to the working file: Edmonton
    #     INTL A only (Climate ID 3012216 — the station with populated data
    #     and current coverage). Chunked so the 600+ MB raw file never loads
    #     into memory at once.
    import pandas as pd
    src = os.path.join(STAGING_DIR, "weather_hourly.csv")
    dst = os.path.join(STAGING_DIR, "weather_edmonton_intl_a.csv")
    print("Filtering weather_hourly.csv -> weather_edmonton_intl_a.csv ...")
    first = True
    kept = 0
    for chunk in pd.read_csv(src, chunksize=200_000, dtype=str):
        sub = chunk[chunk["station_climate_identifier"] == "3012216"]
        kept += len(sub)
        sub.to_csv(dst, mode="w" if first else "a", header=first, index=False)
        first = False
    print(f"  -> saved {dst} ({kept:,} rows)")

    # 3. Neighbourhood Boundaries (City of Edmonton, dataset 65fr-66s6)
    #    Static reference data — low churn, but pulled the same way for consistency.
    fetch_socrata_csv(
        "https://data.edmonton.ca/resource/65fr-66s6",
        "neighbourhood_boundaries.csv",
    )

    # 4. City of Edmonton Rooflines (as of 2019) — PRIMARY building-form source
    #    (dataset jpxi-a9a5). 384,228 building polygons with building_height,
    #    area, and ground/rooftop elevation. Static 2019 vintage: misses
    #    post-2019 construction. Live count checked 2026-07-09: 384,228 rows.
    #    NOTE: uses the full-export endpoint, NOT /resource/…?$limit — the SODA
    #    endpoint silently truncated this geometry-heavy dataset at ~235K rows
    #    even with $limit=500000. Always compare the downloaded row count
    #    against $select=count(*) on the live API.
    download(
        "https://data.edmonton.ca/api/views/jpxi-a9a5/rows.csv",
        "rooflines.csv",
        params={"accessType": "DOWNLOAD"},
    )

    # 5. Environment Canada citypage forecast for Edmonton (site s0000045) —
    #    the forward-looking weather input. Snapshot XML; re-run daily in
    #    season to refresh. NOT hosted on data.edmonton.ca (checked
    #    2026-07-09: the portal has no forecast dataset).
    fetch_edmonton_forecast()

    # 6. Microsoft Canadian Building Footprints — REJECTED ALTERNATIVE
    #    (replaced by Rooflines; see Dataset/rejected_alternatives/README.md).
    #    Kept fetchable behind a flag for reproducibility of the write-up.
    if FETCH_REJECTED_ALTERNATIVES:
        fetch_and_unzip(
            "https://minedbuildings.z5.web.core.windows.net/legacy/canadian-buildings-v2/Alberta.zip",
            "Alberta_footprints.zip",
        )

    # 7. Validate everything just fetched, then promote passes into
    #    Knowledge/Dataset/ (failures are rejected; last known-good kept).
    print("\nRunning source-integrity-guard ...")
    rc = subprocess.run([sys.executable, GUARD, "--promote-staged"]).returncode
    if rc == 0:
        print(f"\nAll sources fetched, validated, and promoted into {OUT_DIR}/.")
    else:
        print("\nsource-integrity-guard FAILED for one or more sources — "
              "failed files were rejected and the previous known-good "
              "versions remain in place. See output above for the specific "
              "check that failed.")
    sys.exit(rc)
