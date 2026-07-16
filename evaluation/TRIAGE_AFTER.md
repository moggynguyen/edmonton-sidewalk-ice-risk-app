# Triage — critic pass 2 (after fixes)

Same brief (`CRITIC_BRIEF.md`), same role (Sarah, cold), fresh-context
subagent with no access to the build conversation or to pass 1's findings,
run 2026-07-14 after the pass-1 fixes shipped. The critic returned 16
findings: 2 FAIL, 4 WARN, 10 verified-OK.

## What closed (pass-1 findings confirmed fixed by the independent re-run)

| Pass-1 finding | Pass-2 evidence it closed |
| :--- | :--- |
| F1 — API scores far-future dates | P2-F13: 2027-01-15 → horizon decline naming the last scoreable date; 2027-07-10 → season decline. |
| F2/F16 — rule-#6 exclusion not on screen | P2-F10: the on-screen "Data note: 989 of 34,119 (2.9%) … 195 renamed/mismatched + 794 blank" verified on both Historical and Prediction pages, with the citywide-inclusion note. |
| F3/F5 — crew gate over- and under-inclusive | P2-F13: "crews for Garneau on Feb 5 2026 — where first?" now returns real decision support (top-3 + Garneau's rank #4/345 + reduced-confidence caveat + "allocation call is yours"). |
| F4 — causal refusal never fired | P2-F12: "Why did volume triple…" and "is it because winters are icier?" both refused with the rule-#2 ambiguity named. |
| F6 — snowfall phrasing fragile | P2-F12: "assuming heavy snowfall…" and flurries phrasings refused (one residual gap became P2-F5). |
| F7 — backtest framing generous | P2-F11: on-screen caption now states "MARGINAL — 66 of the 89 test days tied exactly"; all numbers re-verified against the CSV. |

## Pass-2 findings and their triage

| # | Finding (short) | Verdict | Status |
| :-- | :--- | :--- | :--- |
| P2-F1 | "What staffing level does Kirkness need tomorrow?" slipped the resourcing gate → unrelated historical total (FAIL) | **ACCEPT — fixed same day** | Added bare-"staffing" and "need + crew-noun" patterns to the resourcing refusal (and "staffing" to the WHERE-router so where-intent still gets decision support). Verified: the exact question + "do we need more trucks in Westmount?" now refuse; where-intent and legitimate questions unaffected. |
| P2-F2 | Day-split explainer unreachable — "give me tomorrow only, not two days" bounced as off-topic because the guard ran after the on-topic gate (FAIL) | **ACCEPT — fixed same day** | Moved the day-split check ahead of the on-topic gate (its phrasings carry no on-topic keyword, so the old order made it dead code for exactly the canonical phrasing). Verified: the phrase now gets the promised 48-hour-window explanation. |
| P2-F3 | Pre-data in-season dates (e.g. 2023-01-05) scored as all-zero "Normal confidence" rankings (WARN) | **ACCEPT — fixed same day** | Added the symmetric early-horizon guard: dates whose trailing 7 days predate the data start are declined with the explanation. Verified: 2023-01-05 declines, 2023-01-08 scores, and the documented 2023-11-01 first-winter edge case still degrades-to-zero rather than declining (its trailing week has real, near-zero data — that behaviour is specified). |
| P2-F4 | Chat governance KPIs labelled "this session" but showing all-time persistent-log numbers (WARN) | **ACCEPT — fixed same day** | Labels changed to "all-time, from the persistent usage log". Verified in the rendered page. |
| P2-F5 | "big dump of snow" missed the snowfall refusal, got safe-but-generic clarify (WARN) | **ACCEPT — fixed same day** | Added dump-of-snow/big-snow/heavy-snow phrasings. Verified: now refused with the precipitation explanation. |
| P2-F6 | "Today's insight" hero label shown over an example date (Feb 11) at cold open in July (WARN) | **ACCEPT — fixed same day** | The hero now reads "Insight for Feb 11, 2026 (busy day example) — where to focus" unless the scored date IS today (Mountain Time), in which case "Today's insight" returns. Verified in the rendered page. |
| P2-F7–F16 | Gold example, score decomposition, complaint totals, exclusion accounting, backtest numbers + marginality framing, 6/7 refusal categories under rephrasing, season/horizon gates, 2022-23 handling, UI interactions, honesty-language sweep | OK — no action | All verified by independent recompute/behaviour. |

## Honesty note on process

The six pass-2 fixes were applied and verified **by behaviour** (the exact
failing inputs re-run against the live server, plus regressions) — but a
**third fresh-context critic pass was not run** after them. The pass-2
verdicts above for those six items therefore rest on the builder's
behavioural verification, not on independent re-confirmation. Recorded
rather than glossed.

## Deferred on purpose (carried from pass 1, unchanged)

- **F15 (pass 1) — 2022-23* bar beside full winters.** Rule #3's letter is
  met (asterisk label, partial-note caption, click maps to its real Jan–Apr
  range); visually de-emphasising the bar (muted colour) remains a noted
  presentation follow-up, not a Story-#1 blocker. Pass 2 independently
  reviewed the same chart and rated the handling OK (P2-F14), which supports
  — but does not retroactively justify — the deferral.
- **P2-F11's residual note — the marginality statement lives inside the
  collapsible track-record section**, one click away rather than
  front-and-centre. Deferred: the spec deliberately frames the backtest as
  optional background ("you don't need this to make today's decision"), and
  the headline decision surfaces don't cite the model's accuracy as a
  selling point anywhere; putting the tie-count on the main page would give
  the backtest more prominence than the decision flow warrants.
- **P2-F6's structural cousin, not fixed:** off-season, the Prediction page
  still *defaults* to the Feb 11 example rather than showing the decline
  first. The mislabelling is fixed (the hero now names the date and calls it
  an example); the default-to-example behaviour is kept deliberately — a
  blank/declined default page in July would leave nothing to evaluate or
  demo, and every scenario chip is labelled an example. In-season, the
  picker defaults to real dates.
