# Edmonton Winter Sidewalk-Ice Risk Workspace — MMA 616 Individual Final Write-Up

## The user and the work it does

This workspace is built for one named person: **Sarah Okonkwo, Roads
Operations Supervisor for Winter Maintenance** at the City of Edmonton.
Every morning in winter she sets a crew plan, and she is on the hook for
justifying next-day crew allocation when a neighbourhood drifts toward
missing the city's own 14-day sidewalk service standard (Bylaw 16620) with
no one sent.
Today she does this with two inputs: yesterday's raw 311 complaint counts,
and a single citywide Environment Canada forecast — one number for a city
of 407 neighbourhoods, with no neighbourhood-level lead time. The
workspace changes exactly one thing: it gives her a daily-refreshed
ranked list of neighbourhoods by predicted sidewalk-ice complaint risk for
the next 48 hours, with every entry traceable to the forecast and history
inputs that drove it.

The mechanism is deliberately modest, and the spec states it as such:
**downscaling, not forecasting**. The workspace takes the one official
forecast the city already operates on and redistributes it across
neighbourhoods using (a) each neighbourhood's complaint history under
similar past conditions and (b) a built-density proxy. It does not claim
to out-forecast Environment Canada. And it is explicit about what it
predicts: where **311 complaints** are likely to concentrate — not
verified ice presence. A neighbourhood with fewer complaints may have less
ice, or simply fewer residents who report it. That distinction is
load-bearing in the spec and appears on every rendered output.

## How it's built

The project's single source of truth is a living `CLAUDE.md` spec —
objective, testable success criteria, a must-never-produce list, data
inventory, a capability-to-form map, and a governance boundary — plus a
data dictionary in `Knowledge/` and a frozen scoring procedure in
`pipelines/SCORING.md`. The spec was cold-read tested partway through the
project (re-read as if by a fresh builder with no context), which surfaced
nine concrete gaps — including one fatal one — that were then fixed. The
sections below show the judgment calls that shaped it, because most of the
build's real work was discovering that the initial plan couldn't be
supported by the data and adjusting honestly.

**The data, and what broke.** Five sources feed the workspace: 311
snow-on-walk complaints (34,119 rows), Edmonton INTL A hourly weather
(123,387 rows, 2012–present), a City of Edmonton building rooflines layer
(384,228 polygons), neighbourhood boundaries (407 polygons), and an
Environment Canada citywide forecast snapshot. Sources are municipal
(City of Edmonton open data) and federal (Environment Canada) rather than
provincial, per the approved project scope. Getting them was not
smooth, and three failures shaped the whole build:

- **Silent truncation, twice.** The first weather download "succeeded"
  with exit code 0 — at exactly 200,000 of ~2 million rows, an arbitrary
  slice of 13 stations spread over seven years (the SODA API's default
  limit). Later, the rooflines dataset truncated at 235,003 of 384,228
  rows *even with an explicit high limit*, a quirk of geometry-heavy
  legacy Socrata datasets that required switching to the full-export
  endpoint. Both were caught only by comparing downloaded row counts
  against a live `count(*)` query — a check that was subsequently
  hardened into a skill (`source-integrity-guard`) that runs after every
  fetch and refuses to overwrite last-known-good files with bad data.
- **The original pitch died on contact with the data.** The initial hook
  was directional shading — "a north-facing sidewalk shaded by buildings
  stays icy while a south-facing one melts by 10am." The building
  footprints layer first chosen (Microsoft Canadian Building Footprints)
  turned out to carry no attributes at all: bare polygons, no heights.
  A time-boxed search found the City of Edmonton's own Rooflines dataset
  (per-building height and area, same API as everything else), which
  replaced Microsoft's — the rejected file is kept in
  `rejected_alternatives/` with a README, as documented judgment rather
  than deleted history. But even with heights available, real shadow
  modelling was genuine modelling work on a 2019-vintage layer, so the
  claim was reframed: building form enters only as a **rooftop-area
  density proxy** (Σ roof area ÷ neighbourhood area), and the spec's first
  must-never rule forbids ever calling it shading.
- **The data is smaller and holier than it looks.** The 311 dataset is a
  rolling window — the live API confirmed its earliest record is exactly
  2023-01-01, so winter 2022-23 is missing its first half and no earlier
  history exists upstream. The weather station's 2025 has real gaps (Feb
  partial; Mar and Dec missing entirely), plus 1,488 corrupt timestamps
  (year "57719"). And 989 complaint rows (~2.9%) cannot be joined to a
  neighbourhood — 195 from four renamed/mismatched neighbourhoods
  (Oliver → Wîhkwêntôwin among them) plus 794 with a blank neighbourhood
  field. That accounting was itself corrected mid-project: the spec
  originally quoted only the 195-row rename component (~0.6%), which
  understated the true exclusion by a factor of five, and the rule was
  rewritten to require both components on every screen.

**The capability-to-form map.** Thirteen verbs were each walked through a
fixed decision order (native action → skill → subagent → connector →
fixed pipeline), taking the cheapest form that works: 3 connectors (all
pre-existing fetch code), 3 skills (`source-integrity-guard`,
`season-confidence-guard`, `honest-render-guard`), 5 fixed pipelines, 1
native action, and **zero subagents**. The zero was pressure-tested rather
than assumed, and the defence is structural: every non-reproducible
judgment in the workspace either froze into pipeline design before
runtime (similarity windows, thresholds, blend weights — required by the
accuracy bar, which can only certify a procedure that returns identical
outputs for identical inputs) or was deliberately reserved for the human
(the complaint-spike ambiguity; the actual crew decision). The recorded
temptations to over-build are also in the spec: the risk scorer as "let
the model weigh it" judgment (rejected — it would make the backtest
meaningless), a third-party weather connector (rejected — thirty lines of
existing fetch code already reached the official source), and the backtest
as a subagent (rejected — it's a measurement, not a decision). One
promotion trigger is named: if request-handling ever becomes an
interpretive, negotiated surface rather than mechanical checks, the
screening role should become a subagent for context isolation.

**Governance.** The boundary formalizes what the capability map implies.
The workspace decides alone on everything reproducible-by-design: the
ranked list, the density proxy, the climatological normals, the backtest
numbers, in-season gating, exclusion-count display. Four things must
escalate to the operations lead: complaint-volume spikes whose cause the
data cannot distinguish (worse conditions vs. city growth vs. more 311
usage); the actual crew deployment decision; a backtest result at or below
the naive baseline; and any *new* neighbourhood-name mismatch beyond the
four documented ones, because the mechanical exclusion rule was designed
for exactly those known cases and a new one deserves human adjudication.
The third escalation path fired for real during the build — see the
evaluation section.

**The dashboard as a layer.** The capability-to-form map above predates the
dashboard, and the dashboard did not add analytical capability to it: the
Flask app is a presentation-and-service layer over the same fixed pipelines
and the same three skills, and its charts, KPIs, and cross-filtering are all
views of computation that already existed. Two things on it are genuinely new
rather than re-presented, and it is worth naming them precisely because most of
the dashboard work was UX refinement, not new capability. The first is the
chatbot's **governed routing** — a fixed refusal → on-topic → computable-query
order decided in code with no language model wired in, which is new *decision
logic* (the same claim-guard discipline the group project uses) rather than a
new view. The second is a **persistent usage log**: every chatbot interaction
is appended to `chat_log.csv`, and the two governance KPIs are recomputed from
it on boot, so a real, durable record of use accumulates rather than resetting
each run — evidence of use, not just a counter.

## What it produces

The daily output is a rendered ranking produced by `honest-render-guard`
— a skill whose entire job is that the labelling discipline holds on every
output regardless of what the numbers say. The gold example in the spec is
not a mock-up; it is the actual generated render for February 5, 2026. A
user sees: the target window and day-of-winter; the weather input honestly
labelled (for historical dates, an explicit note that observed weather
substitutes for the forecast because no forecast archive exists; for live
dates, the official forecast's condition text quoted verbatim with its
issue timestamp); an amber **reduced-confidence flag** when the historical
comparison window overlaps the documented 2025 weather gaps (16% overlap
on Feb 5, so it fires); the top-10 ranked neighbourhoods, each decomposed
into its three drivers (recent rate, weather-weighted seasonal rate,
density tilt — e.g. WESTMOUNT ranks #1 at 6.48 expected complaints/48h,
driven by recent activity at 8.57, while KIRKNESS ranks #2 mostly on its
seasonal norm); and a caveat block stating the baseline (3 complete
winters plus the partial 2022-23, n = 33,130), the full exclusion
accounting (989 rows / 2.9%, both components), the 2019 density-vintage
caveat, and the complaints-are-not-verified-ice disclaimer.

Just as importantly, the workspace refuses when it should: asked for a
ranking on July 10, it declines with the reason (99.96% of complaints fall
Nov–Apr; an off-season ranking would be noise presented as signal) rather
than producing one.

That render engine sits underneath a full **Flask web application**
(`dashboard/server.py` + a single-page `static/index.html`), which is the
form the lead actually uses. It is a white/winter-themed, City-of-Edmonton-
branded app with a persistent sticky sidebar carrying the shared filters,
and four pages:

- **Prediction** — the decision view, built around a green-to-red
  choropleth **risk map**. Clicking a neighbourhood opens a side panel that
  decomposes its score into plain-language drivers (recent activity,
  seasonal-typical, built-up-ness tilt), anchors it to the map legend's own
  bands, gives the two sub-components a 1–5 level indicator, and shows a
  plain verdict tag ("Prioritize today" / "Worth a look" / "Low priority
  today"). A hero "**Today's insight — where to focus**" card names the
  **top-3 neighbourhoods and the share of the predicted citywide total they
  carry** (a WHERE statement, never a WHEN one — there is no hourly model).
  Six KPI cards, a "**Top 5 to watch today**" box (each scored as "N× the
  citywide average"), a distribution chart of neighbourhoods per risk band
  (two-way cross-filtered with the map), the full ranking as three
  independently scrolling High/Medium/Low columns with **inline-expandable
  rows** that open a three-bar breakdown, and a collapsible "**model track
  record**" chart of the 89-day backtest (scorer vs naive). Off-season
  dates show the plain decline; an off-season activity spike shows the
  amber anomaly alert instead of a fabricated ranking.
- **Historical Patterns** — real recorded history only (never prediction),
  driven by three shared controls (period, neighbourhood, hour-focus) with
  Power BI-style **click-to-filter cross-filtering** wired across every
  chart that has a real filter dimension. It carries a volume choropleth, a
  busiest-neighbourhoods bar, a density-vs-complaints scatter with its
  honest weak `r` (labelled "Linear trend (r = 0.2 — weak)"), a
  **handling-time-to-close** metric (median days, framed strictly as how
  long complaints stayed open and never as staffing or dispatch
  performance, since no such field exists), and month/week/day/hour
  breakdowns. **Honest volume gates** run throughout: a per-neighbourhood
  chart is withheld with a "not enough data" message below its documented
  threshold, and the weekday×hour heatmap flags thin data rather than
  hiding it.
- **Ask a Question** — a governed chatbot with **no free-form LLM wired
  in**: a fixed refusal → on-topic → computable-query routing decided in
  code, refusing the seven forbidden topics (resourcing counts — "how many
  crews should I send?" — since the workspace has no crew or dispatch data
  and the allocation call is the lead's; shading; snowfall-conditioned
  prediction; hour-of-day; ice-presence; address-level precision; causal
  "why is volume changing") and returning real backend-computed numbers for
  answerable ones. Every interaction is appended to a persistent
  `chat_log.csv`, and two governance-transparency KPIs (total asked, count
  refused/redirected) are recomputed from that log on boot, so they survive
  restarts as durable evidence of use.
- **How to Use** — a plain-language landing page (no rule numbers on
  screen) laying out what the tool does, the near-term-only limitation, how
  to interact, and the honest limits (complaints-not-ice, winter-only,
  short 3-winter history, the 2025 weather gaps, neighbourhood grain / ~3%
  exclusion, 2019 building data).

Missing data is never dressed up as safety anywhere in it: neighbourhoods
with no complaint history are shown and labelled, not rendered as low risk,
and every honesty rule and refusal from the spec is carried into the UI in
plain language. (The earlier static Leaflet prototype that this write-up
originally described has been superseded by this Flask app and archived,
unreferenced, under `archive/pre-flask-static-dashboard/`.)

## What the evaluation showed

The spec set the accuracy bar before the scorer existed: backtested over a
held-out window (Feb 1 – Apr 30, 2026, 89 days, scoring each day with only
data available before it), the scorer's daily top-10 must beat a naive
baseline — ranking neighbourhoods by raw complaint counts over the prior
7 days — on mean top-10 overlap with the neighbourhoods that actually
generated the most complaints in the following 48 hours. No-lookahead was
enforced three ways, including recomputing climatological normals from
pre-2025 data only so the test winter could not leak into its own normals.
Because no archive of past forecasts exists, observed weather substituted
for the forecast input — a limitation stated with every result.

The result was honest and unflattering: **scorer 2.44/10, naive 2.42/10.**
Sixty-six of 89 days tied exactly. That is a marginal edge — a statistical
tie, not a win — and the topline number alone would not justify shipping
the scorer over the simpler baseline. Per the governance boundary, a
near-threshold result is a human decision, not an auto-ship; the
escalation fired, and the recorded decision was to ship the scorer, for
three reasons that are also recorded in the spec rather than smoothed
over. First, the edge concentrates where decisions carry weight: on busy
days (≥20 complaints in 48h, n=55) the scorer scored 1.40 vs the naive's
1.31, while quiet-day numbers for both are tie-breaking artifacts. Second,
the backtest window was itself degraded — 59 of 89 days carried the
reduced-confidence flag because their comparison pools overlap the 2025
weather gaps, which suppresses the test's power to detect a real effect if
one exists. Third, the scorer decomposes every ranking into its drivers,
which the user story requires ("traceable to the inputs that drove it")
and which the naive baseline cannot provide at any accuracy. The spec
records this explicitly as a marginal-improvement decision, not a strong
win, and names the revisit condition: if a backtest on cleaner data —
winters after the 2025 gaps, ideally with an accumulated archive of real
forecast snapshots replacing the observed-weather substitution, and with
the identified-but-not-yet-integrated daily precipitation dataset
(`s4ws-tdws`) lifting the temperature-only constraint — shows the scorer
failing to beat naive, the decision should be reversed.

A learned-model alternative was then attempted as a genuine, time-boxed
experiment with a walk-away rule agreed before starting: an XGBoost
regressor with a Poisson objective (predicting the same
expected-complaints-per-48h count), rebuilt from scratch on corrected data
because an earlier ML-course version had been trained on since-disproven
inputs (pre-2023 complaint rows that don't exist upstream, and the
attribute-less Microsoft footprints). Alongside it, a Poisson-regression
baseline was trained on the identical 31-feature set and time-respecting
split — Poisson rather than logistic regression because the target is a
count, not a yes/no label. Evaluated on the exact same top-10 overlap
metric, the four-way comparison was decisive in the wrong direction for
the complex models: **hand-fit scorer 2.44, naive baseline 2.42, XGBoost
1.38, Poisson regression 1.10.** The walk-away rule was applied and the
hand-fit scorer kept. Two findings are worth recording honestly. First,
XGBoost's own feature importances put ~67% of predictive weight on the
recent and seasonal complaint signals the hand-fit scorer already uses,
with each weather, freeze–thaw, daylight, and morphology feature under 2% —
evidence that at three winters of data there was little extra signal for a
more expressive model to find. Second, XGBoost did edge the scorer on busy
days (1.51 vs 1.40, n=55) while losing badly on quiet days, where the
overlap numbers are partly alphabetical tie-break artifacts a
continuous-valued model can't share in; this is recorded but not acted on,
because the pre-committed metric was overall overlap. One caveat against
over-reading this: the scorer's 0.5/0.5 recent-vs-seasonal weighting was a
reasoned starting choice fixed before any of this, not a data-fitted
parameter — the XGBoost importance finding is a post-hoc data point
suggesting that guess wasn't a bad one, not evidence the weights were ever
empirically derived.

That is the honest state of the project: a defensible, fully reproducible,
governance-bounded workspace whose core model currently earns its place on
traceability and busy-day performance rather than headline accuracy — a
verdict that survived a fair test against a learned alternative — with the
conditions for a stronger result named, and the machinery already in place
to test them.
