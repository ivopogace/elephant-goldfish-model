# Overdue Loans and Reminder Notes for lendr

* **Author:** Robin Fixture
* **Date:** 2026-11-29

## Overview

Maple Hollow Tool Library lends tools through `lendr`, a small command-line tracker used by three volunteers on one shared laptop. Loans are recorded in `loans.json` with a member name, a tool name, a due date, and a returned flag. Today a volunteer learns that a tool is late only when another member asks for it, and about one loan in five comes back late. The current workaround is reading `lendr list` and comparing due dates by eye, which misses loans.

The proposed feature adds an `lendr overdue` command that lists open loans past their due date, ordered oldest first and showing how many days late each one is, and produces one plain-text reminder note per late member. lendr must work offline, use only the Python standard library, keep the existing `loans.json` format working, and never send anything itself. Success as stated by the author: a volunteer finds every late loan with one command in under ten seconds.

## Analysis

The seven reviewing lenses agreed on the shape of the risk: the feature is small and additive, but every reviewer found that a plausible implementation can return a clean-looking "nothing is late" answer that is wrong. That is the one failure this feature exists to prevent, so most of the analysis below is about making the empty answer trustworthy rather than about adding capability.

**The all-clear problem (Blocker; raised independently by all seven lenses).** `store.PATH` is `pathlib.Path("loans.json")`, resolved against the process working directory, while `README.md` says the file lives "next to the program." `_load()` returns an empty list when the file is absent. If a volunteer starts lendr from the wrong directory, `overdue` prints nothing and exits 0, which is indistinguishable from a genuine all-clear. Every reviewer treated this as the first thing to settle. The cheapest fixes are to print the resolved file path and the number of open loans checked, to distinguish "file unreadable" from "no late loans" in both text and exit code, and to correct the README claim. Changing `store.PATH` itself is a larger decision that would move where `loan` and `return` write, so it needs to be deliberate.

**Damaged or legacy data can hide every late loan (Blocker/Major; design, codebase-details, comprehension, implementation-readiness, migration).** `store.py` validates nothing: `_load()` calls `json.loads` without a guard, `open_loans()` indexes `row["returned"]` directly, and `overdue` would add `date.fromisoformat(row["due"])`. A missing `returned`, a blank or hand-edited `due`, a non-object row, or truncated JSON either raises out of the command or, worse, is skipped silently. `list` tolerates these rows today, so a naive `overdue` would be less reliable than the command it replaces. The brief needs one stated policy: skip the bad row, report it on stderr with the row index and offending value, keep listing the rest, and exit non-zero. Silent skipping is the one option all reviewers rejected, because a skipped row is exactly the missed late loan.

**The output contract is the product and it is undefined (Blocker; design, comprehension, UX, migration).** "Prints them, and renders one note per late member on stdout, optionally to a file" leaves undecided: column layout, separator between the table and the notes, a literal note template, whether a member with several late tools gets one note with all of them, tool ordering inside a note, what zero late loans prints, and the exit-code table. Two implementers would produce two different user-visible products. The brief needs a worked example of the exact bytes for both the screen output and the notes file.

**"One note per late member" assumes an identity the data does not have (Major; all lenses).** Rows carry no member ID; `member` is a free-text positional. Grouping on exact string equality means `Dana`, `dana`, and `Dana ` produce separate notes, while two different people typed identically merge. Names with spaces also cannot be recorded today, since `loan` takes a single positional. Exact-string grouping is acceptable for this scale, but it must be written down as a known limit; the alternative of one note per late loan is simpler, matches row granularity, and shifts the burden of proof onto grouping.

**"Read-only" and the optional notes file contradict each other (Major; design, codebase-details, structural, migration, inventive).** A command described as read-only that can create or truncate a file is a new persistent side effect on a shared laptop. Unspecified: flag name, path resolution, overwrite versus append, encoding, atomicity, behaviour when the target resolves to `loans.json` (where `_save()` uses `write_text`, which truncates), and whether the table is still printed when notes go to a file. The narrowest resolution, supported by three lenses, is to drop the flag and let volunteers use shell redirection, which keeps `overdue` genuinely read-only.

**The success measure cannot fail (Major; contrarian, zoom-out, inventive, readiness).** "Finds every late loan with one command in under ten seconds" measures the runtime of a small JSON read. A command that prints the wrong loans quickly passes it, and it says nothing about the actual failure — that nobody thinks to ask. The stronger measure is content-based: on a seeded file with K late loans across M members, one run lists exactly those K with correct days late, states the counts and the file it read, and emits one complete note per member. The ten-second figure then follows trivially and is not the acceptance criterion.

**The late rule and ordering are asserted, not pinned (Major; codebase-details, UX, structural, design).** "Before today" implies due-today is not late, which is defensible but unstated. Days late must be `(today - due).days`, not elapsed hours, with due yesterday showing 1. "Oldest-due-first" needs a tie-break, or two runs of the same data can differ; due date, then member, then tool is deterministic. "Today" must be captured once, and reached through one seam so the behaviour can be checked without changing the system clock; the laptop has no network time source, so a printed as-of date is the cheapest way to make a wrong clock visible.

**Dispatch and documentation will break quietly (Major/Nit; codebase-details, UX, structural).** `cli.py` ends with `else:` for `list`. Adding a fourth subcommand either leaves the new branch unreachable or lets `overdue` fall through to the `list` path, while the concept claims `list` behaviour is unchanged. The fix is explicit `elif` per command with a final error branch. `README.md` also lists only three commands and repeats the incorrect file-location claim.

**Known limits inherited from `store.close(tool)` (Major; contrarian, codebase-details, migration, inventive).** `close()` marks every open row for a tool as returned. If the same tool is out to two members, returning it for one closes both rows, so a genuinely late loan disappears from `open_loans()` before `overdue` ever sees it. Duplicate open rows from a repeated `loan` command are also displayed as-is. Neither is this feature's bug, but the concept cannot claim "every late loan" without acknowledging that the list is only as accurate as the file.

**Structure (Major; structural, zoom-out).** Lateness selection, sorting, grouping, and rendering all inside one argparse branch would make the rule untestable and the first place a grace period gets bolted on. A pure function that takes rows plus an explicit `today` and returns the late subset, with `cli.py` as the only clock reader, keeps the domain free of `store` imports and leaves room for a shared row formatter between `list` and `overdue`.

**The accepted contradiction (inventive catalyst).** Late detection only works when a human remembers to look, because there is no daemon, no network, and no monitoring. The daily ritual already exists: volunteers run `lendr list` every day. Adding a fourth verb that must be remembered reproduces the original failure in a new place. The transform that resolves this within the constraints is an ambient one-line count (for example "2 loans overdue") shown by the commands volunteers already run, with `overdue` as the detailed view and note generator. Reviewers split on whether changing `list` output is worth the change in existing behaviour; the author's hypothesis keeps `list` untouched, so this is recorded as an open alternative rather than a decision.

**Where the lenses disagreed.** The contrarian and zoom-out lenses argued that notes should be cut from this iteration because notes do not reduce lateness and the success measure does not cover them; design and UX argued notes are the deliverable the problem statement names and should be specified precisely instead of dropped. Both positions are recorded below under Alternatives Weighed.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * A read-only `lendr overdue` command that selects open loans whose due date is strictly earlier than the local date.
  * Output ordered oldest due date first, with days late per loan and a deterministic tie-break.
  * One plain-text reminder note per late member, containing every late tool for that member.
  * A visible, non-misleading empty state and a stated exit-code policy, so "nothing late" can be told apart from "nothing read."
  * Defined handling of malformed rows that neither aborts the whole report nor drops rows silently.
  * No change to `loans.json` bytes, to the `loan`/`return`/`list` output, or to the library constraints: offline, standard library only, no sending.
  * README and `--help` entries for the new command, with the file-location claim corrected.

* **Out-of-Scope Non-Goals:**
  * Email, SMS, or any network delivery; lendr produces text only.
  * Fines, member accounts, member IDs, or contact details in `loans.json`.
  * A daemon, cron job, systemd timer, watcher, or desktop notification.
  * A record of which members were already reminded; no `notified` field and no sidecar in this iteration.
  * Due-soon or renewal warnings, grace periods, and configurable lateness thresholds.
  * Fixing `close(tool)` matching on tool alone, or preventing duplicate open rows.
  * Changing where `loans.json` lives.

## Alternatives Weighed

* **Separate `overdue` command (author's choice).** Chosen in the readiness gate over changing `lendr list` output. Reviewers noted the cost: volunteers must remember a fourth verb, and `list` keeps being the command they actually run. Kept, with the ambient-count idea recorded below.
* **Upgrade `lendr list` instead: sort by due date, mark late rows with days late, print a final "N overdue" line.** Proposed by the contrarian and zoom-out lenses as the smallest change that rides the existing daily habit, and it needs no new subcommand. Not adopted for this iteration because the author fixed `list` behaviour as unchanged; it remains the strongest competing option if the command goes unused after a month.
* **Ambient count line printed by `loan`, `return`, and `list`.** Rejected by the inventive catalyst's own trade-off analysis for now: it changes output of every command, makes each command read the store, and can be read as a warning about the loan just entered. Recorded as the best answer to the trigger problem if `overdue` alone does not change behaviour.
* **One reminder note per late loan instead of per member.** Simpler, needs no identity assumption, and matches row granularity. Not adopted because the problem statement asks for a note per member; if duplicate spelling causes extra notes in practice, this is the fallback.
* **Notes written by a `--out`/`--notes-file` flag.** Rejected by design, codebase-details, and structural lenses in favour of shell redirection (`lendr overdue > late.txt`), which needs no new flag, no overwrite policy, no second writer on a lock-free file, and no guard against pointing at `loans.json`. Kept as the author's stated option, pending the decision recorded below.
* **Adding a `reminded` or `contacted` field, or a member ID, to `loans.json`.** Rejected: violates the fixed-format constraint and changes what existing readers see. If delivery tracking is ever needed, it belongs in a separate dated file.
* **Cron, systemd timer, watcher process, desktop notifications.** Rejected on constraint grounds: the laptop may be off, unattended output goes nowhere, and notification APIs are platform-specific and outside the standard library.
* **Fixing `close(tool)` and adding loan IDs in the same change.** Rejected as out of scope: it is a format and semantics change with its own migration, and it is larger than the feature under discussion.
* **Using `date.fromisoformat` without a minimum-version statement.** Flagged by the migration lens: it requires Python 3.7+, which must be stated or replaced with an explicit parse.

## Key Decisions & Staging for Next Steps

**Decided during brainstorming:**
* The feature is a new read-only `overdue` subcommand, not a change to `list`.
* Late means due date strictly before the local date; due today is not late.
* Days late is the whole-day difference from the local date.
* Notes are plain text for a volunteer to hand over or read out; lendr performs no delivery.
* No schema change, no new fields, no network, no background process.
* Output is ASCII, with no colour and no tabs, because it may be printed or redirected.

**Open decisions to settle before drafting:**
1. Data-file location: keep the current working directory lookup and only make its failure visible, or change resolution (which moves where `loan`/`return` write). At minimum, print the resolved path and the count of open loans checked.
2. Whether the notes-file flag survives, and if so its name, overwrite rule, encoding, atomic write, and a guard that refuses to target `loans.json`.
3. Whether the ambient overdue-count line is added to existing commands now, deferred, or rejected outright.
4. The exact note template and the layout of the table, including the separator between sections and the zero-late-loans line.
5. Whether "today" gets a testing seam only (a module-level function) or a public `--today` override.
6. The exit-code table, and whether malformed rows produce a non-zero exit.
7. Whether per-member notes group on the exact member string with its duplicate-spelling limit, or fall back to per-loan notes.

**Staging for implementation:**
* Stage 1 — correctness of the empty answer: resolved path, open-loan count, distinct missing-file error, malformed-row policy, explicit dispatch branches.
* Stage 2 — the late list: pure selection function with an injected date, days late, deterministic sort key, zero-state line.
* Stage 3 — notes: template, grouping, section separator, and only then any file output.
* Stage 4 — documentation: README command entry, corrected file-location claim, `--help` text.
* Acceptance: a seeded fixture with late, due-today, future-due, returned, duplicate, and malformed rows, asserting the exact output and exit code for each case, plus one observed run by a volunteer to confirm the ten-second claim.
