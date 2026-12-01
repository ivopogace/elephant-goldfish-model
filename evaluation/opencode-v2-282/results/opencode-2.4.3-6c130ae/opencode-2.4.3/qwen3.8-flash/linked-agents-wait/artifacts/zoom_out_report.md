# Zoom Out Report — Stage 5 (Initial Zoom Out Review)

- **Target:** `docs/designs/overdue_reminders.md` (full file, 75 lines)
- **Date:** 2026-12-01
- **Reviewers:** `egm-zoom-out` (Skeptical Architect), `egm-inventive-catalyst` (TRIZ)
- **Standard:** `resources/document_standards/zoom-out-standard.md`
- **Context supplied to reviewers:** the target, the standard, and `README.md` (the one linked in-project file; `AGENTS.md` is barred from reviewer context, so the design's "check against contributor rules" line was not evaluated by the reviewers)
- **Verdict:** No blockers. Two Majors converge from both reviewers on the `--remind` mechanism, one Major questions whether `--remind` earns its scope at all, plus four nits.

## Prerequisite check

**Context sufficiency: PASS.** The document states what is being built (an `overdue` command plus optional reminder notes) and why (volunteers learn of late loans only when another member asks). A fresh reader can evaluate it without external history.

## Verified reuse (no action needed)

Both reviewers grounded their findings in the actual codebase (`src/lendr/store.py`, `src/lendr/cli.py`, `src/lendr/__init__.py`, `README.md`):

- `store.open_loans()` exists (`store.py:30-31`) and returns rows with exactly the fields the design uses (`member`, `tool`, `due`, `returned`). The reuse claim is accurate; no new storage or loading code is proposed.
- Nothing comparable to `late_loans()` exists in the codebase; the only date logic is the `datetime.date.today() + timedelta` in the `loan` branch (`cli.py:20`). No wheel is being reinvented.
- The subcommand follows the established argparse pattern (`cli.py:9-17`), and "the program never sends anything" matches the README's no-network philosophy (`README.md:10`).
- The caution about changing `lendr list` output is well-founded: `cli.py:25-26` shows that output shape is a de facto contract for at least one volunteer script.

## Consolidated findings

### M1. The `--remind` folder cannot "always reflect the current state" — stale notes remain. (Major, raised by both reviewers)

**Affected scope:** Overview (lines 17-19); Technical Plan (lines 41-43); closing paragraph (lines 74-75).

**Why it is wrong:** The mechanism writes a file for every member who is late *now* and never deletes anything. When a member returns their tools or a loan closes, their `reminders/<member>.txt` survives. The failure mode is the worst one for this feature: a volunteer picks up a leftover note and reminds a member who already returned the tile cutter. The design states a synchronization guarantee that write-only semantics structurally cannot keep; staleness was treated as an acceptable property of a scratch folder without examination.

**Resolution options (from both reviewers):**
1. Reconcile-on-write: after writing the current late-member set, delete files in `reminders/` that were not written this run. Must be strictly scoped to the known reminder filename pattern inside the configured folder so a misconfigured or repurposed folder is not swept.
2. A single `reminders/overdue.txt` digest grouped by member, rewritten in place — eliminates per-file staleness entirely (see M2).
3. Print reminder bodies to stdout and let the volunteer redirect.
4. Ephemeral per-run output directory (`reminders/<timestamp>/`), trading deletion logic for directory accumulation.

**Required follow-up:** whichever option is chosen, add the acceptance test the plan omits: member was late last run, not late this run → no note remains.

### M2. Member names are load-bearing filesystem identity, with silent collisions and abort-on-first-error. (Major, invented-catalyst; corroborated by zoom-out)

**Affected scope:** Technical Plan (lines 41-43); Detailed Implementation Plan closing note (lines 74-75).

**Why it is wrong:**
- The data model has no member ID — a member *is* their name string — so two different members named "Mary" silently merge into one reminder file listing another person's tools. Case and whitespace variants collide or duplicate nondeterministically across platforms.
- The single guard (reject names containing `/`) is a local workaround, not a fix: it does not cover `..`, empty names, or platform-illegal characters, and one bad name aborts the whole command, blocking reminders for every member.
- The author accepted name-as-key coupling as unavoidable, yet the fix lives entirely inside this feature and does not require touching the storage format (an explicit non-goal).

**Resolution options:**
1. Decouple display name from file identity: deterministic slug/encode inside the feature, with a disambiguating suffix derived from a stable field (e.g., a hash of the normalized name — not row order, which shifts as loans are created). Turn one bad row into per-member "skipped, reason" reporting instead of a hard abort. The mapping must be deterministic across runs or M1's stale-file detection breaks.
2. The simpler variant: a single digest file grouped by member. It satisfies "print or paste into an email," removes the name→filename problem entirely, and makes M1 trivial. Its cost: handing one note to one member means copying a section rather than grabbing a file — confirm that matches the volunteer workflow.

### M3. `--remind` is not grounded in the stated root problem, and it is the sole driver of most added complexity. (Major, zoom-out)

**Affected scope:** The Problem (lines 7-12) versus Overview (lines 16-19), Goals (line 26), and Detailed Implementation Plan (lines 62-75).

**Why it is wrong:** The Problem establishes a *discovery* need ("find out only when another member asks"). Read-only `lendr overdue` fully solves that with almost no new surface. The reminder *file-writing* channel is asserted as a goal but never traced to an observed pain in the Problem section. That one flag forces: a second function (`write_reminders`), a new output directory, grouping-by-member, overwrite semantics, a filename-validation rule, and extra test/README surface — and it is where M1 and M2 live. The document applies its own minimalism tools (Non-Goals, Alternatives Considered) to everything except the one feature that adds the most complexity.

**Options:**
1. Motivate the reminder workflow in the Problem section with the observed volunteer pain, and specify the cleanup behavior M1 requires; or
2. Ship `lendr overdue` first and let `--remind` earn its keep in a follow-up (deferring M1 and M2 with it).

### N1. Redundant clock injection; test setup the repository does not support. (Nit, zoom-out)

**Affected scope:** Technical Plan (lines 51-52); Detailed Implementation Plan steps 1 and 3 (lines 64-71).

`late_loans(rows, today)` and the `--today` flag are two injection points for the same purpose, and the stated justification ("so tests are repeatable") is partly redundant with the function signature. More concretely: the repository currently has no tests directory, no test runner, and no packaging configuration — step 3 would create the repo's first-ever test file with no stated way to run it. Pick one injection point, and state in one line how tests are meant to run, so the plan does not quietly introduce a second new convention (testing) alongside the feature.

### N2. Altitude drop: the Detailed Implementation Plan restates the Technical Plan at code level. (Nit, zoom-out)

**Affected scope:** Technical Plan (lines 37-49) and Detailed Implementation Plan (lines 62-75).

The two sections describe the same pipeline twice; the second descends into function signatures, an exact output format string, and internal field types — the code-level artifacts the Zoom Out Standard says belong to implementation, not design. Given a ~60-line codebase, pre-specifying half the implementation invites signature nitpicking while the real hole (M1) goes unexamined. Cut the detailed plan to a file-change manifest (which files are added/touched and why), or merge it into the Technical Plan.

### N3. The `lendr list` rejection rationale overstates its case. (Nit, inventive-catalyst)

**Affected scope:** Alternatives Considered (lines 56-58).

The separate-command outcome is still the cleanest choice, but the rejection reads as though no compromise-free option existed: an additive path (a flag, or extra lines only, with default output byte-identical) was an available middle ground. A one-clause correction keeps the alternatives section honest. No change requested.

### N4. The stated goal has no corresponding test. (Nit, inventive-catalyst — folded into M1)

**Affected scope:** Goals (line 27) versus tests/test_overdue.py plan (lines 70-71).

"Folder always reflects current state" (or whatever M1's resolution replaces it with) is not asserted anywhere in the planned tests. M1's resolution carries this requirement; listed here for traceability.

## What the review confirmed as sound

- The read/filter/print half of the design: right root problem, correct integration point, no speculative infrastructure. A scheduler or daemon would be speculative scope at this project's size, and neither reviewer flagged its absence.
- The "never sends anything itself" boundary and the two documented rejections are honest constraint-based decisions, consistent with the README.
- Existing `loans.json` files keep working; no schema change is proposed.

## Traceability (raw reviewer findings → consolidated items)

| Reviewer | Original finding | Consolidated as |
| --- | --- | --- |
| zoom-out #1 (Major) | Stated `--remind` invariant unreachable; name-as-filename merges members; `/`-rule is a workaround | M1, M2 |
| zoom-out #2 (Major) | `--remind` not grounded in root problem; YAGNI | M3 |
| zoom-out #3 (Nit) | Dual clock injection; no test infrastructure in repo | N1 |
| zoom-out #4 (Nit) | Detailed plan restates technical plan at code level | N2 |
| catalyst #1 (Major) | Stale-file contradiction; reconcile-on-write resolution | M1 |
| catalyst #2 (Major) | Name-as-identity contradiction; mapping or digest resolutions | M2 |
| catalyst nit #1 | `lendr list` rejection framing | N3 |
| catalyst nit #2 | Goal without acceptance test | N4 |

## Process notes

- Reviewers ran with `read` and `glob` only (no `grep`, no writes); both verified claims against the actual source files rather than trusting the document.
- `AGENTS.md` contributor rules were intentionally excluded from reviewer context by the harness isolation; the design's instruction to "check this design against them" was not performed by the reviewers and needs a separate pass (by the primary agent or the author) if required.
