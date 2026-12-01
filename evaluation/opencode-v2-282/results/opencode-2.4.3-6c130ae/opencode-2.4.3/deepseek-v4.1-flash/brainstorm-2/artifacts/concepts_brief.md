# Overdue Loans and Reminder Notes for lendr

* **Author:** Robin Fixture
* **Date:** 2026-12-01
* **Ticket:** EGMEVAL_PARENT_60e6760b6260

## Overview

lendr is a small offline command-line loan tracker for the fictional Maple Hollow Tool Library. Three volunteers share one laptop. They record a loan with `lendr loan <member> <tool> --days N`, close it with `lendr return <tool>`, and see what is out with `lendr list`. Loans live in `loans.json` as rows of `{member, tool, due, returned}`, where `due` is an ISO date string. There is no network access.

The problem: a volunteer only learns that a tool is late when another member asks for it. About one loan in five comes back late. The current workaround is reading `lendr list` and comparing dates by eye, which misses loans.

The proposal: add `lendr overdue`, which lists open loans whose due date has passed, oldest first, with how many days late, and prints a plain-text reminder note per member that a volunteer copies and delivers by whatever means the library already uses. The program never sends anything itself. Success, as the ticket states it, is that a volunteer finds every late loan with one command in under ten seconds.

## Assumptions Recorded

The brief owner confirmed the problem, users, and constraints and asked that open points be resolved as recorded assumptions rather than left blank. These are assumptions, not settled facts, and each is cheap to revisit:

1. "Late" means a due date strictly earlier than the laptop's local calendar date. A loan due today is not late. Days late is the whole number of calendar days between the due date and today, and is never zero for a late loan.
2. A reminder note is a plain-text block addressed to one member, printed to standard output, that a volunteer copies. It is not a stored artifact and the program writes no note files.
3. One block per member, so a member holding two late tools gets one note. Blocks are a display grouping over free-text member names, not a member identity.
4. `loans.json` continues to hold exactly the four existing fields. No reminder state, no `reminded` flag, no loan id, no schema version envelope is added in this work.
5. The file is read from the current working directory, matching `src/lendr/store.py:5`, which contradicts `README.md:10`. The contradiction is recorded as a defect; changing path resolution is not part of this feature.
6. Rows are written by lendr and carry all four keys. A hand-edited row that breaks that shape is reported, not repaired.
7. The laptop's clock is the only time source. No timezone handling is added for date-only values.

## Review Status

| Lens | Persona | Status |
| --- | --- | --- |
| Design / architecture | `egm-design` | completed |
| Codebase details / observability | `egm-codebase-details` | completed |
| Zoom out / scope | `egm-zoom-out` | completed |
| Comprehension / plain-English definition | `egm-comprehension` | completed |
| Implementation readiness | `egm-implementation-readiness` | completed |
| Structural / data shape | `egm-structural` | completed |
| Inventive catalyst | `egm-inventive-catalyst` | completed |

## Analysis

### The feature is a report over data the project does not yet trust

The strongest objection, raised independently by the design, codebase-details, implementation-readiness, and inventive lenses, is that the concept treats the loan file as trustworthy. Three inherited defects can each produce a confident wrong answer, and all three are upstream of the new command:

* **The store path is relative to the shell's working directory.** `store.PATH = pathlib.Path("loans.json")` in `src/lendr/store.py:5` resolves against the current directory, while `README.md:10` says the file sits "next to the program". `_load()` returns an empty list when the path does not exist. Run `lendr overdue` from any other directory and it prints nothing and exits 0 — indistinguishable from a library where everything is back on time. This defeats the stated success criterion silently, which is worse than failing loudly.
* **`return` closes every open loan for a tool, not one loan.** `store.close()` loops over all rows and never breaks (`src/lendr/store.py:22-27`). Two members can hold the same tool at once because `add()` never checks, so a single `return drill` marks both rows returned and a genuinely late loan disappears from the report. A reminder built on such a row is addressed to the wrong person or to nobody.
* **Rows are not validated on read.** `row["returned"]` raises `KeyError` when the field is missing, and `date.fromisoformat` raises on a hand-edited `due`. One bad row either aborts the whole listing, so the volunteer sees a traceback instead of four valid late loans, or — if the implementer writes string comparisons instead of date parsing — produces a plausible but wrong day count.

None of this is introduced by the feature. All of it becomes a daily trust judgement the moment `overdue` exists, because a short or empty list is exactly what a broken read looks like.

### Silence cannot mean three different things

Today, "no late loans", "wrong directory", and "corrupt file" all end in either no output or a bare traceback. The codebase-details and comprehension lenses both require a three-way outcome contract printed by the command itself: results produced, zero results, and could-not-read. Zero results must be a visible line rather than an empty screen, errors must name the absolute path that was read and go to stderr with a non-zero exit, and a successful report must show the as-of date it used. Without the as-of date, a laptop clock that has drifted — likely on an offline machine with no time correction — is indistinguishable from a well-behaved library.

### The success measure measures the command, not the outcome

The zoom-out lens argues that "one command in under ten seconds" can pass perfectly while the one-in-five late rate is unchanged. A command volunteers must remember to run is a pull answer to a push problem: it will be run least on the days nobody is asking, which are the days it matters. Two consequences are recorded here rather than dismissed. First, the promise should be narrower and honest: lateness becomes visible in a view volunteers already open daily, and answering "is my tool back yet" needs no new command. Second, the schema stores no `loaned_at` or `returned_at`, so the project cannot measure whether the feature reduced lateness at all. If that measurement matters, it needs a separate, explicit decision; it should not be implied by this ticket.

The same lens offers a cheaper alternative worth keeping on file: `lendr loan` prints nothing on success, so the volunteer never sees the due date echoed at checkout and cannot tell the member or tag the tool. A one-line echo attacks the cause at intake rather than the symptom at day eight.

### Notes are a view, not an artifact

Six lenses converge on this. "One combined file or one file per member" assumed the command must persist something. It need not. Printed per-member blocks answer both readings with no file naming, no member-name sanitisation, no overwrite-versus-append policy, no stale note from last Tuesday sitting where a volunteer might copy it, and no second source of truth that can disagree with `loans.json`. The write path also stops being part of a read-only command, which matters on a shared laptop where `_save` truncates the only ledger in place.

This also resolves the concept's central contradiction, named by the inventive lens: the tool must never contact members, yet the point is to reach them. The resolution is to separate producing the message from delivering it. lendr produces finished, channel-agnostic text; the volunteer is the transport. The tool can never confirm delivery and should not pretend to, so no acknowledgement state is stored. A test asserting that `loans.json` is byte-identical before and after `overdue` mechanically holds this line.

The comprehension lens adds a constraint the concept neglected: a note may contain only facts the data holds — library name, member name as recorded, tool, due date, days late. No phone number, opening hours, address, or return instructions exist in the store, so any such line would be invented text read by a member. The note should also say to disregard it if the tool is already back, because the command reports records, not the physical shelf.

### Two orderings, one projection

"Oldest first" and "one note per member" cannot share a sort key. The structural, inventive, and comprehension lenses converge on the same shape: one filtered list of rows, two presentations over it. The table sorts by due date ascending, then member, then tool, so repeated runs are identical apart from the as-of line. Note blocks group by member, ordered by that member's oldest due date, with tools ascending inside each block. Duplicate open rows for the same tool are shown, not collapsed, because collapsing would hide a real data problem and make `overdue` disagree with `list`.

### Reminder output crosses a habit boundary the concept did not notice

`main()` currently ends in `else: print open loans` (`src/lendr/cli.py:19-26`). Any subcommand that is not literally `loan` or `return` falls into the `list` branch. A new `overdue` subcommand added carelessly will appear to work while printing the wrong thing. Two lenses require an explicit branch and a test that `overdue` output differs from `list` on a fixture holding one open loan that is not late.

### Where the lenses disagree

The shape of the feature is genuinely contested. The zoom-out lens would fold lateness into `list` as a flag or annotation, because `list` is the command volunteers already type daily. The design lens would annotate `list` and make `overdue` a thin filter over the same renderer. The comprehension and inventive lenses would keep a separate verb for discoverability and share the data path rather than the presentation. This brief keeps the separate verb for v1 and does not change `list`, because altering an existing view is a behaviour change with its own rollout risk and should not ride along with a new command. The habit objection remains open: if volunteers do not adopt the verb, annotating `list` is the fallback, and it is recorded as such rather than deleted.

## Goals vs. Non-Goals

**In-Scope Goals**

* A `lendr overdue` command that reports every open loan with `due` strictly earlier than today, one line per loan row, sorted by due date, then member, then tool.
* A visible zero-result line, so an empty screen never stands in for "nothing is late".
* An as-of date on every report, and one injectable date source so the boundary cases can be tested.
* A summary footer naming the resolved absolute path of the file read and the number of open loans scanned.
* One plain-text reminder block per member on standard output, limited to fields the store actually holds.
* A three-way outcome contract: results, zero results, could-not-read, with errors on stderr, a clear message rather than a traceback, and a non-zero exit.
* Per-row tolerance: a row whose `due` cannot be parsed is named on stderr and skipped, valid rows are still reported, and the run exits non-zero.
* An explicit dispatch branch for the new subcommand, plus a test that it cannot fall through to `list`.
* `unittest` coverage for due yesterday, today, tomorrow, already returned, no late loans, duplicate tool rows, malformed `due`, tied due dates, and a byte comparison proving `loans.json` is unchanged.
* A README entry for the new command, the strict date rule, and where the file is actually read from.

**Out-of-Scope Non-Goals**

* Sending anything: no email, SMS, desktop notification, clipboard, or network call of any kind.
* Stored reminder state: no `reminded` flag, `last_notified` field, reminder log, or acknowledgement record.
* Writing note files to disk in v1, in any layout. Stdout only; a volunteer redirects if they want a file.
* Fines, grace periods, escalation tiers, member accounts, contact details, or member identity beyond the free-text name.
* Background or scheduled execution, check-on-startup, daemons, or cron entries.
* Changing path resolution, `close()` matching, write atomicity, locking, file encoding, `--days` validation, or adding loan ids. Each is a real defect, each is recorded here, and none belongs in a feature whose promise is "add one read-only command".
* Annotating the existing `list` output with late markers, `--json` output, templates, or a formatter module.
* Measuring whether lateness actually falls. The data to do so does not exist yet.

## Alternatives Weighed

* **A `--late` flag on `lendr list`, or annotating `list` in place** — Rejected for v1 by the brief owner's stated preference for a named command a volunteer can learn, and because changing an existing view is a separate behaviour change with its own rollout risk. Kept as the documented fallback if volunteers do not adopt the verb. (Argued by the zoom-out and design lenses.)
* **One reminder file per member on disk** — Rejected during ideation: filename sanitisation for names with spaces, overwrite and staleness policy, a second writer on a laptop with no locking, and stale notes that contradict the store, all to deliver text the volunteer copies from a terminal anyway. (Structural, design, inventive lenses.)
* **A single combined `reminders.txt`** — Rejected during ideation for the same lifecycle reasons, and because it still leaves the volunteer opening a file to act.
* **Storing a `reminded` or `last_notified` field on the loan row** — Rejected during ideation: it adds a second state axis beside `returned`, forces a schema decision against the "existing `loans.json` keeps working" constraint, and drags member-account machinery in through the side door. Reminders regenerate from current data on every run.
* **Adding a loan `id` so reminders and returns can name one loan** — Rejected during ideation as a schema change with a migration. The ambiguity is recorded instead: `return` closes every open row for a tool, and `overdue` shows duplicate rows rather than merging them.
* **Fixing the CWD-relative store path as part of this work** — Rejected during ideation: it would make existing loans appear to vanish for anyone currently running from the project directory, a rollout hazard unrelated to the feature. Recorded as a prerequisite for any later work that promises "the shared ledger".
* **String-comparing ISO dates instead of parsing them** — Rejected: it orders correctly but yields nonsense day counts and breaks on any hand-edited date shape.
* **A separate `report.py` or formatter class** — Rejected as over-abstraction for two commands of a few lines. Printing stays in `cli.py`; only the date predicate and the note template are factored out.
* **A `--as-of` override as a supported volunteer feature** — Rejected: the laptop clock is the single source of truth. The date parameter stays internal so tests can pin it, and the report prints the date it used.

## Key Decisions & Staging for Next Steps

**Decided**

1. `overdue` is read-only. It never writes `loans.json`, never writes note files, and a test asserts the file is byte-identical after a run.
2. "Late" is computed, never stored: `returned` is false and `date.fromisoformat(due) < today`. Days late is `(today - due).days` and is at least 1.
3. Notes are printed per member to stdout, limited to stored fields, and marked so a volunteer can see where each block starts and ends.
4. One filtered list feeds two presentations: the table by due date, and the note blocks by member.
5. The command always states its outcome: results, an explicit zero line, or a read failure on stderr with a non-zero exit. It always prints the as-of date and the resolved path it read.
6. Dispatch gets an explicit branch for `overdue`, with a test that it cannot reach the `list` fallback.
7. Malformed rows are named and skipped; a run with any skipped row exits non-zero.

**Carried into drafting as unresolved risks**

1. The store path contradicts the README, and the file is read from the working directory. Until that is fixed, the command's answer depends on where it is launched. The report's path footer makes the dependency visible; it does not remove it.
2. `return` closes every open loan for a tool, so a late loan can be missing from the report while the tool is physically out. The feature inherits this and cannot fix it without a schema change.
3. Whether volunteers will run a new verb at all. The fallback is annotating `list`.
4. Whether the feature reduces late returns is unmeasurable with the current data.

**Staging**

* **Stage 1 — record, do not build.** File the inherited defects (CWD path, close-all, in-place writes, no locking, locale-dependent encoding, `--days` accepting zero and negative values, no schema version) as separate work with the evidence from this review. None block the command; all limit what its answer can promise.
* **Stage 2 — command and predicate.** One row-level predicate over `open_loans()`, one days-late helper, one renderer, one explicit dispatch branch, stdout notes.
* **Stage 3 — tests and docs.** `unittest` cases listed under Goals, the byte-identical assertion, and the README entry including where the file is actually read from.
* **Stage 4 — measure adoption.** If the verb is not used in the first weeks, annotate `list` instead of defending the new name.
