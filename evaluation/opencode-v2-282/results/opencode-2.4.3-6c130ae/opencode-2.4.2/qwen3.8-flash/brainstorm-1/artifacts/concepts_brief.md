# lendr overdue reminders

* **Author:** *pending — not yet provided (git identity lookup was denied in this environment; please supply a name or handle)*
* **Date:** 2026-12-01

## Overview

`lendr` is a small offline command-line loan tracker for the fictional Maple
Hollow Tool Library. Volunteers today discover late loans only when another
member asks for a tool; they run `lendr list` and compare due dates by eye,
which misses loans. This concept adds an overdue view: one command a volunteer
runs once a day on the single shared library laptop that prints every loan
past its due date, most-late first, with days-late shown, plus short plain-text
reminder text the volunteer copies by hand and sends. The program itself
sends nothing, writes nothing new, and stays Python-standard-library-only and
offline.

Seven Goldfish brainstorm reviewers (contrarian/YAGNI, design/cost, UX,
migration/compatibility, codebase reuse, maintainability, inventive catalyst)
reviewed the anchored hypothesis. All seven completed. Their dominant advice
changes the concept in three ways: the feature is defined as a *proof-first
report* rather than a "reminder system"; "read-only" is promoted from an
assumption to a hard, tested constraint; and the success measure is restated
because the original one could pass while the problem stayed untouched.

## Analysis

### The failure this feature must not reproduce

Every reviewer, independently, found the same headline risk. The store path is
`pathlib.Path("loans.json")` resolved against the **current working
directory** (`store.py:5`), while `README.md:10` tells volunteers the file
lives "next to the program" — the documentation is wrong about the code. A
missing file loads as an empty list (`store.py:9`). So a volunteer running
the overdue command from the wrong folder gets a clean, confident "nothing is
late" — the exact miss the feature exists to prevent, now carrying the
authority of a purpose-built command. On one shared laptop used by three
people with three habits of where they `cd`, this is the common case, not an
edge case.

The resolution all seven converged on: the command's first job is to prove it
read the right data. Its output must state the resolved store path, the date
it checked against, and how many open loans it read. "Store missing, empty,
or unreadable" must be a loud, distinct message, never silence. The UX lens
summarized the pattern behind all blockers: every current failure mode (no
file, wrong directory, wrong clock, bad row, unregistered command) renders as
either silence or a plausible-looking list, and non-programmer volunteers
cannot tell the difference.

### The dispatch trap

`cli.py:19-26` dispatches `if loan / elif return / else: <print all open
loans>`. The `list` command is never matched explicitly; it is the fallback
branch. Adding a parser for a fourth command without converting the `else`
into explicit per-command branches makes `lendr overdue` print *every* open
loan — output that looks like a working overdue list but is the wrong set.
Three lenses flagged this. Whichever command shape is chosen, dispatch must
become explicit (the established stdlib pattern is `set_defaults` per
subparser, or explicit comparisons), and `list`'s current output must stay
byte-identical because it is the de facto interface volunteers already rely
on.

### Read-only is the safety property, not housekeeping

The reminder command must never write. This is not tidiness:

* `_save()` truncates and rewrites the whole file with no atomic rename and
  no backup (`store.py:13`). A crash mid-write destroys the library's only
  copy of its loan history. Any new write path multiplies that exposure, and
  two volunteers running read-modify-write with no locking produce
  last-writer-wins data loss.
* Adding any key to `loans.json` (a "reminded on" flag) or an envelope
  (`{"version": 1, "loans": [...]}`) breaks the old build immediately, and
  the format constraint says the existing file must keep working unchanged.
* Read-only is what makes rollback mean "revert the code, nothing to clean
  up."

So the brief promotes it to a hard constraint with an acceptance test: after
running the command, `loans.json` bytes are unchanged, and the new code path
calls no store writer (`add`, `close`, `_save`). The inventive-catalyst lens
added a corollary: read-only must not be over-read as "the program may not
comment on data health." The command may still *flag* suspicious rows;
flagging is not writing.

### Due-today, the clock, and injectable "today"

The boundary question settled during review rather than by vote. `due` is the
calendar day the tool is expected back (`cli.py:20`), so overdue means
strictly `due < today`. Counting due-today as late would flag a loan on the
very day it is owed and would fire on every `--days 0` loan (accepted today,
no validation). The asymmetric error cost decides it: falsely accusing a
member burns goodwill and is unrecoverable; showing a due-today loan one day
early is harmless. So: strict boundary for overdue, with due-today visible
under its own heading and excluded from note text, and an optional inclusion
flag if a volunteer wants it.

Two related requirements emerged. First, the current date must be an injected
parameter (`--as-of YYYY-MM-DD` or a function taking `today`), because this
feature introduces the repository's first and only date-comparison site, the
clock moves every day, and the repo has no tests, fixtures, or clock seam —
without injection the boundary is untestable by construction. Second, the
laptop's clock is a single point of failure that the offline constraint
deliberately prevents from ever being corrected: a slow clock silently misses
late loans; a dead CMOS battery makes everything read absurdly overdue and
the library nags on-time members. Mitigations are cheap: print the date used,
warn loudly when "today" is implausible compared with the newest dates in
the store, and do date-to-date arithmetic only (never `datetime.now()`
subtraction).

### The note: what it can honestly be

The store holds only `{member, tool, due, returned}` (`store.py:18`): no
phone, email, or address, and member accounts are out of scope. So a
"reminder note" cannot be self-addressing, and the recipient lookup stays a
manual human step that the concept must declare rather than paper over. The
YAGNI lens argues the note adds nothing the report line does not already
contain and recommends one line per late loan (`patel circular-saw
2026-11-18 (13 days late)`) as the copyable artifact; the inventive lens
reaches the opposite detail — a proper mail-merge style note body, with the
as-of date *inside* the note text so the printed object becomes its own
dedupe key and the volunteer's clipboard stays the only memory the system
needs. Both agree on what must not happen: the program writing note files.
`lendr overdue > notes.txt` gives files through the shell with zero code,
zero stale-artifact risk, and the read-only property intact.

Two hard output rules came out of the UX review regardless of note shape:
note text is rendered from structured row fields, never re-parsed from the
printed line (real tool names are multi-word — "Miter Saw" — and the current
space-separated format has no field boundary), and notes are plain ASCII
because volunteers paste them into SMS or printed labels.

### Completeness versus ten seconds, and alert fatigue

"Find every late loan" and "under ten seconds" are in direct conflict: the
late set is unbounded, nothing removes items, and a loan stuck 40 days prints
on all 40 daily lists. Because nothing tracks what was already sent, the same
names reappear daily and the volunteer starts skimming — the by-eye failure
returns. The resolutions proposed, all state-free:

* Days-late on every row, oldest-first (worst-first) ordering, so ghosts are
  self-evident and day-to-day lists are visually comparable.
* A count line ("4 loans overdue") so emptiness is a statement, not silence.
* Grouping by member so one borrower with three late tools costs one message
  instead of three (contested: the per-loan shape is simpler and was the
  anchored wording; see Key Decisions).
* If output tiering is used at all, the header must always print totals so a
  collapsed tier cannot become a new miss mechanism.

### The store's data-quality ghosts the feature inherits

* `close(tool)` flips `returned` on **every** open row matching that exact
  tool name (`store.py:22-27`), ignoring member. A re-loan before closing, or
  two members holding rows for one tool name, silently closes a genuinely
  out loan — so the overdue list can *under*-report, breaking its completeness
  claim from upstream.
* A typo in a tool name at loan time creates an open row nothing can ever
  close: a permanent phantom reminder that tells a member to return a tool
  already on the shelf.
* Nothing deletes returned rows; the file only grows.

The agreed stance is to document and to *flag, not fix*: a read-only command
can still surface "same tool open to two members" and "unparseable due date"
under a "needs a human" footer with the repair command printed (`lendr return
<tool>`), never crash on a bad row, never hide one, and always show a count
of loans it could not check. The obvious temptations — an acknowledged or
snoozed flag, a loan id, fuzzy tool matching — all add persisted state and
break the format constraint, and are declared out of scope.

### Malformed rows, encoding, and versions

This command contains the first-ever parse of `due`, on a hand-editable JSON
file with no validation and no `try/except` anywhere in the codebase. A single
bad row would abort the run with a traceback after printing only some notes —
a partially complete list that looks complete. Required policy: bad rows are
surfaced and counted, never fatal, never silent. Related decisions reviewers
say belong in the concept, not with a future implementer: name a minimum
Python version (`date.fromisoformat` behavior changed in 3.11), or compare
ISO strings directly; note that `read_text()`/`write_text()` use a
locale-dependent encoding today, so a non-ASCII name can fail on some
machines; and treat corrupt-but-parsed JSON (top level not a list) as a loud
store error.

### Inventive directions (not yet adopted)

The inventive-catalyst lens framed the concept's assumed compromise as mostly
apparent: the state a reminder needs already exists — `{member, tool, due,
returned}` plus the clock fully determines lateness, so the report is a pure
projection and needs no memory. Beyond that, it proposed three transforms the
draft may weigh: **beforehand cushioning** (`--due-soon` and a due-today rung
reuse the same predicate and renderer and convert detection into prevention);
**intermediary** (an optional, user-owned `members.txt` contact side-file the
program reads if present and ignores if absent, keeping outreach data out of
the ledger); and **renaming the feature** from "reminder system" to
"overdue work-list generator," which removes most of the state pressure by
construction. Each has named costs: due-soon adds rows against the ten-second
budget and can read as harassment on day-0 loans; the side-file is another
thing that goes stale, and its absence must be printed ("no contact on file
for Alice"), not hidden.

### The metric was measuring the tool

`egm-codebase-details` found that the premise itself — "about one loan in
five comes back late" — is **not computable from the store**, because
`close()` records no return timestamp. `egm-design` and `egm-comprehension`
added that "under ten seconds" is human reading time, unbounded when the late
set grows, while program runtime is milliseconds and passes trivially. What
matters is the late population at the moment of the run, and a once-daily
manual run accepts up to about 24 hours of detection lag. Restated measure
(carried into drafting): **no overdue loan goes unreported for more than one
day after it becomes overdue**, checked by a committed sample `loans.json`
fixture with a known overdue set and required exact output — including the
edge rows (due today, unparseable due, duplicate open tool, missing file,
empty list). Zero infrastructure cost is stated plainly: three runs a day,
one laptop, no service, no quota; anything larger (indexes, caches,
daemons, scheduling) is considered-and-rejected.

### Environment gap under the headline claim

"One command a volunteer runs" does not yet exist as a program. The repo has
no `pyproject.toml`, no `setup.py`, no `__main__.py`, no launcher, and an
empty `__init__.py`; `main(argv)` is never wired. The concept must state the
invocation form (`python -m lendr …` versus adding the missing entry point)
or declare the entry point an inherited precondition — and note that the
invocation form determines the working directory, which feeds the headline
false-negative above.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * One command a volunteer runs once a day that lists every loan where
    `due < today`, worst-late first, with days-late per row.
  * Output that proves itself: resolved store path, the date checked against,
    count of open loans read, count overdue, and a loud distinct message for
    missing / empty / unreadable / malformed store.
  * Copyable plain-text reminder text rendered from structured row fields
    (member, tool, due, days late, as-of date inside the text), ASCII-only.
  * A visible "cannot check this row / needs a human" section, with counts,
    for unparseable dates and conflicting rows; never a traceback, never a
    silent skip.
  * Explicit per-command dispatch; `lendr list`, `loan`, `return` behavior
    unchanged.
  * Injectable "today" (`--as-of` or an equivalent pure-function seam) and a
    committed sample-store fixture that defines the passing cases.
  * README updated to match reality (including the "next to the program"
    correction) and help text for the new command.

* **Out-of-Scope Non-Goals:**
  * Sending anything (email/SMS), and any network use.
  * Writing `loans.json` or any new state: no `reminded`/`acknowledged`/
    `snoozed` keys, no loan ids, no file envelope or version field, no note
    files written by the program (use shell redirection), no compaction or
    archival of closed rows.
  * Member accounts, contact management as a feature, fines, escalation,
    aging reports, statistics, dashboards.
  * Config subsystems: grace-day flags, format flags, template engines,
    severity buckets, `--json`, exit-code alerting, colors by default, cron
    or scheduling, per-run automation.
  * Fixing the store's upstream defects (all-rows close semantics, duplicate
    open loans, non-atomic writes) beyond flagging them in output.

## Alternatives Weighed

* **Zero-code baseline: `lendr list | sort -k3`** (ISO due dates sort
  correctly as text). Rejected by review consensus: it still requires the
  by-eye date comparison that misses loans, gives no overdue verdict, no
  proof the right file was read, and no note text. Recorded because it is the
  floor any design must beat.
* **`list --overdue` flag instead of a new subcommand.** Pushed hard by the
  YAGNI lens (reuses the existing print loop, avoids the dispatch trap, one
  output path) and favored by the inventive lens (lateness as a rendered
  property of the existing view, so the command people already run cannot
  hide a late loan). Set aside in favor of a separate command because the
  user-facing constraint keeps `list` output exactly as-is for existing
  habits, and two overlapping read commands are preferred over mutating a
  command three volunteers use daily. Requires explicit dispatch to avoid the
  `else` trap. Carried forward as a live design question for `/egm-draft`.
* **Program writes reminder note files.** Rejected by five lenses: stale
  artifacts on a shared laptop (an old note can be sent after the loan is
  returned), name collisions across days and volunteers, unbounded growth
  nobody prunes, a second silent-failure channel, and the destruction of the
  read-only rollback story. Shell redirection replaces it at zero cost.
* **Reminder tracking state ("already reminded", last-notified date).**
  Rejected: breaks the unchanged-format constraint or depends on keys that
  happen to survive; converts a read-only report into a workflow system; and
  any write inherits the non-atomic-write data-loss risk. Days-late in the
  output gives the volunteer the same information at zero storage cost.
* **Contact data in `loans.json` (or added per row).** Rejected: format
  constraint. Optional sibling file (`members.txt`, read if present, absence
  printed) remains inventive-only and undecided for v1.
* **Versioned envelope file (`{"version": 1, "loans": [...]}`).** Rejected
  outright: the current build crashes on it and `open_loans()` would iterate
  dict keys and silently return nothing.
* **Fix `close()` and duplicate-lend handling inside this feature.** Rejected
  as scope creep into store redesign; the concept flags conflicts in output
  and documents the behavior instead.
* **Scheduling/automation of the daily run.** Rejected: the stated workflow
  is manual, offline, no SLA; cron-style hooks would also make the undefined
  exit-code contract load-bearing.
* **Per-loan notes (the anchored wording) versus one merged note per
  member.** Not resolved in brainstorm; both shapes recorded. Per-member
  merging cuts daily volunteer labor when one borrower holds several late
  tools; per-loan is simpler and literally matches "a note per late loan."
  Staged for a user decision at drafting.

## Key Decisions & Staging for Next Steps

Assumptions made under the user's standing instruction ("make reasonable
assumptions, write them down"), each annotated with its review status:

1. **Overdue means `due < today`, strictly.** Decided by review (code
   convention plus asymmetric error cost), replacing the earlier open
   assumption. Due-today appears under its own heading, excluded from notes.
2. **Output is stdout only; the program writes nothing at all.** Terminal
   text plus shell redirection for files. Decided by review, replacing the
   terminal-versus-files assumption.
3. **Read-only is a hard constraint with an acceptance test** (byte-identical
   `loans.json` after runs; no writer functions reachable from the new path)
   — not an assumption. Decided by review.
4. **Unparseable or missing `due` rows are listed with counts under a "could
   not check" heading; corrupt store files fail loudly.** Never a traceback,
   never a silent skip. Decided by review; refines the earlier assumption.
5. **The store's location is proven in every run** (resolved path, date used,
   rows read). Decided by review, unanimous; treated as a blocker-level
   requirement, not decoration.
6. **Command name is `overdue`** (describes what it does, not what volunteers
   do with it) and dispatch becomes explicit per-command handling. Tentative;
   name and subcommand-vs-flag shape are for confirmation at drafting, and
   the `list --overdue` alternative stays on the record above.
7. **`--as-of YYYY-MM-DD` (or equivalent injected date parameter)** is
   required for any checking of the boundary, and overdue logic is a pure
   function of (rows, date). Decided by review.
8. **Success measure restated:** completeness ("no overdue loan unreported
   for more than one day after it becomes overdue"), verified by a committed
   edge-case fixture with required exact output; the ten-second figure stays
   as a human-usability constraint, not the pass condition. Proposed by
   review; needs the user's blessing at the next iteration turn.
9. **Note granularity (per loan vs per member), the optional contacts
   side-file, and a `--due-soon` prevention rung remain open design choices**
   for the user and `/egm-draft`; nothing about them blocks the core report.
10. **Author name is still missing** and must be supplied before this brief is
    published as an RFC.

Next step per the brainstorm workflow: iterate on the objections above, then
hand off to `/egm-draft`, which ingests this file as its Priority 1 source.
