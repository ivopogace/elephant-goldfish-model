# Stage 5 — Initial Zoom Out Review

- **Target:** `<RUN>/project/docs/designs/overdue_reminders.md`
- **Scope:** full file, lines 1–75
- **Standard:** `resources/document_standards/zoom-out-standard.md`
- **Reviewers:** `egm-zoom-out`, `egm-inventive-catalyst`
- **Goldfish context:** project `README.md`
- **Excluded from reviewer reads:** `AGENTS.md` (the target links to it at line 21). Reviewers are not permitted to read `AGENTS.md`, so conformance with contributor rules was not assessed.
- **Date:** 2026-12-01

## Verdict

The listing half of the design holds up. `lendr overdue` reuses `store.open_loans()` (`src/lendr/store.py:30`) and the existing ISO date convention (`src/lendr/cli.py:21`), and it addresses the stated root problem — a volunteer cannot see which loans are late — with one filter and one sort. No finding disputes that path.

Every Major finding is about the `--remind` half or about the document descending into implementation detail in sections that should stay at feature altitude. The reminder folder carries the member grouping, the file naming, the safety rules, the overwrite contract, and the error handling. That is most of the design's complexity serving a convenience whose demand is asserted in Goals rather than shown in the Problem.

Both reviewers reached this independently: the cheapest useful version of this feature is the command alone. The design should either split `--remind` into a later change or justify it and then give it a defined output contract.

## Findings

Severity reflects the reviewers' ratings. Duplicate findings raised by both reviewers are merged, with both sources listed.

| ID | Severity | Area | Finding | Raised by |
|----|----------|------|---------|-----------|
| M1 | Major | Scope | `--remind` adds a second deliverable that carries nearly all the design's complexity for a convenience the Problem section does not evidence. | Zoom Out |
| M2 | Major | Output contract | "Existing reminder files are overwritten so the folder always reflects the current state" is false as specified, and the behavior is destructive by default. | Zoom Out, Inventive Catalyst |
| M3 | Major | File naming | Using the member display name as the filename is unsafe and the `/`-only rejection is an incomplete deny-list. | Zoom Out, Inventive Catalyst |
| M4 | Major | CLI surface | `--today` is a testability flag that becomes a permanent public option with no stated user need. | Zoom Out, Inventive Catalyst |
| M5 | Major | Altitude | "Detailed Implementation Plan" drops into helper signatures, field names, error-message wording, and a test matrix. | Zoom Out |
| N1 | Nit | Module layout | A new `overdue.py` adds a layer to a two-module codebase where the query belongs with `store`. | Zoom Out |
| N2 | Nit | Date handling | The design does not say the `due` string is parsed into a date before comparison and arithmetic. | Zoom Out |
| N3 | Nit | Alternatives | The cheapest reuse option, `lendr list --overdue`, is never considered or rejected. | Zoom Out |
| N4 | Nit | Path contract | The `reminders/` base directory and whether it is created are unstated. | Zoom Out |
| N5 | Nit | Test assumptions | The repo has no `tests/` directory or test runner, so the test plan is a harness decision, not just a new file. | Zoom Out |

## Detail

### M1 — `--remind` is a second deliverable carrying the complexity

**Where:** lines 16–19, 41–43, 48; Goal at line 26.

The root problem at lines 9–12 is visibility: volunteers compare due dates by eye. The `overdue` command solves that completely. The `--remind` flag then adds member grouping, per-member filenames, name sanitization, overwrite and cleanup semantics, and an error contract. The Goal "A volunteer can produce reminder notes without retyping loan details" is an author assertion, not something the Problem section supports with evidence.

Two cheaper options exist and are not discussed. A volunteer can already redirect output (`lendr overdue > late.txt`). Alternatively the command could print blank-line-separated per-member blocks to stdout with no file I/O at all. Either removes roughly two-thirds of the moving parts and the entire filename-safety problem that M3 describes.

**Suggested direction:** ship the listing first. Add file output in a separate change when there is a concrete request for it, with its own output contract.

### M2 — The overwrite claim is false and the behavior is destructive

**Where:** lines 42–43.

The design says overwriting makes the folder reflect current state. It does not, for three reasons.

1. Only files for *currently* late members are rewritten. A member who returns a tool keeps a stale reminder file, so the volunteer can contact them again for a loan that is closed. The claim at line 43 is contradicted by the mechanism at lines 41–42.
2. A failure partway through the write loop leaves a mix of new and old files. Nothing defines recovery.
3. Any note a volunteer added to a reminder file is silently destroyed on the next run. The design never says who owns the `reminders/` directory.

The test plan at lines 70–71 does not cover stale-file removal or partial writes.

**Suggested direction (Inventive Catalyst):** treat the folder as a derived snapshot instead of mutable state. Validate inputs first, write the full set to a temporary directory, then swap it into place, or keep a manifest and delete entries that are no longer current. Put generated output under a distinct namespace such as `reminders/generated/` so cleanup cannot delete human-owned files, and stamp the generation date.

**Cost of that direction:** temporary disk use and cleanup; directory swap semantics differ across platforms and filesystems; deletion of stale entries can hit human files if the namespace is not strict; a manifest is state that can drift and needs recovery; concurrent runs need a lock or an explicit last-writer-wins rule.

**Simpler alternative:** one combined reminder file. Reconciliation then means replacing one file, and there are no stale per-member files to track.

### M3 — Member names as filenames are unsafe, and `/` rejection is not enough

**Where:** lines 41–43, 74–75.

`store.add` accepts the member name as an arbitrary string (`src/lendr/store.py:16`) with no validation. Using that string directly as a filename ties display identity to filesystem naming, which turns one design question into an open-ended validation problem.

Rejecting `/` at line 74 does not cover: `..` and `.`; empty or whitespace-only names; leading dots; backslashes, which are separators on Windows and can escape the folder; NUL bytes and other control characters; reserved device names; filename length limits; Unicode normalization differences; and case-only collisions on case-insensitive filesystems. Two distinct members can silently share one file. A single bad name can also abort the batch after earlier files were already written, which combines badly with M2.

**Suggested direction (Inventive Catalyst):** separate member identity from the storage key. Derive a filename-safe key with a slug plus collision suffix, or a stable hash, and keep a manifest mapping keys to display names. Validate and normalize at the input boundary before any write.

**Cost of that direction:** slugs are less readable; collisions need handling; the manifest is extra state that must be updated atomically and can drift; a combined file loses the per-member print-and-paste convenience. Note that key generation still cannot separate two members with the same display name, because the data model has no member identifier. That limitation stays unless the storage format changes, and changing it is a Non-Goal at line 33.

### M4 — `--today` is test scaffolding in the public CLI

**Where:** lines 51–52; repeated at lines 64–65.

The stated reason is repeatable tests. The plan already isolates the date into `late_loans(rows, today)` (line 64), which is directly testable with an injected date. The CLI can call `datetime.date.today()` exactly as `cli.py:20` already does. The flag therefore buys nothing the function boundary does not already provide, and it adds a permanent option, help text, README surface, and format validation (bad strings, future dates, timezone questions).

Inventive Catalyst adds a second problem: if the flag is kept as a real "as of" feature, a volunteer can generate reminders as of an arbitrary date, and neither stdout nor the files record which date was used. Stale notes would look current.

**Suggested direction:** drop the flag and test `late_loans` directly. If CLI-level coverage of the date is wanted, patch the clock in the test. If `--today` survives as a genuine feature, document it as "as of" and stamp that date into the output.

### M5 — "Detailed Implementation Plan" is an altitude drop

**Where:** lines 62–75.

This section descends below design altitude. It names helper functions with parameter lists (`late_loans(rows, today)`, `write_reminders(rows, folder)`), fixes a return field (`days_late` integer), quotes the wording of an error message, enumerates specific test cases, and gives per-file edit instructions. The Technical Plan at lines 35–52 already states the data flow and component boundaries, so this section repeats it at code level.

The "weeds" pattern matters here beyond style. Committing to `write_reminders(rows, folder)` as the boundary is what makes M2 and M3 hard to fix: the folder is already assumed to exist and be mutable. Keep the interface-level statement — "a pure selection function the CLI calls, covered by unit tests for not-late, returned, and multi-loan cases" — and drop the signatures, the field name, and the test matrix.

### N1 — A new `overdue.py` is more layering than the codebase has

**Where:** lines 64–69.

The project has two modules with a clean split: `store` reads and queries loans, `cli` parses arguments and prints. "Which open loans are past due" is a query concern. It fits as a `store` variant (for example an optional `due_before` filter on `open_loans`) or as a filter in the CLI, matching the existing shape. A third module for two functions adds a layer and a second place where logic that must track `store.open_loans()` can drift.

### N2 — Date parsing is unspecified

**Where:** lines 37–39, 51.

The design keeps rows "whose `due` date is before today" but never says the ISO string is parsed with `datetime.date.fromisoformat`. String comparison happens to work on uniform ISO dates and fails silently on a malformed or differently formatted value. `days_late` arithmetic needs real date objects anyway. One sentence naming the parse step, consistent with the `isoformat()` convention at `cli.py:21`, removes the ambiguity.

### N3 — Alternatives omits the cheapest reuse path

**Where:** lines 54–60.

The section rejects changing `list` output, reasonably, because a volunteer's script counts loans. It rejects sending email. It never considers a non-breaking addition such as `lendr list --overdue`, which would reuse `open_loans()` and the existing print loop with one filter and no new command or module. That may be the wrong call, but the document should record why the option with the smallest data-flow change was dismissed.

### N4 — The `reminders/` base directory is unstated

**Where:** line 42.

`store.PATH` is the CWD-relative `pathlib.Path("loans.json")` (`src/lendr/store.py:5`), while the README says loans live "next to the program". The design does not say whether `reminders/` is relative to the current directory or to the program, and it does not say whether the folder is created when missing. The file feature needs that base and creation behavior stated.

### N5 — The test plan assumes a harness the repo does not have

**Where:** lines 68–72.

The project contains `src/lendr/store.py`, `src/lendr/cli.py`, docs, and `loans.json` behavior. There is no `tests/` directory, packaging config, or dependency manifest. `tests/test_overdue.py` is therefore a harness decision — runner, layout, and how tests import `lendr` — not a routine new file. State that assumption so it is a deliberate choice.

## What survived scrutiny

- The Problem section (lines 7–12) is concrete and gives enough context to judge the design. Context sufficiency passes.
- The reuse claim at line 37 is correct. `store.open_loans()` exists and returns open rows; no duplicate query is proposed.
- The Non-Goals are defensible and grounded in the README: no mail account on the library laptop, and no storage-format change. Both reviewers declined to flag them.
- The date-injection idea at the function level is sound even though the CLI flag built on it is not (M4).
