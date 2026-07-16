# CLAUDE.md — Edmonton Winter Sidewalk-Ice Risk Workspace

## 1. User Stories

Three stories, sharpest first, per the course's convergence method. Story
#1 is the one this workspace must not fail — the person any evaluation or
critic plays. Stories #2 and #3 are real candidates considered from the
same data and explicitly set aside, not future features or partially-
served scope — they exist to show the choice of Story #1 was a decision,
not a default. Checked against the common failure mode of splitting one
decision cosmetically across two personas (two people making the "same
Monday review"): all three stories here represent genuinely different
decision cadences — daily (Story #1), seasonal (Story #2), and per-
complaint (Story #3) — not one decision told three ways.

**Story #1 (must not fail — the workspace is built and tested against
this one alone):**

**Role:** Sarah Okonkwo — Roads Operations Supervisor, Winter Maintenance,
who sets tomorrow's crew plan every morning and answers for whether the
city's sidewalks are meeting its own service standard.

Every winter morning before shift assignments, Sarah needs to know where
complaints are about to spike — not where they already have. The City's
own Snow and Ice Control Procedure (Bylaw 16620) commits to maintaining
most city sidewalks to a safe, passable surface within 14 days of snowfall
ending — missing that window in a given neighbourhood is a real, citable
failure, not just a bad feeling. Before the workspace, she had yesterday's
raw complaint count and one citywide forecast for a city of 407
neighbourhoods, so she'd spread crews evenly or chase yesterday's hot
spot, then explain to her supervisor why a neighbourhood slipped past the
standard with no one sent. Now she opens the daily ranking — ten
neighbourhoods, each decomposed into recent activity, seasonal norm, and
built density — and sends crews to the ones actually drifting toward
missing that 14-day commitment, a plan she can defend against the city's
own published standard, not a guess she's stuck justifying.

- **On the hook for:** justifying next-day crew allocation when a
  neighbourhood drifts toward missing the city's 14-day sidewalk service
  standard with no one sent.
- **What she does today without this:** sets tomorrow's plan off
  yesterday's raw complaint count and a single citywide forecast, with no
  neighbourhood-level lead time.
- **What changes:** a daily-refreshed ranked list of neighbourhoods by
  predicted risk, each entry traceable to the forecast/history/density
  inputs driving it.

**Short version: As Sarah, I want to see tomorrow's predicted complaint
hotspots by neighbourhood before I set the morning crew plan, so that
crews reach areas about to miss the city's service standard instead of
arriving after residents have already been calling for days.**

**Story #2 (considered, explicitly not served):**

**Role:** David Chen — Materials & Logistics Coordinator, Roads
Operations, setting sand/salt stock levels before winter starts.

Before the season begins, David needs to know which neighbourhoods
chronically run heavy on ice complaints regardless of any single day's
weather. Before, he had only a running citywide total from last winter
with no neighbourhood breakdown, so stock got spread roughly evenly and
adjusted reactively once complaints started rolling in. This workspace's
daily-refresh design tells him what's likely tomorrow, not what a whole
season's stock plan should look like — this remains a real candidate,
explicitly not served by the current build.

**Short version: As David, I want to see which neighbourhoods chronically
generate ice complaints across seasons, so that I can pre-position
seasonal stock instead of reacting week to week.**

**Story #3 (considered, explicitly not served):**

**Role:** Priya Sharma — Constituency Services Coordinator, Ward
Councillor's Office, answering a resident asking why their sidewalk still
isn't cleared.

When a resident calls asking why their street hasn't been treated, Priya
needs to know if that's genuinely behind schedule for their neighbourhood,
or just normal given current conditions. Before, there was no answer
beyond "we're working on it." This workspace's neighbourhood-level grain
doesn't reach the individual-complaint resolution this question needs —
this remains a real candidate, explicitly not served by the current build.

**Short version: As Priya, I want to know whether a specific complaint is
genuinely slow for its neighbourhood or just normal for current
conditions, so that I can give a resident a defensible answer instead of a
guess.**

## 2. Objective

This lets Sarah Okonkwo, Edmonton's Roads Operations Supervisor for
Winter Maintenance (Story #1), see which neighbourhoods are likely to
generate sidewalk-ice complaints in the next day, so she can pre-position
crews there before the calls come in.

**The stakes are citable, not just felt:** the City's own Snow and Ice
Control Procedure (Bylaw 16620) commits to maintaining most city sidewalks
to a safe, passable surface within **14 days of snowfall ending**. A
neighbourhood drifting past that window is a measurable service failure
against the city's published standard — the ranking exists to catch that
drift while there is still lead time to act on it.

**The mechanism is downscaling, not forecasting.** We take the one citywide
Environment Canada forecast Edmonton already operates on (fetched as
`forecast_edmonton_citypage.xml` — see §5) and combine it with
(a) each neighbourhood's historical complaint rate under similar past
conditions, from the 3-winter complaint history, and (b) a built-density
proxy, to produce a neighbourhood-adjusted ranking. We are redistributing
the existing official forecast across neighbourhoods — **not** inventing a
better forecast. Today Sarah has that forecast as one number for the
whole city and builds tomorrow's plan off yesterday's complaint counts;
this adds the neighbourhood-level lead time. The output always shows the
official forecast's own condition text verbatim (e.g. "Chance of flurries")
alongside the temperatures, so she sees exactly what the city forecast
said — displaying that text is not a precipitation-driven prediction (see
must-never rule #4).

**Near-term only, and why.** The ranking is reliable only about a day ahead —
and the reason is not the calendar date, it is whether the days *before* the
target have already happened. The score leans on each neighbourhood's actual
complaint counts from the trailing week; for a live prediction made on, say,
Nov 1, that trailing week (late October) has already occurred, so `recent` is
simply a real, low number and the ranking computes normally (little snow yet,
low scores — not a failure). For a date months or years in the future, those
trailing days have not happened yet, so there is no recent activity to build
on and the tool does not pretend otherwise. Asking *today* to predict a
future Nov 1 correctly declines; a prediction made *on* Nov 1 works. This is
the same distinction the dashboard chatbot explains in plain language: "the
week before" has to already exist. (Edge case: the earliest winter's opening
week, 2023-11-01, has no prior-winter seasonal history at all, so its seasonal
term is empty; the app degrades that to zero — recent-only — rather than
erroring.)

**Core problem:** Snow-on-walk complaint risk varies sharply by neighbourhood
in ways a single citywide forecast can't capture. The same weather produces
very different complaint loads in different areas, reflecting local built
form and each area's own historical complaint pattern, not just temperature.
The workspace's job is to surface that neighbourhood-level variation against
the official forecast, so crew attention can be directed where complaints
are actually likely.

**The built-density proxy, defined (the only building-derived feature):**
for each neighbourhood, **rooftop-area density = Σ `area` (m²) of rooflines
whose centroid falls inside the neighbourhood polygon ÷ the neighbourhood
polygon's own area (m²)** — a floor-area-ratio-style measure of
built-up-ness, computed once from `rooflines.csv` +
`neighbourhood_boundaries.csv` (project both to a metric CRS first).
There is no distance-to-nearest-building measure: complaints join at
neighbourhood grain only, so a within-neighbourhood distance has no valid
anchor point.

**What this workspace predicts:** where 311 complaints are likely to
concentrate — **not** verified ice presence. A neighbourhood with fewer
complaints may have less ice, or simply fewer residents who report it. This
distinction is load-bearing throughout the spec, not a footnote.

## 3. What Good Looks Like

**Testable criteria:**

- Given a date, the workspace produces a ranked list of Edmonton
  neighbourhoods by predicted complaint risk for the next 24–48 hours,
  each entry traceable to the weather and historical-complaint inputs that
  drove it.
- The workspace states which season/window it is currently operating in
  (in-season: Nov 1–Apr 30) and gracefully declines to produce a
  risk ranking outside that window, stating plainly why (see Scope).
- Every output states the baseline it's compared against (currently: 3
  complete winters — 2023-24, 2024-25, 2025-26 — plus 2022-23 usable only
  for Jan–Mar comparisons) and never implies a longer or more solid history
  than actually exists.
- **Accuracy bar (the ranking must earn its keep):** backtested on a
  held-out slice of winter 2025-26 (Feb 1 – Apr 30, 2026, scoring each day
  using only data available before that day), the workspace's daily
  **top-10** list must beat the **naive baseline** — ranking neighbourhoods
  by their raw complaint count over the **prior 7 days** — on **mean top-10
  overlap** with the 10 neighbourhoods that actually generated the most
  complaints in the following 48 hours. Report both numbers with the build.
  If the model cannot beat the naive baseline, ship the naive baseline and
  say so. (Honesty note: no archive of past forecasts exists, so backtests
  substitute *observed* weather for the forecast input; state this
  substitution wherever backtest results are shown.)

**Backtest result and ship decision (recorded 2026-07-09):** Backtested
against Feb 1 – Apr 30, 2026 (89 days), the scorer achieved mean top-10
overlap of 2.44/10 vs. the naive baseline's 2.42/10 — a marginal, not
decisive, edge (66 of 89 days tied exactly). The topline number alone would
not justify shipping the scorer over the simpler naive baseline.

Three factors informed the decision to ship the scorer anyway:

1. The edge concentrates on operationally-relevant busy days (≥20
   complaints in 48h): scorer 1.40 vs naive 1.31 (n=55) — exactly the days
   where crew-allocation decisions carry real weight. On quiet days (n=34)
   both numbers are tie-breaking artifacts, not meaningful signal either
   way.
2. 59 of 89 backtest days (66%) carried the reduced-confidence flag because
   their seasonal pools overlap the documented 2025 weather gaps — the
   backtest window was itself substantially degraded by a known data
   limitation, which suppresses the test's ability to detect a real effect
   if one exists.
3. Unlike the naive baseline, the scorer decomposes every ranking into its
   three driving components (recent/seasonal/density), which serves Story
   #1's requirement that output be "traceable to the inputs that drove it"
   — a capability the naive baseline cannot provide regardless of accuracy.

This is a marginal-improvement decision, not a strong-win decision, and it
is recorded as such rather than overstated. If a future backtest on cleaner
data (post-2025-gap winters) shows the scorer failing to beat naive, this
decision should be revisited — it is not a permanent verdict.

**Learned-model alternative attempted and not adopted (recorded
2026-07-09):** an XGBoost regressor (Poisson objective, predicting the
same expected-complaints-per-48h quantity) plus a Poisson-regression
baseline were built as a time-boxed experiment (2-day hard stop and
walk-away rule pre-committed) on **corrected data only** — the earlier
ML-course XGBoost could not be reused because it was trained on
since-disproven inputs (pre-2023 complaint rows that don't exist upstream,
and the attribute-less Microsoft footprints). Feature set (31 features:
recent/seasonal complaint signals, temperature aggregates and
freeze–thaw state, astronomical daylight/solar elevation,
rooflines-derived morphology; sparse wind/visibility/pressure columns
excluded outright) and the time-respecting split (train ≤ 2026-01-30,
test = the same Feb 1 – Apr 30 2026 window) are documented in
`experiments/xgb_scorer/FEATURES.md`. On the identical mean top-10
overlap metric: **XGBoost 1.38/10, Poisson regression 1.10/10 — both
clearly below the shipped scorer's 2.44 and the naive baseline's 2.42.**
The walk-away rule was applied: the hand-fit scorer stays. Honest
nuances recorded with the loss: (a) XGBoost slightly beat the scorer on
busy days (1.51 vs 1.40, n=55) — its topline loss is amplified by
quiet days, where the scorer/naive numbers are partly alphabetical
tie-break artifacts that a continuous-valued model can't share in;
(b) the model's own top features were the signals the scorer already
uses (recent14 + recent7 + seasonal_w ≈ 67% of gain), i.e. the added
weather/morphology features carried little extra signal at three
winters of training data; (c) a future iteration would need more
winters of data, a precipitation signal (the `s4ws-tdws` path), and a
busy-day-weighted evaluation target agreed in advance.

**Gold example (real output, not a mock-up):** generated 2026-07-09 by
`honest-render-guard` for Feb 5, 2026 (reproduce with
`python .claude/skills/honest-render-guard/render.py --date 2026-02-05`).
It demonstrates every testable criterion above at once: a ranked list with
per-row decomposition (traceability), the season window stated, the
baseline + N stated, the rule-#5 confidence flag, the rule-#6 exclusion
breakdown, and the observed-weather substitution note required for any
non-live date.

```
========================================================================
EDMONTON SIDEWALK-ICE COMPLAINT RISK — DAILY NEIGHBOURHOOD RANKING
========================================================================
Target window : 2026-02-05 + next 48h (day 97 of winter)
Weather input :
    HISTORICAL RENDER — OBSERVED weather substituted for the
    forecast (no archive of past forecasts exists; per the §3
    honesty note this substitution must be stated).
    Observed daily mean +4.4°C vs the -13.2°C normal for this date
    (12 yrs) -> +17.6°C vs normal.
Confidence    : REDUCED CONFIDENCE: 16% of the historical comparison
                window has no usable weather data (Feb (partial), Mar and
                Dec 2025 — documented weather gaps). The ranking stands
                but leans on a degraded baseline (must-never rule #5).
------------------------------------------------------------------------
Top 10 predicted complaint concentration (score = expected complaints per 48h):
 rank neighbourhood  score  recent  seasonal  tilt
    1     WESTMOUNT   6.48    8.57      3.68  1.06
    2      KIRKNESS   4.35    3.71      4.90  1.01
    3     GRIESBACH   3.56    6.57      0.84  0.96
    4       GARNEAU   3.35    3.43      2.70  1.09
    5      MCKERNAN   3.09    4.86      1.19  1.02
    6     ALLENDALE   3.06    4.29      1.45  1.07
    7      GLENWOOD   2.98    4.57      1.26  1.02
    8       MACEWAN   2.97    3.43      2.12  1.07
    9    WINDERMERE   2.88    4.00      1.91  0.97
   10       RITCHIE   2.71    3.71      1.23  1.10
------------------------------------------------------------------------
Traceability  : score = (0.5*recent + 0.5*seasonal) * tilt — the
                frozen procedure in pipelines/SCORING.md; every row
                decomposes into its inputs. Seasonal pool: 51 comparable days.
Baseline      : 3 complete winters (2023-24, 2024-25, 2025-26) plus
                2022-23 Jan-Mar rows only (partial winter — never
                compared as a whole season). n = 33,130 joined complaints.
Exclusions    : 989 of 34,119 complaint rows (2.9%) excluded from
                neighbourhood-level modelling — 195 (0.57%) renamed/mismatched
                (incl. Oliver -> Wîhkwêntôwin, Chappelle Area) + 794 (2.33%)
                blank neighbourhood. (must-never rule #6)
Density note  : built-density tilt uses 2019 rooflines — undercounts
                post-2019 growth areas (e.g. Chappelle). Density is a
                built-up-ness proxy, never a shading claim (rule #1).
Read it right : this ranks where 311 COMPLAINTS are likely to
                concentrate — NOT verified ice presence. Fewer
                complaints may mean less ice or fewer reporters. It
                informs the operations lead's crew plan; it does not
                dispatch crews (§7).
========================================================================
```

(In live in-season mode the "Weather input" block instead quotes the
official Environment Canada forecast's condition text verbatim with its
issue timestamp — see `honest-render-guard`'s SKILL.md. All neighbourhood
names are exact `neighbourhood_boundaries.csv` `name` values.)

**Must-never-produce list:**

1. Must never claim to detect, model, or predict **shading, shadow direction,
   sun exposure, sidewalk aspect, or melt direction** from the building
   footprints layer. Rooflines' height/area feed a density/built-up-ness
   proxy only, always labelled as such — never "shading."

   *Why (the two-stage refusal, not one):* Shading was refused in two
   separate stages, not one. First, the original building-form source
   (Microsoft Canadian Building Footprints) had zero attributes — no height
   field at all — making shading mathematically uncomputable, not just
   risky. Second, even after Rooflines was adopted and provided real
   `building_height` values (making shading geometrically possible), it was
   refused again: real shadow modelling requires solar position calculation,
   height/orientation-based shadow casting, and projection onto specific
   sidewalk segments — genuine physics/geometry modelling, not a lookup —
   and any result would rest on Rooflines' 2019 vintage, which already
   undercounts new construction in exactly the fast-growing neighbourhoods
   (Chappelle, Heritage Valley) where the claim would matter most. A rough
   shading estimate on outdated geometry, without validated ground truth,
   would look more rigorous than the honest built-density proxy while being
   less verifiable — the opposite of this spec's traceability standard.
   Refused on both technical and epistemic grounds, not merely descoped for
   time.
2. Must never assert "ice conditions are worsening" from raw complaint
   volume trend alone. Volume roughly tripled across the three complete
   winters (2023-24 → 2025-26); this could reflect worse conditions, city
   growth, or increased 311 usage, and the data alone cannot distinguish
   these. Any volume-trend statement must name this ambiguity.
3. Must never compare 2022-23 as a whole-season total against other winters —
   it is missing its Nov–Dec 2022 half. Its role, stated precisely: its
   Jan–Mar rows **are included** in training/baseline calculations (they are
   valid same-window data); the prohibition is on **displaying or comparing
   it as a whole season**.
4. Must never claim a **precipitation-driven** prediction **from the currently
   integrated weather file**. The hourly feed used
   (`weather_edmonton_intl_a.csv`, from `ib2b-3mi4`) has **no
   precipitation/snowfall column** — confirmed against the portal's full
   column list on 2026-07-09, not just our filtered pull. A usable source
   **does exist but is not yet integrated**: "Weather Data (Daily) —
   Environment Canada" (`s4ws-tdws`, same Socrata portal) carries
   `total_rain_mm`, `total_snow_cm`, `total_precipitation_mm`, and
   `snow_on_ground_cm`, with Edmonton INTL A (3012216) covered daily
   2012-04-12 → present and ~99% populated snow values (most other stations
   have these columns 100% null). Until that dataset is fetched, verified,
   and added to the Data section, any precipitation-based claim is
   out of bounds; temperature-driven reasoning is fine. (Boundary case: the
   forecast snapshot's condition text — e.g. "Chance of flurries" — may be
   *displayed verbatim as part of the official forecast*, but the risk
   score must not be **conditioned on** precipitation until the historical
   precipitation source is integrated: we have no complaint-response-to-
   snowfall history to condition on.)
5. Must never present a risk ranking **whose historical baseline/training
   window overlaps** a known weather-data gap (2025: Feb partial, Mar and
   Dec missing entirely) without flagging reduced confidence. The rule is
   about the data *feeding* a prediction — the predicted date itself is
   normally in the future; what triggers the flag is a baseline that leans
   on the gap periods.
6. Must never silently drop or misjoin the complaint rows that cannot be
   assigned to a neighbourhood. The true exclusion from neighbourhood-level
   modelling is **~989 rows (~2.9%), in two components that must both be
   shown**: (a) **195 rows (~0.6%)** tied to the four renamed/mismatched
   neighbourhoods (Oliver → Wîhkwêntôwin, Chappelle Area, Heritage Valley
   Town Centre, Lewis Farms Industrial), and (b) **794 rows (~2.3%)** with a
   blank neighbourhood field entirely. **The handling rule, stated
   concretely: both groups are excluded from neighbourhood-level modelling —
   not manually remapped or imputed — and every neighbourhood-level output
   shows the excluded count and percentage on-screen, broken down into both
   components** (renamed/mismatched + blank), not just the rename count.
   The name-based join covers 99.4% of rows that *have* a neighbourhood;
   quoting that figure alone understates the exclusion.

## 4. Scope

**In scope (smallest valuable version):**

- Daily-refreshable risk ranking of Edmonton neighbourhoods, Nov 1–Apr 30
  only, using: 311 complaint history (2023–present), Edmonton INTL A hourly
  weather (2012–present, with documented 2025 gaps), the Environment Canada
  citywide forecast snapshot (the forward-looking input), and the
  rooftop-area density proxy per neighbourhood (formula in §2).
- Explicit statement of baseline size and any data-quality caveats with
  every output — never presented as more solid than it is.

**Explicitly out of scope:**

- Real shading/shadow modelling (documented as a stretch possibility via
  Rooflines' height field, not attempted in the core build).
- Any analysis outside the Nov–Apr season window — the workspace should
  state plainly that off-season months carry effectively zero historical
  complaint volume (99.96% of all complaints fall Nov–Apr) and decline to
  produce a ranking, rather than generate a meaningless one.
- Address-level or building-level precision — complaints only join to
  neighbourhood grain; the workspace must not imply finer resolution than
  that.
- Pre-2023 complaint analysis — the 311 dataset is a confirmed rolling
  window starting 2023-01-01; earlier history does not exist at this
  source and cannot be recovered by re-fetching.

**Out-of-season anomaly override (a narrow, deliberate exception to the
season gate — not a contradiction of it):** the season gate is calendar-based
and normally declines outside Nov 1 – Apr 30. But a purely calendar rule would
stay silent through a genuine freak off-season event (e.g. a June snowstorm).
So off-season, the workspace still checks real recent activity: if the
trailing-7-day citywide complaint count is **≥ 20** (the off-season norm is
near zero — measured max is 1 complaint/week in May–Oct), it surfaces a
distinct **alert** ("outside the normal season, but recent activity is
unusually elevated — worth investigating") instead of the plain decline. It
still produces **no ranking** — there is no off-season historical baseline to
rank against, so none is fabricated; the anomaly is surfaced honestly and
handed to the human. If off-season activity is normal (near zero), the plain
decline message stands unchanged. The threshold (20) is documented in
`server.py` as `OFF_SEASON_ALERT_7D` with its rationale.

## 5. Data

(See `Knowledge/data-dictionary.md` for full detail — summarized here.
All files live in `Knowledge/Dataset/`; the refresh mechanism for every
source is `Knowledge/fetch_data.py` — re-running it refreshes the live
sources and re-snapshots the forecast.)

| File (`Knowledge/Dataset/…`) | Rows | Range | Refresh | Key caveat |
| :--- | :--- | :--- | :--- | :--- |
| `snow_on_walk_complaints.csv` | 34,119 | 2023-01-01 → present | Daily (live SODA, via fetch_data.py) | Rolling window; no pre-2023 data exists upstream |
| `weather_edmonton_intl_a.csv` | 123,387 hourly | 2012-04 → present | Re-fetchable (live SODA, filtered) | 2025 gaps in Feb/Mar/Dec; no precipitation column; 1,488 corrupt timestamps to drop |
| `forecast_edmonton_citypage.xml` | 12 forecast periods (~6-7 days) | Snapshot at fetch time | Re-fetch daily in season (EC Datamart, via fetch_data.py) | Ephemeral — no archive of past forecasts exists; one citywide value; precipitation is condition *text*, not amounts |
| `rooflines.csv` | 384,228 | Static, 2019 capture | Static (no refresh expected) | 2019 vintage — misses post-2019 construction (Chappelle, Heritage Valley); undocumented Layer split; area feeds the density formula only |
| `neighbourhood_boundaries.csv` | 407 | Static, current | Static (no refresh expected) | ~2.9% of complaint rows can't join: 195 renames/mismatches + 794 blank neighbourhood (see rule #6); name-based join covers 99.4% of the rest |

**Join keys:** complaints `neighbourhood` (name) ↔ boundaries `name`
(case-insensitive), preferred over the `neighbourhood_id`/`neighbourhood_number`
code join (98.4% match vs. 99.4% for names — the two files disagree on codes
for at least two neighbourhoods).

**Exclusion accounting (rule #6, measured by the verb-6 pipeline):** of
34,119 complaint rows, 33,130 (97.1%) join to a neighbourhood; **989
(~2.9%) are excluded from neighbourhood-level modelling — 195 (~0.6%) from
the four documented renames/mismatches + 794 (~2.3%) with a blank
neighbourhood field.** Both components are recorded in
`Knowledge/Dataset/derived/join_exclusions.json` and must appear in every
neighbourhood-level output's on-screen caveat.

**Rooftop-area density (the §2 formula, restated):** per neighbourhood,
Σ rooflines `area` (centroid-in-polygon assignment) ÷ neighbourhood polygon
area, both in m² after projecting to a metric CRS. Computed once; static.

**What the pre-2023 weather years are for:** complaints only exist from
2023, but the 2012–2022 weather history has an explicit job — a
**climatological baseline**: average temperature for each day-of-winter
across all available years, so current/forecast conditions can be described
as "colder/warmer than normal for this date" (as in the §3 gold example).
It is never used to infer complaint behaviour — no complaints exist to pair
with it — and it is separate from the 3-winter complaint baseline.

**Identified but not yet integrated:** "Weather Data (Daily) — Environment
Canada" (`s4ws-tdws`) — daily precipitation/snowfall/snow-on-ground per
station; Edmonton INTL A covered 2012 → present with ~99% populated snow
values. This is the designated path to lifting must-never rule #4; it must go
through the same fetch-verify-document pipeline (count(*) check against the
live API, null-rate verification, data-dictionary entry) before any output
uses it.

**Rejected alternative (documented, not deleted):** Microsoft Canadian
Building Footprints — replaced by Rooflines because it carried no attributes
(bare polygons only) and required manual clipping from a province-wide file;
see `Knowledge/Dataset/rejected_alternatives/README.md`.

## 6. Capabilities — capability-to-form map (Day 2)

Decision order applied per verb, stopping at the first "yes":
(1) native action → (2) skill → (3) subagent → (4) connector →
(5) fixed pipeline. Cheapest form that works wins; the cheapest capability
is the one you don't build.

| # | Verb | Form | Why (first "yes" in the decision order) |
| :-- | :--- | :--- | :--- |
| 1 | Ingest new complaint records (daily) | **Connector** (existing: SODA fetch in `Knowledge/fetch_data.py`) | Q1–Q3 no (nothing to judge — the data lives outside); Q4 yes: reaches the live Socrata API, and the connector already exists as ~10 lines of `requests` — nothing new is built. |
| 2 | Ingest/refresh weather data, drop corrupt timestamps | **Connector** (same script; cleaning rule hard-coded inside it) | Q4 yes, same live SODA source; the drop-corrupt-timestamps rule rides inside the connector as fixed code so it cannot drift run to run. |
| 3 | Fetch the latest citywide forecast snapshot | **Connector** (existing: `fetch_edmonton_forecast()` walking EC Datamart hour folders) | Q4 yes: live external feed (dd.weather.gc.ca); the newest-file walk plus XML parse is the entire connector. |
| 4 | *(added)* Verify a fetched file landed clean | **Skill** — `source-integrity-guard` (instructions + code check) | Q2 yes: the exact same checks — downloaded rows vs live `count(*)`, null rates on key fields, 12/12 forecast periods present — must hold identically on every refresh; this skill exists because two real silent truncations (weather at 200K, rooflines at 235K) were only caught by these checks. |
| 5 | *(added)* Handle a failed or stale fetch | **Skill** — same `source-integrity-guard` | Q2 yes: the fallback is a fixed check-and-degrade rule (keep the last good snapshot, show its age on-screen, never present stale forecast as current), not a judgment to re-make each time. |
| 6 | Join complaints ↔ boundaries, exclude + count unmatched (rule #6) | **Fixed pipeline** | Q1–Q4 no (deterministic transform on local data); Q5 yes: identical inputs must yield the identical exclusion (195 renamed/mismatched + 794 blank = 989 rows) every run, or the on-screen caveat and any audit of it break. |
| 7 | Compute the rooftop-area density proxy (formula in §2) | **Fixed pipeline** (computed once, cached) | Q5 yes: pure geometry over two static files — any run-to-run variation would be a bug, not insight. |
| 8 | Compute the day-of-winter climatological temperature normal | **Fixed pipeline** | Q5 yes: a fixed aggregation over a fixed 2012–present history; reproducibility is the entire point of a "normal." |
| 9 | Score neighbourhood risk (3-winter baseline × citywide forecast, Nov–Apr only) | **Fixed pipeline** | Q5 yes, and load-bearing: the §3 accuracy bar certifies *this exact procedure* on a backtest — a scorer with model judgment inside cannot be certified by that bar, because its outputs aren't reproducible. |
| 10 | Flag and gracefully decline out-of-season or low-confidence requests | **Skill** — `season-confidence-guard` | Q2 yes: a refusal rule that must fire identically every time (date-in-window check + baseline-overlaps-gap check), with the explanation required by §3/§4 — a named bundle, not ad-hoc model discretion. |
| 11 | Produce the daily ranked-risk output with traceable inputs and stated caveats | **Skill** — `honest-render-guard` | Q2 yes: the wording is native-model work, but the labelling discipline (baseline named, N shown, rule-6 exclusion count, partial-season and gap flags, forecast condition text verbatim) must hold identically on every output. |
| 12 | *(added)* Explain a ranking entry's drivers in plain language ("why is Chappelle high?") | **Native action** | Q1 yes: the model reads the entry's traceable inputs (history, density, forecast) and explains them — no scaffolding needed; build nothing. |
| 13 | Run the backtest/accuracy check vs the naive baseline (§3) | **Fixed pipeline** | Q5 yes: this produces a graded, quotable number, so it must be exactly reproducible — it is the scoring pipeline (verb 9) replayed over held-out days plus a fixed overlap metric. |

**Net build:** 3 connectors (all already written in `fetch_data.py`),
3 skills (`source-integrity-guard`, `season-confidence-guard`,
`honest-render-guard`), 5 fixed-pipeline steps (one deterministic daily
job plus a backtest harness), 1 native action, **0 subagents**.
The verb-9 scoring formula, its frozen constants, and the verb-13 backtest
protocol are documented in `pipelines/SCORING.md` — changing any constant
there is a spec change that invalidates the backtest result.

**Where we were tempted to over-build (real calls, recorded):**

- **The risk scorer as model judgment (skill or subagent).** "Let the model
  weigh this neighbourhood's history against the forecast" sounds smarter
  and would be easy to write. Rejected via Q5: the §3 accuracy bar can only
  certify a procedure that returns the same ranking for the same inputs —
  a judgment-based scorer would make the backtest meaningless and the
  gold-example numbers unreproducible. The model's judgment belongs in verb
  12 (explaining), not verb 9 (scoring).
- **A weather/forecast MCP connector.** The connector registry has weather
  servers, and wrapping EC Datamart "properly" was tempting. Rejected via
  "check what already exists": the existing ~30-line fetch in
  `fetch_data.py` already reaches both live sources, and a third-party
  weather connector would reintroduce exactly the ambiguity we refused —
  forecasts from a source other than the official one the city operates on.
- **The backtest as a subagent** ("one distinct decision deserving focused
  attention") briefly fit Q3's wording — but it isn't a decision, it's a
  measurement, and measurements must replay identically: fixed pipeline.

**Zero subagents at current scope:** every non-reproducible judgment either
froze into pipeline design pre-runtime (similarity binning, thresholds,
baseline choice — required by the §3 accuracy bar) or was deliberately
reserved for the human (rule #2's complaint-vs-condition-change ambiguity;
final crew placement). Promotion trigger: if request-handling grows into an
interpretive, negotiated surface rather than mechanical checks,
`season-confidence-guard`'s screening role should become a subagent for
context isolation.

## 7. Human-in-the-Loop / Governance

The human is named: **Sarah Okonkwo, Roads Operations Supervisor, Winter
Maintenance (Story #1).** The workspace informs her decisions; it does not
make them. The boundary below formalizes what §6 already implies — nothing
here is a new rule.

**The workspace decides alone (its own authority):**

- The daily ranked list, the rooftop-area density proxy, the climatological
  normal, and the backtest numbers — *why:* fixed pipelines,
  reproducible-by-design and measured against the §3 accuracy bar (whose
  recorded result is marginal — see §3); there is no judgment call inside
  them to escalate.
- In-season/out-of-season gating, low-confidence (gap-overlap) flagging,
  the rule-#6 exclusion count display, and stale-fetch fallback — *why:*
  mechanical checks held by the three §6 skills; the right behaviour is
  identical every run, so a human adds nothing but latency.

**Must escalate to Sarah, the Roads Operations Supervisor (the workspace
surfaces, flags, and stops):**

- **Any complaint-volume spike that could be a real condition change, a
  311-usage/campaign effect, or a reporting artifact.** *Why:* must-never
  rule #2 — the data cannot distinguish these causes, so the workspace
  presents the spike with the ambiguity named and lets Sarah adjudicate;
  asserting a cause would be manufacturing an answer the data doesn't hold.
- **The actual crew deployment decision.** *Why:* the Objective (§2) — the
  ranking is an input to Sarah's plan, not a replacement for it; the
  workspace never dispatches, instructs, or implies that crews *must* go
  anywhere. Sarah owns the consequence, so Sarah owns the call.
- **A backtest result where the model fails to beat the naive baseline.**
  *Why:* the §3 accuracy bar's fallback ("ship the naive baseline and say
  so") is a product decision, not a mechanical one — the workspace reports
  the underperformance and Sarah confirms the fallback before it ships;
  a silent automatic revert would hide a model failure inside a config
  change.
  *This escalation path was exercised for real on 2026-07-09:* the first
  backtest came back marginal (2.44 vs 2.42) rather than a clear pass or
  fail; Claude Code surfaced the result with its caveats instead of
  deciding unilaterally, and the human (project owner, standing in for
  Sarah's role) made the ship-the-scorer decision recorded in §3. The
  governance boundary functions in practice, not just on paper.
- **Any new, unrecognized neighbourhood-name mismatch beyond the four
  documented renames** (Oliver → Wîhkwêntôwin, Chappelle Area, Heritage
  Valley Town Centre, Lewis Farms Industrial). *Why:* the §6 subagent
  pressure-test — the rule-#6 exclusion logic was designed for exactly
  those four known cases; a *new* mismatch is an interpretive judgment (a
  rename? a data error? a genuinely new neighbourhood?) that the mechanical
  rule wasn't built to adjudicate, so the workspace flags it instead of
  silently extending the exclusion to a case nobody reviewed.

---

## Dashboard application build spec (reproduce this exact app)

This section is load-bearing for reproducibility: a fresh session, given only
this file and `Knowledge/`, should rebuild the same local dashboard. It lives
in `dashboard/` (Flask backend + single-page frontend) and reads the cached
pipeline outputs in `Knowledge/Dataset/derived/`. Every §2 honesty rule and
§3/§6 refusal carries through into the UI in **plain language, never citing
rule numbers on screen**.

### Architecture (four layers)
- **Data:** the cached derived outputs — `complaints_joined.csv`,
  `neighbourhood_density.csv`, `climatology_normals.csv`,
  `join_exclusions.json`, `backtest_results.csv` — plus the live sources
  `snow_on_walk_complaints.csv` and `weather_edmonton_intl_a.csv`, and a
  runtime-written **`derived/chat_log.csv`** (persistent chatbot usage log; see
  `/api/chat`). Scoring and guard code is imported from `pipelines/` and
  `.claude/skills/season-confidence-guard/`.
- **Service:** Flask (`dashboard/server.py`), **cache-first** — `load_data()`
  runs at import, loading derived data and scoring the five scenario dates
  into memory; the heavy pipelines are NOT recomputed every boot.
- **Presentation:** one white/winter-themed SPA
  (`dashboard/static/index.html`), **persistent (sticky) left sidebar holding
  both nav and the page filters**, Chart.js + Leaflet.
- **Governance:** the chatbot's refusal/on-topic/query routing is fixed in
  code; `source-integrity-guard` validates every refresh before promotion.

### Backend endpoints (`dashboard/server.py`)
- `GET /` serves the SPA; `GET /edmonton_logo.svg` the official City wordmark.
- `GET /api/meta` — source freshness (incl. `last_updated`, the most recent of
  the two live sources, formatted in **Mountain Time with an MST/MDT label**;
  storage stays UTC), the 5 scenario dates + labels, exclusion counts,
  score breaks, and `data_range`: `min`, `max` (last date with real complaint
  data), and **`max_predict` = `max` + 1 day** — the freshest date whose full
  trailing-7-day window is real, and the value the date picker's upper bound
  uses. All three are **recomputed live in `load_data()` on every boot and
  after every refresh** (never a cached/stale constant); the frontend re-reads
  them and re-applies the picker bound after each refresh. Note `max` tracks
  the newest *complaint* date, not the fetch time — off-season it sits in late
  June even after a July refresh, because summer has ~zero new complaints. Also
  returns **`chat_stats`** (`{total, declined}` read from the persistent chat
  log) so the chatbot KPIs show real cumulative usage the moment the page loads,
  not 0 until the first question of the session.
- `GET /api/boundaries` — 407 neighbourhood polygons as GeoJSON (WKT parsed
  once, cached to `derived/boundaries.geojson`).
- `GET /api/history?start&end&label` — descriptive history **for a selected
  period** (no params → cached full range; a range recomputes the whole payload
  and is memoized): period total + label, weekday×hour heatmap, monthly
  distribution, per-neighbourhood totals + `nbhd_max`, top-15, citywide and
  per-neighbourhood hour-of-day, busiest hour/day, **weather-coverage %** (for
  the selected days — surfaces the 2025 gaps), day-of-week totals,
  year-over-year winter totals (winters overlapping the range), and the
  density-vs-volume scatter + its correlation `density_r` **and linear-fit
  `density_fit`** (slope/intercept for the trend line). It also carries the
  **per-neighbourhood series that the shared-neighbourhood filter reads
  client-side** (same pattern as `hour_by_nbhd`, so switching neighbourhoods is
  instant and always reflects the current period): `dow_by_nbhd` (7),
  `month_by_nbhd` (12), `season_by_nbhd` (aligned to the shown winter labels),
  and `heat_by_nbhd` (7×24), each with its documented volume gate
  (`dow_min_total` 30, `month_min_total` 50, `season_min_total` 20,
  `heatmap_min_total` 700 — see the threshold section below). And a
  **`resolution`** block — handling time = `date_closed − date_created` on
  matched rows with a valid, non-null, non-negative close date (invalid/missing
  excluded, not guessed): citywide `median_all`/`mean_all`/`p90_all`/`n`, a
  per-neighbourhood `by_nbhd` map of `{median, n}`, and `min_total` (30). It is
  **descriptive only — how long complaints stayed open, never a measure of crew
  size, staffing, or dispatch performance** (no such field exists in the data;
  such a reading would be an unsupported causal claim, same category as the
  refused shading claim). Everything is filtered to the range, so one page-wide
  control keeps all visuals on one window.
- `GET /api/scenario?date=YYYY-MM-DD` — the ranking for **any** date: cached
  scenario dates return instantly; any other date is scored fresh on demand
  (same mechanism as the backtest) and memoized. Includes per-neighbourhood
  rank/score/recent/seasonal/tilt/tier, **`recent_level`/`seasonal_level`**
  (1–5, see below), a **`verdict`** tag, + KPIs (high-risk count, citywide
  predicted total, top neighbourhood + score, day-of-winter, confidence,
  **concentration_pct/_names**), a **`concentration`** block (top-3 share of the
  predicted citywide total + names) and **`citywide_avg`** (mean score per ranked
  neighbourhood, the baseline the ranking rows and side panel compare each area
  against). The computed **"today's insight"** is a **WHERE-to-focus** statement —
  the top-3 neighbourhoods and the % of today's citywide total they carry — never
  a WHEN/time-of-day claim (no hourly breakdown exists).
  - **`recent_level` / `seasonal_level` (1–5, quintile of THIS date's own
    distribution):** for the requested date, each neighbourhood's recent-activity
    value is ranked against *all* ranked neighbourhoods' recent values that day
    and bucketed into fifths — **Level 5 = top 20% that day, Level 1 = bottom
    20%** — and the same is done separately for the seasonal-typical value. The
    cut points come from the real distribution (rank-percentile, `ceil(pct×5)`),
    **not fixed thresholds**, so they self-adjust to a busy vs quiet day; tied
    values (e.g. the many areas at 0 on a quiet day) share one level via averaged
    rank rather than being split arbitrarily (so a lumpy day can legitimately
    leave a level empty). The **density tilt is deliberately NOT levelled** — it
    is already a bounded 0.9–1.1 multiplier and reads fine as-is.
  - **`verdict` (plain-language tag):** derived straight from the risk **tier**
    (the same score bands the map colours and ranking groups use — ≥2 High,
    ≥0.5 Medium, else Low): High→**"Prioritize today"**, Medium→**"Worth a look"**,
    Low→**"Low priority today"**. Deriving it from the tier (not the rounded score)
    guarantees the badge always agrees with the group/map colour a row is shown
    under (no 0.5-boundary mismatch).
  **Horizon guards at the service layer (added after the 2026-07-14 critic
  pass):** any date past `max_predict` (in-season) or earlier than the data
  start + 7 days is `declined` with a plain explanation — the trailing week
  the score leans on either hasn't happened or predates the data — so an API
  consumer can never get the structurally-broken all-zero "Normal confidence"
  ranking the UI date picker used to be the only guard against. Off-season
  far dates keep the (more honest) season decline. Three status values: `ok`;
  `declined` (off-season, too-early, or too-far, plain message); and
  **`anomaly`** (off-season but
  trailing-7-day citywide complaints ≥ `OFF_SEASON_ALERT_7D` = 20 — an alert,
  never a ranking). A first-winter opening date with an empty seasonal pool
  degrades NaN scores to zero (recent-only) instead of erroring.
- `GET /api/trend?nbhd&start&end` — one neighbourhood's day-by-day ACTUAL
  recorded complaints over a range, plus (as a separate series) the model's
  scored expectation on any scenario dates inside the range — never blended.
- `GET /api/backtest` — the 89-day held-out backtest series (scorer vs naive
  daily top-10 overlap + means), powering the Prediction page's "model track
  record" look-back.
- `POST /api/refresh?force=` — **incremental (Option B):** re-fetch only
  complaints + Edmonton INTL A weather to `_staging/`, validate+promote via
  `source-integrity-guard` (last-good preserved on failure), re-run the join
  + climatology pipelines, reload cache. Density/boundaries only re-run on
  `force=true` (static rooflines). Returns `ok` + a report; on any failure
  keeps serving last-good data. **Deployment-driven code change (2026-07-15):**
  `server.py` originally imported `density_proxy` at module top, but that
  module needs geopandas/shapely — not included in the production
  `requirements.txt` — so the import was made **lazy, scoped inside
  `do_refresh()`'s `force=true` branch only** (the sole code path that uses
  it). The server now boots without the geo stack; the consequence, stated
  in `DEPLOY.md`, is that `force=true` refresh is not supported on the
  deployed instance (normal refresh works).
- `POST /api/chat` — the governed chatbot (below). Every interaction is
  appended to a **persistent log** `derived/chat_log.csv` (columns: `timestamp`
  in Mountain Time, `question`, `outcome` = answer/refused/offtopic/clarify, and
  `reason` — the refusal/redirect explanation when applicable). The governance
  KPIs (`total`, `declined` = refused + offtopic) are **recomputed from this log
  in `load_data()` on every boot**, so they survive server restarts instead of
  resetting to 0 — and the log doubles as durable evidence-of-use.

### Frontend pages (`dashboard/static/index.html`, single file)
White/winter theme. A **full-width top banner spans above both sidebar and
content**: official City of Edmonton logo, dashboard title, the "student
prototype, not an official City tool" disclaimer, and the single
**"Last updated: [Mountain Time]"** line + Refresh button — no small
corner-logo or decorative snowflake. Below it: a **persistent (sticky) left
sidebar** + page content.

**The sidebar holds nav AND the page filters together, and stays visible on
scroll** (`position:sticky; top:0; height:100vh` with its own overflow) so the
user never has to scroll back up to re-filter. Under the 4-item nav sits a
**Filters** block whose groups show per active page: **Neighbourhood** (shared,
on Historical + Prediction), **Period** + custom range (Historical), **Date**
(Prediction), and **Show-on-map risk tier** (Prediction); How-to-Use and Ask-a-
Question show no filter groups. The **Neighbourhood selection is shared across
pages** — one control in the sidebar, so selecting an area on Historical carries
into Prediction's panel/map and vice versa (setting it while on Prediction opens
that area's side panel and re-styles the map; the shared dropdown and both pages
can never disagree). Because the Prediction filters live in this same styled
sidebar, the Prediction filter bar automatically matches Historical's styling
(the earlier plain Prediction date/tier bar is gone). Period, Date and tier
filters remain page-specific; only Neighbourhood is shared.
1. **How to Use** (landing) — plain language, no rule numbers, laid out as
   **scannable icon cards** (icon left, bold heading + 1–2 sentences right —
   the same row style as "how to interact"), not prose paragraphs. Four
   labelled groups in order: **"What this tool does"** (cards: ranks the next
   **48 hours** of complaint risk; informs the plan, you decide; open it fresh
   each morning = rolling "next 48h from now"; what a risk score means = one
   combined 48-hour number, not split by day); **"How far ahead can this
   predict?"** (renamed from the old "near-term only — why") — a small **visual
   timeline** ✓ *the week before* → ✓ *tomorrow* → ✕ *months out*, with a
   one-line caption (a prediction needs the real week just before the target;
   a far-future date doesn't have it); **"How to interact with the app"**
   (four icon rows, each icon + bold heading + 1–2 sentences, kept current with
   the app: **filter from the sticky sidebar** — period/date/tier/neighbourhood,
   neighbourhood shared across pages; **click a chart to filter everything else**
   on Historical — busiest bar / map / density scatter / handling-time bar →
   neighbourhood, volume-by-winter → period, heatmap cell / hour bar → hour focus
   (both hour charts linked), click again to clear; **click a map neighbourhood**
   on Prediction → the side-panel breakdown with score band, verdict tag and 1–5
   levels; **click a ranking row to expand it** → the three-column High/Medium/Low
   ranking, each row opening its mini-bar breakdown); and **"Good to know (honest
   limits)"** (a 2-column grid of
   compact icon cards: complaints-not-ice, winter-only + off-season alert,
   short 3-winter history, 2025 weather gaps, neighbourhood grain / ~3%
   exclusion, 2019 building data). A **collapsed "Glossary & data sources"**
   `<details>` holds the reference detail. The old "who it's for" and "what
   each page shows" sections were deliberately removed. "Next 48 hours" wording
   is used consistently here and everywhere — no "next two days" /
   day-1-vs-day-2 phrasing anywhere in the app.
2. **Historical Patterns** — real recorded history only. **Three shared
   controls** drive the page (the "one control, everything responds" principle —
   no duplicate chart-local filters): (a) a **period filter** in the sidebar
   (All 3 winters · 2023-24 · 2024-25 · 2025-26 · custom From/To) driving **every
   visual at once** via `GET /api/history?start&end&label` (recomputes + memoizes
   the whole payload per range); (b) the **shared Neighbourhood selector** in the
   sidebar (with a **✕ Clear selection** button shown only when one is active)
   that, when set, switches **every neighbourhood-aware visual** to that area at
   once — the map highlight, the day-by-day trend, the per-neighbourhood
   hour-of-day bar, the day-of-week bars, the month/season-shape bars, the
   volume-by-winter bars, the weekday×hour heatmap, and the handling-time chart —
   and stays shared with the Prediction page; and (c) an **hour-focus selector**
   (kept in the Hour section, next to the two hour charts it drives). One window,
   one neighbourhood, one hour focus — nothing silently shows a different slice.
   The **busiest-neighbourhoods bar and the handling-time bar list *every*
   neighbourhood** that clears the relevant threshold (not just the top 15), each
   inside a **fixed-height scroll frame** so the full ranking is reachable while
   the card keeps its size.
   Each neighbourhood-aware chart **defaults to citywide/"All" when no
   neighbourhood is selected** and switches to the per-neighbourhood view (with
   its own documented volume gate) when one is picked, exactly like the existing
   hourly and trend charts. **Expected, correct side effect:** narrowing the
   period *or* focusing a low-volume neighbourhood thins the data, so
   weather-coverage drops (a single winter includes the 2025 gaps → ~69%) and
   the **family of per-chart volume gates** (below) fire more often — surfaced
   honestly, not suppressed. Layout, coarse to fine: **6 KPI cards** (period
   total, busiest neighbourhood, busiest hour, busiest day, **typical time to
   close a complaint — median days**, weather-coverage % — all for the selected
   period); a **Where** block (choropleth map with green-to-red volume scale +
   legend *outside* the map; **busiest-neighbourhoods bar with a period-dynamic
   title**, e.g. "Busiest neighbourhoods (2024–25 winter)"; **density-vs-
   complaints scatter** with its honest `r` **and a deliberately understated
   dashed grey linear trend line, labelled on-chart "Linear trend (r = 0.2 —
   weak)"** — line + label recompute with the period, so it looks as
   unconvincing as the relationship actually is, and the **selected
   neighbourhood's dot is highlighted amber** while all dots stay plotted); a
   **How-long-complaints-take-to-close** card (handling time — see §handling-time
   below); then **Month**
   (monthly bars, neighbourhood-aware) then **Week** (day-of-week bars +
   year-over-year winter volume, both neighbourhood-aware, 2022-23 flagged
   partial, showing only winters overlapping the range) then **Day**
   (per-neighbourhood day-by-day trend — **no own date picker; it follows the
   shared period + neighbourhood**, defaulting to the busiest neighbourhood
   until one is picked) then **Hour** (weekday×hour heatmap in the green-to-red
   scale, neighbourhood-aware with its own scaled gate + a citywide/per-
   neighbourhood hour-of-day bar that follows the shared neighbourhood). **The
   two Hour-section charts share one Hour-focus state**: clicking a heatmap cell
   *or* an hour-of-day bar (or using the Hour-focus dropdown) sets the same
   focused window, and **both charts re-render together** — the heatmap dims
   out-of-window cells, the bar fades out-of-window hours — so they can never
   show a different hour. Every visual has a specific plain-language insight
   caption; each is labelled history, not prediction. **Power BI-style
   click-to-filter cross-filtering** is wired on every chart with a real filter
   dimension — the busiest-neighbourhoods bar, the map, the density scatter, and
   the handling-time bar set the shared **Neighbourhood** filter; a heatmap cell
   or an hour-of-day bar sets the local **Hour-focus** (linked, above); a
   volume-by-winter bar sets the **Period**. The **day-of-week and month bars
   have no click handler at all** (hover-only) — an earlier round gave them a
   cosmetic highlight-on-click, but it changed no state and served no function
   (no "day of week" or "month" filter exists elsewhere to drive, and hovering
   already shows the count), so it was removed. See §cross-filtering below;
   clicking a chart and using the dropdowns are equivalent, interchangeable ways
   to set the same shared filter state.
3. **Prediction** — the decision view. The **Date** picker (any date in
   `data_range`) and **risk-tier** filter live in the sidebar; the page keeps the
   **5 starred scenario quick-picks** with a plain-language note explaining what
   each example date demonstrates (busy day, quiet day, reduced-confidence,
   a day the model got wrong, out-of-season decline). A computed **"Today's
   insight — where to focus"** box, styled as a **distinct hero card** (unique
   brand-blue gradient with white text — the single boldest box on the page, a
   "start here" that shares its style with nothing else): instead of a bare
   citywide stat it names the **top-3 neighbourhoods and the share of the
   predicted citywide total they carry** ("Focus on X, Y and Z first — together
   ~N% of today's total"), a decision-relevant **WHERE** statement — it never
   claims anything about **WHEN** in the day (the model has no hourly breakdown).
   A **top strip laid out as two side-by-side blocks**: on the left, the **6 KPI
   cards arranged as two rows of three** (all visually matched — high-risk count,
   citywide predicted total, highest-risk area + its count, **concentration
   ("Top 3 = N%")**, day-of-winter, data confidence); on the right, a compact
   **"Top 5 to watch today"** box — five scannable rows (not a table), each a
   neighbourhood with its predicted complaint count and its score as **"N× the
   citywide average"** (reusing the same language as the panel/rows), given a
   distinct accent treatment — brand-blue border with a thicker left edge, soft
   icy-blue gradient tint + light shadow (the sidebar filter panel's gradient
   family) — so it reads as important supporting content, clearly quieter than
   the hero insight card, which stays the single boldest element. Below the
   strip, a **small distribution chart** — a **horizontal** bar per map risk-band
   (`<0.25 … ≥4` labels down the left; 6 bars) counting how many neighbourhoods
   fall in each, coloured with the same green→red ramp — visualising the citywide
   48-hour total as "many low, a few high" (reuses per-neighbourhood scores; no
   new computation). It sits in a **fixed-height `position:relative` wrapper
   (`.distwrap`, 220px)**: the canvas uses `maintainAspectRatio:false`, so it MUST
   have a height-constrained parent or it grows unbounded (an earlier missing
   constraint rendered it >1000px tall) — the same wrapper/height rule the
   Historical scroll-frame charts use, and the pattern to reuse for any future
   `maintainAspectRatio:false` chart. All 6 bars + labels fit with no scrolling.
   It is **two-way cross-filtered** with the map/selection (kept at exactly 6 bars):
   **clicking a bar** highlights exactly that band's neighbourhoods on the map
   (dark outline + full opacity, everything else dimmed) with a plain-language
   line ("Highlighting on the map: the 11 neighbourhoods in the highest band")
   and a Clear control (or click the same bar again); and **selecting a
   neighbourhood** (map click, sidebar dropdown, or a ranking row) outlines its
   band's bar in amber and states its position ("WESTMOUNT is in the highest band
   (≥ 4) today"). A
   weather+confidence banner; the choropleth risk map (green-to-red) as the
   primary visual with a click-to-open side panel that decomposes each
   neighbourhood into plain-language drivers, **anchors its score to the map
   legend's own bands** ("on the map's scale this is the 2–4 band (High risk) —
   about N× the citywide average today", reusing the exact legend labels/colours),
   shows a **plain-language verdict tag** ("Prioritize today" / "Worth a look" /
   "Low priority today") and gives the two sub-components (**recent activity,
   seasonal typical**) a scannable **1–5 level indicator** (5 dots, filled to the
   quintile of that date's own distribution) beside their existing phrase — the
   **built-up-ness tilt is left as a plain ×multiplier, not levelled** — followed
   by a short clarifying note that **"a level compares this ONE factor to other
   areas today — even a busier-than-usual single factor can still add up to an
   overall Low risk once combined"** (the same note appears in each expanded
   ranking row, addressing real confusion about a high single level under a Low
   overall tier). Directly **below the map** sits an actionable **"Read it right"**
   takeaway (moved out of the side panel): use it to decide **where to send crews
   first**, not as confirmation ice already exists. A **collapsible "how is this
   calculated?"** block; the full ranking shown as **three side-by-side columns
   (High / Medium / Low), each with its count and each scrolling independently**
   (reusing the Historical scroll-frame pattern); collapsed rows show **only the
   neighbourhood name + score** (the past-week/typical figures moved into the
   expand), and **each row expands inline** (click) to a **small 3-bar visual**
   (past-week vs typical share a count scale; built-up-ness is a separate grey
   ×multiplier bar) with the same verdict tag, the level note, and its
   vs-citywide-average multiple — a shape that scans faster than repeated number
   tiles, reusing already-computed data (no new computation). *(Layout note: the
   `.minibars` row must NOT carry a fixed height — an earlier `height:76px` with
   `align-items:flex-end` let the taller column content push its value text up
   over the verdict tag in the narrow tier columns; it now sizes to content, and
   the verdict tag sits in its own row with clear margin.)* Clicking a row both
   expands it **and** sets the shared neighbourhood selection (so the map panel
   and the distribution-chart band marker follow — a ranking row is a selection
   source alongside the map and dropdown). And a
   **collapsible "model track record"** section charting the 89-day backtest
   (scorer vs naive), opened by a short **"you don't need this to make today's
   decision — the ranking already reflects it; it's here if you want to see how
   well-tested the tool is"** note so the backtest reads as optional background,
   not required reading. Off-season dates show the plain decline; an off-season
   anomaly shows the amber alert instead — never a fabricated ranking.
4. **Ask a Question** — the governed chatbot UI: message log with visually
   distinct bubbles (user = brand blue; answer = icy blue; **refused =
   amber**; off-topic/clarify = slate). Example questions are **split into two
   visually distinct groups**: a **"Try these — real answers"** set of normal
   suggestion chips (each returns a real computed answer), and a separately
   labelled, muted/slate **"See what this tool won't guess at"** set of
   **refusal-demo** chips (guaranteed refusals — shading, snowfall, ice-presence)
   styled so they read as proof of the tool's honesty, not as suggestions to
   expect an answer from. **Two governance-transparency KPI cards** — total
   questions asked and the count refused/redirected — **computed from the
   persistent `chat_log.csv`, so they show real cumulative usage on page load and
   survive server restarts** (seeded from `/api/meta`'s `chat_stats`, then live-
   updated per question). (An earlier "% answered directly" middle card was
   removed as redundant — trivially derivable from those two.) A note states no
   free-form LLM is wired in.

### Chatbot routing (fixed order in code — `answer_chat()` in server.py)
Truth and refusals are decided in code, in this order; any optional language
layer would only phrase an already-computed answer (none is configured in
this build, so answers are phrased deterministically — state that plainly if
asked for something that would need it).
0. **Crew WHERE-routing** (added after the 2026-07-14 critic pass, ahead of
   the refusal gate): a crew/staffing mention WITH where-intent ("where
   should I send crews today?", "crews for Garneau on Feb 5 — where first?")
   and WITHOUT a quantity phrase gets real decision support — the date's
   top-3 focus areas (plus the named area's rank if one is given), closing
   that the tool has no crew data and the allocation call is the lead's.
   Quantity phrasings fall through to the resourcing refusal. This fixed the
   gate being simultaneously over-inclusive (bouncing Sarah's core Story-#1
   question) and under-inclusive (new phrasings slipping to the count path).
1. **Refusal gate** (first, regardless of phrasing) — refuse + explain in
   plain English (never citing rule numbers): **resourcing-count asks**
   (incl. bare "staffing"/"need + crew-noun" phrasings)
   ("how many crews/workers/trucks", "how much salt/sand/staff should…",
   send/deploy/dispatch-crews phrasings — the workspace has no crew,
   staffing, or dispatch data, and per §7 it informs the allocation
   decision, never makes it; the refusal redirects to the risk ranking and
   states the crew call is the lead's. This category was added 2026-07-13
   after a real gap: "how many crews should I send to downtown on Feb 5?"
   keyword-matched the complaint-count query path and answered an unrelated
   historical total — worse than no answer. The gate must run before the
   query path so shared keywords can never route around it);
   shading/shadow/sun-exposure;
   snowfall/precipitation-conditioned predictions; hour-of-day predictions;
   ice-presence / "is there ice" claims (vs. complaint predictions);
   address/street-level precision; and causal "why is volume changing" claims.
2. **On-topic gate** — if unrelated to the workspace's data, redirect with
   "here is what I can answer" rather than guessing.
3. **Query path** — computable questions answered by REAL backend
   computation: neighbourhood complaint totals (all-time or a named winter)
   from the cached counts; risk score/rank for a neighbourhood on a date via
   the scorer; and **"which area is riskiest [today/tomorrow/on a date]"** →
   the top-1 of that date's ranking (relative dates resolve in Mountain Time;
   an off-season resolved date returns the decline/anomaly message).
   Unmatched-but-on-topic returns a clarify message + examples.
   A **far-future guard** sits ahead of scoring: a prediction question with a
   far-horizon phrase ("6 months out", "next year", a 2027+ date) returns the
   plain-language explanation of why only near-term works — the trailing week
   before the target has to have already occurred (consistent with §2). A
   **day-split guard** likewise catches "tomorrow only / not two days / 24
   hours / day-by-day" asks (running BEFORE the on-topic gate, since these
   phrasings carry no on-topic keyword — moved there after the 2026-07-14
   critic pass caught it bouncing as off-topic) and explains that the estimate is one combined
   48-hour window (opened fresh each morning for a rolling near-term view),
   never fabricating a day-1/day-2 split by halving the number. A per-session
   counter of refused + off-topic replies is returned as `stats` and shown on
   the chat KPI card.

*Named future extension (not built): a genuine 24-hour-only prediction would
need its own separate backtest before it could be trusted — a shorter window
means less signal per neighbourhood — so the tool deliberately serves the
daily need with a rolling, opened-fresh-each-morning 48-hour estimate rather
than splitting the certified window.*

### Colour theme
Decorative chrome uses the **City of Edmonton brand blue #005087** (sourced
from the city's visual identity / digital style guide) blended with a winter
palette (icy blue `#eaf2f8`, white, silver-blue lines, deep navy sidebar
`#063a5c`). The **green-yellow-red scale is reserved for data severity only**
(risk map, volume choropleth, weekday×hour heatmap) and never appears on
buttons, nav, or headers, so a coloured control can never be mistaken for a
risk indicator. Refusal bubbles are amber; off-topic/clarify are slate — both
distinct from the data scale.

### The per-chart volume gates (why they exist, and why they differ)
Every per-neighbourhood chart is only drawn once that neighbourhood clears a
minimum complaint count; below it, the chart is withheld and an honest "not
enough data" message shows instead — the same discipline as the
reduced-confidence flag and the rule-#6 exclusion display. The thresholds are
**not one shared number**: they are all derived from a single rule so that a
chart with more, finer buckets (which *looks* more precise) must clear a
proportionally higher bar. The rule: a per-neighbourhood chart is trustworthy
at roughly the hour-of-day chart's floor of `HOURLY_MIN_TOTAL / 24 ≈ 4.2`
complaints per bucket, so **each chart's minimum = ~4.2 × its bucket count**,
rounded to a clean number:

| Chart | Buckets | Gate (constant) | Below-gate behaviour |
| :--- | :--- | :--- | :--- |
| hour-of-day bar | 24 | **100** (`HOURLY_MIN_TOTAL`) | hide chart + message |
| month bars | 12 | **50** (`MONTH_MIN_TOTAL`) | hide chart + message |
| day-of-week bars | 7 | **30** (`DOW_MIN_TOTAL`) | hide chart + message |
| volume-by-winter bars | 4 | **20** (`SEASON_MIN_TOTAL`) | hide chart + message |
| weekday×hour heatmap | 168 | **700** (`HEATMAP_MIN_TOTAL`) | **show sparse grid + warning banner** |

The **weekday×hour heatmap is the deliberate special case**: reusing the
24-bucket chart's 100 would let a confident-looking 168-cell grid through on
very thin per-cell data, so its gate scales to `168 × ~4.2 ≈ 700` (7× the
hour-of-day chart, because it has 7× the cells). And rather than a full hidden
state, below-gate it **keeps the grid visible but flags it hard** — a prominent
amber "thin data — read with caution" banner, empty cells greyed, only cells
with real complaints coloured — because seeing the raw sparse pattern (with the
warning) is more honest than hiding it. In practice *no* single neighbourhood
clears 700 at three winters of data (the busiest, Westmount, has ~500), which
is exactly the point the gate is making.

### The handling-time metric (how long complaints take to close)
Handling time = `date_closed − date_created`, computed on matched rows with a
valid, non-null, non-negative close date (~0.3% of matched rows have no close
date and are **excluded, not guessed**). Surfaced as: a citywide **KPI**
("typical time to close a complaint" = **median** days, not mean, so the long
right tail — overall median ≈ 17.7 d, mean ≈ 22.7, p90 ≈ 43.9 — can't dominate
one headline number); and a **per-neighbourhood horizontal bar chart** (median
days, same visual style as the busiest-neighbourhoods chart — a real Chart.js
bar chart, never a text list), which responds to **both** the page period filter
and the shared neighbourhood filter — citywide it shows **every area** that
clears the gate, slowest-first, inside a **fixed-height scroll frame** (not just
the top 15) (**click a bar to set the shared Neighbourhood filter**), and with
a neighbourhood selected it shows that area vs the citywide median (click the
area's own bar to clear), gated by `RESOLUTION_MIN_TOTAL` (**30** closed
complaints for a stable median). **Framing
rule (load-bearing):** this is described *only* as how long complaints stayed
open, **never** as a proxy for crew count, staffing levels, dispatch speed, or
whether the city met its clearing standard — the dataset has no crew/dispatch
fields at all, so any such reading would be an unsupported causal claim, the
same category of overclaim already refused elsewhere in this project (e.g. the
shading refusal). Every caption carries that caveat.

### Cross-filtering (Power BI-style click-to-filter)
Clicking a chart element and using the matching dropdown are **equivalent,
interchangeable ways to set the same filter state** — a chart click routes
through the *same* filter-change logic the dropdowns use (no separate code
path), so after a click the dropdown visually reflects the new selection and
every other chart re-renders exactly as if the dropdown had changed. Click
handlers are added to **every chart that has a real filter dimension to drive**
— five interactions across two categories, plus two deliberate highlight-only
exceptions and two charts with no click:

**Set the shared Neighbourhood filter** (every neighbourhood-comparison chart;
each highlights the selected item amber, keeps all items plotted for
comparison, and clears when the same element is clicked again):
- **"Busiest neighbourhoods" bar → Neighbourhood.** The chart keeps all bars —
  clicking one just focuses the *other* charts, it does not shrink to one bar.
- **Choropleth map polygon → Neighbourhood.** A distinct, stronger action than
  the hover tooltip.
- **Density-vs-complaints scatter → Neighbourhood.** Clicking a dot selects that
  neighbourhood; the selected dot is highlighted (amber, enlarged, bordered) —
  the same emphasis the busiest-neighbourhoods bar uses. All dots stay plotted
  (it remains a citywide comparison chart); clicks on the dashed trend-line
  dataset are ignored. The scatter highlight tracks the shared selection from
  **any** source (dropdown, bar, map, resolution chart, or the scatter itself).
- **Handling-time ("how long to close") bar → Neighbourhood.** Citywide it shows
  every gated area (scrollable); clicking a bar focuses that area (and the chart
  itself switches to the area-vs-citywide comparison). In area mode, clicking the
  area's own bar clears the selection.

**Set the local Hour-focus filter** (page-local, not shared across pages) — the
two Hour-section charts are **linked to one shared Hour-focus state**, so setting
it from either chart re-renders **both**:
- **Weekday×hour heatmap cell → Hour focus.** Clicking a cell focuses that cell's
  part of the day; the clicked hour maps to its containing dropdown bucket
  (overnight / morning / afternoon / evening) so the **Hour-focus dropdown stays
  in sync**. Clicking a cell already in the focused bucket resets to all hours.
- **Hour-of-day bar → Hour focus.** Clicking a bar sets the same Hour-focus
  bucket (the heatmap dims out-of-window cells, the bar fades out-of-window
  hours); clicking a bar already in the focused bucket resets to all hours.

**Set the shared Period filter:**
- **"Volume by winter" bar → Period.** Clicking a winter's bar sets the page
  period to that winter (the partial 2022-23* maps to its custom Jan–Apr 2023
  range).

**Charts with no click handler (hover-only) — deliberate, not an oversight:**
- **Day-of-week bars and month bars.** There is **no "day of week" or "month"
  filter anywhere else in the app** for a click to drive, and hovering already
  shows the exact count a click would surface. An earlier round gave these two a
  cosmetic highlight-on-click; it changed no state and served no function, so it
  was **removed** — they are now plain descriptive charts.
- **Trend chart and (single-series) hour-of-day view** are single-series
  follow-on views of the already-selected neighbourhood, with nothing further to
  pick (the hour-of-day *bar* does, however, participate in the Hour-focus link
  above).

Plus an explicit **✕ Clear selection** control beside the neighbourhood dropdown
in the sidebar. Every click routes through the same shared logic as the
dropdowns, so a dropdown and a chart click can never disagree.

### Logo & attribution
`dashboard/static/edmonton_logo.svg` is the official City of Edmonton wordmark
from Wikimedia Commons (File:City of Edmonton Logo.svg), used for a
non-commercial student prototype; the sidebar disclaimer states on every page
that this is **not an official City of Edmonton tool**.

### Live deployment (GitHub → Render, added 2026-07-15)
The project is hosted on GitHub at
**github.com/moggynguyen/edmonton-sidewalk-ice-risk-app** and deployed live
via Render at **https://edmonton-sidewalk-ice-risk.onrender.com**, with
**Auto-Deploy on commit enabled** — pushes to `main` automatically redeploy.
Free-tier caveat: the instance sleeps after inactivity, so the first load can
take ~50 s to cold-start. The data approach on Render **ships the derived
files (and the two live-source snapshots) with the app** rather than fetching
on boot — the rationale, the runtime-required file list, and the
`/api/refresh` caveats (ephemeral disk; `force=true` unsupported without the
geo stack) are documented in `DEPLOY.md`.

### Regenerate from scratch (procedure)
1. Ensure the derived caches exist (run the `pipelines/` steps once: join,
   density, climatology; they cache to `Knowledge/Dataset/derived/`).
2. Build `dashboard/server.py` to the endpoint spec above; call `load_data()`
   at import so `python dashboard/server.py` (port 5000) boots cache-first in
   ~1s and scores the 5 scenario dates in memory.
3. Build `dashboard/static/index.html` to the four-page spec (sidebar nav;
   Historical Patterns in Month→Week→Day→Hour order; green-to-red for data
   only; plain language, no rule numbers on screen).
4. Fetch the official logo SVG into `dashboard/static/` and serve it.
5. Verify by behaviour: refresh fetches live data and the row count moves;
   the chatbot refuses all seven forbidden topics (including a
   resourcing-count ask like "how many crews should I send to downtown?" —
   the historical gap case) and returns real numbers for
   computable ones (e.g. Westmount total; Kirkness risk on 2026-02-05 equals
   the scorer's own number); out-of-season dates decline; the
   per-neighbourhood hourly chart hides below 100 complaints.
6. Carry every §2 honesty rule and §3/§6 refusal through every endpoint,
   visual, and chatbot response.

---

## Convergence record (locked criteria → candidates → verdicts)

The real convergence and rejection decisions this project made, consolidated
in one place. **Locked criteria, set before choosing:** (1) the data can
honestly carry the claim; (2) a real owner can act on it daily; (3) it needs
the dataset's depth, not a single chart.

| Decision point | Candidate | Verdict |
| :--- | :--- | :--- |
| **User story to serve** | Story #1 — Sarah, daily crew-plan risk ranking | **Chosen** — passes all three criteria; the daily cadence matches the data's daily refresh and the forecast's near-term reliability. |
| | Story #2 — David, seasonal stock pre-positioning | Considered, **explicitly not served** — a real candidate, but a seasonal decision doesn't need (or fit) the daily-refresh design; serving it cosmetically would split one build across two cadences. |
| | Story #3 — Priya, per-complaint "is this slow?" answers | Considered, **explicitly not served** — needs individual-complaint resolution; this workspace's honest grain is the neighbourhood, and implying finer resolution is on the must-never list. |
| **Building-form source** | Microsoft Canadian Building Footprints | **Rejected** — zero attributes (bare polygons, no height field), plus manual clipping from a province-wide file. Kept in `rejected_alternatives/` with a README. |
| | City of Edmonton Rooflines (2019) | **Chosen** — per-building height + area, same Socrata API as everything else; 2019 vintage documented as a standing caveat. |
| **Building-form claim** | Directional shading / sun-exposure modelling | **Rejected twice** (see must-never rule #1) — first mathematically impossible (no heights), then, even with Rooflines' heights, refused on epistemic grounds: real shadow modelling on 2019 geometry without ground truth would look more rigorous than it is. |
| | Rooftop-area density proxy | **Chosen** — Σ roof area ÷ neighbourhood area, honest about being a built-up-ness measure, deliberately capped at a ±10% tilt in the scorer. |
| **Scoring model** | XGBoost (Poisson objective) + Poisson-regression baseline | **Tested and rejected** per the pre-committed walk-away rule — 1.38 and 1.10 mean top-10 overlap vs the hand-fit scorer's 2.44 on the identical metric and split (§3). |
| | Hand-fit frozen scorer (0.5·recent + 0.5·seasonal) × tilt | **Kept** — beats both learned models outright; its marginal edge over the naive baseline (2.44 vs 2.42) shipped on recorded reasons, not oversold. |
| **Precipitation signal** | Condition the score on snowfall via the integrated hourly feed | **Refused** (must-never rule #4) — the feed has no precipitation column; the designated path (`s4ws-tdws` daily data) is identified but not yet fetch-verified, so the claim stays out of bounds until it is. |

**The most instructive rejection: the shading pivot.** Shading was the
original pitch — the hook that made the project sound compelling ("north-
facing sidewalks stay icy while south-facing ones melt by 10am"). When the
first data source made it impossible, a better source appeared that made it
*possible* — and it was refused anyway. That second refusal is the
instructive part: with real building heights in hand, a rough shading score
would have been easy to compute, impressive to present, and impossible to
verify — resting on 2019 geometry that undercounts exactly the fast-growing
areas where the claim would matter most, with no ground truth to check it
against. The honest alternative (a density proxy labelled as such, capped at
a ±10% tilt) is less impressive and more defensible, which is the trade this
whole spec exists to make. The rejection is preserved as must-never rule #1
rather than deleted, so the temptation stays visible.

---

## Regenerate the workspace from a fresh session (procedure)

A fresh Claude Code session, given only this file and `Knowledge/`, rebuilds
the same workspace by following these steps literally. (The dashboard-only
regeneration procedure in the build spec above is step 6 of this one.)

1. **Read this file in full**, then `Knowledge/data-dictionary.md`. Do not
   skim: the must-never rules and the data caveats are load-bearing.
2. **Verify the data** against the sources in §5: run
   `Knowledge/fetch_data.py` to fetch/refresh, then
   `.claude/skills/source-integrity-guard/validate.py` — every row count
   must match a live `count(*)`, null rates must match documented normals,
   the forecast must have 12/12 periods. (Two real silent truncations were
   only ever caught by this check.)
3. **Build the fixed pipelines** per §6 into `Knowledge/Dataset/derived/`:
   `pipelines/join_complaints_boundaries.py` (must reproduce the rule-#6
   exclusion exactly: 989 of 34,119 = 195 renamed/mismatched + 794 blank),
   `pipelines/density_proxy.py` (§2 formula), and
   `pipelines/climatology_normals.py` (2012→present day-of-winter normals).
4. **Build the scorer and backtest** to `pipelines/SCORING.md` — the
   formula, constants, and no-lookahead rules are frozen; changing any of
   them invalidates the certified result. Run
   `pipelines/backtest_harness.py` over Feb 1 – Apr 30, 2026 and reproduce:
   **scorer 2.44/10, naive 2.42/10, 66 of 89 days tied, busy-day split
   1.40 vs 1.31 (n=55)**.
5. **Confirm the three skills** (`.claude/skills/`): `source-integrity-guard`
   (step 2), `season-confidence-guard` (season gate + gap-confidence flags —
   `guard.py` is imported by the scorer and the dashboard), and
   `honest-render-guard` (`render.py --date 2026-02-05` must reproduce the
   §3 gold example verbatim).
6. **Build the dashboard** per the "Dashboard application build spec"
   section above (`dashboard/server.py` + `dashboard/static/index.html`).
7. **Test by behaviour, not code:**
   - `/api/scenario?date=2026-02-05` reproduces the gold example (Westmount
     6.48 = recent 8.57 / seasonal 3.68 / tilt 1.06; Kirkness 4.35 at #2;
     16% reduced-confidence flag).
   - Season gate: 2026-07-10 declines in plain language; horizon guards:
     2027-01-15 (too far) and 2023-01-05 (trailing week predates the data)
     both decline; 2023-11-01 degrades to recent-only zeros without erroring.
   - Chatbot: all seven refusal categories fire under rephrasings
     (resourcing counts incl. "staffing level"; shading; snowfall incl.
     "flurries"/"big dump of snow"; hour-of-day; ice presence; address-level;
     causal-why incl. "why did volume triple") — while "where should I send
     crews on Feb 11 2026?" gets the top-3 decision-support answer, and
     computable questions return real numbers (Westmount 2024-25 = 185).
   - The rule-#6 data note (both components) renders on Historical and
     Prediction; the track-record caption says "MARGINAL — 66 of the 89 test
     days tied exactly."
8. **Run the critic** (`evaluation/CRITIC_BRIEF.md`) in a fresh session as
   the final check — it tests the claims, which is where past defects hid.

### Full file inventory (what the project actually produces)

| File | What it is |
| :--- | :--- |
| `CLAUDE.md` | This living spec — the single source of truth. |
| `WRITEUP.md` | The individual-final write-up (user, build, output, evaluation). |
| `DISTINCTNESS.md` | Distinctness statement vs. the group project. |
| `RUNLOG.md` | Honest log of what was run and learned (evidence of use). |
| `Knowledge/fetch_data.py` | The three connectors — complaints, weather, forecast (+ static fetches). |
| `Knowledge/data-dictionary.md` | Field-level documentation of every source. |
| `Knowledge/Dataset/snow_on_walk_complaints.csv` | 311 complaints, 2023-01-01 → present (34,119 rows at snapshot). |
| `Knowledge/Dataset/weather_edmonton_intl_a.csv` | Hourly temps 2012 → present (2025 gaps documented). |
| `Knowledge/Dataset/forecast_edmonton_citypage.xml` | The EC citywide forecast snapshot (ephemeral; re-fetched in season). |
| `Knowledge/Dataset/rooflines.csv` | 384,228 building rooflines (2019) — feeds the density proxy only. |
| `Knowledge/Dataset/neighbourhood_boundaries.csv` | 407 neighbourhood polygons (WKT). |
| `Knowledge/Dataset/manifest.json` | Fetch metadata written by the connectors. |
| `Knowledge/Dataset/derived/complaints_joined.csv` | The rule-#6 join output (matched rows + join_status). |
| `Knowledge/Dataset/derived/join_exclusions.json` | The audited exclusion accounting (989 = 195 + 794). |
| `Knowledge/Dataset/derived/neighbourhood_density.csv` | The rooftop-area density proxy per neighbourhood. |
| `Knowledge/Dataset/derived/climatology_normals.csv` | Day-of-winter temperature normals. |
| `Knowledge/Dataset/derived/backtest_results.csv` | The 89-day held-out backtest series (scorer vs naive). |
| `Knowledge/Dataset/derived/boundaries.geojson` | Parsed polygons cached for the map. |
| `Knowledge/Dataset/derived/chat_log.csv` | Persistent chatbot usage log (governance KPIs + evidence of use). |
| `Knowledge/Dataset/rejected_alternatives/` | The rejected Microsoft footprints + README (documented judgment). |
| `pipelines/SCORING.md` | The frozen scoring formula + backtest protocol (constants are spec). |
| `pipelines/join_complaints_boundaries.py` | Verb-6 fixed pipeline (join + exclusion count). |
| `pipelines/density_proxy.py` | Verb-7 fixed pipeline (§2 density formula). |
| `pipelines/climatology_normals.py` | Verb-8 fixed pipeline (temperature normals). |
| `pipelines/risk_scorer.py` | Verb-9 fixed pipeline (the frozen scorer). |
| `pipelines/backtest_harness.py` | Verb-13 fixed pipeline (the certified backtest). |
| `.claude/skills/source-integrity-guard/` | SKILL.md + validate.py — fetch validation and staging/promotion. |
| `.claude/skills/season-confidence-guard/` | SKILL.md + guard.py — season gate + gap-confidence flags. |
| `.claude/skills/honest-render-guard/` | SKILL.md + render.py — the labelled daily ranking render. |
| `dashboard/server.py` | Flask backend — endpoints, guards, governed chatbot. |
| `dashboard/static/index.html` | The single-file four-page SPA. |
| `dashboard/static/edmonton_logo.svg` | Official City wordmark (attributed; student-prototype disclaimer). |
| `Procfile` | Web start command (gunicorn) for Heroku-style hosts; Render itself uses `render.yaml`. |
| `render.yaml` | Render Blueprint — free-plan web service, Python 3.13.4, the gunicorn start command. |
| `requirements.txt` | Production dependencies (flask, pandas, numpy, requests, gunicorn — deliberately no geo stack). |
| `.python-version` | Pins Python 3.13 for Render (replaces the deprecated Heroku `runtime.txt` mechanism). |
| `.gitignore` | Keeps the >100 MB sources (rooflines, legacy weather pull, rejected alternatives), staging, and course PDFs out of the repo. |
| `DEPLOY.md` | Render deployment guide — data-ships-with-repo approach, refresh caveats, exact deploy steps. |
| `experiments/xgb_scorer/` | The rejected ML experiment (FEATURES.md documents features + split). |
| `evaluation/CRITIC_BRIEF.md` | The four-decision critic design (who/what/returns/independence). |
| `evaluation/TRIAGE_BEFORE.md` | Pass-1 findings triaged (accept/defer/reject with reasons). |
| `evaluation/TRIAGE_AFTER.md` | Pass-2 re-verification + same-day fixes, honestly annotated. |
| `evaluation/BEFORE_AFTER_SUMMARY.md` | Consolidated findings table + closing judgment. |
| `deliverables/SUBMISSION_Phuc_Minh_Nhat_Nguyen_Sidewalk_Ice_Risk.html` | The single-file final submission (self-contained, embedded screenshots). |
| `screenshots/` | The captured dashboard screenshots embedded in the submission. |
| `archive/pre-flask-static-dashboard/` | The superseded static prototype (historical record only). |

---

## Project deliverables (file map)

One place to find every submission artifact from a cold open of the folder:

- `CLAUDE.md` — this living spec (objective, honesty rules, capability map,
  governance, and the reproducible dashboard build spec).
- `WRITEUP.md` — the individual-final write-up (user, build, output,
  evaluation — including the marginal backtest and the ML walk-away).
- `DISTINCTNESS.md` — the distinctness statement vs. the group project
  (Edmonton Fire Rescue Incident Duration & Workload Monitor).
- `RUNLOG.md` — short honest log of what was run and learned (evidence of
  use: the truncation catches, the shading→density pivot, the exclusion
  recount, the forecast integration, the backtest + ship decision, the ML
  experiment, the five render scenarios, and the dashboard iterations).
- `dashboard/` — the Flask app (`server.py`) + single-page UI
  (`static/index.html`); `pipelines/`, `.claude/skills/`, and
  `Knowledge/` hold the scoring code, the three guard skills, and the data.
  **The one live dashboard file is `dashboard/static/index.html`, served by
  `dashboard/server.py`** (`static_folder = dashboard/static`, route `/` returns
  `static/index.html`) — nothing else in `dashboard/` is part of the running app.
- `Procfile`, `render.yaml`, `requirements.txt`, `.python-version`,
  `.gitignore`, `DEPLOY.md` — the deployment set (GitHub → Render, live at
  https://edmonton-sidewalk-ice-risk.onrender.com; see the "Live deployment"
  note in the dashboard build spec).
- `archive/pre-flask-static-dashboard/` — the original minimal **static** HTML
  prototype (`index.html` + `data/boundaries.js` + `data/snapshots.js`, dated
  2026-07-09), built before the decision to go full-Flask. Moved here 2026-07-13
  (was previously at `dashboard/index.html` + `dashboard/data/`); it is
  superseded, unreferenced, and kept only as historical record with a README —
  do not run or edit it.
