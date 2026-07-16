---
name: season-confidence-guard
description: Refusal and confidence rules for the sidewalk-ice risk ranking — declines out-of-season dates (Nov 1–Apr 30 only) with the required explanation, and flags reduced confidence when a prediction's historical baseline overlaps the documented 2025 weather gaps. Canonical implementation in guard.py, imported by the scoring pipeline and renderer.
---

# season-confidence-guard

CLAUDE.md §6 verb 10 — the two mechanical checks that must fire identically
every run, with the explanation §3/§4 requires. This is a **skill with a
code check**: the rules live in `guard.py`, and the pipelines that need
them (`pipelines/risk_scorer.py`, `honest-render-guard`'s renderer)
**import this module** rather than re-implementing it — one implementation,
no drift.

## Check 1 — season window (the refusal)

`season_check(date)`: rankings exist only for dates in **Nov 1 – Apr 30**
(Feb 29 included; day-of-winter index Nov 1 = 1). Out-of-season requests
are **declined with the reason stated** — 99.96% of all complaints fall
Nov–Apr, so an off-season ranking would be tie-breaking noise presented as
signal (CLAUDE.md §4). The decline is a feature, not an error.

Exercised for real: the live scorer declined 2026-07-10 (July, exit 4)
with the full explanation.

## Check 2 — gap confidence (must-never rule #5)

`gap_confidence(pool_gap_share)`: when the historical pool feeding a
prediction has more than **10%** (frozen threshold, SCORING.md) of its
days without usable weather data — the documented 2025 gaps (Feb partial,
Mar and Dec missing) — the output must carry a **REDUCED CONFIDENCE**
flag naming the gaps. The rule is about the data *feeding* the prediction,
not the predicted date itself.

Exercised for real: fired on 59 of 89 backtest days (Feb–Apr 2026), whose
±7-day seasonal pools reach back into Feb/Mar 2025.

## Contract

- `season_check` → `(in_season: bool, message: str)`; the message is
  user-facing and must be shown verbatim on declines.
- `gap_confidence` → `(flagged: bool, message: str)`; when flagged, the
  message must appear in the rendered output (honest-render-guard displays
  it).
- CLI: `python guard.py --date YYYY-MM-DD` — exit 0 in season, 4 declined.
- Frozen constants: season window Nov 1 – Apr 30; gap threshold 0.10.
  Changing either is a spec change (CLAUDE.md §4 / rule #5).
