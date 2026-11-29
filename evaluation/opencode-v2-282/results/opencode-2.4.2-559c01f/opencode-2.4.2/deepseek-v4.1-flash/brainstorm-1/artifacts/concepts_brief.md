# Overdue Loans and Reminder Notes for lendr

* **Author:** Robin Fixture
* **Date:** 2026-11-29

## Overview

`lendr` is a three-file command-line tool used by volunteers at the Maple Hollow Tool Library to record loans in `loans.json`. Today `lendr list` prints every open loan as member, tool, and due date, with no comparison to the current date. Volunteers compare dates by eye, miss loans, and usually learn that a tool is late only when another member asks to borrow it. About one loan in five comes back late.

This feature adds two commands:

* `lendr overdue` — a read-only command that prints open loans whose due date is before today, with member, tool, and how many days late. No arguments. This is the command the success measure refers to.
* `lendr remind` — produces plain-text reminder notes, one per member, covering that member's overdue tools and how many days each is late. The program does not send anything; a volunteer decides how the text reaches the member.

Hard constraints from the author: offline only, Python standard library only, the existing `loans.json` row format keeps working unchanged, and the program never sends anything. Out of scope: email or SMS sending, fines, member accounts, pre-due reminders, scheduling.

## Review Status

The seven Goldfish brainstorm lenses were **not run** in this session. Dispatch attempts against the `subagent` tool returned `Unknown tool 'subagent'` from every reachable surface, and the brainstorm skill forbids replacing a Goldfish review with a review in the parent context. `egm-design`, `egm-codebase-details`, `egm-zoom-out`, `egm-comprehension`, `egm-implementation-readiness`, `egm-structural`, and `egm-inventive-catalyst` are all recorded as **not run**, not as lenses with zero findings.

Everything under Analysis is parent-derived reasoning from the source code and the author's answers. It is not reviewer output and carries no independent-review authority. The brief is provisional until a real seven-lens review runs; `/egm-draft` should not treat the Analysis as surviving scrutiny.

## Analysis

**Duplicate tool names defeat the feature silently.** `store.close(tool)` marks *every* open row with a matching tool name as returned. If the library owns two "Cordless drill" units and one comes back, both rows close and the still-late unit vanishes from `overdue`. This is the same class of miss the feature exists to prevent, and it originates upstream in the data model (no item identity, no loan identity). The brief must not paper over it: either the tool name is a unique key by library convention (needs a stated invariant and a way to detect violations), or `overdue` is untrustworthy for duplicated tools.

**One malformed row blocks the entire list.** `due` is written as `date.isoformat()`, but nothing validates it on read. A hand-edited `loans.json` with a missing or malformed `due` makes `date.fromisoformat` raise, and the volunteer gets a traceback instead of the late loans they asked for. Per-row tolerance with a one-line warning to stderr keeps the command useful; failing whole-file means one bad row hides every other late loan.

**`loans.json` resolves against the current directory, not the program.** `store.PATH` is `pathlib.Path("loans.json")`, but the README says the file sits "next to the program". A volunteer who runs `lendr` from their home directory reads an empty file and is told, in effect, that nothing is late. The fix is not part of this feature, but `overdue` must not be the first command whose result depends on this ambiguity being noticed.

**"Late" needs an explicit boundary and a stated clock.** The proposal treats a loan as late only when `due` is strictly earlier than today. A loan due today is not late. Days late is a whole-day count, minimum 1 for anything listed. The clock is the shared laptop's local date; if that clock is wrong, the list is wrong, and being offline means nothing corrects it. This is an accepted limitation, not a solved problem.

**`remind` introduces a side effect that `overdue` does not have.** Writing files means choosing a directory, an overwrite policy, and a filename scheme — and a volunteer who runs it twice gets either duplicates or silent overwrites. Printing to stdout keeps `remind` as read-only as `overdue` and leaves delivery to the human, which matches "the program sends nothing". Filename writing, if wanted later, is an addition, not a default.

**Member identity is a free-text string.** `"Robin Fixture"` and `"robin fixture"` are two members, and a note will be split or duplicated. Grouping is exact-match in this design. If typos are common at the desk, the fix belongs to `loan`, not to `remind`.

**Late returns leave no trace.** Once a row is closed, it disappears. The success measure counts loans that are *still open and past due*. A volunteer cannot learn from `lendr` how often loans come back late, so "one in five" stays an impression. Recording lateness at return time would answer that, and is outside this scope.

**The date logic is not testable as written.** `cli.main` calls `datetime.date.today()` directly, so any test of `overdue` depends on the machine clock. Passing "today" into the overdue filter as a parameter makes the boundary cases (due today, due yesterday, one year late) testable without a network or a fake clock library.

**Second subcommand versus a flag.** A `list --overdue` flag would reuse the existing print loop, but a volunteer reading `lendr --help` once a week is better served by a top-level `overdue`. Both can hold: `overdue` as the user-facing command, internally reusing one formatter and a filter predicate, so there is one print path and no second output format to drift.

**Inventive note — the real contradiction is "filter more, know less".** The library wants volunteers to find more late loans with less work. A filter that silently drops rows it cannot parse, or that closes duplicates, resolves the conflict in the wrong direction: fewer visible results, more confidence. The design should prefer showing a warning plus a partial list over a clean, wrong answer.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * `lendr overdue` lists open loans with `due` before today's local date, showing member, tool, and days late, in one command with no arguments.
  * `lendr remind` produces plain-text notes, one per member with that member's overdue tools and days late.
  * Existing `loans.json` rows are read unchanged. No new fields, no migration.
  * Python standard library only; no network access at any point.

* **Out-of-Scope Non-Goals:**
  * Sending email, SMS, or any message from the program.
  * Fines, fees, or member accounts.
  * Pre-due ("due in 2 days") reminders.
  * Scheduling, background jobs, or daemons.
  * Correcting the `loans.json` path ambiguity or adding item identity to the schema.
  * Reporting how often loans come back late.

## Alternatives Weighed

* **Rejected by author:** sending email or SMS from the program — requires network and contact data that does not exist.
* **Rejected by author:** fines and member accounts — outside the library's practice and the ticket.
* **Rejected by author:** pre-due reminders — dilutes the meaning of "late" and expands scope.
* **Rejected by author:** adding phone or email fields to `loans.json` — breaks the format constraint and puts contact data on a shared laptop.
* **Rejected in ideation:** `list --overdue` as the only interface — reuses the print loop, but is less discoverable than a top-level command; kept only as an internal implementation detail.
* **Rejected in ideation:** `remind` writing one file per member by default — adds a directory, an overwrite policy, and a filename scheme to a command the ticket describes as producing text; stdout first.
* **Rejected in ideation:** an `overdue` command that fails the whole file on a malformed row — one bad row would hide every late loan.

## Key Decisions & Staging for Next Steps

1. **Overdue definition:** open row (`returned` is false) with `due` strictly earlier than today's local date.
2. **Days late:** `today - due` in whole days, minimum 1 for any listed row.
3. **Ordering:** most days late first; ties by member, then tool, so repeated runs are identical.
4. **Empty result:** `overdue` prints nothing and exits 0. Silence is the daily signal; a "0 overdue" line is noise. Reversible if volunteers ask for confirmation.
5. **Malformed rows:** skip the row, print one warning line per bad row to stderr, still list everything valid. Exit status stays 0.
6. **`remind` output:** stdout, one note per member separated by a blank line, each note naming the member and listing tool plus days late. No files written, no sending.
7. **Grouping:** exact member string match across that member's open overdue rows; multiple loans collapse into one note.
8. **Implementation shape:** one filter function taking `today` as a parameter, one shared row formatter used by `list`, `overdue`, and `remind`, and unit tests covering due-today, due-yesterday, long-late, empty file, and malformed row.

**Assumptions made to continue without a Goldfish review, to be re-tested at the next gate:**

* The `subagent` tool was genuinely unavailable for this session, not misconfigured only for the parent agent.
* The library treats tool names as unique; if it does not, decision 1 produces an incomplete list and the feature needs item identity first.
* Volunteers run `lendr` from the directory that contains `loans.json`.
* Reminder notes are plain text read by a human; nobody needs a machine format.
* The shared laptop's local date is correct enough for day-level accuracy.
