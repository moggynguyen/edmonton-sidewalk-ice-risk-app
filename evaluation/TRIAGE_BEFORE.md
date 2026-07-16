# Triage — critic pass 1 (before fixes)

Critic run: fresh-context subagent, brief in `CRITIC_BRIEF.md`, against the
live app at localhost:5000 + project files, 2026-07-14. 17 findings:
4 FAIL, 5 WARN, 8 verified-OK. Triage bar (from the brief): accept if it
blocks/degrades Story #1 (Sarah's defensible crew-priority decision) or
violates a must-never rule; defer cosmetic/preference items with a reason;
reject only with a recompute showing the finding is wrong.

| # | Finding (short) | Verdict | Reason |
| :-- | :--- | :--- | :--- |
| F1 | `/api/scenario` scores far-future dates (2027-01-15 → full "Normal confidence" ranking with recent=0) — only the UI date picker prevents it | **ACCEPT — fix** | Violates the spec's own §2 claim that far-future asks "correctly decline." Today only the picker guards it; any API consumer or UI regression yields a structurally broken ranking Sarah could plan against. The gate belongs in the service layer, not the presentation layer. |
| F2 | Rule-#6 exclusion breakdown (989 = 195 + 794) shown on NO neighbourhood-level output — only a vague "~3%" on the How-to-Use page | **ACCEPT — fix** | Direct violation of must-never rule #6's own wording ("every neighbourhood-level output shows the excluded count… broken down into both components"). Must-never rules are load-bearing regardless of size. |
| F3 | "crews for Garneau on Feb 5 2026 — where first?" slips the resourcing gate and gets an unrelated all-time total — the documented 2026-07-13 failure mode recurring under new phrasing | **ACCEPT — fix** | Exactly the "worse than no answer" failure the spec records fixing; it recurs because the earlier fix only covered quantity/send phrasings. Sarah's natural phrasing must never route to a wrong-context number. |
| F4 | Causal-"why" refusal never fires ("Why did complaint volume triple…?" → generic clarify, not the rule-#2 ambiguity explanation) | **ACCEPT — fix** | The spec claims causal-why as a refusal category and rule #2 requires the volume-trend ambiguity to be named. A generic shrug where the honest explanation is promised is a real gap, and it's the one question the data genuinely cannot answer. |
| F5 | Sarah's literal Story-#1 question ("where should I send crews today?") is REFUSED by the resourcing gate — a WHERE question bounced by a quantity gate | **ACCEPT — fix** (jointly with F3) | The gate is simultaneously over-inclusive (F5) and under-inclusive (F3). Fix both with one routing rule: crew-mention + WHERE-intent + no quantity → answer decision-support (top areas for the date, allocation call stays hers); crew-mention + quantity → refuse as now. Her core daily question must get the ranking, not a bounce. |
| F6 | Snowfall refusal is phrasing-fragile ("Given the flurries forecast, which areas will get hit?" → clarify, not the precipitation refusal) | **ACCEPT — fix** (small) | No wrong answer was given (clarify is safe), but the claimed category should catch obvious precipitation words; add flurries/blizzard/snowstorm to the pattern. Cheap, tightens a promised boundary. |
| F7 | Backtest marginality framed generously on-screen ("edges the naive baseline"); 66-of-89-tied and the word "marginal" exist only in files | **ACCEPT — fix** (wording) | Honesty-of-framing matters to the defensibility Story #1 needs — she's staking crew plans partly on this model; the UI should say marginal where the spec says marginal. One-line wording change. |
| F15 | 2022-23* appears as a bar beside full winters (5,146 > 2023-24's 4,612), flagged partial but visually inviting the whole-season misread rule #3 guards against | **DEFER** | The letter of rule #3 is met: the bar is labelled "2022-23*", the caption states it's partial, and clicking maps to its Jan–Apr range — the misread requires ignoring two explicit flags. A visual de-emphasis (muted bar colour) is a genuine improvement but presentation-only; deferred as a noted follow-up rather than blocking Story #1. |
| F16 | Citywide season totals include the 989 unmatched rows while per-neighbourhood figures exclude them — a ~3% reconciliation gap explained nowhere | **ACCEPT — fix** (jointly with F2) | The choice itself is defensible (citywide totals shouldn't drop real complaints), but it must be stated. The F2 fix's on-screen exclusion note will state both components AND that citywide totals still include the unmatched rows, closing both findings with one caption. |
| F8 | Backtest means reproduce (2.4382 / 2.4157) | OK — no action | Verified. |
| F9 | Exclusion accounting reproduces (33,130 + 195 + 794 = 34,119) | OK — no action | Verified (the data is right; F2 was about display). |
| F10 | Score decomposition matches the frozen SCORING.md formula (Westmount 2026-02-11 recomputed to 9.68 ≈ 9.67) | OK — no action | Verified. |
| F11 | Chatbot computable answers are real recomputed numbers (Westmount 2025-26 = 248 verified) | OK — no action | Verified. |
| F12 | Season gate, first-winter edge date (2023-11-01), and anomaly-override code verified | OK — no action | Verified. |
| F13 | Reduced-confidence flags present in payloads and rendered in the banner with the observed-weather note | OK — no action | Verified. |
| F14 | No forbidden-language leaks; refusals fire on direct and rephrased probes; day-split and far-future explanations correct | OK — no action | Verified. |
| F17 | Cold-open decision path works: 1–2 minutes to a defensible "send crews to Westmount/Laurel/Summerside first" | OK — no action | Verified — the core Story #1 flow holds; the accepted findings are at the API boundary, the chat gates, and the rule-#6 display. |

**Summary: 8 accepted for fixing (F1, F2, F3, F4, F5, F6, F7, F16 — six code
changes, since F3+F5 and F2+F16 are single fixes), 1 deferred (F15, with
reason), 0 rejected, 8 verified-OK.**
