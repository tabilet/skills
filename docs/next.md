# Next

Implement and verify one actionable memory-bank task, update its records, and
commit under the governing policy.

Send the request in a session for your project:

| Agent | Conversation request |
|---|---|
| Claude Code plugin | `/memory-bank:memory-bank-next` |
| Codex plugin | `$memory-bank:memory-bank-next` |
| DSH | `/memory-bank-next` |

Accepts optional `--email ADDRESS` and an explicit `CORRECTIVE_PLANNING` policy.
Plain English works too: *"tackle next pending item in
memory bank"* does the same job.

For direct skill-folder installs, see the
[invocation prefixes](installation.md#invoke-a-skill).

For adopted chapters, follow the relevant startup pointer, update the authoritative chapter with the code and give the reviewer its path. Capture opening registrations once. At closure show additions and removals, chapter bytes and subtotal, the combined startup and chapter size, and journal growth separately.

In a fresh request without a launch file, use `ISOLATION_POLICY: rootless` to
require [qualified rootless verification](goal.md#verification-isolation).
A resumed assignment keeps its approved policy and limits. To change a
launch selection, approve the revised launch and its new checksum first.

## When to use it

Use it when an initialized project has an approved task ready for execution.
This request authorizes implementation within that scope; Next does not add an
Init-style proposal gate before every file edit. The agent still stops for
missing decisions, permissions, or required capabilities.

Also for **resumption**. If a row is already in progress, next resumes it rather
than selecting a new one.

## What one run does

1. In interactive Next, run a light selection pass (`status-*.md`,
   `amend-*.md`, and `option-*.md` for an existing `[~]` row, plus the
   candidate spec's dependencies and `**Conditional trigger.**`), build or
   `--check` `tmp/context-<ID>.md`, and read `AGENTS.md`, `tmp/context-<ID>.md`,
   and the active `status-<ID>.md`, `amend-<ID>.md`, or `option-<ID>.md`
   (falling back to full canonical reads if `build` refuses or fails). The API
   runner and controller keep full `AGENTS.md` startup reads.
2. Select exactly one actionable row, guided by `milestone.md` priority.
3. Implement it.
4. Run the row check named in `tech-stack.md`.
5. Update the status row and any memory-bank file whose facts changed.
6. Review the verified task diff before committing under the governing policy.
   Keep a held attempt uncommitted and separate until accepted. Preserve
   existing commits if a later review raises a hold. Record the hold and
   handle any follow-up separately.

When a row changes a fact, update its existing entry. For example, if a test
command changes in `tech-stack.md`, update the command where people look it up,
keep any platform-specific variants, and put the run result in the task status.
Merge repetitions in that passage when their meaning, scope and force match. Preserve
materially superseded wording through the project's journal rules.

The usual policy is one status row per commit. A governing explicit commit
policy, including one inside a goal-protocol run, can change that. A milestone is the
unit of review.

## Status markers

| Marker | Meaning |
|---|---|
| `[ ]` | Pending |
| `[+]` | Completed |
| `[~]` | In progress |
| `[!]` | Blocked |
| `[X]` | Cancelled |
| `[-]` | Closed historical evidence |

A `[-]` row is a consumed failed attempt or a superseded row kept for audit. It
is never retried, and it does not block its accepted successor. Its notes name
the consumed attempt and the successor that replaced it.

!!! warning "The backticks are required"
    Write markers exactly as in the table above: `` `[ ]` ``, not `[ ]`. A
    current API runner rejects a malformed marker with **exit 11** and the
    message "unknown or non-backticked state marker". Older runners ignored such
    a row silently and exited as though the work were finished, so check the
    version of a separately installed runner as well as the row syntax.

For example, a task table contains the literal backticks shown here:

```markdown
| Item | State | Notes |
|---|---|---|
| Add quantity validation | `[ ]` | Verify zero and multi-unit orders. |
```

If an existing project uses another layout or marker convention, inspect it
before making changes. Dashboard warnings can indicate a legacy format or a
parser limitation. Do not rename permanent IDs or infer task outcomes from
unrecognized syntax; use [Upgrade](upgrade.md) to compare the rules first.

## One in-progress row

Across the active status ledger, zero or one general row may be `[~]`. Resume it
before selecting another. The API harness enforces this before the first network
call.

Before invoking an operational launcher, its exact authorized operation row must
already be `[~]`. The marker records the selection; it never grants
external-mutation authority.

## Action authority

Read optional `AUTHORIZATION_REQUIREMENTS` in the owning milestone, and check
protected actions against the current scoped human request. Declarations,
proposed grants, and status notes never prove approval. Ordinary local work
does not authorize installs, elevated privileges, arbitrary network activity,
remote commands, or live browser actions. A browser requirement declared for a
`fixture` environment may use goal policy; every other browser environment needs
explicit authority. Resolve exact targets read-only;
reuse a valid grant, and obtain fresh approval for changed scope.

Within a goal, use its narrowed effective grants and preserve commit and
external-mutation restrictions. Outside a goal, the current one-row request
and project rules govern; a previous run's grants do not carry over. Required
unperformed actions prevent closure. See [the authorization guide](goal.md#authorization-requirements-and-grants).
Legacy field omission adds no authority or migration, and host/tool controls
still apply. The Python API paths do not consume these grants.

## Correcting current truth

When an implementation invalidates a current product or architecture fact, the
same task corrects it, even if a later documentation task exists. The memory
bank is not allowed to be wrong in the interval.

## Expensive checks

Next resolves the project's test policy first: an explicit `TEST_POLICY` in your
request, otherwise the path `AGENTS.md` declares, otherwise
`tabilet/memory-bank/test-policy.md` when it exists, otherwise none. Under a test
policy, class O (offline) checks simply pass or fail and are fixed and rerun.
Some rows have acceptance that depends on a class R (real-effect) check, or on an
expensive or protected check when no test policy applies. For those rows, the run
follows the project's verification-attempt gate:

- it diagnoses in the cheapest environment that reproduces the failure;
- it runs every independent case;
- it persists the attempt count;
- it stops to ask after three consecutive same-stage failures, or after a
  failure outside the milestone's owned scope.

Interactive Next also resolves `REVIEW_MAX_GATE_ITERATIONS` (positive integer,
default 3): the number of failed milestone checks allowed in one milestone,
independent of review rounds. A row needs only its row check. When the last row
closes, Next reviews the milestone and then runs the milestone check once. If that
check fails, Next fixes the cause, reviews only the fix and runs every required
suite without a valid pass. After an interruption, this includes unfinished
suites. Before retrying a real-effect check that may have started, Next first
establishes what it did. Next stops for you at the limit and before weakening
a test or changing a product limit. See
[the goal guide](goal.md#test-policy-and-real-effect-checks) for the full list.

Next uses the approved race schedule. In the closing milestone, **Stage
completion** is part of that same check. Record the suite results before
retirement. A missing or failed result blocks closure.

## Corrective prerequisites and approval email

`CORRECTIVE_PLANNING: confirm` is the default. Under human-approved `auto`,
Next may prepare and check necessary repair plans, amend pending work or create
repair milestones within the selected task's original delivery outcome,
approved owning repositories, action grants and explicit limits. It completes
only those prerequisites and returns to the original task, preserving its
interrupted work, identity and review evidence. New permissions, scope or
higher limits require approval. See [standing corrective planning](goal.md#standing-corrective-planning).

Next suspends the interrupted `[~]` row as `[!]` before activating a repair row,
recording prerequisite IDs, approval source and resumption condition. It restores
`[~]` after prerequisite acceptance and clearance of every blocker, without
another approval for the covered repair. Resume the same chain; preserve partial
work and pause if overlapping changes cannot be separated safely. Repairs cannot
weaken acceptance or cancel unmet obligations, and their own reviews cannot
reset or replace the original milestone's persisted review gate.
Resume through the interactive Goal/Next owner with its verified approval context.
The Python API runner/controller do not inherit corrective-planning authority
and cannot restore the suspended row; switching launchers is not an automatic
recovery path.

To request one email per workflow approval need:

```text
$memory-bank:memory-bank-next --email abc@def.gh
```

The flag selects one recipient for this run and its resumes; a new invocation
with no flag disables email. Use your agent's normal invocation prefix.
[Configure Cloudflare delivery once](installation.md#approval-email-setup).
The sender checks configuration locally, sends only a short sanitized summary,
and suppresses duplicate or uncertain attempts. Children report needs to their
owner. Delivery never supplies approval; unavailable delivery leaves the
original approval pause intact. Native host tool-approval prompts and Python
API-runner/controller invocation are outside this feature.

## Milestone close

When a row is the last unfinished item in its milestone, next runs the milestone
review in `milestone.md` before continuing. The initial full review is iteration
1. P1 and higher block by severity. Every blocking fix, and any
other review change, is verified and followed by a narrowed next iteration over
the previous blocking findings, the change since the reviewed state and its
direct consumers. Under the revised gate, carry eligible findings in
`Open review findings` with owner and rationale. Optional improvements alone
do not trigger another round. An escalated P2 requires repair or your
explicit deferral if acceptance, evidence and dependent work remain safe.

Before selecting work, Next checks conditional triggers, including those
of parent milestones. It skips absent triggers and pauses affected work
on uncertain evidence. An unstarted row blocked solely for API handoff
returns to pending for normal selection and verification. Interactive Next
runs an approved closing milestone even if its dispatch line is missing.
Only the standalone API loop initiates the handoff.

Next takes one row at a time from the approved closing batch. Leave eligible
verified attempts awaiting your decision marked `[!]`. Integrated review
can begin with only those holds left. Task passage and dependent work wait
for resolution. If a hold blocks unfinished work or would mix changes,
Next asks for an early decision. Decide on remaining findings together
after integrated review and before qualification. A disposition
on unchanged work consumes no iteration. A clean pass is required
within the approved review limit (default ten), and the counter persists across
sessions and reviewers. A project that has not adopted the register keeps its
stricter gate in which P2 also blocks.

Closing a milestone also asks whether `tabilet/evolution/` needs a new version. Only a
real change in product direction, architecture boundary, milestone target, or
public contract justifies one.
