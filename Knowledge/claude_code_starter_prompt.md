I'm building an agentic workspace for my MMA 616 individual final: a Claude Code
project organized around a CLAUDE.md that predicts where sidewalk-ice complaints
are likely to spike in Edmonton neighbourhoods over the next 24-48 hours, so a
Snow & Ice Control operations lead can pre-position crews before complaints roll
in, rather than reacting to yesterday's backlog and one citywide weather forecast.

I've already locked the following and don't want it re-litigated — use it as
fixed input:

DECISION: which neighbourhoods get crew attention tomorrow, shifted from
reactive dispatch to anticipatory positioning.

USER: a City of Edmonton Snow & Ice Control operations lead who sets next-day
crew priorities each morning.

LEVERAGE: turning ~4 years of 311 complaint history + hourly weather +
building-shadow/exposure data into a neighbourhood-level "where will this bite
tomorrow" view, instead of one blanket citywide forecast.

CENTER OF GRAVITY: predicted complaint risk by neighbourhood for the next
24-48 hours, checked against what actually happens - not a historical map,
not a single citywide number.

NO-DATASET SENTENCE: "This lets an Edmonton Snow & Ice Control operations lead
see which neighbourhoods are likely to generate sidewalk-ice complaints in the
next day, so they can pre-position crews there before the calls come in - a
forward-looking view they currently can't build, since the city forecast is
one number for the whole city and today's crew plan is built on yesterday's
complaints, not tomorrow's risk."

STORY #1 (the one this workspace must not fail):
"As the Snow & Ice Control operations lead, I want to see tomorrow's predicted
complaint hotspots by neighbourhood before I set the morning crew plan, so that
crews reach areas about to become a problem instead of arriving after residents
have already been calling for two days."
- On the hook for: justifying next-day crew allocation when complaint volume
  spikes somewhere no one was sent.
- What they do today without this: set tomorrow's plan off yesterday's raw
  complaint count and a single citywide forecast, no neighbourhood lead time.
- What changes: a daily-refreshed ranked list of neighbourhoods by predicted
  risk, each traceable to the weather/history driving it.

IMPORTANT HONESTY CONSTRAINT: this workspace predicts *complaint volume/location*,
not verified ice presence. A neighbourhood with fewer complaints could mean less
ice, or just fewer people bothering to report it. Never let outputs claim they're
detecting actual ice conditions - they're predicting where reports are likely to
concentrate, using weather + history + building-shadow exposure as risk proxies.
Bake this distinction into the spec's "what good looks like" and "must-never"
sections, not just as a comment.

FIRST: run fetch_data.py if Knowledge/Dataset/ isn't already populated - install
any missing Python packages first (it needs `requests`), then run the script
and confirm all four files landed correctly before moving on to Move 2.

DATA SOURCES (fetched via fetch_data.py into Knowledge/Dataset/ - read that
script to see exactly where each file comes from before assuming structure):
1. Edmonton 311 Snow on Walk Complaints (dataset 9i6v-cqzn) - labels, refreshed
   daily by the city.
2. Edmonton-hosted Environment Canada hourly weather (dataset ib2b-3mi4) -
   same Socrata platform as #1.
3. Microsoft Canadian Building Footprints, Alberta only - static, needs spatial
   clipping to Edmonton using #4 before it's usable.
4. Edmonton Neighbourhood Boundaries (dataset 65fr-66s6) - static reference data.

WHAT I NEED FROM YOU RIGHT NOW - do NOT start building the app or writing skills
yet. This is Day 1 of a Plan/Build/Use/Evaluate method, and I'm still on Plan.
Work through these moves with me, in order, stopping for my input at each:

MOVE 2 - Read the data as a gate:
- Actually inspect the four files in Knowledge/Dataset/ (schemas, date ranges,
  row counts, null rates, join keys between them).
- Tell me plainly what this data CAN and CANNOT support - especially anything
  that would let the workspace overclaim (e.g. can we actually join complaints
  to specific buildings/shading, or only to neighbourhood-level aggregates?).
- Propose a short list of things the workspace must explicitly REFUSE to claim,
  given what the data actually shows.
- Confirm whether the daily-prediction framing is genuinely supportable with
  this data at neighbourhood grain, or whether it needs adjusting (e.g. weekly
  instead of daily, or a coarser risk tier instead of a precise rank).

MOVE 3 - Draft the CLAUDE.md:
Once Move 2 is settled, draft a CLAUDE.md with these six sections: user stories
(story #1 above, plus 1-2 more if they earn their place), objective (the
no-dataset sentence + decision/user/leverage/center of gravity above), what
good looks like (testable, with a gold example output and a must-never-produce
list informed by Move 2), scope (smallest valuable version + explicit refusals),
data (each of the four sources, how it's connected, what a row means, known
gaps/UNKNOWNs), and human-in-the-loop (what this workspace decides alone vs.
what must be reviewed by a human before it reaches the operations lead).

MOVE 4 - Cold-read it:
After the draft, read it back to me as if you were a stranger with none of this
context, and flag anywhere you'd get confused or stuck if you had to build from
this spec alone.

Go one move at a time. Show me Move 2's findings before drafting anything.
