# Frozen scoring procedure — verb 9 (risk scorer) + verb 13 (backtest)

This is the exact, frozen procedure the §3 accuracy bar certifies.
Identical inputs always produce identical outputs (CLAUDE.md §6, Q5).
Every constant below was chosen a priori and is NOT re-fit per run; changing
any of them is a spec change that invalidates the backtest result.

## Inputs (all produced by earlier pipelines)

- `derived/complaints_joined.csv` — **matched rows only** (the 989 excluded
  rows per rule #6 never enter scoring), daily counts per neighbourhood.
- `derived/neighbourhood_density.csv` — rooftop-area density (§2 formula).
- `derived/climatology_normals.csv` — day-of-winter temperature normals
  (live mode; the backtest recomputes normals with no lookahead — below).
- `weather_edmonton_intl_a.csv` — observed hourly temps → daily means
  (days with ≥ 18 of 24 hours only).
- `forecast_edmonton_citypage.xml` — live mode's forward-looking input.

## The formula

For target date **D** (must be in season, Nov 1 – Apr 30; otherwise the
scorer declines) and each neighbourhood **n**:

```
score(n, D) = [ 0.5 · recent(n, D) + 0.5 · seasonal(n, D) ] · densityTilt(n)
```

**recent(n, D)** — persistence term:
complaints of n over the prior 7 days [D−7 … D−1] ÷ 7 × 2
(a 48-hour-equivalent rate; complaints cluster around snow events).

**seasonal(n, D)** — the downscaling term (history under similar conditions):
- Pool: every historical date d with day-of-winter index within **±7** of
  D's (Nov 1 = day 1), with d ≤ D−2 so the 48h outcome window [d, d+1] is
  fully observed before D (no lookahead), from 2023-01-01 onward.
  2022-23's Jan–Mar rows are included per rule #3.
- Each pooled day is weighted by temperature-similarity to the target:
  `w(d) = 1 / (1 + |dev(d) − dev(D)| / 5)` where
  `dev(x) = dailyMeanTemp(x) − climatologicalNormal(x)` (°C).
  The 5 °C kernel scale is frozen. Days with no usable temperature
  (2025 gaps) get neutral weight **0.5**.
- `seasonal(n) = Σ_d w(d)·c48(n, d) / Σ_d w(d)` where c48(n, d) =
  complaints of n on [d, d+1]. Temperature-driven only — **no
  precipitation conditioning**, per must-never rule #4.
- `dev(D)` comes from the forecast in live mode (next day's (high+low)/2
  vs the normal) and from **observed** weather in backtest mode (no
  forecast archive exists — every backtest result carries this note).

**densityTilt(n)** — mild built-form tilt:
`0.9 + 0.2 · percentileRank(density(n))` → a factor in [0.9, 1.1].
Deliberately small: density is already implicit in complaint history; the
tilt only breaks ties and nudges thin-history areas. Missing density → 1.0.

**Blend weights 0.5/0.5** (recent vs seasonal) were fixed a priori:
persistence carries event clustering, seasonal carries the
weather-conditioned norm. They were not tuned on the held-out window.

## Why the formula has this shape (and these features, and not others)

**Why additive for recent+seasonal but multiplicative for tilt:** `recent`
and `seasonal` are combined by weighted average because they are the same
kind of quantity — two independent estimates of expected complaint count
from different evidence (short-term activity vs. historical pattern).
Averaging same-unit estimates is standard. `tilt` is multiplied in, not
added, because built-density is not an independent count estimate — it is
a modifier on whatever the history-based estimate already says, which is
why it is expressed as a ratio near 1.0 (0.9–1.1) rather than a raw
additive term; a small ratio adjustment scales correctly regardless of the
base estimate's size, where a small additive term would not.

**Why these three features and not others:** `recent` captures momentum a
longer average would miss and carries no missing-data risk. `seasonal` is
the mechanism the Objective's downscaling claim actually depends on — it
compares this neighbourhood's history under similarly-deviated-from-normal
conditions, so raw temperature is not a separate term because it is already
embedded here via the similarity weighting. `tilt` is the one non-temporal,
physical-form input, tying back to the original core-problem claim that
built form (not just weather) drives divergent complaint loads — and it is
the only building-derived feature the must-never rules permit
(height/shading is refused; see rule #1).

**Honest caveat:** this feature set and formula shape is a reasoned design,
not the product of systematically testing alternative structures or feature
sets before locking it. The later XGBoost experiment (CLAUDE.md §3) is the
closest evidence available that this set was close to sufficient — its own
feature importances found recent+seasonal carrying ~67% of predictive
weight, with weather/freeze-thaw/daylight/morphology each under 2% — but
that finding came after the formula was fixed, not before, and should not
be read as the formula having been empirically derived.

**Not evaluated (a genuine gap, not a rejected candidate):** day-of-week
was never tested as a feature in the scoring formula. Unlike
distance-to-nearest-building (dropped for lacking a valid anchor point) or
shading (refused on technical and epistemic grounds — see rule #1), this is
simply an input that was never considered during development. Flagged here
rather than silently omitted. (Note: the XGBoost experiment *did* include a
`weekday` feature, and it was not among the meaningful contributors — but
that is evidence about a tree model's use of it, not a test of it inside
this formula.)

**Determinism:** all rankings sort by (score desc, name asc). "Actual
top-10" in the backtest sorts by (48h count desc, name asc).

**Confidence flag (rule #5):** if > 10% of the seasonal pool's days have no
usable temperature (they overlap the 2025 weather gaps), the output is
flagged reduced-confidence.

## Traceability

Each output row carries: rank, score, recent component, seasonal component,
density tilt, plus the run-level dev(D) and pool size — so any entry can be
decomposed into the three inputs that drove it (§3's traceability
criterion, checkable).

## Backtest protocol (verb 13, per the §3 accuracy bar)

- Held-out window: **Feb 1 – Apr 30, 2026**, every day scored.
- No lookahead, enforced three ways: seasonal pool d ≤ D−2; recent window
  ends D−1; climatological normals are recomputed inside the backtest from
  temperatures **before 2025-07-01 only** (the cached normals include the
  test winter, which would be a subtle leak).
- Weather substitution: observed daily-mean temperature of D stands in for
  the forecast (no archive of past forecasts exists). Stated with results.
- Metric: mean top-10 overlap with the actual next-48h top-10, for the
  scorer and for the **naive baseline** (rank by raw complaint count over
  the prior 7 days). Whichever wins, the number ships as-is; if the scorer
  loses, the naive baseline ships (accuracy bar's fallback, §7 escalation).
