# DEPLOY.md — Edmonton Sidewalk-Ice Risk dashboard on Render

Written 2026-07-15 against the app as it exists today (`dashboard/server.py`
+ `dashboard/static/index.html`, governed chatbot, persistent chat log,
horizon guards). This replaces any earlier deployment notes.

## What runs

- **Start command:** `gunicorn --chdir dashboard server:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 180`
  (`server.py` computes its own project root and `os.chdir`s there, so
  `--chdir dashboard` is all gunicorn needs; `load_data()` runs at import,
  so gunicorn boots warm in ~5 s.)
- **Python:** 3.13 (`.python-version`; `render.yaml` pins `PYTHON_VERSION=3.13.4`).
- **Dependencies (`requirements.txt`):** flask, pandas, numpy, requests,
  gunicorn. `requests` is used by `/api/refresh` and the
  `source-integrity-guard` validator. **geopandas/shapely are deliberately
  NOT required:** they are only imported lazily inside the `force=true`
  refresh branch (density rebuild over re-fetched rooflines) and the
  boundaries-GeoJSON fallback — both paths that never run in production
  because their inputs (`boundaries.geojson`, `neighbourhood_density.csv`)
  ship pre-built in the repo.
- **One worker on purpose:** the data cache lives in module memory (~free
  tier's 512 MB fits one copy, not several).

## Data-dependency approach: ships with the repo (no first-boot fetch)

The app is cache-first and reads everything from files committed to the repo:

| Committed (runtime-required) | Size | Used by |
| :--- | :--- | :--- |
| `Knowledge/Dataset/derived/` (join, density, climatology, backtest, boundaries.geojson, join_exclusions.json, chat_log.csv) | ~21 MB | every endpoint |
| `Knowledge/Dataset/weather_edmonton_intl_a.csv` | 38 MB | risk scorer (daily temps) |
| `Knowledge/Dataset/forecast_edmonton_citypage.xml` | tiny | scorer's forecast deviation |
| `Knowledge/Dataset/snow_on_walk_complaints.csv` | 21 MB | `/api/refresh` re-join + validator |
| `Knowledge/Dataset/neighbourhood_boundaries.csv` | 2.6 MB | validator + geojson fallback |
| `Knowledge/Dataset/manifest.json` | tiny | freshness stamps on `/api/meta` |
| `pipelines/`, `.claude/skills/` | tiny | scorer, guards, validator (imported by server.py) |

**Excluded via `.gitignore`** (would break GitHub's 100 MB/file limit or are
simply not the app): `weather_hourly.csv` (606 MB legacy pull — the app uses
the filtered INTL A file), `rooflines.csv` (149 MB — only the `force=true`
density rebuild needs it, and that path re-fetches it from the API),
`rejected_alternatives/` (450 MB, README kept), `Knowledge/Class Materials/`
(course PDFs), `_staging/`, `__pycache__/`.

**In the repo but not needed at runtime:** `deliverables/` (3.2 MB submission
HTML), `screenshots/` (~2.3 MB), `evaluation/`, `experiments/`, `archive/`,
the write-ups. They ride along for the repo's sake; Render just ignores them.

## `/api/refresh` on Render — works, with two caveats

1. Render's disk is **ephemeral**: a refresh updates the running instance,
   but every redeploy/restart reverts to the committed snapshot. Fine for a
   demo; a persistent disk would be the fix if it ever mattered.
2. `force=true` (rooflines re-fetch + density rebuild) is **not supported on
   the deployed instance** — it needs geopandas, which is intentionally not
   installed. Normal refresh (complaints + weather, re-join, re-climatology)
   works.

## Deploying (exact steps)

1. Push this repo to GitHub (see the render.yaml — it is a Blueprint).
2. On render.com: **New → Blueprint**, pick the repo, Render reads
   `render.yaml` and creates the web service on the free plan.
   (Alternative: New → Web Service and accept the same build/start commands.)
3. First deploy takes a few minutes (pip install + boot). The service is up
   when the logs show the `[load_data] cached 5 scenarios…` line.
4. Free-tier note: the instance sleeps after ~15 min idle; the first request
   after that takes ~1 min to cold-start.

`Procfile` is kept for Heroku-style hosts; Render itself uses `render.yaml`.
(`runtime.txt` is the deprecated Heroku mechanism — replaced here by
`.python-version` + the `PYTHON_VERSION` env var.)
