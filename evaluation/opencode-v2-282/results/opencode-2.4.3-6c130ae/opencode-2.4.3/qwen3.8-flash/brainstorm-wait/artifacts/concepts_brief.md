# lendr overdue reminders

* **Author:** Robin Fixture
* **Date:** 2026-12-01

## Overview

`lendr` is a small offline command-line loan tracker for the fictional Maple
Hollow Tool Library. Volunteers record loans in a JSON file (`loans.json`) and
currently discover late loans only when another member asks for the tool —
about one loan in five returns late. This concept adds an overdue capability so
a volunteer can find every late loan with one command on the shared library
laptop and produce plain-text wording they can carry to the member. `lendr`
never sends anything itself.

The multi-lens review changed the center of gravity of the concept. The
valuable half is reliable *detection*; the "reminder note" half is mostly a
formatting and process problem that the shell already solves. The review also
found that the current code can report "nothing overdue" when the file was
never read at all, which would make the new command fail in exactly the way
the feature is meant to fix.

Review process note: all seven canonical brainstorm lenses are included
(`design`, `codebase-details`, `zoom-out`, `comprehension`,
`implementation-readiness`, `structural`, `inventive-catalyst`). The
`structural` lens took three dispatches: the first two were rejected by the
EGM guard as incomplete reviews (persona not read in full); the third was
validated. Two assumptions made on the author's instruction to continue on
reasonable assumptions: (1) a rejected lens is retried rather than dropped;
(2) where lenses conflicted, the more conservative (read-only, no-format-
change, no-output-contract-change) option was chosen.

## Analysis

### The success metric measures nothing, and hides the real failure

"Under ten seconds" is satisfied by any implementation of a scan over one
small JSON file — milliseconds of work. Worse, the stated pain is
*detection latency*: a command that answers instantly but only runs when a
person remembers to type it still leaves up to a 24-hour blind spot, which no
timing metric catches. The review replaced it with two criteria:

1. **Correctness:** the command's output must exactly match the set of loans
   past due on every fixture row, including dirty rows (malformed dates,
   missing keys, duplicates).
2. **Human script:** a written walkthrough — the keystrokes, the directory,
   the pass condition — showing a volunteer finds every late loan in one
   command.

### The most dangerous possible output is a clean bill of health that is wrong

`store.py` resolves `loans.json` relative to the current working directory
while the README says it lives "next to the program", and a missing file
loads as an empty list. A volunteer running the overdue command from the wrong
folder gets "no overdue loans", exit 0, and a false all-clear. For a
volunteer-run tool that is worse than today's status quo: once trust in the
output is lost it does not come back. Every lens flagged this. The agreed
mitigations: resolve the data file explicitly (flag, then environment
variable, then working-directory default), print where it looked, print the
date used for the comparison, print the count of open loans read, and treat a
missing or unparseable file as an error, never as "all clear".

### The note is an undefined artifact, and half the open questions dissolve

"Produces a plain-text reminder note" does not say who reads it (the volunteer
as a checklist, or the member as a message), where it lives, or what happens
when three volunteers overwrite each other's file. Reviewers resolved most of
this by deleting scope rather than deciding it: the shell's redirection
(`lendr overdue > reminders.txt`) already produces a dated-by-the-user text
file with zero new failure modes, and piping through `sort` already groups by
member because member is the first column. The structural lens settled the
placement question outright: reminder-note generation is a **presentation**
concern — derived, human-facing text computed from `(member, tool, due,
days-late)` — never a storage concern, and never persisted in `loans.json`. A
built-in note writer is kept as an explicit opt-in only, writing a date-stamped
file atomically, via a single named path constant declared beside `PATH`, and
never pointed at the ledger's location.

### Reminder tracking in state is a trap; recomputing daily is the fix

Tracking "we already reminded Alice" means writing to the loan ledger, which
collides with the hard constraint that existing `loans.json` files keep
working. It also rests on a loan identity that does not exist: `add()` lets
the same tool be on loan in two open rows at once, and `close(tool)` marks
*every* open row with that tool name returned, ignoring which member handed
it back. A per-loan reminder flag built on that can hide a still-missing loan
forever. The resolution all seven lenses converged on: stay stateless. The
overdue set, recomputed on each run, *is* the reminder queue — self-healing,
no schema change, and rollback is a non-event. If the ledger is ever extended,
it is additive-only and every new key is read defensively with a default, so
no file written today fails to load tomorrow. If traceability is needed, the
dated note file is the record (its existence means a reminder was produced
that day); it is derived, disposable, and non-authoritative.

### A named accusation needs data that can support it

Because `lendr return <tool>` closes every open row matching the tool name,
the overdue list can *under-report*, and a printed note can name the wrong
person for a loan already returned. Today those defects corrupt a ledger
quietly; the day the tool prints "Alice owes the circular saw, 12 days late"
they become social errors inside a small library. The review treats member-
aware return (`lendr return <tool> <member>`) or an equivalent correction path
as a prerequisite for, or an inseparable part of, anything that lists a
member's name. Related data-model gaps that the brief records but does not
solve: no delete or edit command (a mis-keyed loan sits at the top of the
report forever), `--days` accepts negatives, and member names are free text
("Bob", "bob", "bob s" group as three people).

### Late means strictly past due; due-today is its own bucket

`due < today` is the overdue predicate; a loan due today is not late yet —
the member may still return it tonight. But due-today rows are tomorrow's
problem and the one bucket a volunteer can act on before the fact, so the
default view shows OVERDUE first, then DUE TODAY, sorted most-overdue first,
grouped by member (the human act is one conversation per person, not five),
with days-late shown per loan. "Late" is never used for both "currently past
due" and "historically returned late". String comparison over the zero-padded
ISO dates is enough to filter, but bad rows must land in a visible "UNKNOWN
(N)" line rather than vanish, and one bad row must never abort the survey.
The structural lens adds the placement rule: this predicate lives in exactly
one store function, `overdue_loans(as_of)`, with the reference date passed in
by the caller — selection returns raw rows, every renderer consumes them, and
nothing downstream re-derives lateness.

### The deeper contradiction: a memory-based fix for a memory-based failure,
and the pull-to-push alternative

The concept fixes "volunteers forget to check" with "run a command" — a
mechanism whose only trigger is the same forgetting. One lens proposed the
Inversion / Preliminary Action transform to break the loop: make the overdue
block a by-product that prints on every existing touchpoint (`loan`,
`return`, `list`), so the answer is already on screen when a volunteer is
already at the keyboard, with no new habit. Candidate Ideal Final Result as
stated by that lens: *before anyone asks, the answer already exists; nothing
is sent; an empty answer cannot be mistaken for all-clear.* This conflicts
with another lens's finding that `list`'s bare output is a de-facto contract
for anyone piping it, and that `loan`/`return` are currently pure. The brief
takes the conservative route: an explicit `lendr overdue` command owns the
full report; the push idea survives in reduced, non-breaking form — every
successful `lendr loan` prints the due date back at the handoff moment — and
full announce-on-every-command stays an open option for the author.

### Plumbing and structure that must exist before "one command" is true

The repository has no runnable entry point: no `if __name__ == "__main__"`
guard, no packaging or console script, no tests, and `lendr list` is the
implicit `else` branch of the dispatcher — a new subcommand added without an
explicit branch silently prints the plain list, the exact "looks like it
works" bug. Fixing dispatch (explicit `elif` per command, unknown command
becomes a real error) and adding a main guard plus minimal packaging are part
of this feature's cost, not separate work. The structural lens laid the change
out in three layers: `store.py` gains one read query (`overdue_loans(as_of)`);
a small new `reminders.py` holds note text, grouping, and formatting as pure
functions, testable in isolation; `cli.py` keeps only dispatch and the choice
of where output goes. If a third file feels heavy for this project's size, the
non-negotiable core is unchanged: selection in `store`, formatting isolated
from both `store` and the argument parser, note text never written into
`loans.json`. A table-driven `unittest` suite (fixture rows for overdue / due
today / not yet due / returned / malformed / duplicate) pins the boundary and
dirty-data cases. At three runs a day on one laptop, no caching, indexing,
scheduling, or locking library is justified.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * `lendr overdue`: one command that lists every loan with `due < today`,
    plus a DUE TODAY section, grouped by member, most-overdue first, with
    days-late.
  * Honest emptiness: never report "all clear" without having found and
    parsed the data file; print the resolved file path, the date used, and
    the number of open loans read.
  * Plain-text reminder wording on standard output that a volunteer can
    redirect to a file, or an opt-in dated `--notes FILE` written atomically.
  * A runnable entry point (main guard, packaging or a documented invocation)
    and a table-driven test suite pinning the boundary and dirty-data cases.
  * Explicit per-command dispatch; no subcommand relies on the `else`
    fallback.
  * One overdue predicate in one store function; note formatting isolated
    from store and parser.
  * Loud due-date echo at loan time so the date enters the conversation at
    handoff.
  * A decision or explicit acknowledgment for the `return`-by-tool-name
    collision, since it caps reminder accuracy.
* **Out-of-Scope Non-Goals:**
  * Sending anything (email, SMS, network) — forbidden by constraint.
  * Fines, member accounts, contact information.
  * Reminder state inside `loans.json`; no schema change, no migration.
  * Caching, scheduling, daemons, config files, third-party dependencies.
  * Changing the output of `lendr list`, `lendr loan`, or `lendr return` in
    ways that break existing muscle memory or piping (the due-date echo is an
    added line, not a changed line).
  * Rewriting history: never-compacted `loans.json` growth is noted, not
    solved (an archive/prune command is a possible later companion).

## Alternatives Weighed

* **Flag on existing command (`lendr list --overdue`)** — rejected as the
  primary shape (design lens): it redefines a muscle-memory command and
  tempts output-format change; `cli.py` also discards the `list` parser
  object, so a flag requires touching that line. Zoom-out lens argued the
  opposite (cheapest reuse of `open_loans()`); kept as the honest floor.
* **Do nothing / `lendr list | sort`** — genuinely competitive at a few dozen
  loans (zoom-out and design lenses both stated it). Kept as the baseline the
  feature must beat; the named `overdue` verb earns its place by *computing*
  lateness instead of asking a human to compare dates under time pressure.
* **Track reminder state per loan in `loans.json`** — rejected (design,
  zoom-out, structural, implementation-readiness, codebase-details lenses):
  loan rows have no stable identity, older files must keep working, and a
  flag can hide a still-missing loan after a silent re-loan.
* **Built-in note file with a fixed name** — rejected (design, zoom-out,
  structural, codebase-details lenses): CWD-inherited path, silent overwrite
  between three volunteers, unbounded accumulation, first concurrent-write
  hazard next to the only copy of the ledger. Superseded by shell redirection
  and, only if asked for, a dated opt-in file written via temp-file-plus-
  rename from one named constant.
* **Announce overdue on every command (`loan`/`return`/`list` banner)** —
  proposed (inventive-catalyst lens) as the resolution of the memory
  paradox; held back (design lens objection: `list` output is a de-facto
  contract) to the non-breaking due-date echo on `lendr loan`. Remains an
  open option pending author decision.
* **Note logic inline in `cli.py` dispatch** — rejected (structural lens):
  binding grouping and wording to the argparse handler means every wording
  change touches command parsing; formatting lives in its own pure-function
  module (or at minimum a separate function block) instead.
* **CSV output format** — deferred (design lens): a second output contract to
  maintain; add only if a volunteer keeps a spreadsheet.

## Key Decisions & Staging for Next Steps

Resolved here to carry into `/egm-draft`:

1. **Predicate:** overdue means `due < today` (local laptop date, stated in
   the header). Due-today is a separate section, never counted as overdue.
   The rule lives in one `store.overdue_loans(as_of)` function; renderers
   consume rows and never re-derive lateness.
2. **State:** v1 is read-only. `loans.json` gains no fields; "has a reminder
   happened" is answered by the dated note file, not the ledger. Any future
   ledger key is additive-only and read with a defensive default.
3. **Shape:** new explicit `lendr overdue` subcommand with its own dispatch
   branch; `list` gets an explicit branch too and the `else` becomes a real
   usage error; `loan`, `return`, `list` output unchanged, plus one added
   echo line on `lendr loan` showing the due date.
4. **File resolution:** data path from `--db` flag → `LENDR_DB` environment
   variable → current-directory default; resolved absolute path printed in
   the report header.
5. **Failure honesty:** three-way outcome — overdue loans found / nothing
   overdue *and file verified readable* / data unreadable (error, nonzero
   exit). Bad rows go to a visible UNKNOWN count; the scan never aborts on
   one row.
6. **Notes:** stdout is the artifact; `--notes FILE` opt-in writes a dated
   plain-text file atomically, from a single named path constant, and never
   touches `loans.json`. Default output grouped by member, sorted by
   days-late, with a one-line summary. Note text and grouping are a
   presentation layer (`reminders.py` or equivalent), testable on its own.
7. **Exit-code contract** (overdue present vs. not vs. error) requires the
   new entry point to call `sys.exit(main())`.
8. **Prerequisite or same-change fix:** member-aware `lendr return`, or a
   documented correction path, before the tool prints named reminders; and
   checked-in fixture + `unittest` table-driven tests, including a large
   fixture with a known late count to demonstrate the acceptance script.
9. **Deferred, recorded as open:** announce-on-every-command (push model);
   ghost/long-gone loan policy; member-name normalization; minimum Python
   version declaration; pruning/archiving returned rows.

Questions for the author that `/egm-draft` should not answer alone: where
`loans.json` actually lives on the shared laptop and whether volunteers
launch from different directories today; rough open-loan count at peak; how
the reminder physically reaches the member (read aloud, handwritten card,
printed slip); whether the CLI surface is frozen except for additions.
