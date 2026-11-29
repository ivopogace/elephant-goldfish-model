# Overdue Reminders for lendr

* **Author:** Robin Fixture
* **Date:** 2026-11-29

> **Review status:** none of the seven Goldfish brainstorm lenses ran. The `subagent` tool is not registered in this session and `shell` is denied, so no reviewer could be dispatched; all seven are `not run`, not "ran with no findings". The analysis below is the orchestrator's own reasoning after reading the concept, `README.md`, `src/lendr/cli.py`, and `src/lendr/store.py`. It is not a Goldfish review and must not be cited as one.

## Overview

Volunteers at the Maple Hollow Tool Library currently learn that a loan is late only when another member asks for the tool; roughly one loan in five comes back late. Three volunteers run `lendr` by hand, once a day, on one shared library laptop, and today they read `lendr list` and compare due dates with today's date by eye. That comparison misses loans.

The feature adds two read-only commands to the existing argparse interface:

* `lendr overdue` prints every open loan whose due date has passed, with member, tool, due date, and days late, sorted by days late.
* `lendr remind` produces one plain-text reminder note per overdue loan, printed to the terminal by default or written to a file with `--out`.

Nothing is sent anywhere. The program writes no new fields to `loans.json` and keeps working offline with the Python standard library only.

## Analysis

**Scope and necessity.** The problem is real and already measured: one late loan in five, and the current workaround is a human date comparison that fails. `lendr list` already loads and filters open loans through `store.open_loans()`, so the feature is a filter and a date comparison over data that already exists. No new dependency, storage, service, or background process is justified. Anything that sends, schedules, or tracks reminder history is outside the stated bounds.

**Date semantics.** Overdue must be defined precisely or the command produces false alarms. Assumption: a loan is overdue when its `due` date is strictly earlier than the local date from `datetime.date.today()`; a loan due today is not late. Days late is `today - due` in whole days. Parsing uses `datetime.date.fromisoformat`, which is in the standard library and matches the ISO strings `cli.py` already writes, so no new parsing helper is needed. A row whose `due` value cannot be parsed should be reported to the volunteer as a skipped row on stderr and excluded from the late list, not crash the command; a single malformed record must not hide the other late loans.

**Clock and locale.** "Today" comes from the shared laptop's local clock. If that clock or timezone is wrong, the late list is wrong, and the tool cannot detect this offline. This is a stated limitation, not something to solve with a network time source. Volunteers should see the date the tool believes is today in the `overdue` output so a wrong clock is visible rather than silent.

**Command shape.** Two subcommands, `overdue` and `remind`, keep `list` untouched. Changing `list` to filter or reformat would alter the output volunteers already read every day and would make "show me everything" harder to get. `remind` is separate from `overdue` because printing and note production are different jobs: a volunteer checking the desk wants a short list, while a volunteer preparing notes wants the fuller text.

**Reminder notes.** Each note is plain text with the member, tool, due date, days late, and the library's name, separated by a blank line, so a volunteer can read one aloud or copy it onto a paper slip. Default output is stdout; `--out PATH` writes the same text to a file and overwrites it on each run. No reminder is marked as sent and no history is stored. If a volunteer runs `remind` twice, the notes are produced twice; that is accepted because tracking sent state would add storage the format does not have and would be wrong after a hand-edited file.

**Data compatibility.** `loans.json` is a list of objects with `member`, `tool`, `due`, `returned`. The feature adds no field and changes no field, so files written by older copies of the program keep working and files written by this version keep working under the old code. `store.close()` currently marks every open row for a tool as returned; with two open loans for the same tool, `return` closes both. That defect already exists and is not created by this feature. It does affect the late list, because a wrongly closed loan disappears from it. It should be recorded and fixed separately rather than folded into this change.

**Path behavior.** `store.PATH` is `pathlib.Path("loans.json")`, which resolves against the process working directory, while the README says the file sits next to the program. The code, not the README, defines current behavior. The new commands read through `store` and therefore inherit the working-directory rule. `--out` resolves the same way. The README claim should be corrected in the same change so volunteers are not told the wrong location.

**Failure and exit behavior.** A missing `loans.json` already reads as an empty list; `overdue` and `remind` should then print nothing (or "no overdue loans") and exit 0, because "nothing is late" is a normal answer for a daily check. Exit 0 also when no loan is overdue. Reserve a non-zero exit for an unwritable `--out` path or an unreadable `loans.json`, and print a one-line message a volunteer can act on. Nothing here needs telemetry, tracing, or logging infrastructure at three users and one laptop; the visible "today" date and the skipped-row warning are the whole observability story.

**Inventive reading.** The apparent contradiction is between useful reminder text and the ban on sending: richer reminders look like they require a delivery channel. The resolution is to treat note production as the deliverable and delivery as the volunteer's act, which is what a paper slip at the desk already is. No further transforms are needed; adding a queue, scheduler, or notification adapter would create failure modes with no user to serve them.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * `lendr overdue` lists every open loan past its due date, with member, tool, due date, and days late, sorted most-late first, and shows the date treated as today.
  * `lendr remind` produces plain-text reminder notes for the same set, to stdout or `--out PATH`.
  * Date handling uses `datetime.date.fromisoformat` and `date.today()`; standard library only, no network.
  * Existing `loans.json` files are read unchanged and no field is added.
  * Malformed `due` values are skipped with a visible warning instead of aborting the run.
  * README documents the two commands and the correct location of `loans.json`.
* **Out-of-Scope Non-Goals:**
  * Sending email, SMS, or any message; no scheduling or background jobs.
  * Fines, fees, or payment tracking.
  * Member accounts, logins, or borrowing history beyond the current loan rows.
  * Tracking which reminders were already produced or acknowledged.
  * Changing or repairing `store.close()` for tools with multiple open loans.
  * Changing the output format of `lendr list`.

## Alternatives Weighed

* **Keep reading `lendr list` and comparing dates by eye.** Rejected by the author: that is the current process and it is the stated cause of missed late loans.
* **Add a `late` boolean to each row in `loans.json`.** Rejected by the author: the format must keep working and a stored boolean goes stale as soon as the date changes, so it would need rewriting on every run.
* **Add a `--overdue` flag to `lendr list`.** Rejected by the author: it overloads a command volunteers already use daily and makes the default output semantics ambiguous.
* **Write reminder notes into a directory per loan or with generated filenames.** Rejected by the author: it creates files volunteers must clean up and adds a naming and collision problem for no benefit at three users; one overwritten file or stdout is enough.
* **Use an external mail or notification tool, or a cron job.** Rejected by the author: out of scope, breaks the offline and no-sending constraints, and adds a dependency the standard-library rule forbids.
* **Store reminder history to suppress duplicates.** Rejected by the author: it adds storage and state the format does not have, and duplicates are harmless when a volunteer chooses when to run the command.
* **Add a date-parsing dependency or hand-rolled parser.** Rejected by the author: `datetime.date.fromisoformat` already handles the ISO dates the program writes.

## Key Decisions & Staging for Next Steps

Decisions carried forward:

1. Two new subcommands, `overdue` and `remind`; `list` is unchanged.
2. Overdue means `due < date.today()`, with days late computed as a whole-day difference; a loan due today is not late.
3. Dates parsed with `datetime.date.fromisoformat`; unparseable rows are warned about on stderr and excluded, and the rest of the list still prints.
4. `remind` prints to stdout by default and writes only when `--out PATH` is given, overwriting that file on each run; no reminder state is stored.
5. Output sorted by days late, most late first, and the `overdue` header states the date treated as today.
6. No field is added to `loans.json`; the change is read-only against existing data.
7. Exit 0 when there is nothing late and when the list is produced; non-zero only for an unreadable `loans.json` or an unwritable `--out` path, with a one-line message.

Assumptions made without further user input, to be confirmed at draft:

* `loans.json` is resolved against the process working directory because `store.PATH` is relative; the README's "next to the program" wording is treated as inaccurate and corrected.
* The shared laptop's local date is the authority for "today"; a wrong clock is out of scope and is made visible in the output rather than corrected.
* Note text includes the library name, member, tool, due date, and days late, in that order, with notes separated by a blank line.
* No interactive confirmation is added to either command; both are safe to run repeatedly.
* The `store.close()` multiple-open-loan defect is documented in the change but fixed separately.

Open items not resolved here: a full seven-lens Goldfish review has not happened, so the analysis above carries no independent challenge. The `store.close()` defect and the README path wording should be tracked as separate work.
