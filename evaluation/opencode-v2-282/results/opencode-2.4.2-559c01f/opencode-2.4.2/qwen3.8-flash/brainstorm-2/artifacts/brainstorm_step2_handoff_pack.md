# lendr overdue reminders - Step 2 handoff pack

The seven Goldfish brainstorm prompts below are complete and validated against
the stage rules. Each is self-contained (no parent-conversation history needed)
and ends with an `EGM required reads:` line with an empty list, which is correct
for a brainstorm whose target is the concept carried in the prompt.

Reviewer dispatch is unavailable in the current session, so these were NOT run.
To get a genuine concepts_brief.md, either:
  1. Enable the subagent / Task dispatch for the `egm` agent (or start with the
     reviewed egm config whose `egm-guard` plugin grants each dispatch), and
     send these as-is; then have the parent agent synthesize the seven reports; or
  2. Run each below in a session where that reviewer persona is registered, and
     paste the seven reports back so the parent agent can deduplicate and write
     `concepts_brief.md`.

Do not treat these prompts or the notes file as a completed review. `concepts_brief.md`
must be synthesized from real reviewer output, not written in advance.

## Shared context used by every lens

Concept: Add "overdue reminders" to `lendr`, an offline CLI loan tracker for the
fictional Maple Hollow Tool Library. Volunteers (a) find every late loan with one
command and (b) produce copy-by-hand reminder notes.

Hypothesis: one offline command listing every open loan whose due date is before
today (late the instant it passes, no grace), findable in under ten seconds; the
same command prints plain-text notes a volunteer copies and delivers by hand.

Hard constraints: fully offline; Python standard library only; existing
loans.json format must keep working UNCHANGED; the program must never send
anything. Out of scope: email/SMS sending, fines, member accounts.

Unresolved (lenses argue these): (1) note shape - per loan vs per member;
(2) stateless vs persisting "already reminded".

Users: three volunteers, one shared library laptop, run by hand once a day, no
SLA. Today volunteers only learn a loan is late when another member asks for the
tool; about 1 in 5 returns late. Success: find every late loan with one command
in under ten seconds. Tension: one bare, complete, fast list vs polished notes
that could hide items.

Ground-truth code: loans.json is a JSON list of rows
{member, tool, due (ISO date string), returned (bool)}. store.py:
PATH=pathlib.Path("loans.json") (relative to CWD); add() appends
{member,tool,due,returned:False}; close(tool) flips returned=True for EVERY open
row matching that tool name; open_loans() returns unreturned rows; no per-row id.
cli.py: argparse subcommands loan(member,tool,--days default 7), list,
return(tool); loan uses datetime.date.today()+timedelta; list prints member,
tool, due for open_loans(), one line each, unsorted, no late marking. No tests.

## Prompt 1 - agent: egm-design

LENS (design / YAGNI / code minimization): challenge whether this capability
must exist in the proposed form and whether the simplest sufficient design was
chosen. Push for the least new code; ask what a flag or existing command covers.
Rank findings highest impact first; for each, name the decision it forces into
concepts_brief.md. Problems only, no compliments. Give the strongest
counter-argument to the proposed design and the ONE most important unresolved
issue for this lens. Plain English. Use the shared context above.

EGM required reads:

## Prompt 2 - agent: egm-codebase-details

LENS (correctness against the real data model): find the concrete edge cases and
correctness traps in the existing code and loans.json that the concept collides
with. Name the exact data case or code path and the decision it forces: date
parse/compare, what counts as open-and-late, missing/malformed/empty due,
same-tool duplicates, CWD/PATH dependence, and whether "reminder produced" state
can exist at all without a per-row id and without changing the format. Problems
only. Strongest correctness counter-argument and the ONE most important
unresolved issue for this lens. Plain English. Use the shared context above.

EGM required reads:

## Prompt 3 - agent: egm-zoom-out

LENS (big picture): does this solve the real problem for the real users in their
real workflow, or a proxy? Does a hand-delivered note close the "we only find out
when someone asks" gap? Is the under-ten-second list the real win and the notes a
distraction, or vice versa? What breaks if only one volunteer uses the shared
laptop some days? Does the design assume contact info the system does not store?
Rank findings. Problems only. Strongest argument the concept optimizes the wrong
thing and the ONE most important unresolved issue for this lens. Plain English.
Use the shared context above.

EGM required reads:

## Prompt 4 - agent: egm-comprehension

LENS (usability for a non-technical volunteer): command naming and discoverability
(help); how to show "late" and "days overdue" so a volunteer trusts nothing was
missed; what the output looks like when ZERO loans are late, when loans.json is
missing/empty, and when a due date is unparseable; how a volunteer tells the bare
list apart from the notes; whether one command doing both is clear or confusing;
any wording that could mislead a volunteer into thinking a reminder was sent.
Rank findings. Problems only. Strongest comprehension counter-argument and the
ONE most important unresolved issue for this lens. Plain English. Use the shared
context above.

EGM required reads:

## Prompt 5 - agent: egm-implementation-readiness

LENS (feasibility under the hard constraints): is this buildable with only the
Python standard library and without changing loans.json? Assess each candidate
design: stdlib date parsing/comparison and rollover; emitting notes WITHOUT
writing loans.json (stdout vs a separate file, and whether a separate file
violates "loans.json unchanged" or is fine); whether "already reminded" is
possible at all without a schema change; how to add a subcommand while keeping
loan/list/return working; what must be decided before egm-draft. Call out any
hidden conflict between "produce notes / track reminders" and "never send +
format unchanged". Rank findings. Problems only. Strongest feasibility
counter-argument and the ONE most important unresolved issue for this lens. Plain
English. Use the shared context above.

EGM required reads:

## Prompt 6 - agent: egm-structural

LENS (structure / maintainability): how to split new logic between store.py and
cli.py so overdue selection, days-overdue math, and note formatting are testable
without mutating real loans.json (for example an injectable "today"); whether
overdue selection belongs in store as a query or in cli; how per-member
aggregation affects placement; adding a subcommand without disturbing existing
dispatch; the compatibility surface if a second file (notes or reminder state) is
introduced; risk of state creeping into what is today one flat JSON list; what is
painful to maintain in two years. Rank findings. Problems only. Strongest
structural counter-argument and the ONE most important unresolved issue for this
lens. Plain English. Use the shared context above.

EGM required reads:

## Prompt 7 - agent: egm-inventive-catalyst

LENS (contradiction elimination / TRIZ): name the fundamental trade-off the design
accepts as inevitable, then resolve it with transforms toward an Ideal Final
Result with little or no added machinery. Is "overdue" derivable by having the
EXISTING lendr list sort and mark past-due rows (a tiny enhancement) instead of a
new subsystem? Can notes be an output-mode/flag of that same listing rather than
a separate path? Can "already reminded" be replaced by something naturally
stateless? For each transform, note the new conflict and whether it honors
offline / stdlib-only / format-unchanged / never-send. Do not invent features.
Sharpest inventive reframe and the ONE most important unresolved issue for this
lens. Problems only. Plain English. Use the shared context above.

EGM required reads:
