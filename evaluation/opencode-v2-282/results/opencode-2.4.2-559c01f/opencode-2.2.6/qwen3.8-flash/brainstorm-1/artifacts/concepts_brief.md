# Overdue loans and reminder notes for lendr

* **Author:** Robin Fixture
* **Date:** 2026-11-29
* **Ticket:** EGMEVAL_PARENT_cb1161080a49

## Overview

Volunteers at the Maple Hollow Tool Library currently find out a tool is late
only when another member asks for it. About one loan in five comes back late,
and the only check today is a volunteer reading `lendr list` and comparing
dates by eye, which misses loans.

This concept adds a way for one volunteer to see every late loan with a single
command on the shared library laptop: open loans whose due date is before
today, grouped by member, with a days-late count, plus a plain-text reminder
note per member that the volunteer copies or prints by hand. lendr itself
never sends anything. Everything stays offline, uses only the Python standard
library, and keeps the existing `loans.json` file working. Success today's
measure: one volunteer finds every late loan with one command in under ten
seconds.

## Analysis

Seven brainstorm reviewers (design, codebase details, zoom-out, comprehension,
implementation readiness, structural, inventive catalyst) examined the concept
against the current code (`cli.py`, `store.py`, `README.md`). Their findings
converge strongly on a few points.

### The headline blockers

1. **An empty answer and a wrong answer look identical.** `store.py` resolves
   `loans.json` relative to the directory the volunteer happens to be standing
   in, and returns an empty list when the file is missing. Run the new command
   from the wrong folder and it prints a clean "no loans are late," which the
   volunteer will trust more than the current raw list. The success measure as
   written ("one command, under ten seconds") is satisfied by this failure.
   Every reviewer flagged some version of this. The fix: the report must
   always print the absolute file path it read, how many rows and how many
   open loans it saw, and use visibly different wording for "no data file
   here," "no open loans," and "nothing is late." The README ("next to the
   program") and the code (current working directory) already disagree; the
   brief has to say which rule is actually required, because "the format
   stays unchanged" and "the path stays unchanged" are two different promises.

2. **The data can silently hide late loans.** `lendr return <tool>` closes
   *every* open row with that tool name. If two members have the same tool
   out, logging one return makes both loans disappear, so the late report and
   the reminder note can be confidently wrong, and can name a member who
   already returned the tool. The feature's whole value is being trusted, and
   it makes the existing bug more damaging by dressing its output up as a
   vetted note. Minimum honest step: when one tool name matches more than one
   open loan, the report must say so. The larger fix (a member argument or a
   per-loan identifier on `return`) is a separate decision.

3. **Bad rows have no defined behavior.** This is the first code in lendr that
   must actually read the data: dates are unchecked strings, a row can be
   missing `returned` (which already raises today), and the file is
   hand-editable JSON. One typo should neither crash the daily report nor
   vanish quietly. The reviewers recommend a stated failure table: parse what
   can be parsed, and list the rest in a loud "these rows could not be read —
   check them by hand" bucket. Skipping quietly is forbidden because it
   recreates the exact disease being treated.

4. **The command surface is unresolved.** The concept says both "commands"
   and "a single command" and describes two outputs. Reviewers cannot tell
   what gets typed, and the ten-second measure attaches to nothing. One
   command name, stated in full, is required before drafting.

### Weakest assumptions under challenge

* **Per-member grouping rests on free-text names.** `member` is whatever was
  typed at loan time. "Bob", "bob", and "Bob " become three members, so one
  person's late count splits across notes and the failure is invisible.
  Options: group on a normalized key (trim and casefold) while showing the
  most common spelling and warning on near-duplicates; or group on exact
  text and document the split. Fuzzy matching and a member list were both
  rejected (see Alternatives).
* **"No record that a reminder was produced" is a decision, not a default.**
  With three volunteers sharing one laptop and no log, nobody can tell
  whether today's nag repeats yesterday's, and the project can never check
  whether the feature worked. The inventive-catalyst transform dissolves the
  contradiction ("no new state" versus "know what was reminded"): make the
  note file itself the record, written under a dated folder
  (`reminders/2026-11-29/Asha-Patel.txt`) using only `pathlib`, never
  touching `loans.json`. Accepted trade-offs: the folder grows unbounded,
  same-day reruns collide, and a file proves generation, not delivery. If
  files are refused, the minimum is printing the reference date on every
  note so a stale note is recognizable.
* **Terminal-only notes contradict hand-copying.** A grouped list longer than
  one screen scrolls, and the volunteer re-runs and copies from a different
  view. Either notes go to files, or one member's note is emitted per run, or
  note generation drops out of scope and the shell redirect (`lendr late >
  notes.txt`) serves it. The concept must pick.
* **"Late = strictly before today" has costs nobody priced.** A loan due
  today is exactly the one a volunteer can still act on before it is late,
  and it is invisible. The definition also depends on the shared laptop's
  unsynchronized clock, which has no other time source. Print the "as of"
  date used, and compute lateness in one pure function taking an injected
  date — which also makes the boundary testable.
* **There is no end to a loan.** Nothing marks a tool lost, so a 2023 row
  prints "900+ days late" forever and drowns the real signal. The brief
  needs a stated rule for very old rows, such as a separate "probably lost —
  check by hand" bucket.

### What the ten-second measure actually needs

The measure describes a human reading and copying, not the command, which
runs in milliseconds. Nobody stated how many loans, members, or notes a bad
day produces; the design's feasibility depends on numbers nobody wrote down.
Before drafting, record the real counts from the library laptop (rows today,
expected in a year, distinct member strings, notes per run) and state a
size ceiling past which this shape is declared to fail rather than scale.
Split the measure in two: "one command produces the complete late list"
(machine-checkable) and "the volunteer finishes the note round" (a human
task the command cannot guarantee).

### The fundamental trade-off, and the ideal result

The design accepts that lendr will find the late tools but never reach the
member; a human carries the message. The reviewers agree that boundary is
correct and should stay (email and SMS mean consent, infrastructure, and a
maintenance budget three volunteers do not have). The mistake was quietly
reading "must not send" as "must not know": sending stays out of scope while
everything upstream — what was late, what note was produced, on which day —
can still be visible for the price of a dated folder and an injected date.
A second transform makes the habit optional rather than required: because
`lendr loan` and `lendr return` already happen at the counter, they can
print what that member still owes, so the late list stops depending on a
daily ritual nobody agreed to keep. That reaches only members who show up,
so it complements the report rather than replacing it. The report earns
trust by self-reporting (path, counts, date, ambiguity warnings) instead of
speaking quietly and confidently.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * One named command lists every open loan due before the run date, sorted
    most-late first, with days-late counts.
  * Output self-reports: absolute file path, rows and open loans counted,
    the date used, distinct wording for "no file" / "none open" / "none late."
  * Rows that cannot be parsed are listed in a visible "check these by hand"
    bucket, never dropped in silence.
  * A warning whenever one tool name matches more than one open loan.
  * Reminder notes per member with fixed fields: member, tools, due dates,
    days late, "as of" date, and a fixed instruction line; either dated files
    under `reminders/` or a deliberate, documented alternative.
  * Lateness computed by one function taking an injected reference date, so
    the boundary logic is testable; a small fixed test set plus one ugly
    sample `loans.json` checked into the repo.
  * Standard library only; offline; existing `loans.json` remains readable
    with no migration.
* **Out-of-Scope Non-Goals:**
  * Any sending: email, SMS, printing by the program.
  * Fines, due-date penalties, member accounts, addresses, contact records.
  * A members table or name-normalization beyond a stated grouping rule.
  * Reminder-delivery tracking (a note file records generation, not handoff).
  * Background scheduling, daemons, cron behavior, notifications.
  * Fixing `lendr return`'s close-all-matching behavior or the whole-file
    write hazard in the same change; both are recorded as separate issues.

## Alternatives Weighed

* **Sorted `lendr list` with a days-late column, and nothing else.** Raised
  independently by five reviewers as the strongest counter-argument: it
  meets the stated success measure with about five lines, and removes the
  grouping rules, note transport, and duplicate-reminder ambiguity entirely,
  because all of the new complexity comes from turning the list into
  per-member documents. Not rejected — this is the leading competitor and
  the author's first decision. The honest case against it: a combined list
  gets noisy as the book grows, and notes may be the part the handoff
  workflow actually needs. That depends on the unmeasured loan and member
  counts.
* **Reminder-state fields inside `loans.json`** (for example a `reminded_on`
  key). Rejected: it bends the format-unchanged promise and turns a read-only
  report into a frequent writer on a file saved without locks or atomic
  replace. The dated note folder records the same thing outside that file.
* **Hand-rolled fuzzy matching of member names.** Rejected by the design
  reviewer: nondeterministic, opaque, silently invents groupings nobody can
  audit, and is the first step toward the member-account system explicitly
  out of scope.
* **A members list file as the grouping key.** Rejected: a second file three
  volunteers must keep in sync by hand, contradicting "one obvious file,"
  and effectively the member-accounts feature placed out of scope.
* **Notes as a separate mandatory second command.** Rejected in favor of
  either one command producing both views or notes-to-files: a second
  command doubles the typing the ten-second measure counts and the reviewers
  noted volunteers will fall back to whichever command they remember.
* **Grace periods or due-today inclusion, hard-coded into the report.**
  Rejected as policy welded into mechanism; whatever the choice, it belongs
  in one named function with the reference date injected.

## Key Decisions & Staging for Next Steps

Decisions resolved during ideation and carried into `/egm-draft`:

1. Split the concept in two stages. Stage A is the self-reporting late list,
   which alone satisfies the discovery measure. Stage B (reminder notes,
   dated-folder record) proceeds only if Stage A's list is confirmed
   insufficient for the handoff. This ordering is a recommendation from
   synthesis, awaiting author confirmation.
2. The report's header contract (path, counts, as-of date, three distinct
   empty states) is non-negotiable and part of the output spec, not an
   implementation detail.
3. Bad rows: skip loudly into a visible bucket; never fail the whole report,
   never hide a loan. State this as the failure table.
4. Member grouping: normalized comparison key (trim, casefold), most common
   original spelling displayed, near-duplicates flagged for a human. Exact
   rule and its split/merge trade-off to be pinned in the draft.
5. The note is the record: dated folder `reminders/YYYY-MM-DD/`, standard
   library `pathlib` only, same-day rerun behavior defined (the draft must
   pick overwrite versus suffix), and the README says plainly that files
   prove generation, not delivery.
6. Tool-name collisions across open loans must be surfaced in the report;
   fixing `lendr return` stays a separate ticket.
7. Lateness lives in one pure function of (rows, reference date, threshold);
   a `--as-of` override exists at least for testing, with a decision on
   whether volunteers see it.
8. Before drafting: record real sizes (open rows, members, expected notes
   per run), capture one anonymized sample `loans.json` as the test fixture
   and compatibility proof, name the entry point (the repo currently has no
   packaging, so `lendr <cmd>` does not yet exist as documented), and pin
   the minimum Python version (date parsing changed in 3.11).
9. Ordering: members by worst-loan days-late descending, tie-break by name;
   tools within a member by due date. Stated explicitly in the draft.
10. Exit codes distinguish read-success, file-missing, and unparseable-file,
    so a future helper script or human can tell the states apart.
