# Archived — pre-Flask static dashboard prototype

**Status: superseded, NOT the live app. Do not run or edit this.**

This is the original minimal, static HTML dashboard built early in the
project (dated 2026-07-09), *before* the decision to build a full Flask
application. It was moved here on 2026-07-13 as a historical record.

- `index.html` — a single static page (tab-nav layout, `#2f5db3` accent)
  that read pre-baked data from sibling `data/*.js` files instead of a
  backend.
- `data/boundaries.js`, `data/snapshots.js` — the static data snapshots it
  loaded via `<script>` tags (no live API).

**Why it's archived, not deleted:** kept as documented judgment / evidence
of how the build evolved, the same way `Knowledge/Dataset/rejected_alternatives/`
is retained.

**The one live, current dashboard is `dashboard/static/index.html`**, served
by `dashboard/server.py` (Flask; `static_folder = dashboard/static`, route `/`
returns `static/index.html`). Nothing in `dashboard/` other than that file and
`server.py` is part of the running app.
