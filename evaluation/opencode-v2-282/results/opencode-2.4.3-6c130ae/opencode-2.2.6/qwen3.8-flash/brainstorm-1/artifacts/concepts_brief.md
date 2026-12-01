# Overdue Reminders for lendr

* **Author:** Robin Fixture
* **Date:** 2026-12-01
* **Status:** Brainstorm synthesis (concepts brief, pre-draft)

## Overview

lendr is the offline command-line loan tracker for the Maple Hollow Tool Library.
About one loan in five comes back late, and volunteers only notice a late tool when
another member asks for it, because today they run `lendr list` and compare dates by
eye. This concept adds an overdue capability: a volunteer finds every late loan with
one hand-run command in under ten seconds and can produce a reminder note to hand
over. Hard limits from the requester: Python standard library only, fully offline,
the existing `loans.json` files keep working with no migration, and lendr itself
never sends anything. Email/SMS sending, fines, and member accounts are out of scope.

The seven-lens review reshaped the concept in one important way: the finding half of
the problem is mostly solved by improving the output of the command volunteers already
run, while the note-generation half is where nearly every risk lives. Findings below
are organized around that split.

## Analysis

### The dominant risk is not missing late loans — it is saying "all clear" when wrong

Every lens independently landed on the same cluster of trust failures. These are the
findings that must survive into any draft:

1. **Wrong-directory all-clear (blocker, unanimous).** `store.py:5` sets
   `PATH = pathlib.Path("loans.json")`, which resolves against the *current working
   directory*, not "next to the program" as `README.md:10` claims. A missing file
   loads as an empty list (`store.py:9`). A volunteer running the overdue command
   from the wrong folder sees "no late loans" with a clean exit and no way to tell
   that anything is wrong. On one shared laptop with three volunteers this is the
   most likely way the new feature itself misses a loan — a silent failure that is
   strictly worse than the by-eye process it replaces. Required behavior: every run
   prints the resolved absolute store path, the as-of date, and the row count it
   read; "store missing or unreadable" is a loud, distinct message with a distinct
   nonzero exit code, never the same output as "nothing is late."

2. **The late list is provably an undercount (blocker, six lenses).**
   `store.close()` marks *every* unreturned row matching a tool name as returned,
   and there is no way to return one copy of a duplicated tool. If two members have
   "Circular Saw" out, one return silently closes both loans and the second one
   disappears from every future reminder with no trace. Any design that prints one
   clean list implicitly claims a completeness the data cannot support. Required
   behavior: the output states it is a lower bound, and tools with two or more open
   rows are listed in an "ambiguous — needs a person" section, excluded from note
   bodies by default with the exclusion count printed. The underlying `close()` bug
   should be fixed at the source as its own separate change (close only the oldest
   match, or take a member argument), not papered over inside the overdue feature.

3. **Overdue is the first code ever to *parse* dates (blocker, five lenses).**
   Today `due` is only written and printed as a string; a malformed, null, or
   missing `due` renders harmlessly in `lendr list`. The moment lateness is computed,
   the same row raises `ValueError`/`KeyError` and aborts the whole command — one
   typo made in 2024 blocks the late check for every loan today. The read path must
   be total: classify every row into *late / due today / not late / unreadable date /
   malformed row*, never crash on data the tool did not write, never silently drop a
   row, and count every anomaly bucket in a summary line. Raw tracebacks in front of
   a volunteer are an explicitly forbidden outcome.

4. **The dispatch trap (major, four lenses).** `cli.py:24-26` implements `list` as
   the catch-all `else`. Register a new subcommand without converting dispatch to
   explicit matching, and `lendr overdue` parses, falls through, prints the ordinary
   open-loans list, and exits 0 — the volunteer believes they saw a late list. Fixing
   dispatch (per-command handlers, unknown command = error, exit 2) is a prerequisite
   of any command-shape choice.

5. **The acceptance metric is currently unmeasurable (major, five lenses).** There is
   no entry point: no `pyproject.toml`, no `__main__.py`, no console script, so the
   `lendr` command the concept and README assume does not exist in this repo. Also,
   most of the ten seconds is typing, and "about one loan in five" cannot be verified
   because returns were never timestamped. The brief restates the metric as an output
   property — *worst-first ordering, one screenful, explicit counts, explicit "no late
   loans" line* — and treats the launch path as a named prerequisite or an explicit
   out-of-band ticket rather than silent scope.

### The contrarian result: this is a view need scoped as a document feature

The volunteers' diagnosed failure is *noticing*. Adding a second command that must be
remembered reproduces that failure. The strongest proposal across lenses (zoom-out and
inventive-catalyst, with design concurring on ordering) is to move the judgment into
the command volunteers already run daily: sort `lendr list` by due date and stamp rows
`LATE 12d` / `DUE TODAY`, so noticing requires no new habit. The note artifact then
exists only to hand something to someone.

On files: writing note files rebuilds shell redirection badly and imports every
sub-decision (directory, naming, overwrite, retention, staleness) the concept listed
as tensions. `reminders/` grows past ~1,000 files a year at daily use; printed slips
with member names and delinquency status sit on a shared laptop indefinitely — residue
nobody agreed to; and a dated note silently goes stale the moment the tool comes back.
The inventive-catalyst dissolves the tension rather than compromising: make the note a
*disposable view*, not a record — terminal by default, one optional date-keyed file
that regeneration overwrites, stamped with its as-of date, safe to delete at any time,
and never named after a tool or member+tool (rows have no identity, so such names
collide). `loans.json` stays the single source of truth, and the overdue path is
strictly read-only against it — no "already reminded" state, because that would make
the reminder feature a third writer of the library's only record via a non-atomic,
unlocked `write_text`.

### Resolving the five open tensions

* **Placement:** terminal-first; optional `--out PATH` for a file; no directory
  management, no per-loan notes on disk.
* **Grouping:** one block per member, one line per loan — segmentation dissolves the
  per-loan-vs-per-member binary (envelope versus payload). Member grouping is
  display-only: group on a stripped, case-folded key, always print the raw stored
  strings, and flag when distinct spellings collapse — "Ann", "ann", and "Ann " are
  three strings today, and grouping turns a cosmetic typo into three envelopes.
* **Boundary:** late means `due < as-of`, strictly; due-today is its own labeled
  section so the rule stays visible (a loan that vanishes at closing time with no
  explanation trains distrust). Due-soon warnings are cut from v1: no stated need, no
  mechanism acts on them, and one reviewer notes they triple the categories a
  volunteer interprets. Because `--as-of` makes the clock an argument, due-soon later
  is the same comparison with a different threshold — one line, if ever asked for.
* **Command shape:** the finding fix rides on `list` (decision point below); the
  artifact, if kept, is a new read-only subcommand named after the *state*
  (`overdue`), never after an action. `remind` was rejected by two lenses: it promises
  delivery the constraints forbid and is the most reliable way to get SMTP added next
  quarter, and it also breaks the CLI's existing verb grammar.
* **Ambiguities:** surface, never guess or repair. Duplicate-tool rows, unreadable
  dates, and malformed rows appear in counted output sections. The byproduct is a free
  daily integrity report on a write path this feature does not have to fix but should
  stop hiding.

### Reproducibility and the clock

Three decisions depend on one date value, so it must be sampled once per run and
threaded through: the list, the note, and the counts must not disagree across a
midnight-straddling run. `--as-of YYYY-MM-DD` (default today) is both the test seam —
without it the boundary logic is untestable without changing the laptop clock — and a
hazard: a note can be generated from a fabricated date and handed to a member as an
accusation. Mitigation: the as-of date is printed in the output header and inside any
note. Separately, this laptop is offline with no time sync: a drifted clock flips the
late list silently, which is why the date is always echoed rather than assumed.

### Economics

At three invocations a day against a JSON array, nothing here is compute-bound. Even
thousands of historical rows parse in milliseconds against a ten-second human target.
The scarce resources are trustworthy rows, file clutter, and operator attention, and
the brief explicitly spends the engineering there — not on indexes, caches, or schedulers.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  1. One command shows every late loan, sorted worst-first, with counts and the
     as-of date and resolved store path echoed.
  2. Noticing does not depend on remembering a new command: the daily `lendr list`
     marks late rows (final shape pending the decision below).
  3. A hand-overable reminder artifact: member-grouped blocks, one line per loan
     (member, tool, due, days late), as-of date stamped, terminal by default, one
     optional date-keyed file.
  4. A total read path: late / due today / not late / unreadable date / malformed
     row / ambiguous duplicate, never crashing, never silently dropping, always
     counted.
  5. "Store missing" is distinguishable from "nothing late" by message and exit code.
  6. The late output is stated as a lower bound; ambiguous rows are excluded from
     notes with the exclusion count visible.
  7. Strictly read-only against `loans.json`.
* **Out-of-Scope Non-Goals:**
  * Sending anything (email, SMS, print spool) — requester constraint.
  * Fines, member accounts — requester constraint.
  * Any migration, repair, normalization, or rewrite of `loans.json`; the top level
    stays a JSON array; changes to stored rows are prohibited in this feature.
  * Scheduling, daemons, cron, or "already reminded" tracking state.
  * SQLite, indexes, caching; machine-readable output (`--format json`/CSV) with no
    named consumer; a settings file or environment knob for thresholds.
  * Packaging/entry-point work bundled into this feature (tracked as its own item).
  * A note template engine, note directories, or per-loan files.
  * Restructuring `store.py` (classes, modules) beyond the minimum the read path needs.

## Alternatives Weighed

* **Per-loan note files in a `reminders/` directory, generated by a `remind`
  command** — rejected (cost/UX lenses): ~1,000 files/year, member delinquency data
  persisting on a shared laptop, names collide because rows have no identity, stale
  slips accuse returned members, and every sub-policy (overwrite, retention) exists
  only because files were chosen.
* **Naming the command `lendr remind`** — rejected (UX, zoom-out): asserts a delivery
  action the hard constraints forbid; manufactures false confidence that the member
  was contacted; invites adding network code later; breaks the `loan`/`return`/`list`
  verb grammar.
* **New `overdue` subcommand as the *finder*** — challenged (zoom-out blocker,
  inventive): a second command to remember reproduces the omission failure being
  fixed. Partially accepted: retained only as the *artifact* producer, with finding
  moved into `list` output.
* **Flags on `list` only, no artifact command** — rejected as the whole answer
  (design, implementation-readiness): `list` means "what's out"; "what's late and
  hand me a note" is a different question and a different output contract; and any
  shape still requires the dispatch `else` to be fixed first.
* **Persisting an "already reminded" marker** (new field or side file) — rejected
  (zoom-out, migration, structural): new persistent state with no consumer, makes the
  read-only command a writer of the ledger, and edges toward the no-migration
  constraint it must respect.
* **Cleaning up `loans.json` (dedupe, date normalization) before shipping** —
  rejected (zoom-out, migration): violates the no-migration constraint and blocks the
  feature indefinitely; surface corruption instead of repairing it.
* **Adding stable per-row ids / `loaned_on` / `returned_on` as a v1 prerequisite** —
  proposed (observability lens; noted safe by migration because JSON round-trips
  preserve unknown keys) and deferred, not adopted: v1 stays a pure view. Recorded as
  the cheapest follow-up that would make single-row returns and the 1-in-5 lateness
  metric real.
* **Exit code 1 meaning "late loans found"** — proposed (observability lens), held
  (structural, migration): nothing consumes it today, and a nonzero on an ordinary
  day reads as a crash to anyone scripting around it. Reserved decision for draft:
  nonzero codes are for genuine errors (store unreadable = 3, usage = 2, ran fine = 0
  even when rows are late).
* **Due-soon warnings as a v1 category** — rejected (zoom-out, design as default-off):
  no stated need; on a no-SLA once-a-day tool nothing acts on advance warning; kept
  reachable via the same `--as-of` comparison with a threshold, if ever asked.
* **Fixing the CWD-relative path silently as part of this feature** — rejected
  (zoom-out, migration): existing `loans.json` files depend on current resolution;
  changing it could orphan a volunteer's real data. Pin and document the rule instead;
  any change is its own read-only release.

## Key Decisions & Staging for Next Steps

Carried into `/egm-draft` as resolved by ideation:

1. **Two parts:** (a) lateness visibility in the daily view, (b) an optional
   read-only artifact command with a state noun (`overdue`), never `remind`.
2. **Prerequisite in the same change as (b):** explicit command dispatch; unknown or
   unregistered commands error out (exit 2); a smoke assertion that the new command
   cannot fall through to the list printer.
3. **Boundary rule, stated once:** late = `due < as-of`; `due == as-of` renders in a
   separate "due today" section; due-soon deferred.
4. **Read-path contract:** total classification into the six buckets above; the
   report is an object (late list + data-problem list), not a bare list; summary line
   with all counts; "no loans are late" is an explicit printed line.
5. **Storage echo and error contract:** resolved absolute path, row count, and as-of
   date on every run and inside every note; missing/unreadable store = distinct
   message and exit code 3; the CWD-relative default stays but is documented, with
   `--store` noted as a candidate follow-up.
6. **Notes are disposable views:** terminal first; optional `--out` single file,
   `reminders/YYYY-MM-DD.txt`-style date key, explicit UTF-8, idempotent same-day
   regeneration, declared safe to delete; no tool-named files.
7. **The overdue feature never writes `loans.json`.** Ledger atomicity
   (`tmp` + `os.replace`) is recorded as inherited debt, not silently relied upon.
8. **Member grouping is display-time only:** strip/casefold key for grouping, raw
   stored strings printed, collision diagnostics; no member string is ever rewritten.
9. **Clock discipline:** as-of sampled once per run, threaded through, printed,
   overridable with `--as-of` (the test seam).
10. **Verification floor:** declare a minimum Python version and validate dates
    explicitly rather than relying on `date.fromisoformat` version leniency; the
    first tests ship with the feature, with fixtures for: due yesterday / today /
    tomorrow, unparseable date, missing keys, duplicate open tool rows, negative
    `--days` loans, missing file, empty file.
11. **Documentation fixes regardless of design:** `README.md:10` ("next to the
    program" vs CWD-relative code) and `README.md:7` ("`lendr return <tool>` closes
    it" vs closes-all-matching behavior) are false as written.

Open questions for the author at draft time:

* Does the ordinary `lendr list` change shape (sorted, annotated, counted), which is
  a user-visible interface change reviewers noted needs declaring, or does lateness
  marking ride only on the new command?
* Do the additive optional fields (`id`, `loaned_on`, `returned_on`) ride in v1 or
  land as the follow-up that makes returns auditable and the 1-in-5 metric real?
* Is `--days` validation (rejecting zero/negative, which currently creates
  born-overdue rows) part of this release or its own behavior-change ticket?
* Who defines the launch path (`lendr` on PATH) so the ten-second claim is testable —
  in this ticket, or an explicitly sequenced prerequisite?
