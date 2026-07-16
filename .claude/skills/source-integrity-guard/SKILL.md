---
name: source-integrity-guard
description: Validates every fetched data source for the sidewalk-ice workspace — row counts vs live count(*), null rates vs documented normals, forecast completeness — and protects last-known-good files via staging/promotion. Runs automatically after Knowledge/fetch_data.py; run validate.py manually to audit current files.
---

# source-integrity-guard

The workspace's first line of defence (CLAUDE.md §6, verbs 4–5). Every other
skill and pipeline step assumes the data it reads passed this guard. It
exists because two real failures were caught only by these checks: the
weather pull silently truncated at 200,000 rows ($limit default) and the
Rooflines pull silently truncated at 235,003 of 384,228 rows (SODA endpoint
cap) — both downloads "succeeded" with exit code 0.

## What it checks

| Source | Checks |
| :--- | :--- |
| `snow_on_walk_complaints.csv` | rows vs live `count(*)` on `9i6v-cqzn` (±1%); nulls: `date_created` ≤2%, `neighbourhood` ≤10% |
| `weather_hourly.csv` (raw) | rows vs live `count(*)` on `ib2b-3mi4` (±1%); nulls: `temperature_degrees_c` ≤20% |
| `weather_edmonton_intl_a.csv` | rows vs live `count(*)` with `$where=station_climate_identifier='3012216'` (±2% — source accrues daily); nulls: temperature ≤15% (normal 3.7%), timestamp ≤1% |
| `rooflines.csv` | rows vs live `count(*)` on `jpxi-a9a5` (±0.1% — static); nulls: `building_height`/`area` ≤2% (normal 0%) |
| `neighbourhood_boundaries.csv` | rows vs live `count(*)` on `65fr-66s6` (±2%); nulls: `name`/`neighbourhood_number` ≤1% |
| `forecast_edmonton_citypage.xml` | ≥12 forecast periods; every period has temperature + condition text; WARN if issued >36h ago |

Null-rate limits are the documented-normal rates from
`Knowledge/data-dictionary.md` plus a margin — a jump past them means the
source changed shape, not that the margin was tight. Column lookup is
header-style agnostic (`Building Height` ≡ `building_height`).

## When it runs

- **Automatically after every fetch:** `Knowledge/fetch_data.py` downloads
  everything into `Knowledge/Dataset/_staging/` and then invokes
  `validate.py --promote-staged`. Staged files that pass **replace** the
  live files; staged files that fail are renamed `*.rejected` and the
  **last known-good file is left untouched**. The fetch script exits with
  the guard's exit code, so a bad fetch fails the whole run loudly.
- **Manually, any time:** `python .claude/skills/source-integrity-guard/validate.py`
  audits the live files in `Knowledge/Dataset/` read-only.
  `--dir <path>` audits any other directory (used for testing the guard
  itself against deliberately corrupted copies).

## Output contract

- Each check prints one line: `[PASS|FAIL|WARN|SKIP] <file> <check> <specific reason>`
  — a failure always names the file, the check, and the numbers
  (e.g. `local 61,693 vs live count(*) 123,411 (beyond ±2.0%) — silent
  truncation`), never a generic error.
- Exit code 0 = all pass (warnings allowed), 1 = any FAIL, 2 = crash.
- `Knowledge/Dataset/manifest.json` records per file: `fetched_at`,
  `status`, `rows_or_periods`, `validated_at`. **Downstream rule (feeds
  `honest-render-guard`): any output built on a file whose `fetched_at` is
  not from the current day must display that date — a stale file is never
  presented as current data.** The forecast staleness WARN (>36h) is the
  in-guard version of the same rule.

## Adding a source

Add an entry to `SPECS` in `validate.py`: dataset id, optional `$where`,
count tolerance, and null limits for the columns the workspace actually
reads. Set limits from *measured* normal rates (document them in
`Knowledge/data-dictionary.md` first), not guesses.
