# lendr overdue reminders - brainstorm working notes (NOT a Goldfish review)

* **Author:** Robin Fixture
* **Date:** 2026-11-29
* **Status:** BLOCKED before Step 2. No reviewer dispatch is available in this session, so the mandatory seven-lens Goldfish brainstorm has NOT run. This file records only the anchored concept and the reasonable assumptions made at the user's request. It is deliberately NOT named `concepts_brief.md` because that artifact must carry synthesized reviewer findings, which do not exist yet.

## Anchored concept
Add an "overdue reminders" capability to `lendr`, the offline command-line loan tracker for the fictional Maple Hollow Tool Library. Volunteers can (a) find every late loan with one command and (b) produce copy-by-hand reminder notes.

## Hard constraints (from the human)
* Fully offline. No network access.
* Python standard library only.
* The existing `loans.json` format must keep working unchanged.
* The program must never send anything itself (no email/SMS).
* Out of scope: sending, fines, member accounts.
* Users: three volunteers, one shared library laptop, run by hand once a day, no SLA.
* Success: a volunteer finds every late loan with one command in under ten seconds.

## Current code facts
* `loans.json` = JSON list of rows `{member, tool, due (ISO date string), returned (bool)}`.
* `store.py`: `PATH = pathlib.Path("loans.json")` (relative to CWD); `add` appends an open row; `close(tool)` flips `returned=True` for every open row matching that tool; `open_loans()` returns unreturned rows. No per-row id.
* `cli.py`: argparse subcommands `loan <member> <tool> --days N` (default 7), `list`, `return <tool>`; `loan` uses `datetime.date.today() + timedelta`; `list` prints member, tool, due, one row per line, unsorted, no late marking.
* No tests exist.

## Reasonable assumptions (proposed defaults, to be stress-tested by the seven lenses once review is possible)
1. **Overdue definition:** a loan is late when `due < today` (strictly before today); no grace period. A loan due today is not late.
2. **Note shape:** aggregate per member (one note lists that member's late tools, due dates, days overdue), because a volunteer reaches out to a person, not to a loan row. Flagged for the design and comprehension lenses.
3. **Statefulness:** keep it stateless. Any "already reminded" tracking would need either a schema change to `loans.json` (violates the format-unchanged constraint) or a second file. Default: regenerate on demand, track nothing. Flagged for the implementation-readiness and codebase-details lenses.
4. **Date parsing/robustness:** a missing or unparseable `due` value is surfaced as "unknown due date," never silently dropped, so a volunteer can see gaps in the data. Flagged for the codebase-details lens.
5. **CLI shape (candidate, undecided):** a new subcommand such as `lendr overdue` for the list, with reminder-note output as a mode of that same command. The inventive-catalyst lens may instead favor extending `lendr list` to mark/sort past-due rows rather than adding a subsystem. Not locked.
6. **Empty output:** when nothing is late, print an explicit line (for example "No overdue loans.") so silence is not mistaken for "the command did not run."

## Why Step 2 is blocked
The `subagent` / reviewer-dispatch tool is not present in this session. Both dispatch attempts (once as seven parallel calls, once again as seven parallel calls) returned `No tool named "task" is currently available`. The canonical skill and the OpenCode V2 integration guide both say to stop when delegation is unavailable and forbid simulating the Goldfish reviewers in the parent conversation. The seven brainstorm reviewer prompts are written and validated against the stage rules (each ends with an empty `EGM required reads:` list, correct for a brainstorm whose target is the concept in the prompt); they are ready to send verbatim as soon as dispatch is restored.

## What must happen before the next real gate
Once reviewer dispatch works, run all seven lenses in parallel, synthesize their findings, and only then write `concepts_brief.md` and present the Step 2/Step 4 approval gates. No approval gate is being passed by this file.
