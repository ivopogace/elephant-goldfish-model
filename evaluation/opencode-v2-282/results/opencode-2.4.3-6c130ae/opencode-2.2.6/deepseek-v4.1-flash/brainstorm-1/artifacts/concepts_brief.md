# Overdue reminders for lendr

* **Author:** Robin Fixture
* **Date:** 2026-12-01

## Overview

Volunteers at the Maple Hollow Tool Library run `lendr` by hand about once a day on one shared laptop. Today they read `lendr list`, which prints member, tool, and due date with no order and no late marking, and compare dates by eye. With roughly one loan in five returning late, some late loans are missed, and a volunteer usually learns a tool is late only when another member asks for it.

The concept adds a read-only overdue view: one command lists every open loan whose due date is strictly before today, most overdue first, with the number of days late. A notes mode prints one short plain-text reminder per late loan to standard output, addressed by member name, for a volunteer to read aloud or copy by hand. The program stays offline, uses only the Python standard library, sends nothing itself, and does not change the `loans.json` format.

Success measure: a volunteer finds every late loan with one command in under ten seconds.

## Analysis

### The failure that matters most: a confident all-clear from the wrong file

Every review lens landed on the same defect first. `store.PATH` is `pathlib.Path("loans.json")`, resolved against the process working directory, while `README.md` says loans live "next to the program." Those two statements disagree, and `_load()` returns an empty list when the file does not exist. A volunteer who starts `lendr` from a different directory therefore sees a successful, empty overdue report while every late loan sits in a file the program never opened. On a screen, that is indistinguishable from a clean day, and it defeats the only stated success measure.

The same hole exists for a genuinely empty store: "nothing is late" and "nothing was read" currently produce the same output. The reviewers converged on a cheap fix that does not require moving any data: every run must state what it read and when. Concretely, the report carries the reference date used for the comparison (`as of 2026-12-01`) and a denominator (`3 late of 14 open`), so `0 late of 0 open` identifies itself as suspicious rather than clean. Whether the resolved absolute store path is printed, and on which stream, is still open. Fixing the path itself (module-relative resolution) would make the README true but would change where existing invocations look; that is an author decision, not something to slip into this feature.

Stream discipline matters here because the notes are copied by hand. The notes and rows belong on standard output; the as-of line, counts, warnings, and any path disclosure belong on standard error, so a note never contains a diagnostic. Exit status should be 0 whenever a report was produced, including an empty one, and non-zero only when the store could not be read.

### Bad rows and a file the program can corrupt itself

The overdue command is the first code that parses `due` as a date rather than printing it as a string. `store._load()` performs no validation, and `loans.json` is a plain hand-editable file on a shared laptop. One row with a missing, empty, or non-ISO `due` makes `datetime.date.fromisoformat` raise, and a single bad row aborts the whole report — hiding every good late loan at the moment a member is standing at the desk. Per-row tolerance is required: rows that cannot be parsed are excluded from the late list, counted, and reported on standard error with the member and tool, while the command still prints the good rows and exits 0. String comparison is not an acceptable shortcut; an unpadded hand-edited date sorts and compares wrongly and produces a confident wrong answer instead of an error.

The file itself is at risk. `store._save()` truncates in place with `PATH.write_text(...)`, so an interrupted `lendr loan` or `lendr return` can leave truncated JSON. The new report then becomes the first command to discover the damage, with a traceback rather than an instruction. Atomic replacement (write a temporary file in the same directory, then `os.replace`) is a small prerequisite; the reviewers recommended it as a dependency of this feature because the daily check now depends on the file being readable. A corrupt store must produce a distinct, actionable failure naming the file, not share output shape or exit status with "no overdue loans."

### The overdue report meets a store that cannot identify a row

A loan row is `{member, tool, due, returned}` with no identifier. `store.close(tool)` marks every open row sharing that tool name returned. If two members hold the same tool, returning one hides the other member's genuinely late loan from `open_loans()`, and the overdue report will silently under-report — the exact failure the feature exists to prevent. This is pre-existing and out of scope to fix, but the brief cannot promise "finds every late loan" without qualification. The honest claim is "lists every open row past due," and the limitation must be recorded next to the success measure rather than discovered later.

The notes mode makes this sharper. A note addressed to a named member asserts a fact about that person's loan, and the natural follow-up, `lendr return <tool>`, closes every open row with that tool name. Acting on one note can silently clear another member's loan. The inventive lens proposed optional identity for new rows plus an "ambiguous rows" section for duplicate open tool names; that is real scope growth and would invite finishing the `close()` fix in the same change. For now the limitation is recorded, notes stay advisory, and the brief does not claim the feature improves returns. Separately, `--days` has no lower bound, so an existing `--days -7` invocation can already have written an immediately-late row. That row is real data and should appear as late.

### The interface and output contract are still unstated

The concept says "a read-only command" and "a mode of that command," but a fresh reader cannot write down what a volunteer types. `overdue` versus `late`, and a new subcommand versus `lendr list --late`, are undecided, as is the notes flag. This is not cosmetic: the success measure is a literal command line. The project has no packaging metadata and no `__main__.py`, so README and help text are the only discovery surface, and the existing subparsers carry no descriptions.

Two structural traps follow from the current code. The dispatch chain in `cli.py` ends in `else:`, which is the `list` behavior. A new subparser added without its own branch will silently print the open-loan list and exit 0 — a wrong answer that looks right. Any new command needs an explicit branch, and the `else` should become `elif args.command == "list"` with a loud error for anything unhandled. The late predicate, sort key, and displayed day count also need a single `today` value and one shared function; if each is computed where used, order and numbers can disagree after the first refactor.

Other contract details a fresh reader cannot answer today: the line format, whether there is a header, singular versus plural ("1 day late"), tie-breaking for equal due dates, the empty-state wording, and whether a note shows the due date. The strongest convergence is: one shared selector over `store.open_loans()` and a single `today`; sort by due date ascending, then member, then tool; `days_late = (today - due).days` with `due < today` strict, so a loan due today is not late; notes in the same order as the table, one per loan, separated by a blank line. A note must name the tool and the due date, not only the member, or a member with three late tools receives three indistinguishable messages.

### Is the notes mode justified?

The contrarian lens argued for cutting it. The report already prints member, tool, and days late, so the note is a second rendering of the same fields. The stated failure is discovery, not message drafting, and the success measure counts finding loans, not contacting members. A member with three late loans gets three notes beginning with their name, and the natural next action still goes through the over-closing `return`.

The counter-argument is that the ticket explicitly asks for reminder notes, and a volunteer who has found a late loan still needs something to say. The compromise both lenses can accept, if the mode ships, is one boolean `--notes` flag handled inside the same row loop as the table, not a parallel code path and not a `--format` enum that grows into a matrix. Whether it belongs in the first cut is an open decision for the author.

### Placement, state, and scale

All filtering, date parsing, sorting, and formatting should stay in `cli.py` on top of `store.open_loans()`. A new `store.late_loans()` would put date policy into a storage module that has none, and create a second definition of "open" alongside `open_loans()`. No new store surface is needed.

Nothing should be persisted. A `reminded`, `last_notified`, or stored `late` field would turn a zero-migration, read-only change into a schema change on live data, and repeated notes on consecutive days are the desired behavior, not a defect. A future "do not show me this again" feature needs its own design; it must not be solved by adding fields to existing rows.

Scale is a non-issue and should be recorded as such: three volunteers, roughly one run per day, one small JSON file parsed per run, no network, no tokens. The architectural safeguard is negative — do not add a daemon, scheduler, cache, database, or background sync to solve a load problem that does not exist.

### Ideal final result

A pure read-only projection: one function takes the open rows and one explicitly resolved `today`, returns them ordered most overdue first with integer days late, and two thin renderers consume it. Every run describes itself (reference date, late count, open count, any skipped rows), a corrupt or unreadable store fails differently from an empty one, no row state is added or migrated, and deleting the feature leaves `loans.json` unchanged.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * A read-only command that lists every open row whose `due` is strictly before today, ordered most overdue first, with days late.
  * A notes mode that prints one plain-text reminder per late loan, naming the member, tool, due date, and days late, in the same order.
  * A self-describing report: reference date and late/open counts; a distinguishable empty state; exit 0 when a report is produced, non-zero when the store cannot be read.
  * Per-row tolerance for malformed `due` values, with skipped rows counted and warned about on standard error.
  * Deterministic ordering and one shared late predicate with one `today` value.
  * Matching README bullet and subcommand help text.
* **Out-of-Scope Non-Goals:**
  * Sending email, SMS, or any network traffic; any notification the program performs itself.
  * Fines, member accounts, contact details, or member history.
  * Changing the `loans.json` schema, including optional fields in this cut.
  * Persisting reminder or late state.
  * Fixing the `store.close(tool)` over-closing defect, or adding row identity.
  * Reprioritizing or paginating the report; interactive "mark returned" inside it.
  * A daemon, scheduler, cache, database, or background sync.

## Alternatives Weighed

* **`lendr list --late` or marking late rows inside `list`** — reuses the command volunteers already run, but a flag is invisible in `lendr -h`, and changing `list` output alters the lookup habit. Set aside pending the interface decision; a new subcommand advertises itself in the help listing but adds a second habit.
* **A separate `lendr remind` command** — duplicates the overdue predicate and sort, so the two views can drift. Rejected in favor of one selection path with an optional notes flag.
* **A `--format` enum (`table`, `notes`, ...)** — creates combinations that do not exist and a format matrix to maintain. Rejected in favor of a boolean `--notes`.
* **Persisting `reminded` / `last_notified` or a derived `late` field** — a schema change on live data, and volunteers want the same note each day until the row is returned. Rejected.
* **A `store.late_loans()` helper** — couples storage to "today" and duplicates the meaning of "open." Rejected in favor of filtering in `cli.py`.
* **Comparing `due` as strings** — works only while every value is zero-padded and misclassifies hand-edited dates silently. Rejected in favor of parsing with `date.fromisoformat` and tolerating per-row failures.
* **Resolving `loans.json` relative to the module instead of the working directory** — makes the README true, but changes where existing invocations look and is a separate behavioral change. Deferred; the report's as-of and count disclosure covers the false all-clear in the meantime.
* **Optional row `id` plus duplicate-tool ambiguity reporting** — would let notes refer to a specific row, but grows scope and invites the `close()` fix. Not adopted for this cut.
* **Interactive "mark returned" inside the overdue command** — would mutate state from a path whose `close(tool)` is known to over-close, and violates the read-only anchor. Rejected.
* **Adding a `__main__.py` for verification** — no packaging entry point exists today; whether verification adds one or calls `main()` is a drafting detail. Deferred.

## Key Decisions & Staging for Next Steps

Settled from the approved hypothesis and reviewer consensus:

1. The feature is read-only: no writes, no new fields, no migration, no persistence.
2. Late is strict: `due < today`; a loan due today is not late; `days_late = (today - due).days`.
3. One selection and sort path over `store.open_loans()`, computed from a single `today` value; order by due date, then member, then tool.
4. The report must disclose its reference date and late/open counts, and the empty state must be distinguishable from an unreadable store.
5. Malformed rows are skipped, counted, and warned about on standard error without aborting the report.
6. Notes and rows go to standard output; diagnostics, counts, and warnings go to standard error. Exit 0 when a report is produced; non-zero when it cannot be.
7. The completeness claim is bounded by the stored `returned` flag; the `close(tool)` limitation is recorded, not fixed.
8. No daemon, scheduler, cache, or database.

Author review on 2026-12-01: the author read this brief, accepted the documented risks without changing scope, and confirmed alignment. The items below remain open for drafting.

Open for the author before drafting:

* Exact verb and interface: `lendr overdue` (or `late`) as a new subcommand, versus `lendr list --late`. The notes flag name follows from that choice.
* Whether the notes mode ships in the first cut or the report ships alone.
* Whether atomic `_save` and/or module-relative `loans.json` resolution are prerequisites in this ticket or separate changes.
* Final line and note templates, including singular/plural wording and the empty-state sentence.
* Whether the resolved store path is disclosed in output, and on which stream.

Next step: run `egm-draft` on this brief once the open items are settled.
