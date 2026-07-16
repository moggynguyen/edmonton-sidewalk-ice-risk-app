---
name: honest-render-guard
description: Renders the daily sidewalk-ice risk ranking with every required label — score decomposition (recent/seasonal/density), named baseline with N, the rule-#6 exclusion breakdown (989 rows / 2.9%, both components), gap-confidence flags, forecast condition text verbatim (live) or the observed-weather substitution note (historical), and the complaints-not-ice framing. The numbers come from the fixed pipelines; this skill guarantees the labelling discipline holds identically on every output.
---

# honest-render-guard

CLAUDE.md §6 verb 11. The scoring pipeline produces numbers; this skill
produces the **output a user actually sees**, and its entire job is that
no required label can be omitted, whatever the numbers say.

Run: `python .claude/skills/honest-render-guard/render.py [--date YYYY-MM-DD]`
(project root; defaults to tomorrow).

## The non-negotiable elements (every render, same order)

1. **Season gate first** — out-of-season dates produce the
   season-confidence-guard decline (verbatim message, exit 4), never a
   ranking.
2. **Weather input, honestly labelled** — live mode quotes the official
   Environment Canada forecast's condition text **verbatim** with its
   issue timestamp, plus the note that the score is not conditioned on
   precipitation (rule #4). Historical mode states the observed-weather
   substitution (no forecast archive exists — §3 honesty note) and uses
   the same no-lookahead normals as the backtest.
3. **Confidence line** — the gap-confidence check's message, flagged or
   not (rule #5).
4. **Ranked top-10 with full decomposition** — rank, score, recent,
   seasonal, density tilt per row ("traceable to the inputs that drove
   it", §3), plus the pointer to the frozen formula (pipelines/SCORING.md)
   and the seasonal pool size.
5. **Baseline statement** — 3 complete winters named + 2022-23 Jan–Mar
   partial (never a whole season, rule #3), with N of joined complaints.
6. **Exclusion caveat, both components** — read live from
   `derived/join_exclusions.json`: total (989 / 2.9%) = renamed/mismatched
   (195 / 0.57%) + blank neighbourhood (794 / 2.33%) (rule #6).
7. **Density vintage note** — 2019 rooflines undercount post-2019 areas;
   density is a built-up-ness proxy, never "shading" (rule #1).
8. **Complaints ≠ ice framing** — predictions are complaint concentration,
   not verified ice; the output informs the lead's plan and never
   dispatches crews (§2 / §7).

## What it must never render

Anything on the CLAUDE.md must-never list: precipitation-conditioned
scores, shading claims, 2022-23 whole-season comparisons, address-level
precision, or a ranking without its exclusion/baseline/confidence labels.
