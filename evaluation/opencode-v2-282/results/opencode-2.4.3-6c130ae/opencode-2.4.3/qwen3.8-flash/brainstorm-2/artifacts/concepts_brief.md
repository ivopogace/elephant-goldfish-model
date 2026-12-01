# lendr Overdue View & Reminder Notes

* **Author:** Robin Fixture
* **Date:** 2026-12-01
* **Ticket:** EGMEVAL_PARENT_47ab10aa794b

## Overview

Volunteers at the Maple Hollow Tool Library do not learn a tool is late until
another member asks for it. About one loan in five comes back late, and the
only current check is reading `lendr list` and comparing dates by eye, which
misses loans. The proposed feature gives a volunteer one offline command that
lists every late loan and produces reminder text the volunteer can carry to a
member by hand.

The concept is small enough to build: no network, standard library only, the
existing `loans.json` must keep working, and the program must not send
anything itself. The brainstorm lenses did not reject the idea. They rejected
the idea that this is mainly a date-comparison feature. Their central finding
is that the data the reminder reads is currently unreliable in three specific
ways, and a reminder that looks authoritative while resting on that data can
report "nothing is late" when something is, which is worse than the by-eye
check it replaces. The feature's real risk is a confidently wrong clean
result, not a crash.

This brief synthesizes seven review lenses. Where the reviews contradict the
original assumptions, that is recorded rather than smoothed over. The open
decisions at the end are for the human to resolve before drafting.

## Analysis

### Three existing-code defects the reminder depends on

These three findings recurred across most lenses and are the core of the
review. None is a reminder problem; all three are present today and become
load-bearing once a volunteer trusts the output.

**1. The loans file is found by the current directory, not the program
location.** `store.py:5` is `PATH = pathlib.Path("loans.json")`, which
resolves against wherever the volunteer's shell happens to be. `README.md:10`
claims the file lives "next to the program." These are different places. Run
from the wrong folder and `_load()` returns `[]`, so the overdue command would
print nothing — and an empty overdue list reads as "all clear," not "I read
the wrong file." With three volunteers launching by hand on one shared laptop,
this will happen. Today the symptom is an obviously-empty `list`; tomorrow it
is a dated, confident "no loans are overdue." (Raised by: zoom-out,
comprehension, design, structural, codebase-details, inventive-catalyst,
implementation-readiness.)

**2. `lendr return <tool>` closes every open row for that tool, not the
first.** The concept text said it "closes the first unreturned row." That is
wrong. `store.py:22-27` loops over all rows with no `break`, marking every
matching row returned. The practical consequence: if two members hold two
copies of the same tool and one returns it, both rows are closed and the
second member's genuinely overdue loan vanishes from the reminder with no
trace. Matching is also exact, case-sensitive, and untrimmed, so `return
Hammer` or `return "drill "` closes nothing, and the stale row reappears as
late forever. (Raised by: zoom-out, comprehension, design, codebase-details,
inventive-catalyst, implementation-readiness. Two lenses mis-stated the
mechanic as "first," but their downstream concern about ghost rows is valid
either way.)

**3. `lendr list` is the `else` fallback in dispatch.** `cli.py:24-26` renders
the list inside a bare `else:`, not under an explicit `list` branch. Add an
`overdue` subparser and, if it is not matched explicitly, it falls through to
the list printer and shows every open loan while looking like a working
reminder. (Raised by: zoom-out, structural, codebase-details,
implementation-readiness.)

### Data-robustness gaps the reminder will surface

* **No defensive parsing.** `store.py` reads `row["returned"]` and
  `row["tool"]` directly, and `_load()` returns whatever `json.loads` gives. A
  hand-edited row missing a key, a row that is a string, a file holding `{}`
  or `null`, or a truncated file all raise a traceback. Because the reminder
  becomes the command run daily, it is the one that surfaces these. Unusable
  rows and unparseable `due` values must be shown in their own "needs
  checking" section, never silently dropped (a dropped row is an unreminded
  late tool), and never crash the whole run. (zoom-out, comprehension, design,
  codebase-details, implementation-readiness.)

* **Date parsing is brand new and version-dependent.** Nothing in the codebase
  ever reads `due` back as a date today. The overdue rule introduces
  `datetime.date.fromisoformat`. Before Python 3.11 it accepts only
  `YYYY-MM-DD`; from 3.11 it accepts more ISO forms. No minimum version is
  declared anywhere (no `pyproject.toml`, no `setup.py`). Two volunteers on
  different interpreters could see different overdue lists from the same file.
  Pin a minimum version and use an explicit form check, or record that the
  version difference is accepted. (codebase-details, implementation-readiness.)

* **No loan identity.** A row is `{member, tool, due, returned}` with no id and
  no checkout timestamp (`store.py:18`). Two byte-identical rows can exist.
  This directly kills "one note per late loan": the only clearing action is
  all-or-nothing per tool name, so a per-loan workflow cannot be completed.
  Notes must group by member or by tool. (codebase-details, design.)

### The success criterion measures the tool, not the problem

"Find every late loan with one command in under ten seconds" can be fully met
while the 1-in-5 late rate never moves. `lendr list` already returns the raw
data in well under ten seconds, and CPU time on a few dozen rows is never the
binding limit — human reading and acting time is. A reminder that fires after
the due date also chases an outcome already lost. Two lenses argue the metric
should be restated as "the complete set of late loans is visible without
scrolling or mental arithmetic," and that prevention (a nudge before the due
date passes) is where the late rate can actually change. There is also no
`returned_at` field, so true lateness is not recorded and the outcome cannot be
measured at all without a schema change. (zoom-out, design, inventive-catalyst,
implementation-readiness.)

### Where the signal belongs

The concept assumes a new, separate `overdue` command. Multiple lenses push
back: a command that must be remembered recreates the original failure, which
is that a volunteer forgets to look. The suggested shape is to make lateness a
property of the command the volunteer already runs — annotate each `list` row
(overdue marker plus days late, sorted oldest-due-first, a header count) so the
existing muscle memory carries the new value — while a focused `overdue`/`late`
command remains for the dedicated ten-second check, and both reuse one shared
selection function so "late" cannot mean two things. This is an open decision,
not a settled one; it is listed under Key Decisions. (zoom-out, design,
structural, comprehension, inventive-catalyst, implementation-readiness.)

### The inventive reframe: deliver at the right moment, not by hand later

One lens found the concept's accepted trade-off ("volunteer prints text and
later hunts down a member") to be a false compromise. The offline constraint
stops the program from acting on a network; it does not stop the library from
acting on the member face-to-face, at two contact points that already happen:

* At `lendr loan`, print the due-date line for a slip handed to the member at
  the desk — a day-zero reminder, signed by a person, no state, no network.
* At `lendr return`, print that member's other still-open loans while they are
  physically at the counter.

The overdue view then becomes the exception path (the member who stops coming
in), not the primary channel. Cost: a printed or written physical artifact per
loan, two representations of the due date that can disagree, and noisier output
on the write commands. This idea is worth keeping even if scheduling stays out
of scope. (inventive-catalyst, reinforced by design's reactive-only critique.)

### Grouping, boundaries, and output shape

* **Grouping.** Per-member notes (one grouped line: "your hand drill, saw, and
  clamp are late") scale effort with how many people a volunteer must reach,
  not how many tools are out. But member names are free text with no registry,
  so `Ann`, `ann `, and `ANN` are three different people unless a compare rule
  is chosen. Decide: exact-string vs display-normalized grouping (normalize for
  display only; never change stored data, which would also change `return`
  matching), the sort and tie-break order, and one literal note template.
  (comprehension, codebase-details, design, structural, implementation-readiness.)

* **The late boundary.** "Strictly before today" hides a loan due tonight — the
  one the volunteer could still act on at the desk. Some lenses want a visible
  due-today/due-soon band (label "late" strictly, but render urgency bands:
  late → due today → due within a couple of days, counts first). A counter-lens
  warns a due-soon tier risks becoming a config knob nobody asked for. This is
  unresolved. (comprehension, design, codebase-details, implementation-readiness
  vs zoom-out.)

* **Output contract.** For a hand-off artifact the current
  `print(member, tool, due)` space-joined format is ambiguous with multi-word
  names. Lenses converge on: a header line that states the resolved file path,
  the as-of date, and the open count (this single line defeats the wrong-file
  false all-clear); labeled or fixed-width columns; days-late shown beside the
  ISO date; an explicit "No overdue loans (read ./loans.json)" empty state,
  never silence; a deterministic sort; no color or ANSI so `lendr list >
  notes.txt` yields a clean printable file; and never read stdin. (comprehension,
  design, codebase-details, implementation-readiness.)

### Write-path conditions the read-only feature quietly depends on

* **`--days` is unvalidated.** `lendr loan ... --days 0` or a negative value is
  accepted, so a loan can be born overdue and appear in every future reminder.
  Because detection is stateless and cannot suppress a bad row, prevention at
  write time (require `--days >= 1`) is the paired fix. (design, codebase-details,
  implementation-readiness.)

* **The due date is write-once.** There is no extend/renew or cancel path
  (`cli.py:19-21`). A member who negotiates more time makes the loan "late by
  the schema" while everyone believes it is agreed, and the volunteer will not
  hand over a note they know is wrong. Whether `lendr extend <tool> --days N` is
  a prerequisite for a credible reminder or a later feature is open. (zoom-out.)

### Invariants worth protecting (decisions the reviews affirmed)

* **Statelessness is correct, not a shortcut to apologize for.** A `reminded`
  flag would need a reset policy and date tracking, could be wrong in both
  directions, and would turn a safe read-only command into a writer. Re-showing
  an unresolved loan is the escalation mechanism, and the printed slip is itself
  the delivery record. Keep it, but make the cost visible by printing days-late
  so a repeated note reads as one aging case, not a new one. (inventive-catalyst,
  zoom-out, design, structural.)

* **Strictly read-only, zero writes.** The overdue path must not call
  `_save`, must not write a `reminders.txt` into the current directory (that
  recreates the wrong-file bug and adds a second stateful artifact), and one test
  should assert the data file is byte-identical after a run. Rollback is then
  trivial: delete the subcommand and its helper; data untouched. (codebase-details,
  structural, implementation-readiness.)

* **Schema headroom.** `due` stays a `YYYY-MM-DD` string; additive keys only; no
  in-place normalization; no schema-version field. A `returned_at` key would make
  the outcome measurable and is harmless to existing readers, but is a later
  decision, not a reason to add state now. (implementation-readiness, zoom-out.)

* **Exit codes, done safely.** Today every path exits 0. A distinct nonzero code
  for "data missing/unreadable/corrupt" is needed so "nothing late" never hides a
  failed scan. But do not return nonzero merely because loans are late — that
  invites a wrapper to wire the command to an alert, crossing the "must not send"
  boundary. Exit 0 on normal (including late) results; nonzero on unreadable data.
  (implementation-readiness, design.)

* **Clock trust.** An unsynced offline laptop silently misclassifies every loan
  and leaves no trace. Printing the assumed date in the header is the cheapest
  human check and pairs with the `today`-injection seam needed for tests.
  (codebase-details, design, implementation-readiness.)

### What to cut (YAGNI list)

No config file, no note templates, no `--format`/export, no per-member toggle, no
grace-period knob, no scheduled task or daemon (an offline print to an unattended
terminal removes the one safety property that matters: a human is reading it), no
class hierarchy (`Loan`, `Reminder`, `Policy`, `Notifier`), no file locking or
concurrency handling (single person at a keyboard; the read-only path strictly
reduces exposure), no fuzzy member-name matching (that is the out-of-scope member
accounts feature). (zoom-out, inventive-catalyst, design.)

### Test readiness

There is no `tests/`, no runner, and `cli.py` needs `src/` on `sys.path`, so the
README's own `lendr list` is not reproducible from a clean checkout. Two good
seams already exist: `main(argv=None)` accepts an argv list, and `store.PATH` is a
module global. Name an entry point (`if __name__ == "__main__": sys.exit(main())`
or a `python -m lendr` module), pick `unittest` from the standard library, and
carry a minimum case list: nothing overdue; one overdue; `due == today` excluded;
`due == yesterday` included; unparseable/missing `due` surfaced; corrupt or
non-list file reported; absent file distinguished from empty; duplicate open rows
for one tool; sort with ties; member grouping; and "file unchanged after run."
Adding pytest is a constraint change, not a convenience. (codebase-details,
implementation-readiness, structural.)

## Working Assumptions & Review Verdicts

The three assumptions carried into the review, and what the lenses concluded:

1. **A loan is late when `due` is strictly before today.** Verdict: sound as a
   definition, incomplete as a view. It hides due-today loans the volunteer could
   still act on, and treats a `--days 0` born-overdue row as normal. Keep the
   strict label; decide separately whether to render due-today/due-soon bands.
2. **The reminder is printed terminal text the volunteer delivers by hand, not a
   file.** Verdict: keep. Writing a note file into the current directory recreates
   the wrong-file bug and makes a read-only feature stateful. Make the printed
   text pipe-safe and self-documenting (as-of date in the header), and consider the
   desk-time delivery reframe so the primary channel is not a slip someone must
   later chase.
3. **Reminder generation is stateless, with no `reminded` flag.** Verdict: survives
   as correct. Promote it from an assumption to an invariant. Its one real gap,
   "was this already delivered on paper?", is answered by the physical slip, not by
   new program state.

## Goals vs. Non-Goals

* **In-Scope Goals:** a single command that reliably lists every open loan past
  its due date from the correct file; a header that proves what was read (path,
  as-of date, open count); a self-contained reminder text the volunteer can carry
  by hand; correct handling of empty, wrong-file, and malformed-row states so a
  clean result is trustworthy; read-only behavior with a byte-identical file after
  a run.
* **Out-of-Scope Non-Goals:** sending anything (email/SMS/subprocess to a
  mailer), fines, member accounts or a member registry, background scheduling or
  a daemon, fuzzy name resolution, per-loan delivery tracking, and any change to
  the `loans.json` schema beyond additive optional keys reserved for the future.

## Alternatives Weighed

* **A separate `lendr overdue` command as the only surface.** Rejected as the sole
  design: a second command to remember recreates the "forgot to look" failure.
  Kept only as a focused check that shares one selector with `list`.
* **A stored `reminded` flag to avoid duplicate notes.** Rejected in review: needs a
  reset policy and date tracking, can be wrong both ways, suppresses correct
  re-nagging, and converts a safe read into an unsafe write. (This is the
  statelessness invariant above.)
* **Program-initiated sending.** Excluded by the user's hard constraint.
* **One note per late loan.** Rejected by the code: no row id and `return` is
  all-or-nothing per tool name, so a per-loan workflow cannot be completed.
  Group per member or per tool instead.
* **A scheduler/daemon that runs the check automatically.** Rejected: an offline
  print to an unattended terminal removes the human-read guarantee and adds
  operational artifacts.

## Key Decisions & Staging for Next Steps

Resolved 2026-12-01 as **author-delegated working assumptions** (the author's
chat instruction was to make reasonable assumptions and write them down;
ticket EGMEVAL_PARENT_47ab10aa794b). These are provisional decisions carried
forward for `/egm-draft`, where a human can reverse any of them; each records
the reviewer pressure that shaped it.

1. **Surface:** annotate the existing `lendr list` (sorted oldest-due-first,
   overdue rows marked, header count line) **and** add a thin `lendr overdue`
   command; both call one shared selection function, so "late" cannot mean two
   things and neither path re-implements the `open_loans()` loop. Dispatch is
   restructured to explicit branches with an unknown-command error, removing
   the `else`-fallthrough trap; characterization tests pin current `list`
   behavior before the change. Accepted trade-off: `list` stdout gains
   annotations and is no longer byte-identical to today's.
2. **Late boundary:** `late ⇔ due < today` remains the single label, hardcoded.
   The view additionally prints a `due today` line explicitly marked as *not
   late* (the still-fixable day); no configurable due-soon band (cut as YAGNI).
3. **Grouping and note text:** one note per member, exact-string grouping
   (no fuzzy matching — that belongs to the out-of-scope accounts feature);
   sort most-overdue member first, tie-break alphabetical, tools within a
   member by due date. Notes are a volunteer work list, not a forwardable
   message: they carry member, tools, due dates, days late, and the as-of
   date, and must not introduce fine or contact language. One literal output
   template is specified at draft time.
4. **Write-path fixes in scope:** `lendr loan` rejects `--days < 1` at
   argparse time; `lendr return` refuses and prints candidate rows (member +
   due) when a tool name matches more than one open row, requiring `--member`
   to disambiguate — without this, the "find every late loan" claim is false,
   and the muscle-memory change is an accepted cost. Out of scope, recorded:
   `lendr extend` (lateness claims stay provisional until renegotiation
   exists) and any schema change; the overdue view annotates possible
   duplicate open rows read-only instead.
5. **Path resolution:** the store stays CWD-relative (no file moves, format
   constraint respected). Every overdue-path output echoes the resolved
   absolute file path, the as-of date, and the open count; a missing or
   unreadable file prints an explicit "no loans.json at <path>" — never a
   clean bill of health. `README.md` is corrected in the same change.
   `store.PATH` remains the module-global test seam; no new config surface.
6. **Exit codes:** 0 for any completed scan (including zero late — late
   loans must never signal, so nobody wires the command to an alert);
   nonzero only for missing/unreadable/corrupt data. Entry point:
   `if __name__ == "__main__": sys.exit(main())`, preserving `main(argv)`
   as the test seam.
7. **Python floor and date parsing:** minimum declared version Python 3.10;
   `due` is validated by explicit form check (length, dash split, integer
   parts) so parse behavior is identical across interpreter versions.
   Unparseable or missing `due` rows are listed under a "needs checking —
   open loans we cannot date" heading, counted in the open total, never
   dropped, never fatal.
8. **Success metric:** restated to detection quality — one command, complete
   late set plus due-today and needs-checking rows visible in a human ten-second
   read with no scrolling, no arithmetic, and a provenance header. Late-rate
   improvement is re-checked qualitatively by the volunteers; no `returned_at`
   measurement schema in this iteration.
9. **Process:** the named owner for the daily check is a human decision this
   brief cannot make; it is flagged as an open item for the library to settle,
   and the as-of date on every note is the by-eye double-delivery guard in the
   meantime.

Invariants reaffirmed: stateless, strictly read-only (file byte-identical
after a run), `due` stays a `YYYY-MM-DD` string, additive keys only, no
sending, no scheduler, no daemon.
