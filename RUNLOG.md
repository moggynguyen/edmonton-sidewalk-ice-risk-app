# RUNLOG — what I actually ran and what I learned

A short, honest, roughly-chronological log for the "evidence of use"
deliverable. Not a full history — just the concrete moments worth showing.
Everything here is drawn from what's recorded in CLAUDE.md / WRITEUP.md.

---

**Fetched the sources — and got burned twice by silent truncation.**
Ran `fetch_data.py` for the 311 complaints, weather, boundaries, and
building footprints. Two downloads "succeeded" (exit 0) but were quietly
cut off: the weather pull stopped at exactly 200,000 rows (the SODA default
`$limit`), and the rooflines pull at 235,003 of 384,228 rows (a SODA paging
cap, even with an explicit high limit). Only a row-count-vs-live-`count(*)`
check caught them. Learned: a clean exit code proves nothing. Turned that
check into the `source-integrity-guard` skill that runs after every fetch
and refuses to overwrite last-known-good data with a short file.

**Killed the original pitch: shading.** The plan was directional shading
("north-facing sidewalks stay icy"). The building footprints I first pulled
(Microsoft Canadian Building Footprints) turned out to have *zero*
attributes — bare polygons, no height. Time-boxed a search and found the
City's own Rooflines dataset (per-building height + area, same API).
Swapped it in; kept the Microsoft file in `rejected_alternatives/` with a
note. Reframed: building form is a **density proxy only**, never shading —
made it must-never rule #1.

**Corrected the exclusion accounting — it was understated 5×.** First pass
reported only the 195 renamed/mismatched complaint rows (~0.6%) as excluded.
Recount showed the real figure is **989 rows (~2.9%)**: 195 renames + 794
with a blank neighbourhood. Fixed the rule and made both components show on
every neighbourhood-level output.

**Cold-read caught a missing forecast source.** Re-read the spec as a fresh
session and hit a wall: the product promises "tomorrow's risk," but the
Data section had no forward-looking input at all. Checked Edmonton's portal
(no forecast dataset), then found Environment Canada's MSC Datamart citypage
feed for Edmonton (site s0000045), verified it (12 forecast periods, temps +
condition text), and integrated it as the downscaling input.

**Backtested the scorer — marginal, shipped anyway (recorded 2026-07-09).**
Held-out Feb 1 – Apr 30 2026 (89 days), mean top-10 overlap: **scorer 2.44
vs naive baseline 2.42**. 66 of 89 days tied exactly — a statistical tie,
not a win. Escalated the ship/no-ship call rather than deciding silently;
shipped the scorer for three recorded reasons: the edge concentrates on
busy days (1.40 vs 1.31), 66% of the test window was degraded by the 2025
weather gaps, and only the scorer gives per-row traceability. Logged as a
marginal-improvement decision, not oversold.

**Tried a learned model; the walk-away rule fired (2026-07-09).** Rebuilt
an XGBoost (Poisson) regressor + a Poisson-regression baseline on corrected
data, same metric, time-respecting split, 2-day hard stop agreed up front.
Result: **XGBoost 1.38, Poisson 1.10 — both well below the hand-fit scorer's
2.44 and the naive 2.42.** Kept the hand-fit scorer. Useful finding: XGBoost's
own feature importances put ~67% of weight on the recent + seasonal signals
the scorer already uses — evidence the small feature set wasn't leaving much
on the table.

**Generated five real outputs and reacted to them.** Ran the renderer for
five deliberately different dates: a busy day (Feb 11, 423 complaints), a
quiet day (Apr 7, 5), a gap-affected day (Mar 9, 29% reduced-confidence
flag), the out-of-season decline (Jul 10), and — deliberately not
cherry-picked — the Feb 9 **miss**, a busy day (449 complaints) where the
top-10 overlap was 0/10. Overall they read well and honestly; Feb 9 is kept
as the "where it fell short" example rather than hidden.

**Built the dashboard over several rounds of real feedback.** Flask +
single-page app, cache-first, incremental refresh against the live APIs.
Iterated on actual use notes: rewrote everything into plain language (no
rule numbers on screen), added honest volume gates (the per-neighbourhood
hourly chart hides below 100 complaints rather than draw noise), built the
governed chatbot (refuses the six forbidden topics in code, answers real
computed numbers otherwise), and caught + fixed a real date-picker bug (the
upper bound was the last data date, not recalculated to last-date + 1 and
not refreshed after a data reload). Added a page-wide period filter and a
model-track-record view so the marginal backtest is shown, not just claimed.

**Caught a real refusal-gate gap in live use (2026-07-13).** Asked "how many
crews should I send to downtown on 5th Feb 2026?" — the chatbot did NOT
refuse; it keyword-matched "downtown"+"complaints" and answered an unrelated
historical total (342), which sounds relevant but isn't. Worse than a
refusal. Fixed: added a resourcing-count refusal category (crews/staff/
trucks/salt/sand counts, send/deploy phrasings) ahead of the query path —
the workspace has no crew or dispatch data, and §7 already said the
allocation call is the human's; the gate now enforces it. Verified the
original question plus 7 rephrasings all refuse, while legitimate
complaint-count and risk-score questions still answer. The persistent chat
log captured both the failure and the fix on the same question.

**Ran the design-your-critic evaluation — two fresh-context passes
(2026-07-14).** Wrote the four-decision critic brief (evaluation/), then ran
it twice in fresh subagents playing Sarah cold against the live app. Pass 1:
4 FAIL / 5 WARN / 8 OK — the big ones: rule #6's on-screen exclusion
breakdown was simply never implemented, /api/scenario scored far-future
dates confidently (only the date picker guarded it), the crew gate both
bounced Sarah's core question AND let a rephrasing through to a
wrong-context answer, and the causal-why refusal never fired. Fixed all
FAILs + 4 WARNs, deferred one with reason. Pass 2 (same brief, fresh
context): all pass-1 fixes held, zero regressions, every recomputed number
matched — and it still found 2 new FAILs (a "staffing level" phrasing leak;
the day-split guard was dead code behind the on-topic gate) + 4 smaller
WARNs, all fixed and behaviour-verified same day. Lesson: the backtest
tests the scorer; the critic tests the claims — and the claims are where
three separate routing bugs and one unimplemented must-never rule were
hiding. Full record in evaluation/{CRITIC_BRIEF,TRIAGE_BEFORE,
TRIAGE_AFTER,BEFORE_AFTER_SUMMARY}.md.

---

*Net: most of the work was discovering the data couldn't carry the first
idea and adjusting honestly — the truncation catches, the shading refusal,
the exclusion recount, the missing-forecast catch, and a marginal accuracy
result reported as marginal rather than dressed up.*
