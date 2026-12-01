# Stage 5 — Initial Zoom Out Review: `docs/designs/overdue_reminders.md`

Target: `docs/designs/overdue_reminders.md` (75 lines), reviewed as the full file.
Standard applied: `resources/document_standards/zoom-out-standard.md`.
Baseline context passed to reviewers: `README.md`. The design's link to
`AGENTS.md` was not passed to reviewers, because reviewer sessions cannot open
instruction files.

Reviewers:
- `egm-zoom-out` — 0 Blockers, 3 Majors, 3 Nits (reported findings Z1–Z6)
- `egm-inventive-catalyst` — 0 Blockers, 4 Majors, 3 Nits (reported findings I1–I7)

## Verdict

No blocker. Both reviewers independently judged the context sufficient: a fresh
reader can recover what is being built and why from the document alone. Both
independently concluded that the read path (`lendr overdue` reading through
`store.open_loans()`) is the right minimal addition, and that the "the program
never sends anything" limit is a real constraint rather than a lazy surrender.
Both independently concluded that nearly all of the added complexity sits on the
`--remind` file-writing side, and that most low-level problems disappear if that
side is cut or reworked.

The design is implementable as written, but it has two structural gaps that will
be paid for later: nothing decides how a date string becomes a date, and nothing
keeps the reminder folder truthful over time.

## Findings

### 🔴 Blockers

None.

### 🟡 Major 1 — `--remind` solves a problem the document never establishes (Z1, I3)

The root problem in "The Problem" is that lateness is invisible. The printed
command output solves that completely. `--remind` solves a different, unstated
problem — volunteers supposedly lose time retyping loan details — and the
document gives no evidence that this costs anyone anything. It also concedes the
program never sends anything, so the notes still have to be carried to a printer
or pasted into an email by hand. The feature is the sole reason the design needs
a new folder convention, overwrite rules, a file-naming scheme, and a rejection
path for bad names.

Simpler version, from `egm-zoom-out`: print per-member blocks to standard output
and let the volunteer redirect the shell output to a file. That removes
`write_reminders`, the `reminders/` folder, and the naming problem (Major 4) in
one move.

Alternatively, keep the folder but restate the Problem section with evidence that
per-member printed artifacts were actually requested.

### 🟡 Major 2 — Nothing converts the stored date string into a date (Z3, I6)

Verified in code: `cli.py` line 21 saves due dates with `due.isoformat()`, so
they are plain strings in `loans.json`. `store.py` does no date handling at all
and `open_loans()` returns those strings unchanged. The design then asks
`late_loans(rows, today)` to keep rows "whose `due` date is before today" and to
produce a whole-number days-late count, without ever saying which component
parses the string. That step is where the feature's correctness lives, and it is
unowned.

Related gaps at the same boundary:
- Whether sorting by `due` sorts the raw string or the parsed date. ISO dates
  happen to sort correctly as text, so the feature would work by luck rather than
  by decision.
- What happens to an old `loans.json` row whose `due` is missing or unparseable.
  A stated goal is that existing files keep working without conversion,
  `store._load()` validates nothing, and the design already invents a
  "name the loan in the error" pattern for bad member names without applying it
  to bad dates.

Fix at the interface level: say that due dates are parsed once at the store
boundary with `datetime.date.fromisoformat`, and that one uniform per-row policy
covers rows that cannot be parsed.

### 🟡 Major 3 — "Overwritten so the folder always reflects the current state" is not what the mechanism does (I2)

`write_reminders(rows, folder)` receives the currently-late rows and writes one
file per member in that set. It never deletes the file of a member who is no
longer late. Overwriting existing files keeps each file current; it does not
remove files that should no longer exist. So the folder drifts, permanently,
toward "everyone who was ever late," and the stated guarantee is false. Because
the stated use is printing or pasting these notes, the drift means reminders get
produced for members who are up to date.

Two ways to make it true, instead of asserting it:
- Make the run the unit of state. Write one date-stamped artifact per run
  (`reminders/2026-11-09.txt`, or a dated subfolder). "Current state" then means
  "the latest batch," nothing goes stale, and the library gains a record of when
  it thought a member was late.
- Keep the flat folder and actually reconcile: have `write_reminders` return the
  members it wrote, delete only files it recognizes as its own, and print each
  deletion.

Trade-offs: dated batches accumulate and need a retention rule. Reconciling
deletes files from a folder a volunteer may have put their own notes in, so it
needs a strict "only delete names I manage" guard. A date-stamped name also
interacts with `--today` (Major 5): a past date would label a batch with a
view that was never true.

### 🟡 Major 4 — Member names are doing a second job as file names (I4, part of Z5)

The design uses a person's display name as a filesystem path and then handles the
consequences by rejecting one character. `/` is one case out of a much larger set:
`..`, leading or trailing dots and spaces, backslash and `<>:"|?*` on other
systems, names too long for a filesystem, `Al Smith` colliding with `al smith` on
a case-insensitive disk, and two different members collapsing onto the same
reminder file. The failure behavior is also pessimistic: rejecting with an error
means one awkward name stops every other member's reminder from being produced.

`egm-inventive-catalyst` gives two fixes. Derive the path segment from a
sanitizer and keep the real name in the file contents, accepting that sanitized
names can still collide and that the file name will no longer match what the
volunteer typed. Or, simpler for this use case, stop making per-member files and
write one combined note file per run with member headings, which satisfies
"print or paste into an email" directly and removes the identity question.
Trade-off of the combined file: you cannot file or track notes per member, and
reprinting one note becomes a manual extract.

`egm-zoom-out` adds that this whole class of work disappears under Major 1.

### 🟡 Major 5 — `--today` is justified by a need the design already meets elsewhere (Z4, I3)

The flag is justified as making tests repeatable. The very next section makes
`late_loans(rows, today)` a function that takes the date as an argument, and says
that is so "the date logic can be tested without the command line." The document
voids its own reason for the flag. What it costs is permanent product surface: a
date to parse, an invalid-input path to handle, a README line to keep true, and
new conventions, since no existing command takes an absolute date and `loan` uses
relative `--days`.

Its behavior on the write side is also undefined: with a past `--today`, does
`--remind` rewrite live notes to match a date that never happened?

Recommended: drop the flag and keep the date parameter on `late_loans`, with
`cli.py` supplying today's date as it already does for `--days`. If the author
wants it, justify it by something volunteers actually need, such as previewing
what was overdue last week, and make `--today` imply print-only so a fictional
date cannot corrupt the folder. Trade-off of keeping it: a mode matrix of
`--remind` against `--today`, and the injected-date seam has to be documented so
the next contributor does not put `date.today()` back inside `late_loans`.

### 🟡 Major 6 — Two plan sections describe one design at two levels of detail (Z2, I7)

"Technical Plan" (lines 35–52) already gives components, the reused interface,
sort order, output format, and data flow. "Detailed Implementation Plan"
(62–75) then re-states the same decisions at function-signature, flag,
test-case, and error-message level. Two sections describing one thing will drift
apart as the document changes.

The cost is not only tidiness. `egm-inventive-catalyst` observes that all three
structural problems above — names as file paths, overwriting without deleting,
the clock injected at the command line — came in through low-level mechanics that
were decided before the rules they had to satisfy were written down.

Recommended split: keep at design level the component boundaries, the output
contract, and the invariants (what may `reminders/` contain, when may a file be
deleted, who owns the clock, what happens to a bad row). Move the numbered
file-by-file edit list and the error wording to the implementation pull request.
Both reviewers kept `late_loans(rows, today)` and `write_reminders(rows, folder)`
as legitimate design content because they are boundaries, and the print format at
line 39 because it is what the user sees. One caution: only make this cut after
Majors 3, 4, and the row-policy part of Major 2 are written down as invariants, or
those decisions get made ad hoc under time pressure.

### 🟢 Nit 1 — The reminder folder's location is never stated (Z6a, I5)

`store.py` line 5 uses `pathlib.Path("loans.json")`, which resolves against
whatever directory the volunteer last cd'd into, while README line 10 says the
file lives next to the program. Following that existing convention means running
`lendr overdue --remind` from a different directory creates a second reminders
folder somewhere else, which quietly defeats Major 3's guarantee. Anchor both to
the storage location (`store.PATH.parent / "reminders"`, or a small
`store.data_dir()` used by both) and correct the README wording, which currently
describes something the code does not do. Trade-off: anyone relying on
current-directory output gets orphaned folders.

### 🟢 Nit 2 — Step 2 never calls the function step 1 defines (I6)

The CLI step lists the `--remind` flag and then says only "call
`overdue.late_loans` and print the rows." `write_reminders` is defined in step 1
and tested in step 3 but is not named in the wiring. It is also unstated whether
`--remind` still prints. Name the call and its folder argument, and say whether
output is additive.

### 🟢 Nit 3 — Lateness still depends on a volunteer remembering to ask (I1)

The problem is that nobody knows a tool is late until an unrelated event exposes
it. The design fixes that by adding a command the volunteer has to remember to
run — the same fallible recall that caused the problem. "Never send anything" was
read as "never surface anything," which it does not have to mean.

Suggested direction from `egm-inventive-catalyst`: attach one summary line to
events that already happen, such as `lendr loan` and `lendr return`, printing
something like "note: 3 loans overdue (tile cutter since 2026-10-12)" from the
same `late_loans` call. This respects the no-sending limit and leaves `lendr list`
untouched, so the volunteer's counting script keeps working. Trade-offs: a
visible line people stop noticing, so it must stay to one line and print nothing
when nothing is late; `loan` and `return` now depend on date parsing, which ties
them to the row-policy decision in Major 2; the feature still misses cases where
nobody runs `lendr` at all.

### 🟢 Nit 4 — Two contracts the document freezes or assumes without stating them (Z6b, I1)

- The rejection of changing `lendr list` rests on an undocumented promise: one
  volunteer's script parses that output. If that contract is load-bearing, say so
  in the README, which step 4 already edits, rather than leaving it as knowledge
  held by one person.
- Step 3 adds `tests/test_overdue.py`, but the project has no `tests/` directory,
  no test configuration, and no packaging files. Name how the new test is meant
  to be run instead of assuming a runner that is not there.

## What both reviewers kept

- Reuse of `store.open_loans()` is real and correct; `late_loans` has no existing
  equivalent anywhere in the codebase, and no `overdue` command exists. Nothing
  here reinvents an existing utility.
- `datetime` is already the project's date mechanism (`cli.py` line 3), so the
  design matches the platform rather than inventing a date type.
- Non-Goals hold the line on email, fines, member accounts, a tool catalogue, and
  storage-format changes. "Alternatives Considered" records both rejections with
  checkable reasons. This is disciplined scope control.
- No premature optimization: no cache, queue, scheduler, daemon, or migration.
- Keeping `loans.json` unchanged is compatible with the current row shape, so no
  migration risk is added.

## Consolidation and gaps

The two reviewers agreed on the file-writing side, the clock flag, the altitude of
the plan section, and the folder location. Three items appeared in only one
report and should not be lost in a later pass: the missing date-string
conversion owner (raised only by `egm-zoom-out`), the stale-file drift that makes
the "current state" claim false (only `egm-inventive-catalyst`), and the
unconnected `write_reminders` call (only `egm-inventive-catalyst`). The
recall-dependency point (Nit 3) is only in the second report and is the one
finding that would change the feature's shape rather than its details, so it
deserves a decision rather than silence.

## Traceability

| Consolidated item | Source finding |
| --- | --- |
| Major 1 | Z1, I3 |
| Major 2 | Z3, I6 (bad-date row policy) |
| Major 3 | I2 |
| Major 4 | I4, Z5 (name-as-path part) |
| Major 5 | Z4, I3 |
| Major 6 | Z2, I7 |
| Nit 1 | Z6a, I5 |
| Nit 2 | I6 (wiring part) |
| Nit 3 | I1 |
| Nit 4 | Z6b, I1 (list contract part) |

Not carried forward as separate items: Z5's placement objection (file writing
belonging in `store.py` rather than `overdue.py`) is folded into Major 1, since it
is only a live question if the folder survives. Z6's test-infrastructure half is
carried as Nit 4.

## Note from the primary agent, not from a reviewer

Line 21 asks that this design be checked against the contributor rules in
`AGENTS.md`. Reviewer sessions cannot open instruction files, so I read the
project `AGENTS.md` myself. It contains no contributor rules — only a line asking
that a rule code be repeated in replies. The design therefore points at a check
with nothing to check against. Drop the sentence or point it at a real rules
document.
