# Status M01 - [Milestone name]

State of each M01 milestone item. Update as items complete. See
[`milestone.md`](milestone.md) for milestone definitions and for the status ID
pattern that names this file.

Status markers:

| Symbol | Suggested Status | Interpretation |
|---|---|---|
| `[ ]` | Pending | Item is actionable when its dependencies pass. |
| `[+]` | Completed | Item finished or done. |
| `[~]` | In Progress | Item is the one general row currently being worked. |
| `[!]` | Blocked | A current unresolved blocker still prevents progress. |
| `[X]` | Cancelled | The approved item was withdrawn; any later replacement needs fresh planning. Cancellation does not prove delivery. |
| `[-]` | Closed Historical | A consumed failed attempt or superseded row retained for audit; it is never retried and does not block its accepted successor. |

Write markers with backticks, exactly as in the table above: `` `[ ]` ``, not
`[ ]`. If you use the API runner, use a current version: it rejects malformed
task markers with exit `11`, including `| Item | [ ] | Notes |`. Older runners
could silently ignore them. Check the separately installed runner as well as
the row syntax when that runner is part of your workflow.

Across the active ledger, zero or one general row may be `[~]`. Resume it before
selecting another row. An operational launcher additionally requires its exact
authorized operation row to be `[~]` before invocation; the marker records the
selected operation but does not grant missing external-mutation authority.

At the first task, capture the four opening file sizes for the
[closure growth report](milestone.md#keep-active-memory-small). Keep them on resume.

Read this milestone's optional `AUTHORIZATION_REQUIREMENTS` in
[`milestone.md`](milestone.md#authorization-requirements); do not duplicate its
declaration here. Check protected actions against the current human-approved
request and effective grants before acting. Notes may record a grant ID,
performed-action evidence, or a missing-authority blocker; they never prove
approval. Required unperformed actions prevent closure. No new task marker is
introduced, and absent authorization metadata grants no additional authority.

Record grant consumption and owner withdrawal here with the grant ID, scope,
and evidence. Leave the approved `suggested.txt` byte-identical during execution,
including comments. On resume, check these notes before reusing a grant.

Repairs under human-approved `CORRECTIVE_PLANNING: auto` suspend and resume an
in-progress row as [standing corrective planning](milestone.md#standing-corrective-planning)
describes. Preserve review counts and frozen history.

Each table row is a commit unit: after changing its state, verify the change,
update the memory bank/docs, and make a scoped `git commit` before starting the
next row, except for repair suspension above and interactive review holds.
For interactive work review the verified task diff before committing.
Keep a held attempt `[!]`
uncommitted and separate from other commits until accepted. Seek an early
decision before overlap. Preserve existing commits and record later holds
without rewriting history. The API runner still commits each run.
A `[-]` row's notes must record the consumed attempt or supersession
and identify its accepted successor. If two rows are inseparable, redefine them
as one row before starting rather than closing several rows in one commit.
During a goal run, the resolved `COMMIT_POLICY` governs instead; `none` means
no commits even when a requirement or grant mentions `git.commit`.

For substantial discoveries, use [milestone families](milestone.md#milestone-families).
Link required amendments and deferred options here; keep their work in their own files.

Keep this file a current-state record, not a log. Replace a superseded checkpoint
instead of appending dated narrative, and link per-attempt detail in evidence
files. A row whose acceptance depends on a class R check, or on an explicit
grant budget, records its attempt count here under the
[verification-attempt gate](milestone.md#verification-attempt-gate). A row that
fixes a carried review finding says "fixes FND-nn" in its notes (see
[Open review findings](milestone.md#open-review-findings)).

Write one line per row check, and one per suite in the milestone check, as the
[test policy](test-policy.md) says. Keep both counts current, using this shape.
No attempt history, manifest or ledger.

```text
Review iterations: <consumed>/<effective limit>; approval: <source>
Milestone check failures: <count>/<REVIEW_MAX_GATE_ITERATIONS, default 3>; current run counted: <yes|no>; approval: <source>
Row check: <command>; <commit or saved diff hash>; <PASS|FAIL>; <time>; <log path>
Milestone check: <suite command>; <commit or saved diff hash>; <PASS|FAIL|pending|UNKNOWN>; <time>; <log path>
```

When a milestone check or a retry after a fix starts, write `pending` only for
required suites without a valid pass, each with a new log path, keep the lines
of the others, and set `current run counted: no`. Fill in each result as it
ends. The first failure in a run raises the count and sets `current run counted:
yes` in the same edit, so a resume never counts that run twice.

On resume, first read the log of each suite still `pending` and record the result
it shows, counting a failure once. Run a suite whose log shows no result, except a
class R suite that may have started: record `UNKNOWN`. Whatever its result,
establish what a class R suite did before any retry, under the
[verification-attempt gate](milestone.md#verification-attempt-gate). Only a class
R check may record `UNKNOWN`.

A row that closes on a `pending` result names that suite in its notes.

Under the Python API runner, never change a check or counter line from before this
run: the runner rejects that when the milestone retires. Add the new line below
it, inside the same fenced block; the last line counts. Edit this run's own lines
as usual.

Resumes, compaction and repairs never reset either count, and every resume
summary shows both. When the [milestone check](milestone.md#milestone-check)
says to stop, mark the affected work `[!]` with the evidence and the proposed
next step, and wait for the owner. The Python API paths do not use the milestone
check count.

After the milestone's review, consolidation, and downstream reconciliation
pass, follow [the retirement procedure](milestone.md#long-term-memory-and-retirement).
Preserve this complete document and the full milestone specification in its
retired record; earlier rows, notes, and original path context must survive.
Retirement follows the governing commit policy and never changes the task
markers or permits reuse of this milestone ID.

| Item | State | Notes |
|---|---|---|
| [Item 1] | `[ ]` | [Notes.] |
| [Item 2] | `[ ]` | [Notes.] |
| [Item 3] | `[ ]` | [Notes.] |
