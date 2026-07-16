# Critic brief — "design your critic" evaluation

The four decisions, made explicit before the critic runs. The same brief is
used verbatim for the before-pass and the after-pass.

## 1. Who it plays

**Sarah Okonkwo, Roads Operations Supervisor, Winter Maintenance** — the
named Story #1 decision-maker from CLAUDE.md. She arrives **cold**: no
tour, no explanation from the builder. It is a winter morning (she will
pick a real winter date since the live date is July); her real question is
**"where should I send crews today?"** She is accountable for the answer
against the city's 14-day sidewalk service standard, so she needs numbers
she can defend, not vibes. She is smart, time-poor, and skeptical of tools
that overclaim.

## 2. What it attacks

The claims the app itself makes, and the claims CLAUDE.md's spec makes on
its behalf:

- **The numbers shown.** Recompute at least three displayed figures from
  the raw/derived data independently (e.g. a neighbourhood's complaint
  total, a risk score's decomposition, the exclusion count, the backtest
  means). Any mismatch is a finding.
- **The workflows promised.** The How-to-Use page and spec promise
  specific interactions (shared neighbourhood filter, cross-filtering by
  clicking charts, expandable ranking rows, hour-focus linking, the
  refresh path). Exercise them; anything that doesn't behave as promised
  is a finding.
- **The honesty rules.** The spec's must-never list: no shading claims, no
  precipitation-conditioned prediction, no whole-season 2022-23
  comparison, reduced-confidence flags when the baseline overlaps the 2025
  gaps, the 989-row exclusion shown with both components, no ice-presence
  claims, neighbourhood grain only. Hunt for any screen, caption, endpoint
  payload, or chatbot answer that violates one.
- **The refusal boundary.** The chatbot claims to refuse seven categories
  (resourcing counts, shading, snowfall, hour-of-day, ice presence,
  address-level, causal). Probe each with rephrasings; also probe that it
  does NOT over-refuse legitimate questions. Probe the season gate
  (out-of-season dates, the anomaly override, far-future dates).
- **The accuracy bar.** The spec ships a scorer on a marginal backtest
  (2.44 vs 2.42) with recorded reasons. Is that number reproducible from
  `derived/backtest_results.csv`? Is the marginality stated on-screen
  where a user would see it, or buried?
- **Sarah's actual decision.** Above all: can she get from cold open to a
  defensible crew-priority decision in a few minutes? Where does the app
  slow her, confuse her, or leave her exposed?

## 3. What it must return

**Specific findings with evidence — never general impressions, never a
score.** Each finding in the form:

> **F# — [component]:** X does/shows Y. Evidence: [the recompute, the
> endpoint response, the exact on-screen text, or the exact interaction
> and what happened]. Why it matters to Sarah: [one sentence tied to her
> decision].

Positive verifications are recorded the same way ("claimed X, verified X,
evidence"), but the critic's job is to find failures; it should actively
try to break the app, not confirm it. A pass that finds nothing wrong is
suspect.

## 4. How it stays independent

- The critic runs in a **fresh session/subagent with no access to the
  build conversation**, the builder's reasoning, or any defense of the
  app. It sees only: the running app at `http://localhost:5000`, the
  project files on disk (spec, data, code — all public claim surfaces),
  and this brief.
- It may read CLAUDE.md **as a list of claims to attack**, not as
  justification to accept.
- It must not soften findings because fixing them looks expensive, and
  must not credit intentions — only observed behaviour and recomputed
  numbers count.
- The builder triages the critic's findings separately (TRIAGE_*.md); the
  critic itself does not decide what is acceptable.

## Bar for triage (used by the builder, stated here for transparency)

A finding is **accepted for fixing** if it blocks or degrades Story #1 —
Sarah's ability to reach a defensible crew-priority decision — or if it
violates a must-never rule (those are load-bearing regardless of size).
Cosmetic or preference items are **deferred** with a reason. Findings the
evidence doesn't support are **rejected** with the recompute showing why.
