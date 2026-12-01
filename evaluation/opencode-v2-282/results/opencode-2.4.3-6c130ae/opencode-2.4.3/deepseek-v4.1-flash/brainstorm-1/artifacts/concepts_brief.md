# lendr Overdue Reminders

* **Author:** Robin Fixture
* **Date:** 2026-12-01
* **Ticket:** EGMEVAL_PARENT_e094f45a38f0

## Overview

`lendr` is a 60-line command-line loan tracker for the fictional Maple Hollow Tool Library. Three volunteers run it by hand once a day on one shared laptop, offline, using only the Python standard library. Loans live in a flat `loans.json` list of `{member, tool, due, returned}` rows, where `due` is an ISO date string.

Today a volunteer runs `lendr list` and compares due dates by eye. About one loan in five comes back late, and a tool is usually discovered late only when another member asks for it.

This change adds two read-only reporting commands:

* `lendr late` prints every open loan whose due date has passed, most late first, with a computed days-late figure. One command should answer "what is late right now" in under ten seconds.
* `lendr remind` writes a plain-text reminder note per late loan into a `reminders/` directory beside `loans.json`, for a volunteer to hand over or read aloud. It prints the path of every note it writes and sends nothing over a network.

Storage is unchanged: no new field, no schema version, no backfill. Both commands derive lateness from the existing rows on every run, and neither writes `loans.json`.

## Analysis

### The change is a filter, and the filter must exist once

`list` is already a loop over `store.open_loans()` that prints `member tool due`. `late` is the same loop with a predicate and a sort. The reviewers agree the risky shape is two commands each deciding independently what "late" means, which would eventually produce a `late` list and a set of notes that disagree.

One pure selector should own parsing, the late rule, the days-late figure, and the ordering. Both commands call it; neither re-implements the comparison. A new small module is the natural home, holding the selector and the two renderers with no file I/O inside them. No class hierarchy, no plugin surface, no configuration file.

ISO dates sort lexicographically, so ordering by due date needs no date math at all. The days-late figure does need parsing, and that parsing is also where malformed rows surface, so it is worth doing once per row rather than twice.

### The `remind` command is the most disputed part

The YAGNI reviewer filed a blocker against `remind`: a note can contain only the member name, tool, due date, and days late, which is exactly what `late` already prints. The note automates no part of delivery, yet it adds a write path, a filename and cleanup problem, stale notes after a return, and member names in cleartext on a shared laptop. `lendr late > reminders.txt` or a glance at the screen would cover the same ground with no code.

The objection is sound and is recorded rather than dismissed. This brief keeps `remind` because the stated need is a note a volunteer can physically hand over, not a transcript. To keep the cost bounded, `remind` is defined as a thin renderer over the same selector, produces regenerable derived output, and owns no state. If the draft cannot keep it that thin, the correct move is to cut it, not to grow it.

### Silence is the main failure mode

`store._load()` returns `[]` when `loans.json` is missing. Run from the wrong directory, that makes `late` print nothing and exit successfully, which looks identical to "nothing is late." For a volunteer at a shared laptop, that is a false all-clear at the moment they depend on the tool.

Three distinct conditions need distinct output: the file cannot be read at all; the file was read but some rows could not be evaluated; the file was read and the answer is genuinely empty. The first is an error. The second must name each skipped row on stderr and state that the result is partial. The third must say so in words, for example "No loans are late." An empty screen is never an acceptable answer.

A missing or malformed `due`, a missing `returned`, a non-object row, or a file whose root is not a list must produce a one-line message, not a traceback. The current code raises `KeyError` and `ValueError` in all those cases, and `date.fromisoformat` becomes lenient on newer Python versions, so `YYYY-MM-DD` must be validated explicitly with `strptime` rather than trusted to the interpreter.

### The late boundary must be closed here

The rule is `late := due < today`, where `today` is the shared laptop's local date. A loan due today is not late. No timezone is stored or configured, and no clock reading is recorded; the machine clock is authoritative and unverified. `today` must be a parameter of the selector, defaulted once at the CLI edge, so the boundary is testable and both commands agree on it.

Because a wrong laptop clock silently shifts every classification, `late` should print its reference date in the closing summary. A `--as-of` replay flag was proposed for debugging and rejected as speculative for three volunteers.

### Duplicate open rows already exist, and they are not corruption

`lendr loan alice hammer` run twice appends two open rows for `hammer` without any hand editing, because `store.add` never checks for an existing open loan. `store.close` then marks every matching open row returned. So the same physical tool can be listed several times with different days-late figures, and one return clears all of them.

The reporting unit has to be pinned. This brief reports one line per open row and marks obvious duplicates, rather than deduplicating to the earliest due date. Deduplication would hide records that `close` will still act on, and the new commands must not repair data. Fixing the duplicate-row behavior of `loan` and `close` is out of scope and is called out as a known inconsistency rather than silently absorbed.

### The data location contradicts the README

`store.PATH` is `pathlib.Path("loans.json")`, resolved against the current working directory, while `README.md` says the file lives "next to the program." Three volunteers launching from different directories can read different files.

Changing where `loans.json` is looked up would move data for existing users, so this brief keeps the current working-directory behavior, prints the resolved absolute path in `late`'s summary, and corrects the README. That is a deliberate compromise: the code stays put, the documentation stops lying, and the volunteer can see which file was read.

### Output and note contracts

`late` must not inherit `list`'s unlabeled tuple. It prints a header, then one row per late loan with member, tool, due date, and days late, then a closing summary with the reference date, the count of open loans evaluated, the count that are late, and the resolved file path. Ordering is days late descending, then due date, then member, then tool, so two runs over unchanged data print identical output.

`remind` prints one confirmation line per note with the member, tool, days late, and absolute file path, then a summary count. It must never write files silently and must report a nonzero exit if any write fails.

Notes are UTF-8 text in `reminders/` beside the resolved `loans.json`, created on demand. Filenames are deterministic and sanitized: due date, member, and tool, with a numeric suffix when two rows would collide. A rerun on the same day regenerates the same files, so it is idempotent and does not append. Nothing ever reads a note back, and no "already reminded" state is stored in `loans.json` or anywhere else. Deleting the directory is the whole cleanup procedure.

Note content is limited to what the data holds: library name, member name, tool, due date, days late, generation date, and a return request. No contact details exist and none may be invented.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * One shared, pure selector that defines late loans, days late, and ordering, injected with `today`.
  * `lendr late`: labeled, sorted, counted output with an explicit empty state, a printed reference date, and the resolved file path.
  * `lendr remind`: one plain-text note per late row in `reminders/`, deterministic sanitized filenames, idempotent same-day rerun, printed confirmations, no reads back.
  * Per-row validation with stderr warnings and a partial-result statement; one-line errors instead of tracebacks for missing, unreadable, or structurally invalid stores.
  * A documented exit-code contract: `0` ran with every row evaluated (including zero late), `1` could not read the store, `2` ran but skipped rows. Lateness itself is never encoded in an exit code.
  * `--help` text for the new commands, a corrected README, and tests covering the due-today boundary, ordering, malformed `due`, missing `returned`, missing file, duplicate rows, and a repeated `remind` run.
* **Out-of-Scope Non-Goals:**
  * Sending email or SMS, fines, member accounts, contact details.
  * Timezone configuration, stored clock readings, run history.
  * Changing the `loans.json` schema, adding a loan id, or backfilling data.
  * Fixing duplicate open rows or the `return`-closes-all behavior.
  * Changing where `loans.json` is resolved from.
  * A database, cache, scheduler, dependency, or any network call.
  * `--as-of` replay, "already reminded" state, note retention policies beyond deleting the directory.
  * Making `lendr late` write anything, including log files.

## Alternatives Weighed

* **`lendr list --late` instead of a standalone subcommand.** Rejected in ideation: it gives one command two output shapes, forces the volunteer to remember a flag, and does not remove the need for a shared selector. The flag would also change `list`'s contract if its default output were touched.
* **Cut `remind` and redirect `lendr late` output to a file.** Not adopted, because the requested artifact is a note to hand to a member. The YAGNI objection stands and is the first thing the draft should re-test; `lendr late > reminders.txt` remains the fallback if the note command cannot stay small.
* **A shell one-liner (`lendr list | awk ...`) using lexicographic ISO comparison.** Rejected as the primary interface: the audience is non-programmers on a shared laptop, and the line has to be retyped or saved as a script with no help text.
* **Deduplicating duplicate open rows to one entry per tool.** Rejected: it hides rows that `store.close` will still close, and it makes the report disagree with the stored data.
* **Parsing dates with `date.fromisoformat` and relying on interpreter behavior.** Rejected: strictness varies by Python version, so `YYYY-MM-DD` is validated with `strptime`.
* **Computing days late with arithmetic in both commands.** Rejected: one selector returns the parsed value, and the renderers only format it.
* **Storing a "reminded" flag per loan row.** Rejected: it changes the schema, creates rollback work, and turns derived notes into state.
* **Fixing the whole-file rewrite and duplicate-row behavior as part of this change.** Rejected as scope creep; both are pre-existing and are recorded as known limitations.

## Key Decisions & Staging for Next Steps

**Decisions carried into `egm-draft`:**

1. Two standalone subcommands, `late` and `remind`, both routed through one pure selector with `today` injected.
2. The late rule is `due < today` in local time; due today is not late; the clock is authoritative and unverified; the reference date is printed.
3. One line per open row, duplicates included and marked, no deduplication, no data repair.
4. A missing or unreadable store is an error, not an empty result; skipped rows are named on stderr and the run is labeled partial.
5. Exit codes `0`, `1`, `2` as defined above; no exit code means "some loans are late."
6. Notes live in `reminders/` beside the resolved `loans.json`, with deterministic sanitized filenames, idempotent same-day regeneration, and no read-back.
7. `loans.json` keeps resolving against the working directory; the README is corrected and the absolute path is printed.
8. No new dependencies, no network, no schema change, no derived state.

**Assumptions recorded (each is a decision the author may overturn):**

* The laptop's local date is the only clock; no timezone handling is wanted.
* `late` is a verb, not a flag, and "days late" is the single user-facing term for the concept.
* Duplicate open rows are expected legacy data, and showing them is better than hiding them.
* Note filenames may include member names in cleartext on the shared laptop; sanitization prevents path escapes, not disclosure.
* A partial result should still exit nonzero (`2`) so a bad file is not mistaken for a clean one.
* The dependencies allowed are the Python standard library only, on Python 3.7 or newer, with strict `%Y-%m-%d` date parsing.
* `remind` is kept despite the YAGNI blocker, and will be re-tested at draft time.

**Staging:**

1. Selector, `late`, and the error/empty/exit-code contract, with boundary and malformed-row tests.
2. `remind`, the notes directory contract, and idempotency tests.
3. `--help` text, README correction, and the fixture set (missing `returned`, `due: null`, impossible date, duplicate rows, empty array, missing file, malformed file).
