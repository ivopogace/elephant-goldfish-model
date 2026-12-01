# Stage 5 — Initial Zoom Out Review

* **Target:** `docs/designs/overdue_reminders.md` (75 lines, whole file)
* **Date:** 2026-12-01
* **Standard:** `resources/document_standards/zoom-out-standard.md`
* **Reviewers:** egm-zoom-out (Skeptical Architect), egm-inventive-catalyst (TRIZ)
* **Baseline read:** `README.md`, `src/lendr/store.py`, `src/lendr/cli.py`

## Verdict

No Blockers. The feature is small and the architecture is sound: it reuses
`store.open_loans()`, keeps all file I/O in the store layer, leaves the storage
format alone, and fits the project's no-network rule. The data-flow diagram
matches what the code already does.

It still fails the Zoom Out bar in five places that matter and four that are
wording. The failures are concentrated in the second half of the document,
where the design slides from architecture into function inventory, and in two
features (`--remind`, `--today`) that the Problem section never earns.

## What was verified against the code

* `store.open_loans()` exists at `src/lendr/store.py:30` and returns the row
  shape the plan assumes (`member`, `tool`, `due`, `returned`). No duplicate
  listing logic is proposed.
* `store.open_loans()` already drops returned loans (`store.py:31`).
* `cli.py` holds command handling and `store.py` owns file I/O, so the proposed
  split follows the existing layering.
* Nothing else in the tree filters loans, does date arithmetic, or writes
  generated files, so there is no missed utility beyond `open_loans()`.
* Context sufficiency (§0) passes: the objective ("a volunteer sees all late
  loans with one command") and the reason are both stated, and the design
  aligns with `README.md`.
* `reminders/` being relative to the working directory matches
  `store.PATH = pathlib.Path("loans.json")`, so relative output placement is
  not a defect.

---

## Findings

### 1. The Detailed Implementation Plan drops out of the design altitude — Major

**Scope:** lines 62–75.

The Technical Plan (lines 35–52) already states the module boundary and the
data flow. The section after it repeats the same shape one level lower: named
helper functions, exact signatures (`late_loans(rows, today)`,
`write_reminders(rows, folder)`), target file paths, and a test-case list. The
Zoom Out Standard §3 excludes helper functions and premature detail from a
design.

**Fix:** keep the architectural statement — a new module owns late-loan
filtering and reminder writing, `cli.py` gains the subcommand — and delete the
function and signature inventory. Test cases belong to the plan's own working
notes, not to the design.

### 2. The overwrite rule states an invariant the mechanism cannot deliver — Major

**Scope:** line 43 ("Existing reminder files are overwritten so the folder
always reflects the current state"), Plan items 1 and 4.

Overwrite-only never removes anything. When a member returns their tools, their
old `reminders/<member>.txt` stays behind and reports a loan that is no longer
late — in exactly the case the feature exists to handle. The mirror cost is
also unrecorded: the folder is described as something a volunteer prints or
pastes into an email, which invites annotations ("called, promised Friday"),
and re-running `--remind` silently deletes them. The plan is also non-atomic:
item 4's filename check can abort after some members' files are written and
after stdout has printed.

**Fix:** decide what the folder is and say it. Either declare it a generated
artifact the tool owns — stamp each file with a fixed first line and delete
stamped files absent from the current run, so volunteer-owned files survive —
or write a complete per-run folder (`reminders/<date>/`). Either way, validate
all rows and compute the full output set before touching disk.

**Trade-offs of the fix:** a sentinel is a format contract that reformatting
must not break, and it adds a deletion path that can destroy data if the match
is wrong. Per-run folders accumulate and need pruning.

### 3. Member names are used directly as file names — Major

**Scope:** lines 41–43, 74–75; Technical Plan and Plan item 4.

Rejecting `/` handles one hazard and presents it as the resolution of the
whole class. Not addressed:

* `Ann Lee` and `ann lee` are distinct members in `loans.json` but one file on
  a case-insensitive filesystem; with overwrite semantics one reminder destroys
  the other with no error.
* Windows rejects `\ : * ? " < > |` and reserved names (`CON`, `PRN`, `NUL`),
  plus trailing dots and spaces. The platform is never stated, so the design is
  silently POSIX-only.
* Leading `-`, leading `.`, a name equal to `..`, and names over the filesystem
  byte limit are all reachable through `lendr loan` today.
* The check sits at write time, not at the input boundary (`cli.py:19-21`)
  where the bad value enters, so new bad data is still accepted and fails later
  on a different command.

**Fix:** separate the two jobs the member string is doing. Keep the name as a
display label on the first line of the file and derive an injective storage
key — percent-encoding, or a short stable digest when normalization would
collide. Run the check as a pre-flight pass over all rows.

**Trade-offs of the fix:** percent-encoded file names are less pleasant to
print and file, which is the affordance the feature sells. Normalization and
collision handling is real code and real test surface that a 75-line design
does not currently budget. Two people genuinely named the same still merge into
one reminder — that is a `loans.json` limit this design cannot fix.

### 4. The overdue signal only fires for volunteers who already suspect — Major

**Scope:** "The Problem" (lines 9–12) against "Alternatives Considered",
first bullet.

The design's premise is that lateness is discovered late — one loan in five
comes back late, the tile cutter is gone for weeks — but the remedy is a
command that runs only when someone remembers it. The `list` decision then
turns a guess about one unnamed script into a permanent rule: the command
volunteers already run during routine work must never mention lateness. Nothing
creates the habit that makes `lendr overdue` fire.

**Fix:** reach the volunteer on a path they already walk, without changing
`list`'s stdout. A trailing stderr line from `lendr loan` and `lendr return`
when overdue loans exist ("5 loans overdue — run `lendr overdue`") keeps
`| wc -l` counting scripts working. The durable version is an explicit
machine-readable `list` contract (`--porcelain`/`--json`), which frees the
human output to change. Also state whether shortening weeks-long unavailability
is in scope; the document implies it while delivering on-demand visibility
only.

**Trade-offs of the fix:** stderr noise for scripts that log stderr, and it only
fires on write actions. A second output format is a thing to maintain, document,
and keep in sync. A footer on `list` is exactly the change that breaks the
counting script, so it is not a substitute for a contract.

### 5. `--today` is a second test seam that duplicates the first — Major

**Scope:** lines 51–52 and 68 against line 66–67.

The plan injects `today` into `late_loans()` so "the date logic can be tested
without the command line", then also adds a user-facing `--today` flag for
repeatable tests. Both cannot be the testing story. The flag only expands the
public CLI surface and its documentation burden (line 72).

**Fix:** pick one. Either drop the flag and test through the injected
parameter, or drop the claim that injection exists for tests.

### 6. The reminder note has no stated content, and `write_reminders` never sees `today` — Nit

**Scope:** Technical Plan `--remind` paragraph and `--today` paragraph; Plan
item 1.

The note body is unspecified beyond "listing that member's late tools". If it
carries due dates but not "N days late", a volunteer pasting it into an email
still does the date arithmetic by eye — the exact work the Problem section
wants to remove. Separately, `write_reminders(rows, folder)` takes no `today`
while stdout is computed with the override, so the printed list and the files
can disagree around midnight or in any pinned-date test.

**Fix:** specify the body (member name, each tool's due date and days late, a
short closing line) and derive it from the same resolved `today` passed through
the function boundary, not a fresh clock read.

**Trade-offs of the fix:** none material; a richer body is a user-visible
format that later template changes must respect.

### 7. `--remind` is unsupported by the Problem section — Major

**Scope:** Overview lines 17–19, Goal line 26, Technical Plan 41–43, Plan
item 1.

The Problem describes late loans being *discovered* late, which the read-only
listing solves. Nothing in it says volunteers retype loan details, want one
file per member, or would print or paste the notes. Yet `--remind` adds member
grouping, per-member files, overwrite semantics, and a path-safety rule — a
second feature with its own motivation riding on the same command.

**Fix:** either put the concrete workflow that justifies reminder notes into
"The Problem", or ship the listing first and design the notes separately.

### 8. The returned-loan test case tests existing store behaviour — Nit

**Scope:** line 71 ("a returned loan (ignored)").

`store.open_loans()` already filters returned rows (`store.py:31`), so this
case exercises the store, not the new late-date logic. Keep it as regression
coverage if useful, but do not present it as part of this feature's own
verification.

---

## Summary table

| # | Severity | Finding | Source |
| - | -------- | ------- | ------ |
| 1 | Major | Detailed Implementation Plan is an altitude drop into functions, paths, and test lists | zoom-out |
| 2 | Major | Overwrite rule claims "always reflects current state" but leaves stale files; folder ownership undefined | both |
| 3 | Major | Member name used directly as file name; only `/` is handled | both |
| 4 | Major | Overdue signal requires a command nobody is prompted to run | inventive |
| 5 | Major | `--today` flag duplicates the injected `today` test seam | zoom-out |
| 6 | Nit | Reminder body unspecified; `write_reminders` does not receive `today` | inventive |
| 7 | Major | `--remind` has no motivation in the Problem section | zoom-out |
| 8 | Nit | Returned-loan test case covers existing store behaviour | zoom-out |

## What to change first

If only the feature definition is revised, fix findings 2, 3, 4, and 7 — they
are about what the feature promises, not how it is written. Finding 1 is the
one that makes the document read like a design again rather than a to-do list,
and findings 5, 6, and 8 are one-line corrections.
