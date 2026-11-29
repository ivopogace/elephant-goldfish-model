# lendr overdue reminders

* **Author:** Robin Fixture
* **Date:** 2026-11-29
* **Ticket reference:** EGMEVAL_PARENT_e69e119ef4d8

## Review Status

**This concept has not been reviewed by the Goldfish lenses.** All seven brainstorm
reviewers (`egm-design`, `egm-codebase-details`, `egm-zoom-out`, `egm-comprehension`,
`egm-implementation-readiness`, `egm-structural`, `egm-inventive-catalyst`) were
dispatched from `egm-brainstorm` Step 2. Every dispatch was refused by the host with
`No tool named "subagent" is currently available`, which means no child session
started. The `egm-guard` plugin that normally grants reviewer dispatch per session is
not active in this run.

Everything below is author reasoning from a single context. It has not been
independently challenged, and it carries the blind spots of whoever wrote the Step 1
clarifying questions. Re-run the seven lenses before `egm-draft`, or before circulating
this as an RFC. Do not read the Analysis section as third-party findings.

## Overview

`lendr` tracks which Maple Hollow Tool Library tool a member borrowed and when it is due
back. Volunteers today run `lendr list` and compare each due date against the calendar by
eye. They miss loans, and a late tool is usually discovered only when a different member
asks for it and it is not on the shelf.

The change adds one command that answers "which loans are late right now, and what do I
say to each member?" It prints the late loans and then a short plain-text reminder note per
member that the volunteer reads, copies, or relays themselves. `lendr` never sends anything.
A person remains the delivery mechanism.

## Problem and Evidence

* About one loan in five comes back late.
* Three volunteers share one library laptop and run `lendr` by hand, roughly once a day.
* No service level or uptime target. No other system consumes this output.
* Success means: one command, under ten seconds, no late loan missed.

Ten seconds is not a performance target. A filter over a few dozen rows finishes instantly.
The real requirement is that the output can be scanned without a volunteer skipping a row,
and that a wrong answer is not quieter than a right one.

## Analysis

### Shape

Two things are bundled in the request: finding late loans, and producing reminder notes.
Finding is a filter over `store.open_loans()` plus a date comparison. Notes are a text
template over that filtered set, grouped per member so one person with three late tools
gets one note instead of three.

Both belong in one command because the volunteer does the two things in one sitting. The
command is read-only: it loads loans, compares dates, prints. It never calls `_save`, so
running it cannot corrupt a loan file.

### The failure mode that matters most

Silence. Three paths can print "No loans are overdue" when loans are actually overdue:

1. `store.PATH` is `pathlib.Path("loans.json")`, relative to the current working
   directory. Run from anywhere but the folder holding the real file and `_load()` returns
   `[]` because the file does not exist there. On a shared laptop, where a volunteer may
   open a terminal in the home directory, this is the most likely single use of the command.
2. A row whose `due` value is absent, empty, or not in `YYYY-MM-DD` form. If date parsing
   fails and the row is dropped, a late loan disappears with no trace.
3. A corrupt or unreadable file raising a traceback. The `loan` and `return` commands
   already behave this way; `overdue` must not, because a traceback that scrolls past a
   volunteer reads as "nothing to do."

Each needs a distinct, loud output naming what it could not see. The command should never
be able to report an empty result without also naming the file it read and how many rows it
could not classify.

### Other data details that decide the design

* **No loan identity.** `close(tool)` marks every unreturned row with a matching tool name
  as returned. If the same tool is on two open rows, one return closes both, and the late
  list over-reports between the two events. The overdue command reports rows, so it will
  show both; that is honest, but the brief should say the underlying record has no identity.
* **Boundary date.** Whether "due today" counts as late is a policy the file does not
  encode. This brief fixes it as not late (see Assumption 1). The choice is visible in the
  output text, so the wording of the note has to state the due date, not just a day count.
* **Sorting.** Most overdue first, by due date ascending. A volunteer working down the list
  in the time they have will otherwise reach the recently late items first.
* **Ties and repeats.** Same due date, or the same member with tools due on different days,
  both resolve by grouping notes per member and ordering within the group by due date.
* **Local clock.** `cli.py` uses `datetime.date.today()`, which is the laptop's local date.
  A volunteer running this just after midnight gets a boundary shift of one day. At a
  once-a-day cadence that is acceptable; it is recorded rather than hidden.

### What this does not fix

The stated problem is that volunteers learn too late. A command that must be remembered and
run by hand closes the discovery gap only as far as the volunteer's discipline, which is the
thing already failing. A 1-in-5 late rate may also reflect member intent or loan periods,
neither of which a report changes.

Printing notes with no record of who was asked creates a second gap: two volunteers, on
different days, can each print the same note for the same member and neither knows the other
already asked. Nothing here closes that gap, because closing it needs persisted state and
per-loan identity, which the record does not have. That conflict is the largest unresolved
item in this brief, not a detail to be tuned later.

## Goals vs. Non-Goals

* **In scope:** one command listing every open loan past its due date; a plain-text
  reminder note per member with late loans; unambiguous output when the file is missing,
  unreadable, or holds rows it cannot classify; the existing `loans.json` format left
  unchanged; a README entry for the new command.
* **Out of scope:** sending email or SMS, or any network use; fines; member accounts or
  contact records; changing the output of `lendr list`; changing where `loans.json` lives;
  recording that a reminder happened; a scheduled or background runner; a database.

## Assumptions

Each was unanswered in Step 1 and is now fixed so drafting can proceed. The column that
matters is what would force a change.

1. **Late means the due date is earlier than today.** Due today is not late. No grace
   period. *Changes if:* Maple Hollow policy says a tool is expected back on the due date,
   in which case due today should count as late.
2. **`lendr overdue` is a new subcommand**, not a `--overdue` flag on `list`. *Changes if:*
   a volunteer or script is shown to depend on the flag form.
3. **Notes print to stdout only.** No files, no write flags. *Changes if:* volunteers want a
   sheet to post at the counter or to take to a member's door, which makes output-to-file a
   real requirement.
4. **One note per member**, listing all of their overdue tools. *Changes if:* volunteers
   deliver per tool rather than per person.
5. **No reminder state.** The command is read-only and repeatable. *Changes if:* duplicate
   nagging turns out to bother members, which forces a written record and loan identity.
6. **Unparseable due dates are reported, never dropped,** in a separate section labelled by
   member, tool, and the raw value. *Changes if:* the real file is clean enough that the
   section is always empty, in which case it can become a warning line only.
7. **A missing file prints the absolute path tried and exits nonzero.** *Changes if:*
   a genuinely new installation is expected to see "no loans yet" quietly.
8. **Sort order: due date ascending.** *Changes if:* volunteers act per member rather than
   per loan, which argues for sorting by member name.
9. **`lendr list` output stays byte-for-byte as it is today.** *Changes if:* a change to
   `list` is accepted as cheaper than maintaining two similar commands.
10. **Standard library only, as a hard constraint:** `argparse`, `datetime`, `json`,
    `pathlib`. *Changes if:* the constraint is lifted.
11. **Tests:** a `unittest` file covering the classification function for boundary dates,
    bad values, and empty input, runnable with `python -m unittest` given `src` on the path.
    The repo has no test setup, packaging config, or import path today, so this is an added
    prerequisite, not an existing facility. *Changes if:* the maintainer declines a test
    directory, in which case the date logic must still be a pure function so it can be
    checked by hand.
12. **Documentation:** the README gains one line for the command. The existing README claim
    that loans live "next to the program" is inaccurate and contradicts Assumption 7's fix;
    this brief records the mismatch and does not silently resolve it.

## Alternatives Weighed

All rejections are author decisions. None is attributed to a maintainer, and no issue,
discussion, or pull request supports them.

* **`lendr list --overdue`.** Rejected: it puts the new behaviour behind a flag on the
  command volunteers already misread, and it makes the no-miss guarantee depend on someone
  remembering the flag.
* **A separate `lendr remind` command writing note files to a directory.** Rejected: on a
  shared laptop, stale note files accumulate, and an old note is indistinguishable from a
  current one, which is worse than no note. Kept as a fallback if Assumption 3 is
  overturned.
* **Persisting a `reminded_on` field per loan.** Rejected for this version: there is no
  per-loan identity to attach it to, so marking by member name and tool name would stamp the
  wrong row after a re-loan, and it changes the record shape that must stay compatible.
  Recorded as the open item in the Analysis, not as a closed question.
* **Moving the data file next to the program or to a fixed location.** Rejected: existing
  `loans.json` files would stop being found, which is a data-loss-shaped break for a report
  feature. Mitigated instead by naming the path read on every run.
* **Fixing `close(tool)` to match one loan by identifier.** Rejected as out of scope: it
  needs an identifier the format does not have. Noted as a likely follow-on.
* **Colour or symbols in the terminal output.** Rejected: the constraint is standard library
  only, and terminal colour handling without a dependency is where unreadable output comes
  from. Plain text ordering carries the urgency instead.

## Key Decisions & Staging for Next Steps

1. Name the command `lendr overdue`. Two commands, `list` and `overdue`, is accepted as a
   small naming cost in exchange for leaving `list` alone.
2. Put date comparison and classification in a pure function that takes a row and today's
   date and returns late, due-today, unknown, or not-yet-due. Output formatting stays in
   `cli.py`. This is what makes Assumption 11 cheap.
3. Print in three ordered sections: overdue loans, then notes per member, then anything
   unreadable. Never print a bare empty result.
4. Keep the command read-only and exit nonzero on the missing-file and unreadable-file paths.
5. Carry forward to `egm-draft` as unresolved: the no-record-of-reminders conflict, the
   `loans.json` location mismatch, exact note wording, and whether `tests/` is acceptable.
6. **Re-run the seven-lens review.** This brief has had no independent challenge, which is
   the whole reason the EGM process exists.
</content>
