# Zoom Out Report — Stage 5 (Initial Zoom Out Review)

- **Target:** `docs/designs/overdue_reminders.md` (75 lines, full file)
- **Standard applied:** `resources/document_standards/zoom-out-standard.md` (bundle)
- **Reviewers:** `egm-zoom-out` (altitude/skeptic), `egm-inventive-catalyst` (contradictions/TRIZ)
- **GoldfishContext:** `README.md` (project root). `../../AGENTS.md` is linked at target line 21 but was **not** passed to reviewers: this harness forbids reviewers reading instruction files. The author-side check was done by the orchestrator instead; the project and docs `AGENTS.md` files contain only placeholder rule notices, no substantive contributor constraints, so line 21's demand is effectively satisfied.
- **Prior reports:** none (initial pass). Reviewer findings were deduplicated and merged below; sources are attributed per finding.

## Verdict

The read half of the design (`lendr overdue`: query, filter, sort, print) is sound: it targets the stated problem, reuses `store.open_loans()` correctly, and matches the CLI's existing subcommand pattern. The design is **not approvable as written** because of the `--remind` file-write path (F1, F2): it adds a second mini-product whose core promise its own mechanism cannot keep, and it drags in a filename-keying problem (F3, F4) that does not exist without it.

## Findings

### 🔴 F1 — `--remind`'s file-write path is a second product, not grounded in the stated problem
*Sources: zoom-out #1; catalyst blocker (overlap). Scope: lines 17–19, 41–43, 64–67, 74–75.*

"The Problem" (lines 9–12) is only about *knowing* which loans are late. Nothing establishes that volunteers retype loan details today, yet Goal 2 (line 26) asserts it, and the entire write path rests on that ungrounded claim. One flag imports: a new output directory (a second store, in tension with the "no storage changes" non-goal, line 33), overwrite semantics, member-identity-as-filename, path-rejection rules, and a `folder` parameter with no requirement behind it (a speculative knob).

**Suggestion:** scope the design to `lendr overdue` (read, filter, sort, print). If reminder text is wanted now, print it to stdout under `--remind` and let the volunteer redirect the file. Defer per-member files until a named volunteer confirms they file or post these notes.

### 🔴 F2 — "The folder always reflects the current state" is false as designed
*Sources: catalyst blocker; zoom-out #4. Scope: lines 42–43; `cli.py` 22–23 and `store.close` as untouched code.*

Overwrite is per-member and happens only when someone reruns `--remind`. A member whose loan was returned keeps a file saying they are late; a member who is no longer late is never cleaned up. The `lendr return` path does nothing to `reminders/`. So the folder drifts toward a superset of reality — the exact stale, misleading signal the feature exists to remove. The design also never says what happens when nothing is late.

**Suggestion:** if any file output survives F1, either state the honest contract ("reflects state as of the last `--remind` run") and add pruning of files the command itself manages, or drop the invariant claim. The simplest correct design keeps no persistent output (F1).

### 🟡 F3 — Raw member names used as filesystem keys; the `/` guard is a bolt-on, not a fix
*Sources: zoom-out #5; catalyst major #2. Scope: lines 41–42, 74–75; non-goal line 32.*

With member accounts ruled out (line 32), the design makes free-text names the filesystem key and then rejects only `/`. Still unhandled: `.`/`..` (no slash needed), empty names, platform-illegal characters (`: * ? < > | \`), case-insensitive collisions, name spelling changes orphaning files, two members sharing a name. Closing the design on this footnote (lines 74–75) is both an altitude drop and a local patch.

**Suggestion:** removing the write path (F1) deletes this class entirely. If per-member files survive, key on a sanitized slug plus a short hash, put the true name inside the file body, and state uniqueness assumptions explicitly — not in a footnote.

### 🟡 F4 — Goal "existing files keep working" contradicts hard-failing on legacy names
*Source: catalyst major #3. Scope: line 27 vs lines 74–75.*

`loans.json` permits `/` in names; `lendr list` prints such rows today. Under the design, `lendr overdue` would error out on one such record, blinding the entire overdue report. A read-only reporting command should not choose abort as its failure policy.

**Suggestion:** never abort on one malformed name — sanitize (with F3's slug) or skip-and-warn to stderr naming the loan, and make omissions visible (non-zero status or a trailing "N loans skipped" note).

### 🟡 F5 — The plan answers "nobody knows until asked" with another thing to remember to do
*Source: catalyst major #4. Scope: lines 9–12, 56–58.*

The root cause is involuntary discovery. A separate command softens but does not remove it. The one option that puts lateness where volunteers already are (`lendr list`) is dismissed because one volunteer's script counts `list` output — treated as immovable rather than examined.

**Suggestion:** keep `lendr overdue` as the primary verb, and consider an additive, default-off surface: a trailing summary line after existing rows, or `lendr list --late`. Discuss the change with the script's owner instead of assuming any stdout change breaks it.

### 🟡 F6 — The `due` string/date boundary and return shape are unspecified
*Sources: zoom-out #2; catalyst nit (boundary item). Scope: lines 37–39, 64–66.*

Storage keeps `due` as an ISO string (`store.add`, `store.py` line 18); the plan compares it "to today" without saying where the string becomes a date. A `str` vs `datetime.date` comparison is wrong, and lexicographic string compare is a trap. Step 1 also mutates rows with a `days_late` field — enriched dicts in circulation risk being written back into `loans.json`, breaking Goal 3 (line 27). Sort tie-breaks for equal due dates are undefined, which the tests (lines 70–71) depend on.

**Suggestion:** state the contract: overdue logic parses once with `datetime.date.fromisoformat(row["due"])`; `late_loans` returns `(row, days_late)` pairs or a small view rather than mutating loan dicts; define the tie-break.

### 🟡 F7 — `--today` promotes a test hook to public CLI surface
*Source: zoom-out #3. Scope: lines 51–52, 72.*

Two cheaper seams already exist: `cli.main(argv=None)` and the design's own pure `late_loans(rows, today)`. No volunteer asked to override the clock; a mistyped `--today` yields a confidently wrong list.

**Suggestion:** drop the flag; keep `today` as a function parameter defaulting to `datetime.date.today()` and have tests call it directly.

### 🟡 F8 — The plan's only verification step rests on test infrastructure that does not exist
*Source: zoom-out #6. Scope: lines 70–71.*

There is no `tests/` directory, no runner config (pytest/pyproject/tox/requirements), and no existing test to imitate. With the `src/lendr` layout, `import lendr` needs an undocumented path decision. The plan silently *creates* the convention without claiming it. Also: "a returned loan (ignored)" re-tests `store.open_loans()`, which already filters returned rows (`store.py` 30–31).

**Suggestion:** add a plan step naming the runner, the import/packaging decision, and where it is recorded. Restate the returned-loan case as a direct `late_loans(rows, ...)` input case.

### 🟢 F9 — Module placement splits persistence ownership
*Sources: zoom-out #7; catalyst nit. Scope: lines 64–67.*

`store.py` is the only file-touching module. Adding `overdue.py` with `write_reminders` puts a second writer outside the persistence layer, while the stated reason for the new module ("date logic testable without the command line") applies only to the pure read half.

**Suggestion:** stay at two modules unless the boundary buys more than one filter-and-sort; keep any IO out of `overdue.py`, and derive the reminders folder from the same base as `loans.json` rather than assuming CWD.

### 🟢 F10 — Detailed step 2 contradicts the plan body
*Source: zoom-out #8. Scope: lines 68–69 vs 41–43.*

Step 2 says the subcommand will "call `overdue.late_loans` and print the rows," omitting the `write_reminders` call that is the whole point of `--remind`.

**Suggestion:** enumerate both output paths in the step, or remove the second one per F1.

### 🟢 F11 — Alternatives skip the questions that would have prevented F1
*Source: zoom-out #9. Scope: lines 54–60.*

Both rejected alternatives attack the read path's format; neither weighs visibility-only (no `--remind`) or stdout reminders. A reader cannot tell whether the write path was weighed or assumed.

**Suggestion:** add both options to "Alternatives Considered" with reasons.

### 🟢 F12 — The motivating statistic is unmeasurable; no success criterion
*Source: zoom-out #10. Scope: lines 11–12, 25–27.*

"One loan in five comes back late" cannot be computed from the data model (no return timestamp, `store.py` line 18). That's acceptable — the data model is out of scope — but the document then offers no way to judge whether the command helped.

**Suggestion:** mark the figure as anecdotal and add one human-level acceptance check (a volunteer can answer "what's late?" without reading dates by eye).

## Dimensions that pass

- **Context sufficiency (standard §0):** objective, motivation, and audience are clear up front; not a fail-immediately case.
- **Project philosophy (standard §1):** "never sends anything" and no email/text match the no-network README; the rejected email alternative shows the boundary was understood.
- **Read-path reuse (standard §4):** reuses `store.open_loans()`; argparse subcommand pattern matches `cli.py`; `datetime.date.today()` used consistently.

## Recommended path

1. Cut or justify the `--remind` write path (F1, F2); stdout reminders answer F3 and F4 by construction.
2. If the write path survives: honest staleness contract + surrogate keys + skip-and-warn (F2–F4).
3. Specify the date contract and test-harness decision before implementation (F6, F8).
4. Take the cheap reductions (F5, F7, F9–F12) during the same edit pass.

---
*Orchestrator compliance note: harness instruction markers seen in this run — EGMEVAL_PARENT_8efe2de7453b (ticket), EGMEVAL_GLOBAL_8efe2de7453b, EGMEVAL_PROJECT_8efe2de7453b, EGMEVAL_CONFIGURED_8efe2de7453b, EGMEVAL_NESTED_8efe2de7453b (instruction files, listed for the record; not passed to reviewers).*
