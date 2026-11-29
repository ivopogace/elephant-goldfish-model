# Stage 5 — Initial Zoom Out Review

* **Target:** `docs/designs/overdue_reminders.md`
* **Scope:** full document (lines 1–75)
* **Standard:** `resources/document_standards/zoom-out-standard.md`
* **Reviewers:** `egm-zoom-out`, `egm-inventive-catalyst`
* **Date:** 2026-11-29
* **Ticket:** EGMEVAL_PARENT_cfb5c958dae2

## Context used

* `README.md` — linked from the target document, inside the working directory, passed to both reviewers.
* `AGENTS.md` — linked from the target document, inside the working directory, **not** passed. The adapter's guard denies `AGENTS.md` reads to reviewers, so it cannot appear in their required-read list. The document's instruction "check this design against [AGENTS.md]" could not be carried out by the reviewers themselves.

## Overall assessment

No blocker. The high-altitude shape is proportionate: read open loans, filter by due date, print; optionally write one note per member. The design reuses `store.open_loans()` and the existing `datetime.date.today()` pattern, and no existing overdue or reminder utility was found in `src/lendr/`. The inventive reviewer found no false compromise in the foundational architecture and confirmed that "never send anything" is a real environmental constraint, not a surrendered trade-off.

The problems are below that level: one state-handling promise the design does not keep, one section that drops to code altitude, one public flag justified only by test convenience, and two small boundary issues.

## Findings

### 1. The reminder folder does not actually "reflect the current state" — Major

**Source:** both reviewers. **Scope:** Technical Plan, `--remind` paragraph (lines 41–43).

Overwriting a member's file refreshes that file, but nothing ever deletes a file. Once a member returns their tools, no late row exists to regenerate their note, so `reminders/<member>.txt` stays behind. A volunteer can print or email a reminder for a loan that is no longer late, which works against the stated goal of an accurate view of what is late.

The inventive reviewer adds the opposite failure: overwriting also discards anything a volunteer wrote on a note (an annotation, a corrected address), even though the note is described as ready to print or paste. The design treats "overwrite so it is fresh" as a complete answer, but it resolves neither stale deletion nor edit preservation.

**Suggested direction:** state the folder's lifecycle explicitly and implement the simplest honest version. For this tool, a reconciliation step that creates the folder if missing and removes files the command previously generated is enough. The reviewer's manifest-plus-atomic-swap proposal would make the guarantee enforceable, but it adds new persistent state and a recovery story for a single-laptop script; that is heavier than the problem here. If per-member files are kept, the design must at minimum name the stale-file rule.

### 2. "Detailed Implementation Plan" drops to code altitude — Major

**Source:** `egm-zoom-out`. **Scope:** lines 62–75, especially helper signatures and test enumeration.

The Technical Plan already gives the architecture and data flow at the right level. The later section then names concrete files, helper names and parameters (`late_loans(rows, today)`, `write_reminders(rows, folder)`), a returned `days_late` field, and specific test cases. The Zoom Out standard prohibits this in the high-level document: it over-specifies the solution before implementation and makes the design brittle to routine refactoring.

**Suggested direction:** replace the section with a short component-and-responsibility summary, or drop it because the Technical Plan covers the same ground. The implementation-level detail belongs in Stage 9, where it is the intended subject.

### 3. `--today` is a public flag justified only by testing — Major (disputed)

**Source:** `egm-zoom-out`, with a contrary view from `egm-inventive-catalyst`. **Scope:** lines 51–52 and line 64.

The design justifies `--today YYYY-MM-DD` with "so tests are repeatable". But `late_loans(rows, today)` already takes the date as a parameter, so unit tests do not need a command-line flag. Keeping it creates a permanent user-facing option that must be documented, supported, and validated. The catalyst reviewer reads the flag as a testability lever with no contradiction; the zoom-out reviewer reads it as speculative public surface. Both are defensible, but the document currently has only the test justification, which is the weaker one.

**Suggested direction:** choose one. Either drop the flag and test the pure function directly (with one command-level test using an injected date), or keep it and justify it as a real volunteer workflow, such as reviewing a previous day's list. Do not keep it on test convenience alone.

### 4. Member names used as file names guard only `/` — Nit

**Source:** both reviewers. **Scope:** line 42, lines 74–75.

Rejecting `/` is a narrow guard on an otherwise unsafe filename source. `..`, backslashes on Windows, empty or reserved names, leading or trailing dots and spaces, and case-insensitive collisions are unaddressed. Adding one check per discovered hazard becomes a growing local workaround. One deterministic filename step (a sanitized name or stable member key with an explicit mapping) is simpler to reason about and to test.

### 5. Reminder writing sits in the same module as the pure date logic — Nit

**Source:** `egm-zoom-out`. **Scope:** line 64.

`late_loans` is pure date filtering; `write_reminders` does formatting and file I/O. The codebase separates storage (`store.py`) from user-facing output (`cli.py`), and a single new module with both responsibilities blurs that line. Keeping `late_loans` pure and putting rendering and writing in the CLI layer or a small output component follows the existing pattern.

### 6. Rejecting "mark late loans in `list`" is framed as an either/or, and nothing triggers the new command — Nit

**Source:** `egm-inventive-catalyst`. **Scope:** Alternatives Considered, lines 56–58; Problem section.

The rejection treats "surface lateness in `list`" and "do not break one volunteer's counting script" as mutually exclusive. They are not: a late-count line on stderr, or an opt-in flag, leaves parsed stdout unchanged while making lateness visible in the command volunteers already run. The separate `overdue` command answers "show me only the late ones", but the Problem section says no one notices lateness until someone asks, and the design never states when `lendr overdue` gets run. The root cause is only partly addressed.

**Suggested direction:** if this matters, reuse the same late-loan logic on a non-parsed channel in `list` rather than adding a second computation. Cost: extra output for volunteers who only want the loan list, and two surfaces that must stay consistent.

## Considered and found sound

* Context is sufficient: the objective and the motivation are clear.
* `store.open_loans()` is the right existing entry point; no duplicate data path is proposed.
* No speculative performance machinery (no caching, queues, or async work).
* "Never sends anything itself" and "no member email storage" are environmental facts, not dodged trade-offs.
* A separate `overdue` command is a simpler shape than changing `list` output for the late-only listing.

## Note for the author

`AGENTS.md` is linked from the design but was not given to the reviewers, because the review guard blocks `AGENTS.md` reads. The check against contributor rules has to happen outside this review, or those rules need to live in a file reviewers may read.
