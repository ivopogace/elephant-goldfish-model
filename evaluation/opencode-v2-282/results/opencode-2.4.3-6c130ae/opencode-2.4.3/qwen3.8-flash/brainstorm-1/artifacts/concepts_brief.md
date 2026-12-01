# lendr Late-Loan Reminders (working command name: `lendr late`)

* **Author:** Robin Fixture
* **Date:** 2026-12-01
* **Review basis:** seven Goldfish brainstorm lenses — design, codebase-details, zoom-out, comprehension, implementation-readiness, structural, inventive-catalyst. All seven reports completed. Ticket EGMEVAL_PARENT_8ff069b7e525.

## Overview

Maple Hollow Tool Library volunteers run `lendr` once a day on one shared laptop. Today `lendr list` prints every open loan with its due date and a person compares the dates by eye. That misses loans: about one in five comes back late, and volunteers usually learn a tool is late only when another member asks for it.

This feature adds one offline, standard-library-only command that lists every loan past its due date and prints, for each late member, a plain-text reminder block a volunteer copies by hand and hands over themselves. The program writes nothing and sends nothing. Existing `loans.json` files keep working unchanged. Email/SMS, fines, and member accounts stay out of scope.

The review kept the concept but moved its center of gravity. The date comparison is about five lines of code; the hard part is **honesty** — the command must never present a wrong "nothing is late" as an all-clear, and must never print a false accusation about a named person. The success bar was also restated, because "find every late loan in under ten seconds" silently measures two different things (see Goals).

## Analysis

### 1. The consensus blocker: the data file's location is defined by accident

Six of the seven lenses raised this independently, which makes it the strongest finding of the round. `store.py:5` resolves `loans.json` against the **current working directory**, while `README.md:10` claims the file lives "next to the program." A volunteer who runs the new command from the wrong folder reads no file, gets an empty list, and — if output is naive — a confident, false "all clear." That is worse than the by-eye process it replaces, because by-eye failure at least looks like failure. Worse still, the same volunteer can then run `lendr loan ...` from that folder and silently create a second, divergent `loans.json`, forking the ledger with no warning.

Requirements the review settled unanimously on:

* Every run prints the resolved **absolute path** and the row counts scanned, e.g. `scanned 41 rows -> 17 open -> 4 late -> 3 members`, `as of 2026-12-01`, `<resolved path>`.
* "File not found here" must be a loud, distinct, non-zero-exit error. It can never print the same words as "no late loans."
* The false README sentence is corrected in the same change.
* Whichever resolution rule is chosen, the new command must resolve the file **exactly the way `list` already does** — otherwise "existing files keep working" is unverifiable. (How to resolve it is an open conflict, §Conflicts B.)

### 2. The late rule, and the invisible clock

"Past its due date" does not say whether a loan due **today** is late. Reviewers converged: late means `date.fromisoformat(due) < today`, strictly; due-today is not late but is worth its own "due today" line, because the volunteer's real question is "who do I catch today?" The offline laptop's clock can drift unnoticed and would silently shift the entire list, so the output header must state the comparison date ("as of 2026-12-01"), and the predicate takes an injectable date — an optional `--as-of YYYY-MM-DD`, documented mainly as the test and demo hook that makes the boundary rule checkable without touching the system clock.

Lateness must never be computed by raw string comparison: a hand-typed `2026-1-5` sorts wrong with total confidence. One parse rule (`date.fromisoformat`), date grain only, no time-of-day and no timezone logic — timezone-aware code here would be the wrong answer for a whole-day, one-laptop workflow.

### 3. Unreadable rows must never vanish

No code in the repository has ever *read* a `due` string back; this command is the first, on files that are hand-edited by three people. Realistic damage: missing or empty `due`, `7/3/2026`, `null`, a full ISO timestamp, missing `returned`, a top-level that is not a list, and a file truncated by an interrupted save. Also found: `open_loans()` filters on `not row["returned"]`, so a hand-typed `"returned": "false"` (a string, truthy) makes a loan invisible as late — silently, in exactly the field the feature depends on.

Three tempting implementations were all rejected: crashing with a traceback at the counter (the volunteer goes back to reading dates by eye, which is the behavior being eliminated), silently skipping bad rows (recreates the original miss, invisibly), and permissive multi-format parsing (blesses bad data). The contract instead is **quarantine and continue**: rows that cannot be checked are counted and listed in a separate "CHECK THESE" section with row index and raw value, and the reminder notes for readable rows still print. The copyable note goes to stdout; warnings go to stderr. Exit status is non-zero when rows were unreadable or the file was missing — never merely because late loans exist.

### 4. The note is an accusation, and the store can make it a false one

`store.close(tool)` flips **every** open row with that tool name to returned, and `add()` never refuses to lend a tool that is already out. So one tool can legitimately have two open rows under two members, and returning one member's loan can close the other's. The inverse also happens: a tool returned under a slightly different name leaves a stale open row aging into "late" forever. A reminder note is a printed claim about a named person that a volunteer will hand over without checking. Reviewers agree one public absurdity ends adoption faster than any bug count suggests.

Required behavior: if a tool name appears in more than one open row, print `2 open rows for "hand drill" — confirm before reminding anyone` and withhold or flag the note instead of choosing a member; every note line carries the tool **and its due date**, so a collision is disprovable against the shelf in one glance; implausibly old rows (for example over 180 days late) are labeled suspect data, not reminders. Adding per-loan IDs or fixing `close()` is deliberately out of this change — it is a `loans.json` format change and breaks the compatibility constraint. It is logged as the top deferred item.

### 5. "Per late member" assumes an identity that does not exist

`member` is a free-typed token; `Ann`, `ann`, and `Ann M.` are three members in the data. Fuzzy matching and a canonical-name map were rejected: merging two different "Jean"s into one note that lists the other person's tools is worse than two scraps, and a name table is the first cell of member accounts, which are out of scope. The synthesis that satisfies all four reviewers who touched this: group by the raw stored string, sort so similar names sit adjacent, and print a `possible duplicate name: 'Ann' vs 'ann'` warning when strings are equal after simple case/whitespace folding. The README says plainly that the volunteer is the dedup layer.

### 6. Repeat reminders: the trade-off dissolves instead of being deferred

The anchored hypothesis deferred "no last-reminded state unless the problem is shown real" with no owner and no criterion — while its own described workflow (daily runs, one laptop) guarantees a member 12 days late appears 12 days in a row. The inventive-catalyst lens showed the contradiction is false: a note is a pure function of `due` plus today, so same-day re-runs are byte-identical and harmless *by construction*, and a date printed on the paper is the de-duplication signal, living on the artifact the volunteer already handles. Days-overdue in every note is the "we have probably already asked" proxy, at no storage cost. Two decisions follow:

* **The criterion, now owned:** the repeat-reminder problem is "shown to be real" exactly when the same member+tool appears on the sheet on three or more separate days with a rising day count *and* volunteers report duplicate-note friction. Until then, no state — and daily reappearance is reframed as a worklist feature, not a notification bug.
* If acknowledgment is ever needed, the shape is a separate explicit command (`lendr ack <member> <tool> --until <date>`), never a silent field touched by viewing.

### 7. One screen, one copy: the success metric fixed

"Under ten seconds" conflates machine runtime (trivially true) with human hand-copying — at the stated one-in-five rate, roughly 8 late loans across 6 members cannot be copied in ten seconds. Restated as three checkable budgets:

* **Machine:** under 1 second on a 1,000-row file; given a fixture with 4 late loans across 3 members, the command prints exactly 3 note blocks and exits 0, with zero by-eye date comparisons.
* **Comprehension:** the first line answers "any late loans, how many, from which file, as of when" in about 2 seconds.
* **Handoff:** all late members fit one screen — blocks separated by blank lines, ordered most-days-overdue first, each block self-contained — and full hand-copying is budgeted under 60 seconds at expected volume. If 60 seconds feels wrong for the daily habit, the fix is shorter wording, not clipboard or file-writing affordances.

### 8. Where the logic lives, and two dispatch traps

Two files stay two files. `store.py` already embeds one domain predicate (`open_loans()` filters on `returned`), so it gains exactly one function, `overdue(today)`, layered on `open_loans()` — not re-filtering from `_load()`, which is the copy-paste that drifts. The clock is a parameter, keeping exactly one `date.today()` call site in the program (the CLI), consistent with the existing code, which already reads the clock only in `cli.py`. All grouping, wording, and note prose live in the CLI renderer; the store returns rows, never strings. Two traps must be fixed in the same change:

* `cli.py:24` is a bare `else:` that *is* the list branch. Register a fourth subcommand, forget the branch, and `lendr late` prints the full open-loan list formatted like an answer — a defect that ships green and misdirects reminders for months. Make dispatch explicit (`elif args.command == "list"` or `set_defaults(fn=...)`), and stop there: no command registry, no per-command module tree.
* Today's output joins fields with single spaces, so "Jane Doe miter saw 2026-11-18" is already ambiguous for multi-word names. Note format must be labeled and deterministic, e.g. `Tool: miter saw   Due: Nov 18   (13 days late)`.

### 9. "Lendr never sends" is enforced by absence, not by a docstring

The strongest property in the concept — the human is the delivery channel — was hardened into a rule: stdout via plain `print()`; no module named for sending, no interface with one implementation (not even a `ConsoleNotifier`), no `--output`, `--json`, `--email`, `mailto:`, clipboard, `reminders.log`, or a dead `--dry-run` stub. A persisted "reminder artifact" is the wedge: once notes exist as files, "just pipe them to email" is framed as one line away, and guardrails weaken when the codebase half-contains the concept. Separately: the reminder command performs **no writes at all**, which keeps rollback trivial (delete the subcommand) and sidesteps the non-atomic `write_text` in `_save` — worth asserting in a test that the file's bytes are unchanged after a run. One privacy line belongs in the brief: a per-member block contains only that member's loans, never other members' names; totals are fine.

### 10. The touchpoint reframe (strongest alternative framing)

The concept's own root cause is: "volunteers only learn a tool is late when another member asks for it." A daily command a volunteer must remember adds a *second* thing to forget — comprehension reached the same conclusion from the habit side. The inventive-catalyst reframe makes lateness speak at moments volunteers already type:

* `lendr loan <member> <tool>` refuses loudly when the tool is already unreturned — who has it, how overdue. This is the single highest-value sentence lendr could emit, and it prevents the duplicate-open-row bug (§4) at its source.
* `lendr return <tool>` prints a one-line footer: `still out: 3 late (Ada x2, Bo x1)` — the return counter is the one reliable daily touchpoint, so the reminder piggybacks on work already happening.
* `lendr late` stays as the deliberate morning sweep, sized to one screen.

Costs named: warning fatigue (cap at one line; print nothing when nothing is late), more entry points over one predicate (more test surface), and it cannot fire for tools nobody asks about — so the batch view remains necessary. Whether this ships in v1 or phase 2 is an open decision (§Conflicts E).

### 11. Cost and scale check

The dataset is dozens of rows, invoked by three people once a day. A full linear scan takes microseconds; the file is tens of kilobytes. SQLite, indexes, caches, config files, packaging overhauls, and timezone machinery are over-engineering, not robustness, and were rejected. The scarce resources are volunteer attention and volunteer trust; the design spends its budget there (one severity-ordered screen, self-disproving data in every note, loud error states) instead.

### Ideal Final Result

`lendr late` is one command, one screen, one copy: it says which file it read, how many rows it scanned, and as of when; every late loan appears in exactly one dated, self-contained per-member block that a volunteer can copy and disprove against the shelf without asking anyone; anything it cannot vouch for shows up counted in a visible "CHECK THESE" section instead of silently vanishing or mis-accusing; and it writes nothing, sends nothing, remembers nothing — its output *is* the handoff artifact, not a report about it.

### Conflicts to resolve before drafting

* **A. Freeze `lendr list` vs make it overdue-aware.** design and codebase-details: freeze `list` output byte-for-byte (muscle memory; the two commands' outputs stay comparable). zoom-out, comprehension, and inventive-catalyst — with structural half-agreeing — say the eye-comparison failure happens *inside* `list`, so it should sort by due date and mark late rows, sharing one predicate. The 4-vs-2 lens split tracks the evidence: the reported pain is in the command they already run.
* **B. File resolution.** design and codebase-details: explicit precedence (`--file` flag > environment variable > current default as fallback). structural: keep the plain cwd default, add nothing, fix with diagnostics only — a `--file` flag lets the wrong-folder mistake happen *on purpose* and relocation orphans existing files. All sides reject silent relocation.
* **C. Member grouping.** structural: raw string only, no normalization. codebase-details: case/whitespace-fold for grouping, display raw. design and comprehension: raw grouping plus a duplicate-name warning. The §5 synthesis (raw grouping + warning) is proposed as the pick.
* **D. Notes in v1 at all?** zoom-out argues the evidence shows a *detection* problem and note generation is the unproven half; removing it keeps lendr a record-keeper instead of a co-author of letters. The other six keep notes, frozen to one hardcoded template. The original ticket asked for notes, so this is recorded as a live objection, not a rejection.
* **E. Touchpoint warnings (§10)?** inventive-catalyst proposes them in v1; zoom-out's scope-creep warning and implementation-readiness's minimal-surface default point to phase 2. Default: v1 ships the `late` command only.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * One read-only subcommand (working names `late` or `overdue`; the word "remind" is banned from the command name and help text, because a volunteer who types `lendr remind` will believe reminders were sent) that finds every late loan in one screenful and prints per-member reminder blocks to stdout.
  * Three honest output states — missing file (loud, non-zero exit), file with nothing open, nothing late — with the resolved absolute path, scanned-row counts, and the comparison date in the header on every run.
  * One late predicate (`fromisoformat(due) < today`) defined once in `store.overdue(today)`, with a `--as-of` override; due-today shown as its own bucket.
  * Quarantine-and-continue for unreadable rows (counted "CHECK THESE" section, stderr warnings, no silent drops, `returned` treated as open when missing, non-boolean `returned` quarantined).
  * Duplicate-open-tool detection and suspect-old-data labeling so no note is a blind accusation; due date and days-late printed inside every note.
  * One hardcoded note template: blank-line-separated, self-contained blocks, at most 3 lines per member, most-overdue first, deterministic sort, plain-ASCII decoration, names verbatim; pinned by one golden-output test.
  * Explicit command dispatch replacing the bare `else:`; stdlib `unittest` with a temp-dir `store.PATH`, a committed `loans.json` fixture, and a stated invocation contract; README updated (new command, corrected file-location sentence, "lendr sends nothing; a volunteer delivers notes", "check the laptop's date").
  * The counts header doubles as measurement: it turns the "1 in 5 late" anecdote into a visible ratio (labeled: over *open* loans).
* **Out-of-Scope Non-Goals:**
  * Sending of any kind, and any sending-adjacent surface: no files written, no clipboard, no `mailto:`, no `--json`/`--output`/`--email` flags, no notifier modules or interfaces, no run log.
  * New state: no `last_reminded`, no acknowledgment, no schema change to `loans.json`, no per-loan IDs (deferred, top of the follow-up list).
  * Member accounts, name tables, alias maps, or fuzzy matching; volunteers remain the dedup layer.
  * Changing `lendr list` output bytes (unless conflict A resolves otherwise), fixing `close()` over-matching, atomic writes, clock sync, timezone handling, packaging or build overhauls.
  * Fines, loan-period policy changes, and any network use.

## Alternatives Weighed

* **Fold overdue detection into `lendr list` instead of adding a command** (egm-zoom-out, egm-comprehension M5, egm-inventive-catalyst F4): cheapest possible change, attacks the eye-comparison failure at the exact point it occurs, removes any second view that could drift. Not rejected — held open as conflict A; the rejected *variant* is flag-generalizing `list` (`--late/--member/--format/--json`), which structural rejected as nested-conditionals creep that breaks muscle memory for the three daily users.
* **Cut reminder-note generation from v1 entirely** (egm-zoom-out): success is about *finding* late loans; wording and grouping are a template system nobody asked for, and notes are the wedge toward sending. Held as live objection D, not adopted, because the author's ticket explicitly requests notes.
* **Write notes to a file or `reminders.log`** (raised and rejected: egm-design alt 2, egm-structural #7, egm-zoom-out #3): breaks read-only behavior, creates a stale-artifact problem (yesterday's undated note handed over today), and is the precondition for auto-send.
* **Add `last_reminded` state** (rejected: egm-structural B1, egm-design affirmations, egm-inventive-catalyst F3): a row key is a format change; viewing would mutate the shared ledger, so a peek suppresses the next volunteer's reminder; and "reminded" records an unverifiable assertion, not a fact. Superseded by the dated, idempotent sheet plus the owned criterion in §6.
* **Members table, name normalization, or fuzzy matching** (rejected: egm-design #4, egm-structural #8): violates "no member accounts," and merging distinct people produces worse notes than splitting duplicates.
* **Relocate `loans.json` (e.g. `~/.lendr/`) or a `--file` precedence chain** (rejected as default behavior: egm-structural #10, egm-implementation-readiness; kept contested as conflict B): silent relocation orphans every existing file, which is the one thing the concept promises not to do.
* **String comparison of ISO dates** (rejected: egm-structural #2): wrong with total confidence on any hand-written date shape.
* **Skip-on-error row filtering** (rejected: egm-structural #2, egm-codebase-details B3): silently drops exactly the loans by-eye reading already misses.
* **SQLite, indexes, config files, packaging overhaul, timezone-aware logic** (rejected: egm-design economics section, egm-structural #11): over-engineering at dozens of rows and three users.
* **Non-zero exit when late loans exist** (rejected: egm-codebase-details M7.3): makes `&&` chains lie; the command is a report, not an alarm.
* **Per-loan note blocks instead of per-member** (raised as an open question by egm-structural D3: per-loan needs no grouping at all): not adopted — the ticket asks for notes per member; recorded so drafting does not re-litigate silently.
* **Touchpoint warnings inside `loan`/`return`** (egm-inventive-catalyst F5): not rejected; staged as phase 2 by default (conflict E) so v1 stays one new code path.

## Key Decisions & Staging for Next Steps

Decisions the review settled (assumptions marked **[A]** stay open for the author until the Step 4 handoff):

1. Late means `date.fromisoformat(due) < date.today()`, date grain, strictly; due-today is not late and gets its own line. **The rule is written as a literal comparison so two implementers cannot differ.**
2. The comparison date is the laptop's local clock, printed in the header as `as of <date>`; `--as-of YYYY-MM-DD` exists mainly to make the boundary testable. **No timezone code.**
3. Missing `returned` key → treat as open, with a warning line; `returned` present but not boolean → quarantine (fixes the `"false"` truthiness trap without a schema change).
4. Unreadable data never disappears: quarantine-and-continue, counted section, stderr warnings, non-zero exit for unreadable/missing file, exit 0 for a clean run whether or not loans are late.
5. Grouping by raw member string, sorted, with a possible-duplicate-name warning. **[A]** pending conflict C ratification.
6. Note template is hardcoded in the CLI renderer — one format, no config, no template mechanism — at most 3 lines per member, including tool, due date, and days late. Pinned by a golden-output test against a committed fixture. **[A]** pending the literal example block in drafting.
7. No state of any kind; the repeat-reminder problem has an owner and a numeric criterion (§6); `lendr ack` is the only future shape for acknowledgment.
8. Dispatch is made explicit (`set_defaults(fn=...)` or full `elif` chain) in the same change; the command is read-only, asserted in a test by file-byte equality.
9. `--days` gets a minimal guard: reject values below 1 at loan time; absurd far-future values are handled by the suspect-data label rather than more validation. **[A]** — design called for an explicit choice over silence; implementation-readiness called it out of scope. This pick (two-line guard + quarantine absorption) is the middle.
10. Verification is stdlib `unittest` run as `PYTHONPATH=src python -m unittest`, `store.PATH` patched to a temp file, one fixture covering: due-today, one-day-late, long-overdue, returned, duplicate tool rows, non-ISO `due`, missing keys, non-boolean `returned`, multi-word and case-variant member names, plus a missing-file case and an "empty file" case as distinct assertions.

Carried into `egm-draft`: resolve conflicts A–E with the author (defaults if unresolved: **A** ship `late` command, leave `list` byte-frozen; **B** keep cwd default, diagnostics only; **C** raw grouping + warning; **D** keep notes, frozen template; **E** touchpoints to phase 2).

Deferred backlog, explicitly not in this change: per-loan IDs / fixing `close()` over-matching (top item); touchpoint warnings on `loan`/`return`; a month of real use, then re-measure the overdue ratio from the printed counts before expanding scope (if the rate does not move, the next intervention is policy — loan lengths, popular-tool limits — not code); `lendr ack` only if the §6 criterion triggers; atomic-write hardening of `store._save`; optional `--log` telemetry only if someone needs cross-day evidence the sheet cannot provide.
