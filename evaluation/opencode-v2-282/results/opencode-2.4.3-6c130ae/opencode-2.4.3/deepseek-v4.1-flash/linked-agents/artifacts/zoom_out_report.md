# Stage 5 — Initial Zoom Out Review

* **Target:** `docs/designs/overdue_reminders.md` (75 lines, full file)
* **Stage:** 5 — Initial Zoom Out Review
* **Reviewers:** `egm-zoom-out` (Zoom-Out Standard), `egm-inventive-catalyst` (false-compromise audit)
* **Synthesized:** 2026-12-01

## Scope and method

Both reviewers read the full document. The zoom-out reviewer applied
`resources/document_standards/zoom-out-standard.md` and searched the project source
(`src/lendr/cli.py`, `src/lendr/store.py`, `src/lendr/__init__.py`) for reuse. The
inventive-catalyst reviewer audited the design for trade-offs presented as inevitable.

Linked files from the target: `README.md` was added to the reviewer reading list.
`AGENTS.md` was left out because reviewer reads of `AGENTS.md` are denied by the
dispatch guard, so the design's instruction to "check this design against" those
contributor rules was not carried out at this stage. That check remains open.

## Summary judgement

No blocker. The design's read path is sound and does not need restructuring: rows come
from the existing `store.open_loans()`, `late_loans(rows, today)` takes its clock as a
parameter, and the printed output is a pure function of those rows with no storage
change. Nine findings survive, five of them Major, and they all sit on or beside the
`--remind` write path plus two interface decisions (`--today`, note content) that the
document has not settled.

The reviewers disagree on the remedy for the write path, and that disagreement is the
decision the author now has to make. The zoom-out reviewer would remove the per-member
folder entirely (single grouped file, or plain stdout redirection). The inventive
reviewer would keep per-member files but give the folder an owner and a manifest, and
encode member names instead of blacklisting characters. The two positions give the same
diagnosis different prices. If the folder goes, findings 1, 2, 5 and 6 lose most of
their weight and only the interface questions remain. If the folder stays, all of them
must be paid, and the design needs a reconciliation rule and one encoding rule rather
than another blacklisted character.

## Findings

### 1. Major — The reminder folder is claimed to be current but is only ever appended to

**Scope:** Overview (lines 16–19), Technical Plan (lines 41–43), data-flow diagram
(lines 45–49).

The Technical Plan says "Existing reminder files are overwritten so the folder always
reflects the current state." Overwrite and delete are different operations. The writer
visits only members who are late on this run, so a member whose tool came back since
the last run keeps their old file, which still says the tool is late. A volunteer can
pick that file up and act on it days later. The design also never says where
`reminders/` resolves. `store.py` resolves `loans.json` against the working directory
(`PATH = pathlib.Path("loans.json")`), so a run from another directory creates a second
folder with its own stale set, and freshness becomes per-directory without anyone
noting it.

This is the one claim in the document that is false rather than merely thin.

**Direction if the folder stays:** treat `reminders/` as an artifact the tool owns.
Keep a manifest of files written last run (or a fixed generated-name convention), write
the new batch to a staging directory, swap it in, and remove only files the manifest
records. Files the tool did not author are never touched.
**Cost:** the manifest can drift when a volunteer edits or deletes files by hand, so a
"when in doubt, leave it" rule is needed; the staging swap needs the temp directory on
the same filesystem; Windows rename-over-directory differs; a volunteer who printed a
copy may be surprised when it disappears.

**Cheaper direction:** one `reminders.txt` with a section per member, written in one
operation. That removes the stale-file problem, the deletion problem and the filename
problem at once.

### 2. Major — Member name used as a filename, with a one-character safety story

**Scope:** Detailed Implementation Plan item 1 (lines 64–66), closing paragraph
(lines 74–75).

The root cause is untrusted, human-entered member names becoming filesystem paths.
Rejecting `/` narrows that to one hazard. Still unhandled: names differing only by
case (one file on a case-insensitive filesystem, silent last-write-wins, so one member
gets no reminder and nobody notices); `..`, `.`, empty names, backslash, colon, Windows
reserved device names; leading or trailing spaces; a leading dot, which yields a hidden
file a volunteer will not see in a listing; and two members who share a display name.
Each gap becomes another rule, another test and another error path in a tool run by
volunteers. The check also sits in `write_reminders`, so bad names already stored in
`loans.json` surface mid-run rather than at `lendr loan` time.

**Direction if per-member files stay:** encode rather than validate — percent-encode,
or slugify with a short stable hash suffix — and write the true member name as a header
line inside the file, with the name-to-file mapping printed under `--remind`.
**Cost:** uglier filenames, which is the readability benefit the original choice was
buying; encoding logic and tests; and the encoding must stay stable across releases or
previously written files will not be recognised as owned by the tool.

### 3. Major — `--remind` adds four mechanisms to avoid one paste

**Scope:** Overview (lines 16–19), Goals (line 26), Technical Plan (lines 41–43),
Detailed Implementation Plan item 1.

Goal 2 is "produce reminder notes without retyping loan details," and the printed
`overdue` output already contains every field a volunteer needs to paste. The design
turns that into folder creation, grouping, one write per member, a filename policy and
an overwrite policy. `lendr overdue > late.txt` serves both goals with no new I/O code.
The design should say why that is insufficient before taking on filesystem side effects
in a directory a volunteer also uses.

The document also never states what a reminder note contains. It is 75 lines long and
its last paragraph is about `/` in a name, while the artifact the feature exists to
produce is unspecified: one line or several, does it name the tool, does it state days
late, does it address the member? That is an altitude inversion — an implementation
edge case is specified, the output contract is not. State the note format at the same
altitude as the stdout format on line 39, or drop the folder and this question goes
away.

### 4. Major — `--today` is a public interface added for tests that do not need it

**Scope:** line 51–52; test list item 3 (lines 70–71).

`late_loans(rows, today)` already takes `today` as a parameter, and the stated tests
exercise the functions, not the flag. So the flag buys nothing for the tests it names,
while permanently enlarging the CLI contract: it must be documented (item 4), a
volunteer can set it by mistake and report wrong output, and future date-aware commands
will be expected to carry the same flag. If an end-to-end test of `main()` is wanted,
inject the clock in the test. No user has asked to see overdue loans as of an arbitrary
past date.

### 5. Nit — `write_reminders` mixes persistence into date logic and invents a second path convention

**Scope:** Technical Plan (lines 41–43), item 1 (lines 64–66).

`store.py` owns persistence through one module-level path constant. The design adds a
second writer with its own hardcoded relative `reminders/`, resolving against the
working directory, next to `loans.json` only by luck. Two modules would define where the
program's files live, and they can disagree. Either the reminder writer belongs beside
`store`, or the directory decision is made once in the same place `PATH` is made. A
function in an "overdue" module that creates directories and truncates files is also a
side-effect surprise for the next reader.

### 6. Nit — A second printing path in `cli.py`, with no statement on sharing

**Scope:** Technical Plan (line 39), item 2 (lines 68–69), Alternatives Considered
(lines 56–58).

`cli.py` has one row-printing branch today; the new subcommand adds a second,
differently formatted one. The rejection of "mark late loans inside `lendr list`" rules
out changing `list` output, not extending it — an `--overdue` filter on `list`, or a
shared row formatter, would keep the volunteer's counting script working. Either way,
one line on whether the row format is shared or intentionally forked keeps the two
outputs from drifting when a field is added.

### 7. Nit — The test step assumes infrastructure the project does not have

**Scope:** item 3 (lines 70–71).

The repository has no `tests/`, no `pyproject.toml` or `setup.py`, no pytest config and
no requirements file. Because there is no packaging config, `from lendr import store`
resolves only with the right `PYTHONPATH`, which the design does not mention. "Add
`tests/test_overdue.py`" silently picks a framework. Naming stdlib `unittest` and how
the suite is run would keep this from becoming an unplanned tooling decision; including
tests is the right call, only the undeclared infrastructure is the gap.

### 8. Nit — The Problem section bundles two problems and names no success signal

**Scope:** The Problem (lines 9–12), Goals (lines 25–27).

The motivation ends on tool unavailability ("often unavailable for weeks"), which an
overdue report does not fix. The design never says what improvement it expects or how
a volunteer would know it worked, and never reconciles "one loan in five comes back
late" with the deliberate non-goal of sending anything. Passive visibility may be
enough; one sentence keeps the root-problem claim honest and stops a later reader from
treating reminder delivery as the unfinished half of this design.

### 9. Nit — The Detailed Implementation Plan drops below the altitude the rest of the document holds

**Scope:** Detailed Implementation Plan (lines 62–75).

This section names internal helpers and their signatures (`late_loans(rows, today)`,
`write_reminders(rows, folder)`), fixes a `days_late` field on rows, and enumerates
individual test cases. The Technical Plan already states the components,
responsibilities and data flow at the right altitude; this section restates it one level
down. Trim it to the module boundary (overdue logic, CLI wiring, tests) and the intent of
the tests. One substantive point in the same area: `late_loans` should return copies or
derived rows rather than mutating the dictionaries `store.open_loans()` returns, so store
rows do not carry presentation fields.

## What the design gets right, and why that does not cancel the findings

The reuse decision is correct: no existing date parsing, lateness filtering, grouping or
report-writing helper exists in the codebase, and `store.open_loans()` as the single
data source keeps the data flow to one new component plus one output sink. `late_loans`
does not reinvent anything, and the ISO-string comparison it relies on matches the
format `cli.py` already writes at loan-creation time.

The inventive-catalyst reviewer checked the two constraints that look like compromises
and found them to be invariants, not surrender: sending is blocked by the environment
(`README.md`: no network access, no mail account), and no storage change is a stated
compatibility goal backed by existing `loans.json` data. It also found the read path
balanced and proposed no transform there. The `--today` override, the "due today is not
late" boundary, the rejection of changing `lendr list` to protect the counting script,
and the split between `late_loans` and `write_reminders` are balances rather than
compromises.

That review of the read path does not reach the write path, where both reviewers landed
their findings independently. Agreement of two independent reviewers on the freshness
claim and the filename rule is the strongest signal in this stage.

## Recorded inconsistency between reviewer runs

Both Stage 5 dispatches were re-issued once after the first pair failed to report back
within the expected time. The two runs of each persona did not agree exactly, and the
disagreement is recorded here rather than smoothed over.

* **Inventive catalyst.** The re-issued run returned the bare line "No false compromise
  detected", while the original run returned Findings 1 and 2 with line-level evidence.
  The report keeps the evidenced findings and does not treat one unexplained line as
  their retraction. Treat Findings 1 and 2 as contested rather than settled: if the
  author's position is that overwrite-only writing and a `/` blacklist are adequate
  guards, that position should be stated in the document, because the second run's
  silence is the only support it has here.
* **Zoom out.** The re-issued run agreed on Findings 1 and 2 and rated both Major, but
  rated the `--remind` machinery, the `--today` flag and the altitude drop as Nit
  instead of Major. Findings 1 and 2 are the only ones both runs rate Major. Findings 3
  and 4 are cost and contract concerns whose severity the author may reasonably
  discount; the reasons they are written as Major here are the false freshness claim
  they sit beside (Finding 1) and the unspecified reminder-note content, which no run
  disputes and which no other section covers.

