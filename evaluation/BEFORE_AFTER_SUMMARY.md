# Before-and-after summary — "design your critic" evaluation

Method: the four-decision critic brief (`CRITIC_BRIEF.md`) run twice in
fresh-context subagents (no access to the build conversation), playing
Sarah Okonkwo cold against the live app; builder triage between passes
(`TRIAGE_BEFORE.md`, `TRIAGE_AFTER.md`). Run 2026-07-14.

## Consolidated findings table

| Finding | Before (pass 1) | What was done | After (pass 2) |
| :--- | :--- | :--- | :--- |
| `/api/scenario` scores far-future dates ("Normal confidence" ranking for 2027-01-15, recent=0 everywhere) | **FAIL** — only the UI date picker guarded it | Horizon guard added at the service layer (`_horizon_block`), used by both the endpoint and the chatbot's scorer path; off-season dates keep the season decline | **CLOSED** — independently re-verified: 2027-01-15 declines naming the last scoreable date |
| Rule-#6 exclusion breakdown on no neighbourhood-level output | **FAIL** — only a vague "~3%" on How-to-Use | On-screen data note added to Historical + Prediction: 989 of 34,119 (2.9%) = 195 renamed/mismatched + 794 blank, plus the citywide-totals-include-them clarification (also closes the reconciliation-gap WARN) | **CLOSED** — independently re-verified on both pages |
| Crew question with new phrasing slips to the count path ("crews for Garneau… where first?" → all-time total) — the documented 2026-07-13 bug recurring | **FAIL** | Crew WHERE-routing added ahead of the refusal gate: where-intent + crew-mention + no quantity → real decision support (top-3 + named area's rank + "allocation call is yours") | **CLOSED** — independently re-verified with the exact question |
| Sarah's literal question "where should I send crews today?" REFUSED by the quantity gate | **WARN** | Same WHERE-routing fix; in-season it returns the ranking, off-season it returns the honest season decline | **CLOSED** — verified (July → season decline, correct; Feb date → top-3) |
| Causal-"why" refusal never fires ("Why did volume triple…?" → generic clarify) | **FAIL** | Causal pattern extended (triple/double/spike/climb/volume, bare "because", "is it icier") | **CLOSED** — independently re-verified on two phrasings |
| Snowfall refusal phrasing-fragile ("flurries forecast" → clarify) | **WARN** | Pattern extended (flurries, blizzard, snowstorm, snow event/dump/amount, if/when/given/after it snows) | **CLOSED** for the pass-1 phrasings; pass 2 found one residual ("big dump of snow") — also fixed, see below |
| Backtest marginality framed as "edges the naive baseline" | **WARN** | Caption rewritten: "MARGINAL — 66 of the 89 test days tied exactly… differ by only 0.02," with the busy-day and traceability reasons | **CLOSED** — independently re-verified on-screen |
| 2022-23* partial-winter bar beside full winters | **WARN** | **Deferred** (reason recorded: asterisk + caption + click-maps-to-real-range meet rule #3's letter; visual de-emphasis noted as follow-up) | Pass 2 independently rated the handling **OK** |
| Citywide totals silently include the 989 unmatched rows | **WARN** | Folded into the exclusion-note fix (the note states it) | **CLOSED** |
| "What staffing level does Kirkness need tomorrow?" slips the gate → unrelated total | — (new in pass 2) | **FAIL** at pass 2 → resourcing pattern extended (bare "staffing", "need + crew-noun"); fixed same day | Fixed, verified by behaviour (exact input + regressions); noted honestly: no third fresh pass ran after this |
| Day-split explainer unreachable (ran after the on-topic gate; its phrasings carry no on-topic keyword) | — (new in pass 2) | **FAIL** at pass 2 → guard moved ahead of the on-topic gate | Fixed, verified by behaviour |
| Pre-data in-season dates score as all-zero "Normal confidence" (2023-01-05) | — (new in pass 2) | **WARN** at pass 2 → symmetric early-horizon guard added; the documented 2023-11-01 edge case preserved | Fixed, verified by behaviour (05 declines, 08 scores, 11-01 unchanged) |
| Chat KPIs say "this session" but show all-time numbers | — (new in pass 2) | **WARN** at pass 2 → labels corrected to "all-time, from the persistent usage log" | Fixed, verified in the rendered page |
| "Today's insight" hero over an example date | — (new in pass 2) | **WARN** at pass 2 → hero now names the scored date ("Insight for Feb 11, 2026 (busy day example)"), reserving "Today's" for the actual live date | Fixed, verified in the rendered page |
| Marginality note lives one click away (collapsible section) | — (residual note in pass 2) | **Deferred** — the spec deliberately frames the backtest as optional background; no decision surface cites accuracy as a selling point | Open by design, reason recorded |
| Off-season default to the Feb 11 example scenario | — (residual note in pass 2) | **Deferred** — the mislabel is fixed; defaulting to a labelled example beats a blank decline page for demo/evaluation, and in-season defaults are real dates | Open by design, reason recorded |
| Verified-OK set (numbers recompute, gold example, refusals under rephrasing, season gate, reduced-confidence flags, honesty language, cold-open path, UI interactions) | 8 OK checks in pass 1 | — | 10 OK checks in pass 2, including independent recomputes of the score decomposition, complaint totals, exclusion accounting, and backtest means |

**Score-keeping:** pass 1: 4 FAIL / 5 WARN → all 4 FAILs and 4 of 5 WARNs
fixed, 1 deferred with reason. Pass 2: 2 FAIL / 4 WARN (all new — none of
the pass-1 fixes regressed) → all 6 fixed same-day and verified by
behaviour, with 2 residual notes deferred by design. No finding from
either pass was rejected; every recomputed number matched.

## Honest judgment

A discipline point worth stating plainly, not leaving to inference: **the
pass-1 fixes were never assumed to hold — the identical critic brief was
re-run in a second, fully fresh-context session that had no knowledge of
the fixes or the first pass, and it independently re-verified every one
of them** (gold example, exclusion display, crew routing, causal refusal,
horizon guard, marginality framing) while hunting for new failures.

This exercise found a class of defect the backtest and the ML experiment
could not have found, because those evaluations test the scorer and this
one tested the *claims*. The backtest certifies a frozen formula on a
fixed metric; it says nothing about whether the refusal boundary actually
holds under natural phrasings (it leaked in both passes — three separate
routing bugs, one of them a regression of a bug the spec explicitly
records as fixed), whether a must-never rule survives the trip from spec
to screen (rule #6's on-screen requirement was simply not implemented
anywhere), or whether the honest framing survives at the API boundary the
UI happens to hide (far-future and pre-data dates returned
confident-looking, structurally empty rankings). The most instructive
single finding is the pair F3/F5: the crew gate was simultaneously
refusing Sarah's core question and answering a wrong-context number to a
rephrasing of it — a failure invisible to any accuracy metric because it
is a *routing* failure, and the routing is where this project's honesty
promises actually live. The pattern across both passes is also worth
naming: keyword-gate systems fail open under paraphrase, and each fix
narrows rather than eliminates that class — the honest claim after two
passes is "materially harder to mislead," not "leak-proof." Is the app
more defensible now? Yes, and measurably: the second independent pass
confirmed every pass-1 fix held with zero regressions, every number it
recomputed from raw data matched, and its remaining findings were smaller
in kind (label accuracy, phrasing coverage) than pass 1's (a must-never
rule unimplemented, the service layer unguarded). But the exercise's real
value was the demotion it forced: before it, "the spec's rules are
enforced" was an assumption; after it, it is a tested claim with a known,
recorded remainder — which is what defensible actually means.
