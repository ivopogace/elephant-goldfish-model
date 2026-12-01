# Overdue reminders for lendr

* **Author:** Robin Fixture
* **Date:** 2026-12-01

## Overview

`lendr` is a roughly 60-line command-line loan tracker for the fictional Maple Hollow Tool Library. Volunteers record a loan with `lendr loan <member> <tool> --days N`, close it with `lendr return <tool>`, and print open loans with `lendr list`. Data lives in a JSON list at `loans.json`; each record is `{member, tool, due, returned}` and `due` is an ISO date string.

The problem is detection, not capacity. Volunteers only learn a loan is late when another member asks for the tool, and about one loan in five comes back late. Today a volunteer reads `lendr list` and compares due dates by eye, which misses loans. Three volunteers share one library laptop, run the tool by hand about once a day, and have no service-level target.

The concept under consideration is a read-only late-loan view over the existing `loans.json`: one command selects open loans whose due date is strictly before today, prints them oldest first, and can render plain-text reminder notes to stdout that a volunteer copies and delivers. Hard constraints are offline operation, Python standard library only, the existing `loans.json` format continuing to work, and the program never sending anything itself. Out of scope: email or SMS sending, fines, member accounts.

The proposed success measure is that a volunteer finds every late loan with one command in under ten seconds.

## Analysis

### What the lenses agree on

The feature is correctly sized for its setting. At three runs a day over a file measured in kilobytes, there is no throughput, quota, or token budget to defend, and no case for an index, cache, database, daemon, or archive. Seven lenses independently reached that conclusion; the cost and quota dimension has nothing to object to. The read-only posture is also a genuine strength: it sidesteps concurrent-writer risk on a shared laptop and requires no schema change, no migration, and no rollback plan.

The risks are not in the new feature. They are in the store and the dispatcher it would sit on top of.

### Three defects the concept would inherit

**1. The data file is found relative to the working directory, not the program.** `store.PATH = pathlib.Path("loans.json")` resolves against whatever directory the process runs in, while `README.md` claims the file lives "next to the program." `_load()` returns an empty list when the path does not exist. A late view run from the wrong directory therefore prints nothing and exits successfully — a silent "nothing is late" that directly falsifies the success measure. This was raised as a blocker by the design lens and as the single biggest hidden coupling by the codebase lens, and it is the one finding that must be settled before any view is built, because every output inherits it.

**2. The dispatcher silently treats unknown commands as `list`.** `cli.py` dispatches with `if loan / elif return / else: print all open loans`. Registering an `overdue` subparser without adding its own branch makes it fall into `else` and print every open loan, unfiltered, with no error. This is a wrong answer that looks like a right one. Any new command requires converting `else` into `elif args.command == "list"` first. No other lens caught this, and it is the strongest argument that the CLI shape is not a cosmetic decision.

**3. "Today" is read inline and never injected.** `cli.py` calls `datetime.date.today()` at loan creation, and the store has no notion of time. A late view that calls the clock again, in the selector or in a renderer, can disagree with itself across midnight and cannot be tested against a fixed date. The lenses converged on the same remedy, and it is not a clock abstraction: resolve `today` once at the CLI boundary, pass it as a parameter, and keep `store.py` time-free. A full Clock class would be premature for a program with no test suite and no other time-dependent policy.

### The note mode is under-specified, and one lens questions whether it belongs

Comprehension and implementation-readiness both rate this a blocker. "A plain-text reminder-note mode on stdout" does not say whether a note is one per loan or one per member, which fields it contains, how notes are delimited so a volunteer knows what to copy, whether notes replace or accompany the table, or what prints when nothing is late. Two implementers would build two products. The structural lens adds a concrete risk: if the table and the note each filter and sort independently, the strictness, order, and tie-break will drift, and a volunteer will read one set of late loans and copy notes for another.

The zoom-out lens goes further and argues the note is a speculative second feature. The stated problem is detection; composing and delivering a reminder is a different problem that the success measure does not reward. It proposes shipping the list first and letting evidence from volunteers justify the note later, or, if reminding really is the bottleneck, saying so and making the note the feature.

The inventive lens lands between: the hard constraint is that the program must not send, but "the human must also compose" is not a constraint. Its Ideal Final Result is that the volunteer is a courier, not a composer — one copy action delivers a complete note containing the library name, member, each late tool, due date, days late, return instructions, and generation date. It also flags that re-running a stateless reminder prints the same notes again with no way to tell new from repeated, and proposes a date-stamped derived artifact that overwrites on the same day rather than any `reminded` state in `loans.json`. The other lenses' objection to writing files — personal names on disk, cleanup, a second writer path on a shared machine — keeps that idea out of the core scope.

### The boundary case cuts both ways

"Strictly before today" was confirmed by the author, and the lenses agree it must be stated with examples rather than inferred: due yesterday is late, due today is not, due tomorrow is not. But the zoom-out lens challenges the consequence: if the daily run is the trigger, a loan due today and still out is exactly the end-of-day case a volunteer could act on, and the rule as written leaves the view one day behind the moment of action. That is a product decision, not an implementation detail, and it stays open in this brief.

### Adoption is the real fork, not the command spelling

Zoom-out argues the highest-leverage change may not be a new command at all. Volunteers already run `lendr list` daily; a separate `overdue` verb only helps if three rotating volunteers remember to run it. Marking overdue rows in `list` by default, or ordering `list` by due date, changes the existing habit instead of asking for a new one. The inventive lens reaches a nearby result by inversion: derive the late set as a byproduct of normal commands, so lateness is ambient rather than a special errand, with one shared selector answering both.

Against that, a new command keeps `list`'s three-column output stable, and no code in the repository parses it, so the compatibility cost of changing `list` is low either way.

### Where the lenses disagree

**Subcommand versus flag.** Design and structural favor `lendr overdue`: it matches the existing one-verb-per-command style, is discoverable in `--help`, and lets note mode attach cleanly. Codebase-details favors `--late` on mechanical grounds — `list` is already reached through the `else` branch, so no dispatch rewrite is needed — while still calling the subcommand stylistically cleaner. Zoom-out calls the whole question a bikeshed and says the real fork is default-surfacing versus opt-in. Inventive calls it a false dichotomy: one pure selector with thin adapters, so the invariant protected is one membership rule, not one spelling.

**String comparison versus date parsing.** Zoom-out argues ISO dates are fixed-width, so `row["due"] < today.isoformat()` is correct, free, and cannot crash. Design, readiness, codebase-details, and structural all reject that: it couples selection to the storage encoding, gives silently wrong order for hand-edited values such as an unpadded `2026-1-5`, and hides malformed data instead of reporting it. The weight of argument favors parsing each `due` with `date.fromisoformat` and reporting what cannot be parsed.

**Whether the reminder note ships now.** Zoom-out says no, build the list first. Inventive says the note is what turns a detection tool into a workflow, but keeps it behind a flag or below the compact view. The note has not been dropped from this brief, but it is not yet specified well enough to build.

### Ideal Final Result the lenses point at

One pure function decides what is late — `select_overdue(rows, today)` returning records ordered by due date — and nothing else filters. The CLI reads the clock once, loads the file once, calls the selector once, and hands the already-selected list to one of two renderers that neither filter nor re-read. The store stays a dumb JSON adapter and remains the only definition of "open." Lateness is visible in the daily routine without a special command, a malformed record is reported rather than silently dropped or allowed to crash the run, and every output says what date it was computed as of and how many rows it found. The volunteer remains the courier; the program never sends.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * Select every open loan whose parsed due date is strictly before today, using one shared rule.
  * Present that set in a stable order with lateness legible without mental date arithmetic.
  * State the resolved data-file path and the as-of date, so an empty result cannot be confused with a broken lookup.
  * Report malformed or missing `due` values to stderr with a count, without dropping them silently or aborting the run.
  * Render plain-text reminder notes on stdout, copyable by hand, with no send path and no persisted reminder state.
  * Keep `loans.json` byte-identical after any read-only command.

* **Out-of-Scope Non-Goals:**
  * Email, SMS, `mailto:` links, or any network or subprocess call.
  * Fines, member accounts, member contact lookup, or member identity beyond the name string.
  * Scheduled or background execution; the volunteer runs the command.
  * A `reminded` flag, reminder templates, or any new field in `loans.json`.
  * Repairing, deduplicating, or reconciling existing loan records.
  * A database, index, cache, archive, or configuration file.
  * A Clock abstraction class; an injected `today` parameter is the whole mechanism.

## Alternatives Weighed

* **`list --late` as the only surface.** Rejected during ideation: a flag reads as a filter but also changes ordering and adds an output mode, quietly giving `list` a second behavioral contract, and it hides the capability from a volunteer who thinks "overdue." Kept as a fallback only if it calls the same selector and duplicates no ordering or formatting.

* **Both `overdue` and `list --late` as independent commands.** Rejected: two entry points invite two filters, which is the drift the shared-rule invariant exists to prevent. Two names are acceptable only as thin adapters over one selector.

* **Comparing ISO date strings instead of parsing.** Rejected by four of seven lenses: it silently misorders unpadded or hand-edited values and turns data corruption into wrong output rather than a reported warning. One lens supported it as the minimal option; the disagreement is recorded because the dataset is small enough that either could be defended.

* **A Clock abstraction.** Rejected as premature: one `today` parameter resolved at the CLI boundary gives the same testability for a program with a single date rule.

* **Writing reminder state to disk** (`reminded.json`, a `reminded` field, or a dated `reminders/<date>.txt` sidecar). Rejected for the core scope: it adds a second writer to an unsynchronized file, puts member names on disk, and requires cleanup. A printed checklist carries "already contacted" marks without any of that.

* **A per-member grouped note.** Not rejected outright but left open: the data model has no member identifier, so two members who share a name would merge, and grouping hides per-loan detail.

* **Changing `list` output by default to mark overdue rows.** Proposed and left open rather than adopted: it targets adoption, which is the real failure mode, but it changes an existing output contract that the current success measure does not require.

* **Email or SMS integration, scheduled runs, fines.** Excluded by the stated constraints and scope, not weighed on merit.

## Key Decisions & Staging for Next Steps

1. **One selector, one order.** `select_overdue(rows, today)` is the only place the late predicate and the ordering exist. Both renderers consume its output. It performs no I/O, prints nothing, and does not import `store` or `cli`.
2. **The store stays time-free and remains the only definition of "open."** `store.open_loans()` is unchanged; the selector must not re-check `returned`. No `_save` on the read path.
3. **`today` is resolved once, in the CLI, as a local date.** It is passed downward as a parameter and documented as machine-local. An override such as `--today` is allowed for verification and must not be the default path.
4. **The dispatcher becomes explicit before any command is added.** Change `else` to `elif args.command == "list"` in the same change that registers a new command, so an unhandled command cannot print the wrong list.
5. **Path behaviour is decided, not inherited.** Either resolve `loans.json` relative to the module/script, or document "run from the directory containing `loans.json`" as an accepted limitation and make a missing file a visible error naming the resolved absolute path. The README must match whichever is chosen. This is the one decision that blocks implementation.
6. **Malformed records are reported, never silent.** Parse `due` per record with `date.fromisoformat`; skip unreadable rows, print a count and the reason to stderr, and keep processing. Missing or non-boolean `returned` is defined deliberately rather than by accident.
7. **Output contract is written down before code.** Columns and order for the table, a deterministic tie-break such as `(due, member, tool)`, an explicit empty state, and an as-of date line. The note mode gets its own documented flag, field list, delimiter, and empty case.
8. **One user-facing term.** The command, selector, help text, and README use the same word; this brief uses "overdue."
9. **Reworded success measure:** given a fixed `today` and a fixture file, one invocation prints exactly the rows whose parsed `due` is before `today` and whose `returned` is falsy, ordered by due date then member then tool, prints an explicit as-of date and count, and leaves `loans.json` byte-identical. "Every late loan" is scoped to every late loan *recorded as open*, because the data only knows what was written.
10. **Duplicate open rows for one tool are stated, not treated as a bug.** `add` permits them and `close(tool)` closes all matching rows, so the same tool can appear twice in the list while one return removes both.
