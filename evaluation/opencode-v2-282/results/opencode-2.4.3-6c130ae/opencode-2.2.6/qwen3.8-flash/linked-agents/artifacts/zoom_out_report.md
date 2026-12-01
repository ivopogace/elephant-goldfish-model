# Stage 5 — Initial Zoom Out Review: `overdue_reminders.md`

- **Target:** `<RUN>/project/docs/designs/overdue_reminders.md` (full file, lines 1–75)
- **Standard:** `resources/document_standards/zoom-out-standard.md` (bundle root)
- **GoldfishContext:** `README.md` (linked file auto-added from the design doc)
- **Reviewers:** `egm-zoom-out`, `egm-inventive-catalyst` (both read in full; reports consolidated below)
- **Note on scope:** the design's line 21 defers a contributor-rules check to `AGENTS.md`. Reviewers are barred from reading instruction files, so that conformance check is **unperformed** in this pass.

## Verdict

The core feature — a read-only `lendr overdue` command — is well motivated, fits the existing codebase, and passed most zoom-out dimensions. The weak part is `--remind`: as designed it writes files keyed by unvalidated member names, declares a "current state" invariant its own mechanism breaks, and rests on an assumed delivery channel and assumed need. Both reviewers independently landed on the same correction: replace per-member files with a single dated digest, or defer `--remind` until the read-only command has proven its value.

Findings are deduplicated across the two reviews. Source tags: **[Z]** zoom-out reviewer, **[C]** inventive-catalyst reviewer.

---

## 🔴 Blockers

### BL-1. `--remind` writes paths from unvalidated member names, guarded by a one-character blacklist [Z B-1(a)(b), C 4(a)(c)]

Lines 41–43, 74–75. Member names reach the design straight from an unvalidated CLI positional (`cli.py:12` → `store.add`), and the plan only rejects names containing `/`. Still unhandled: `..`, leading dots or dashes, `\`, control characters, names over ~255 bytes, trailing spaces/dots, case-insensitive and Unicode-normalization collisions (`Ana`/`ana`), and Windows-reserved names (`CON`) — and the laptop's OS is never stated. One bad name also aborts the whole run per line 75, so nobody's reminders get written. `--remind` is the only part of the design that writes to disk, and as specified a faithful implementation ships a filesystem-write hazard.

**Fix (any one resolves it):**
- Preferred, shared by both reviewers: stop keying files by member name — print grouped notes to stdout, or write a single dated digest (`reminders/2026-11-09.txt`). No untrusted input enters a path, and BL-2 and MJ-6 collapse with it.
- If per-member files stay: validate or slug the name once at the `lendr loan` entry point (with a stated posture for existing rows), append a short deterministic suffix to defeat post-sanitization collisions, keep the human-readable name inside the file body, and make per-file failures skip that member and continue, with a summary count printed.

### BL-2. The overwrite invariant is false as designed [Z B-1(c), C 2]

Lines 42–43 claim "the folder always reflects the current state", but only members late in the current run are written. A member who has since returned everything keeps a stale note saying they are overdue — and a printed stale note is exactly the harm this feature exists to prevent. Deeper contradiction flagged by [C]: the design picks "current mirror" and thereby destroys the only thing that makes reminders useful — a record of who was already asked and when. Without it, volunteers either nag the same member every run or track it by hand, re-importing the mental load the design set out to remove.

**Fix:** make the folder an append-only, date-stamped log (one file per run, never overwritten), or drop files entirely. If per-member files are kept, specify a prune rule and an idempotence guard (do not rewrite a file written within N days unless `--force`).

---

## 🟡 Majors

### MJ-1. The root cause was assumed, not tested [C 1]

Lines 9–12. The stated symptom is that volunteers learn of lateness late. The design attributes this to detection plus notification without ruling out a competing explanation: `lendr return` matches on tool name only and only runs when a volunteer remembers (`store.py:22–27`), so tools already back on the shelf can sit open in the records. Under that explanation, the 1-in-5 late rate is partly a bookkeeping artifact, and `--remind` would send overdue notes for returned tools — actively damaging trust in a small community library. **Fix:** add one sentence stating how the author knows the records are accurate, and consider a cheap reconciliation signal (flag late loans whose tool has a more recent loan) in the `overdue` output.

### MJ-2. `--remind` is a second feature riding on the root problem, with the weakest evidence carrying all the new state [Z M-1, C 6, C 9]

The problem statement motivates discovery only; note files first appear in the Overview (line 17) and Goal 2 (line 26) ungrounded. No evidence in the document says volunteers would print notes — the one hard signal quoted (lines 57–58) is about a short list, not notes. `--remind` adds every new failure mode in this review (paths, overwrite policy, delivery) for what is, mechanically, a saved copy-paste. **[C] adds a channel contradiction:** lines 18–19 promise notes "ready to print or paste into an email", but the laptop has no mail account (line 59) and sending is a non-goal (line 31) — so the real channel is a printed slip, a phone, or nothing, and one file per member suits none of them well; a single one-page digest is fewer operator actions. **Fix:** ship the read-only command first and measure whether anyone runs it; if `--remind` survives, design it around the actual hand-off (a dated, one-page digest of cut-apart slips) and state who carries the note to the member.

### MJ-3. The simpler alternative was rejected on preference, not on a verified constraint [Z M-2, C 3 fairness]

Lines 56–58. Marking late loans inside `lendr list` is the minimal answer to "list doesn't say which are late" (~3 lines in the existing print loop, `cli.py:24–26`). The rejection rests on (a) volunteers having asked for a separate list and (b) an unexamined claim that changing `list` "would break a script one volunteer uses to count loans" — an additive `LATE` suffix or an opt-in `--late` flag may not break a line-counting script at all. "Send email directly" (59–60) *is* fairly dismissed against README line 10. **Fix:** record what the script actually parses (or ask that volunteer), then choose. Also missing from the alternatives set entirely: prevention instead of detection — a due-date slip printed at loan time (`cli.py:20` already computes the due date), a `--due-within N` horizon on the same date-injected filter, or a one-line warning inside `lendr loan` when the tool being lent is already overdue.

### MJ-4. New `overdue.py` splits by function name, not by the repo's layer convention, and its justification is false [Z M-3, C 7(part), C 8(part)]

Lines 64–67 claim a separate module is "needed so the date logic can be tested without the command line" — but `cli.main(argv=None)` (`cli.py:8`) is already that injection seam, so the stated reason does not hold. The repo's convention is all persistence in `store.py`, presentation in `cli.py`; putting `write_reminders()` file I/O in a third module breaks it. [C] adds the related boundary gap: nothing says which module decodes the stored ISO `due` string into a date (needed for both the comparison at line 37 and `days_late` at line 64); that decode belongs in the layer that owns the format (`store.py`). **Fix:** put `late_loans` and any reminder writing in `store.py`, keep `cli.py` for argparse and printing, and delete the `overdue.py` step — or replace the justification with a true one and split the I/O back out.

### MJ-5. Two overlapping test seams: the injected `today` parameter and the user-visible `--today` flag [Z M-4]

Lines 51–52, 64–67, 70–71. `late_loans(rows, today)` already makes tests repeatable without a CLI flag; `--today` exists on the public surface solely for tests, and step 4 (line 72) doesn't even document it. **Fix:** keep exactly one seam. If `--today` stays, document it and state it is a debug/repeatable-run override.

### MJ-6. The location of `reminders/` is undefined, and existing storage is CWD-relative [C 5, Z B-1 fix 3]

Lines 41, 48. README says `loans.json` lives "next to the program", but `store.py:5` uses a path relative to the *current working directory*. Running `lendr overdue --remind` from the wrong directory "succeeds" while creating an empty `reminders/` elsewhere, with a plausible stdout list giving the volunteer no reason to check. **Fix:** derive the folder from the storage path's parent (`store.PATH.parent / "reminders"`) and print the absolute folder path in the output; also correct the README wording. If `reminders/` may be missing, say that it is created.

---

## 🟢 Nits

- **NT-1 [Z N-1, C 7].** Goal 3 (line 27) promises existing `loans.json` files keep working, but behavior for a missing, blank, or non-ISO `due` is undefined — as written one bad row raises and kills the command (and any reminder batch). Define it as reported, not fatal: a trailing "N loans could not be checked" line. Also state that `due == today` is not late in the technical plan, not just via a test name (line 70).
- **NT-2 [Z N-2].** `tests/test_overdue.py` will be the first test file in a repo with no `tests/` directory and no stated runner; one line should name the runner and how imports resolve under the `src/` layout.
- **NT-3 [Z N-3, C 8].** Line 21 delegates a requirements check to `AGENTS.md`. Restate any binding rule inline so the design is self-verifying; reviewers cannot open instruction files, so the claim was unverifiable in this pass.
- **NT-4 [Z N-4].** The reminder note's content is described two different ways ("reminder note" at 17 vs "listing that member's late tools" at 42). Goal 2 requires due dates and days late, i.e. the same fields as the stdout row — specify one shared rendering.
- **NT-5 [Z N-5, C 8].** "Technical Plan" (35–52) and "Detailed Implementation Plan" (62–75) describe the same design at two altitudes and will drift apart on edit. Merge them; keep the per-step "Needed to…" rationales, and move signatures to the implementation ticket.

## Consolidator's note on a design-level tension [C]

Both reviewers converge on one reframe: the artifact that generates BL-1, BL-2, MJ-2, MJ-6 and NT-1's batch-failure problem is `reminders/<member>.txt` itself. A single dated digest per run removes all of it, satisfies Goal 2 ("without retyping loan details"), keeps every stated constraint (offline, no member accounts, unchanged `loans.json`), and preserves a record of who was already asked.

---

## Dimensions that pass

- **Context sufficiency [Z]:** what and why are legible from lines 7–20 to a fresh reader; objective unambiguous.
- **Project alignment [Z]:** "never sends anything" (19), the non-goals (29–33), and the human-in-the-loop shape match README's no-network baseline. Non-goals are crisp.
- **Codebase reuse on the load path [Z]:** `store.open_loans()` exists and returns exactly the fields used; ISO dates make the comparison work as stated; the argparse subcommand pattern is correctly followed; no existing utility duplicated.
- **Minimalist data flow [Z]:** one read path, one filter, one optional sink; `days_late` computed at read time, no new persisted state.
- **No premature optimization or infrastructure [Z]:** no caching, daemon, scheduler, or queue; a full scan is right at this scale.
- **No architectural dead-ends [Z]:** a later `list` marker, moved reminder writing, or a real send path all remain open.

## Traceability

| Consolidated ID | Raw finding(s) | Reviewer |
|---|---|---|
| BL-1 | B-1(a)(b) / 4(a)(c) | Z, C |
| BL-2 | B-1(c) / 2 | Z, C |
| MJ-1 | — / 1 | C |
| MJ-2 | M-1 / 6, 9 | Z, C |
| MJ-3 | M-2 / 3 | Z, C |
| MJ-4 | M-3 / 7, 8 | Z, C |
| MJ-5 | M-4 / — | Z |
| MJ-6 | B-1 fix 3 / 5 | Z, C |
| NT-1 | N-1 / 7 | Z, C |
| NT-2 | N-2 / — | Z |
| NT-3 | N-3 / 8 | Z, C |
| NT-4 | N-4 / — | Z |
| NT-5 | N-5 / 8 | Z, C |
