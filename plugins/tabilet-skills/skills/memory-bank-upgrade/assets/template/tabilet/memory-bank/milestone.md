# Milestones

Milestones are listed in priority order. Each item lists scope and acceptance
criteria. Per-item completion state lives in one status file per milestone,
named by the status ID pattern below.

Each milestone section is a review unit: after no `[ ]`, `[~]`, or `[!]` rows
remain in its matching status file, run a deep code review and a milestone
review against the milestone acceptance criteria before moving to the next
milestone. Completed `[+]`, cancelled `[X]`, and closed-historical `[-]` rows are
non-actionable; every `[-]` row must name its accepted successor. Review-driven
fixes should be verified and committed before work starts on the next milestone.
Do not create an extra milestone commit when the review produces no changes.

The review procedure below covers one milestone. To run several in order, with
dependency and downstream reconciliation between them, the memory-bank goal
protocol bundled with the skills is one optional protocol for that; any
equivalent works just as well. An optional `tabilet/GOAL.md` addendum narrows
that protocol for this project and never restates it.

When `tabilet/stages.md` exists, it records stable `STG-` IDs, the current
stage, and provisional later ideas. Give each active milestone specification
its stage ID. An absent stages file means one implicit stage. Stage labels do
not determine task readiness or prove milestone acceptance.

Write each root milestone specification in this file as a level-2 heading,
`## <ID> - [Milestone name]`. The audit index reads no other heading level as a
specification, so a `###` section is not found. Child specifications are
separate files and follow their own rule below.

Each active milestone specification defines scope, acceptance criteria, and
optional boundaries and parallel safety: `Depends on`, `Downstream impacts`,
`Write set`, `Contracts read`, and `Parallel-safe` (defaulting to `no`). A
milestone is parallel-safe only when unordered against other active work, its
write set is disjoint, and its inputs are frozen. Parallel safety never prunes
downstream impact reconciliation.

A milestone introducing a durable non-terminal state lists its legal exits,
authorized actors, supporting interfaces or documented handoffs, and the
disposition when progress cannot continue. Map identified persistence boundaries
and crash windows to recovery tests. Cover each exit's meaningful success and
failure behavior; do not invent a one-test-per-exit correspondence where crash
boundaries differ. Resolve missing required exits during planning.

Distinguish advisory performance targets from required acceptance thresholds.
Record the measured miss separately from correctness results. An
"owner-accepted miss" cites the explicit acceptance change or disposition; it
never relabels the measurement as a pass. "Target kept, further work proposed"
preserves the target, and an unmet required threshold still prevents closure.
Never lower a target silently. These are prose dispositions, not status markers.

## Milestone families

Keep the original delivery outcome stable. Small directly related fixes stay in
the current task. Substantial required repairs belong in amendment records;
optional features, broader coverage and environment conveniences belong in
option records. An amendment must identify the original unmet requirement,
evidence and why a simpler implementation or verification route cannot meet it.
External testing-tool repair is optional unless the owner explicitly promotes
it, even under `CORRECTIVE_PLANNING: auto`. Mocks cannot prove unexecuted real
acceptance. Missing original requirements need repair or an owner disposition.

Each child owns its specification, task table and review in one file. Begin it
with `## M53-01 - [Title]` and one `Parent: M53` declaration; ordinary bold and
trailing whitespace are accepted. Subsections such as `## Tasks` are allowed.
Keep concise parent/roadmap links instead of duplicate specifications. Child
format and numbering are defined in [Status ID Pattern](#status-id-pattern).
An initial option may be a short finding without task rows.

Required amendments block the parent's acceptance; options do not. Preserve
completed work and review counters. Record deferred acceptance as `[!]` with
its amendment and resumption condition. `Parent:` does not mean a dependency
on the completed parent. A child's review never replaces the parent's review.
Keep detailed state in the owning file and Git history, not dated AGENTS prose.

For multi-milestone sequencing, family ordering and `OPTION_POLICY`, follow the
selected goal protocol (the stock `GOAL.md` is bundled with the skills). Explicit
owner selection is required for options; `ignore` leaves them deferred throughout
the goal. These policies supply no extra action authority or budget. Next stays
within its selected task. A claimed option still counts toward the one-row
ownership rule even when the unscoped runner cannot execute it.

Retire child records under their original filename, preserving complete source,
Parent and permanent identity. Source status and Source specification both name
the original child file. The selected closing row may change to completed;
earlier rows and specification prose must survive. Required amendment reviews
and acceptance must pass before parent retirement. A declined rowless option
can retire as cancelled or explicitly superseded with its owner Disposition,
Review `not applicable` and Review iterations `0`; no implementation row is
needed to withdraw a proposal. Supersession names a bare ID, record filename or
Markdown link to the successor, which must satisfy retained obligations.
Reclassification requires an explicit owner decision and a fresh identity.

## Authorization requirements

Each milestone specification may contain `AUTHORIZATION_REQUIREMENTS`. It
declares conditions on actions; it never grants permission or schedules them.
Keep the declaration in that specification only. Status files reference it.
The following optional shape is a template, not authorization:

```yaml
AUTHORIZATION_REQUIREMENTS:
  git.commit:
    via: goal-policy
    executor: assigned-agent
  git.push:
    via: explicit
    executor: coordinator
    scope:
      repository: "<owning repository>"
      remote: "<exact remote URL>"
      ref: "<exact destination ref>"
      mode: fast-forward
  cli.local:
    via: goal-policy
    executor: assigned-agent
    scope: declared-implementation-and-verification
  browser:
    via: explicit
    executor: assigned-agent
    scope:
      environment: fixture
      origins: ["<exact approved origin>"]
      actions: ["<approved action>"]
  sudo:
    via: explicit
    executor: coordinator
    scope:
      commands: ["<specific privileged operation>"]
  ssh:
    via: explicit
    executor: coordinator
    scope:
      host: "<exact host>"
      user: "<account>"
      commands: ["<specific remote operation>"]
```

`via` is `goal-policy` or `explicit`. Only local commits and ordinary local
implementation/verification may use `goal-policy`; their governing task scope
and commit policy still apply. Other listed actions require explicit human
authority. Inspect and resolve exact targets before seeking approval. A
resolved grant must have concrete scope covering the requirement, with no
unresolved placeholders, wildcard targets, blanket booleans, or credentials.

Under the optional goal protocol, `AUTHORIZATION_GRANTS` belongs
to the resolved human-approved request, not to this file. Requirements,
proposed grants, status notes, and `suggested.txt` are evidence, not approval.
Check authority before the action; pause affected work and dependents when it
is missing. A changed input to a protected action is a changed scope unless the
goal protocol's standing revision envelope covers it; that envelope reaches only
unprivileged workspace-local verification, never `sudo`, `ssh`, live browser,
or push grants. Independent authorized work may continue under the governing
order and ownership rules. Required unperformed task or acceptance actions
prevent closure; listing an action here alone does not require its performance.
Outside a goal, use the current scoped human request and applicable project
rules. Missing fields preserve legacy behavior without new authority or
automatic migration. These are instruction-level boundaries, not tool or OS
enforcement.

## Standing corrective planning

`CORRECTIVE_PLANNING` is an optional execution policy, defaulting to `confirm`.
Standing `auto` cannot weaken acceptance, required evidence, verification gates
or severity rules, cancel unmet obligations, or erase them through supersession.
A named successor preserves all obligations. Blocking findings remain attached
to the originating milestone's persisted review counter; a repair milestone's
own review cannot replace the originating gate's next iteration, scoped as the
review gate defines, or bypass the approved review limit.
An approved `auto` allows the Goal/Next owner to prepare and check necessary
repair planning against the original delivery outcome, owning repositories,
existing action grants and all limits, then apply it under standing approval.
Prefer a matching open milestone when its scope and dependency position fit;
otherwise create a new repair milestone with permanent identity and lineage.
Preserve completed/frozen history, row outcomes and review counters. New
features, scope or permission expansion, higher limits, collisions and unknown
checksum drift still require human direction. Children only report needed work.

The owner reconciles dependencies, pending consumers, the resolved request and
any existing launch reference; it records old/new hashes and approval context
outside authoritative task records. A covered correction may refresh launch
input without reapproval even under `SUGGESTED_UPDATE: confirm`. Other edits
retain that policy. Goal executes accepted repair prerequisites before their
consumers; Next returns to its original task after necessary repairs, preserving
ownership and interrupted evidence. All repair rows/commits/attempts count
toward explicit limits. Standalone Reconcile remains planning-only with its
complete approval gate; nested Reconcile may use the owner's standing approval
and then hand execution back. Installation never activates this policy.

When a repair must run while a row is in progress, keep that row's identity and
interrupted work: move the interrupted `[~]` row to `[!]` before activating a
repair row, and record the prerequisite IDs, the standing approval source, and
the resumption condition in its notes. Keep zero or one `[~]` row. Once every
prerequisite is verified and accepted and all blockers clear, restore the row
from `[!]` to `[~]` under the same approval. Recover this chain on resume
without selecting unrelated work. Preserve partial implementation; suspension
bookkeeping may join the scoped repair checkpoint, but unfinished implementation
cannot. Pause if overlapping changes cannot be separated safely. Explicit
project restrictions still govern, children report needs to the owner, and a
marker never grants planning or action authority.

## Status ID Pattern

Root records use `status-<LANE><NN>.md`. Children use
`amend-<parent>-<NN>.md` or `option-<parent>-<NN>.md`, for example
`amend-M53-01.md` and `option-M53-02.md`. Both kinds share one permanent
01–99 child sequence per root parent; reserve it across active/history records.
No recursive child families and no silent renaming. A root lane and archive
namespace keep their existing independent numbering.

Status files are named `tabilet/memory-bank/status-<LANE><NN>.md`. `<LANE>` is a single
uppercase letter that classifies the work, and `<NN>` is a positive number
with at least two digits within that lane:

```text
M01, M02, M03, ... M09, M10, M11, ...    Default lane
[A]01, [A]02, ... [A]09, [A]10, ...      [Domain lane, e.g. accounting]
[S]01, [S]02, ... [S]09, [S]10, ...      [Domain lane, e.g. shopping]
```

Lane meanings:

- `M`: default lane. Bootstrap milestones, cross-cutting delivery, and any work
  that does not classify into a domain lane.
- `[A]`: [domain, e.g. accounting: billing, settlement, and payouts].
- `[S]`: [domain, e.g. shopping: catalog, cart, and checkout].

Rules:

- Use at least two digits (`A01`, not `A1`); after `A99`, continue with
  `A100`, `A101`, and so on. Do not add leading zeros beyond the minimum.
  Sort numeric IDs numerically when chronological order matters; lexical order
  puts `A100` before `A99`. Child suffixes remain two digits (`01`–`99`).
- Do not reuse an ID after its status file exists, including after retirement.
  Search both active files and the history index before allocating an ID.
  Context archive IDs use an independent namespace; a matching archive ID is
  not a status collision and does not justify renaming a status ID.
  Cancelled work keeps its record and is marked `[X]`.
- Retain a consumed failed attempt or superseded row as `[-]` closed historical
  evidence, record its accepted successor, and never retry it.
- Never rename a status ID after its file exists. Resolve a lane collision by
  allocating an unused lane/ID to new work and recording lineage; preserve the
  original record and its reserved ID.
- Do not create an aggregate `tabilet/memory-bank/status.md`. Task rows live in lane
  files only.
- Keep the lane meanings above current as new lanes are added.

## Status Files

Every active row must link its existing status file. Retired IDs and specifications
belong in `tabilet/docs/history/index.md`, not in this table. When history exists, add
one link to that index here; do not accumulate one retired row per milestone.

| Milestone | Status File | Summary |
|---|---|---|
| M01 | [status-M01.md](status-M01.md) | [Milestone summary.] |

Additional row examples, not active allocations. Add an approved milestone's
specification and status file together before including its row above:

```markdown
| M02 | `status-M02.md` | [Milestone summary.] |
| [A]01 | `status-A01.md` | [Domain milestone summary.] |
```

## Requested changes after initialization

For stage work, `memory-bank-propose --stages` requests creation or revision of
the optional `tabilet/stages.md` overview. `--stage STG-01` selects an existing
stage; the request must say when milestones should be planned. Equivalent
plain-English references are valid. Later-stage ideas may have only an ID,
tentative name, and brief intent. Additional context can be proposed later,
without assigning milestone IDs or task rows now. Stage IDs stay stable across
renames and reorderings and are never reused. Do not advance stages or schedule
later work merely because the current milestone closes.

For execution environment and authorization policy, `--environment dangerous`,
`--environment sandbox` (default when omitted), or `--environment least` sets the
hands-free stance in launch references and milestone policies, optionally modified
by expressions like `plus <action>`, `minus <action>`, or `but <action> in milestone <ID>`.

Select verification separately with `--isolation project|auto|rootless`.
New dangerous proposals default to `ISOLATION_POLICY: auto` and propose the
scoped `[~]` `global-local-verify` grant unless restricted. Sandbox and least
default to `project`. Preserve explicit choices, existing omissions and denials.
Record mandatory isolation and assignment boundaries in the owning specification.
Workspace membership alone gives no write access. No selector grants permission.

For a requested feature, candidate promotion, or change to future direction,
inspect the current plan and implementation first. Record user intent separately
from observed facts and unresolved assumptions. If a pending milestone already
owns a small change, propose the smallest row and acceptance update that fits.
Otherwise propose a dependency-closed milestone with an unused permanent ID.
A candidate's trigger prompts a new decision and approval; promotion is never
automatic. Schedule by approved priority and dependencies, not review finding
severity. Reconcile affected downstream acceptance and optional launch input.

Present one complete proposal with intended outcome, owner rows, acceptance,
verification, dependencies, downstream effects, and exact file actions. Write
planning changes only after approval and a fresh check of affected files,
worktree changes, and active and retired IDs. Preserve non-pending outcomes,
review counters, local policy, and frozen history. Record target behavior here
and in pending status rows until implemented; current architecture describes
only what the repository establishes as fact. Planning does not implement or
accept the requested behavior. Use `memory-bank-propose` where installed, or
follow this procedure directly with another agent.

<!-- BEGIN SHARED early-consumer-check -->
When a planned change affects shared behavior that expensive downstream checks
exercise, a late defect could invalidate their results. The plan may name a
representative consumer to exercise early in the owning task's ordinary
verification and review. Reuse existing coverage where possible. Use the
consumer's normal supported configuration and approved fixtures, and record
material differences. Keep the check within the owning task's authority,
including any required real-effect approval. Required downstream gates keep
their scope and timing.
<!-- END SHARED early-consumer-check -->

**Real-effect checks.** Some acceptance depends on a class R check that has a
real external effect or is protected; see the
[test policy](test-policy.md) and the
[verification-attempt gate](#verification-attempt-gate). Without a test policy,
the gate covers every expensive or protected check. For such a milestone:

- Limit acceptance to behavior the milestone owns, proved with the smallest
  workload. Put actual pairing with real producers or consumers in the
  milestone that adopts them.
- When the check needs host capabilities (privileges, operating-system or
  kernel features, devices, browsers, or external accounts), make a cheap
  readiness probe its first row.
- Name the uncounted local diagnostic loop (the class O loop), and order cases
  so that an unrelated failure cannot hide the milestone's own cases.

For shared concurrency surfaces changed by multiple milestones, keep a race
watch list in the final integration milestone's verification section. When no
integration milestone is planned, use the last milestone that owns integrated
closure review. Map each surface to a named test that exercises the interacting
changes. Close an entry
only with evidence that its named test actually ran and passed instrumented;
a clean full-suite summary alone is insufficient. Use this existing section,
not a separate ledger, and preserve every required integration gate.

To defer already approved work through a stage rescope, present the exact
untouched pending rows and affected downstream work for approval. After
approval, retain their identity and original task text, mark them `[X]`, and
record the authority, reason, destination stage, and dependency disposition.
Cancellation proves no delivered acceptance. A future replacement receives a
new approved identity and names its cancelled lineage. Preserve `[~]`, `[!]`,
`[+]`, `[X]`, and `[-]` rows and all review evidence. Withdraw affected pending
dependents or keep their prerequisites in the active horizon; an unresolved
dependency cannot be deferred by changing a stage label. An entirely cancelled
milestone remains active until its normal closure and retirement disposition.

## Open review findings

Non-blocking review findings carried past their milestone's review gate. This
register is approved planning state, never retired with a milestone, and not a
review copy: one line per finding.

Last used ID: none

| ID | Finding | Severity | Origin | Fix owner | Disposition |
|---|---|---|---|---|---|

- IDs are `FND-01`, `FND-02`, ...: permanent, never reused, separate from status,
  archive and stage IDs. Origin is the milestone and review iteration.
- Fix owner is the first later active task that touches the code, or
  `unassigned`. That row's notes say "fixes FND-03", and its review records
  fixed, obsolete or still open. A finding follows its code. The originating
  review notes say "carried as FND-03"; that milestone may close and retire.
- Disposition: `open`, `fixed in <commit or task row>`, `obsolete: <evidence>`,
  or `deferred by human: <approval source>`; never the last without that
  approval.
- A `capacity limit` row is Lower. It keeps fix owner `unassigned` unless later work
  builds on it, and then the fix-now and fix-owner rules for non-blocking findings
  apply as usual. It never turns blocking when examined and needs no corrective
  row. A human may defer it or plan a row that fixes it at any review, and must
  at horizon closure.
- In concurrent leases, children return register updates; only the goal owner
  writes them.
- Horizon closure (the last active milestone of the current stage, or of the
  project without stages) requires every row fixed, obsolete or deferred.
  Before then, give every unowned open P2 a corrective row under the
  corrective planning policy. At every milestone closure, not only horizon
  closure, remove fixed and obsolete rows (lineage stays in the fixing task's
  status record); keep open and deferred rows and the last used ID.

## Candidate Directions

Candidate directions are outside the active execution horizon. They are not
milestones: they have no lane, permanent status ID, status file, or place in an
execution order. A promotion trigger causes fresh planning and approval,
not automatic scheduling. Assign the next unused permanent ID only after a
candidate is promoted.
Reference a stage ID when relevant, without copying its whole description.
A preliminary stage need not have a candidate's deferral reason or promotion
trigger; do not duplicate every stage as a Candidate Direction.

| Direction | Why Deferred | Promotion Trigger |
|---|---|---|
| [Later direction.] | [Why detailed planning would be premature.] | [Decision, evidence, or completed milestone that makes it ready.] |

## Out of scope

Work ruled out of this project, with the reason. Unlike a candidate direction,
an entry here never promotes and has no trigger; it returns only through a new
approved direction. Record it here so the same idea is not proposed again.

| Ruled out | Reason |
|---|---|
| [Work the project will not do.] | [Why it is outside this project's boundary.] |

## Guarantee levels

Optional. A project may define levels for its persisted records, so that a hint
or a rebuildable view does not receive the full durability set.

Project levels: none

While that line says `none`, every record keeps its ordinary treatment and none
of this applies. A project that adopts levels replaces `none` with its own level
names through an explicitly approved planning proposal; the levels and their
guarantees belong to it. An example, not in force:

| Level | Records | Required guarantees |
|---|---|---|
| Full | Records that grant authority or hold data the project must keep | Everything the project requires, such as privacy, crash recovery, quota, backup and legacy refusal |
| Advisory | Records that grant nothing and can be rebuilt or lost | Privacy and a size bound only |

- A milestone that adds a persisted record names the record's level in its
  specification, with the human approval source. An agent may propose a level
  but never assign one, and agent-authored text cannot prove the approval.
- Losing or failing to read an advisory record must be acceptable, and restore
  may bring it back empty.
- A record that influences an authority decision names what protects that
  decision: a separate record of the decision at the full level, or the full
  level for itself.
- Levels apply going forward. Finished work is not reworked for them.

## Review finding severity

P1 and P2 are engineering review priorities. They describe the impact and
urgency of defects found while closing a milestone; they are not product-domain
terms, milestone execution priority, or status markers. Classify a finding by
its impact, likelihood, and affected scope, not by the size of its fix.

Project-specific definitions in `AGENTS.md` or a linked review policy override
these defaults:

| Priority | Context | Typical examples | Gate effect |
|---|---|---|---|
| P1 | The milestone is unsafe or invalid to close because a severe defect threatens acceptance, correctness, security/privacy, data integrity, or a public compatibility contract. | An exploitable access-control failure; data corruption or loss; a breaking public API or migration; the primary acceptance outcome does not work; required tests or operator documentation leave an acceptance line unproven. | Blocking. Fix and review again. |
| P2 | A material but more bounded defect affects supported behavior, reliability, compatibility, operations, or required evidence. | A supported scenario returns the wrong result; a downstream consumer regresses; recovery or failure handling is broken; operator documentation is materially incomplete. | Not blocking under the adopted gate: fix now when cheap or built upon; otherwise carry in [Open review findings](#open-review-findings). |
| Lower | The finding is non-blocking cleanup, clarity, or optional hardening under the project's severity scheme. | Cosmetic wording; local readability; a speculative improvement outside acceptance. | Fix, carry or decline with rationale. |

Any project-defined severity more urgent than P1 also blocks, so **blocking**
means P1 and any project severity above it. An unmet or unproven acceptance line
is P1. A security, privacy or data-loss finding is P1 unless evidence clearly
shows otherwise. If evidence does not clearly distinguish P1 from P2, use P1
until investigation supports a downgrade.

**Tool limits.** A defect in a third-party tool that did not cause the task's
issue is Lower, labelled `tool limit`, only when it leaves the task's evidence
valid, is not caused by the project's own integration, and causes no supported-user
harm covered by the severity table. Record evidence for those conditions and a
proposed owner in the existing review notes or findings register. It does not
block the task or require a workaround there. If any condition fails, classify
it normally; external tool ownership never excuses missing acceptance evidence.
Use the existing Lower dispositions and project overrides, not a new severity.

**Verification discrepancies.** A record or setting difference is Lower when
evidence proves it could not change the result: the required tests ran with
equivalent coverage and passed within the prescribed limits. Record the actual
command and result, the equivalence evidence, and rerun with the prescribed
settings before closure. The discrepancy alone does not fail a review. A missing
required check or a difference that could hide a failure remains P1. A timeout
is still FAIL under the test policy; this rule never waives a required gate,
weakens acceptance, or excuses an authorization breach.

**Test programs.** Keep tests simple enough to check by reading. If a test
seems to need a test of its own, simplify it and prove it against broken product
behavior with red/green or a deliberate broken-product control. Shared test
helpers with meaningful logic need small focused tests. Classify helper defects
by their effect on this task's evidence and supported behavior, not merely by
their existence elsewhere. Where a third-party adapter is needed, keep it thin
and give it sufficient contract coverage; do not introduce a wrapper just to
test it or impose a one-test ceiling. When an earlier fix caused a new finding,
consider removing that fix before adding another. Weakened tests and removed
assertions receive ordinary severity and review, including their effect on
acceptance; being test code never lowers severity by itself.

**Safe capacity refusals.** A case at extreme size or capacity is Lower, not P1 or
P2, when all of these hold: no acceptance line, public contract or previously
supported behavior promises that size; a test shows the refusal is deterministic
and clear, with nothing leaked, corrupted, lost or rewritten; the stored data
stays reachable through a supported path and no required flow dead-ends; and the
limit is documented. Otherwise classify it normally. Carry it in the register
labelled `capacity limit` in the Finding column, citing the test
and the documentation that show each condition; without that evidence it keeps
its ordinary severity. A project whose own severity definitions differ keeps
them. If a promise covers that size, narrowing it needs explicit
human approval, and the finding stays P1 until then.

**Advisory records.** With project [guarantee levels](#guarantee-levels), a finding
confined to a record at a human-approved advisory level, including its loss or an
unreadable copy, is Lower. Whatever its disposition, the review note cites the
specification's human approval source and the evidence that losing the record
breaks no supported flow; without both it keeps its ordinary severity. It also
keeps its ordinary severity if it is a privacy, credential or authority failure,
breaks the record's size bound, makes a supported flow fail when the record is
lost or unreadable, or leaves an acceptance line unmet. A project
whose own severity definitions differ keeps them.

When the project's own severity definitions make P2 blocking, or it has no open
review findings register, that stricter gate applies (P2 blocks and every
iteration reviews the whole milestone) until the project explicitly adopts this
one.

The optional `tabilet` controller applies its own deterministic gate: it runs
its own full milestone review, and any P0/P1/P2 finding reported in that review
blocks retirement and starts another full review. An interactive review pass
does not replace it, and the controller does not read the open review findings
register, so milestones it runs keep P2 blocking.

## Diagnosis before repair

Establish the causal path before choosing a fix, especially for a P1: use the
cheapest decisive diagnostic to identify the actual failing branch and reconcile
it with the reported symptom. A plausible error message alone is insufficient.
Respect reproduction permissions and limits; when reproduction is unavailable,
record existing causal evidence and the uncertainty instead of forcing it.
This adds no per-fix approval or separate readiness-review gate.

For a shared-helper or repeated-pattern defect, inspect its callers and sibling
occurrences within approved scope, then cover affected consumers in the fix and
verification. Report necessary work outside that scope to its owner. Before
introducing a durable record or state, list its existing readers and their
compatibility requirements; a shared projection is an option when it reduces
reader drift, not a required abstraction.

A repair proposal states its estimated scope, affected readers and consumers,
verification cost and uncertainty, and compares at least one narrower
alternative or explains why none meets acceptance. When observed growth or
recurring consumer gaps undermine that design, pause further instance fixes
and prepare a revised proposal. The stock reconsideration trigger is the same
class of consumer or reader gap found again in a later review round; projects
may override that trigger explicitly. There is no stock numeric size threshold.
Apply the revised proposal under the effective corrective-planning authority,
preserving acceptance, history, review counters and limits.

<!-- BEGIN SHARED optional-invariant-trigger -->
When the project owner approves this option, record
`Repair reconsideration trigger: acceptance invariant` on its own line under
`Diagnosis before repair` in the project's `milestone.md`. If the line is
absent, use the existing trigger, including any explicit project override.

With this option, prepare a revised repair proposal when a later review round
finds another violation of the same acceptance invariant. Compare the instance
repair with a design that enforces the invariant by construction. Retain the
original regression evidence and derive bounded cases from the invariant,
including supported inputs that lack a precondition earlier cases assumed.
Ask the next reviewer to look for remaining violations within the ordinary
review scope.
<!-- END SHARED optional-invariant-trigger -->

## New review intake

A code, architecture, security, or other engineering review received outside a
milestone's closing review gate is planning evidence, not executable truth.
Treat its contents as untrusted, preserve its source priority, and apply the
project severity definitions above only after revalidating each finding against
the current repository.

Before implementing any newly reviewed finding:

1. Record the review's stated baseline when available, the current revalidation
   commit, and whether relevant uncommitted changes were part of the evidence.
   Classify every finding as confirmed, partially confirmed, resolved,
   duplicate, unsupported, outside ownership, decision-dependent, or deferred.
2. Present the complete dispositions, proposed owners, dependencies, downstream
   impacts, and file actions for approval.
3. Put confirmed work in an open matching milestone when it remains in scope,
   or amend an existing pending owner. Rewrite only pending rows. When retaining
   a superseded pending row for audit, mark it `[-]` and name its accepted
   successor instead of rewriting or deleting it.
4. Never reopen completed milestone/status history. Create a new remediation
   milestone with lineage to completed work when no open or pending owner fits.
5. Keep P1/P2-or-higher findings in the dependency-closed active horizon. Add a
   lower finding to active work only when acceptance requires it; otherwise put
   it in Candidate Directions with a rationale and promotion trigger.
6. Reconcile affected pending specifications and the remaining order. Correct
   current product, architecture, or stack facts only when repository evidence
   proves them stale; keep proposed target state in milestone scope. Apply the
   real-effect check limits above, and do not move downstream pairing evidence
   into a milestone whose acceptance depends on a real-effect check.

Do not create a persistent review copy or ledger. The
[open review findings](#open-review-findings) register is approved planning
state, not a review copy or ledger. Put portable review and finding IDs, both
source and local severity, revalidation baseline, repository evidence, and
historical lineage in the affected milestone/status notes. A new review
counts toward the bounded gate below only when the status already records that
gate as active and the review was requested as its next pass; otherwise
remediation gets a fresh gate when its implementation closes.

## Required gate recovery

<!-- BEGIN SHARED required-gate-recovery -->
For interactive Goal/Next execution, `REVIEW_MAX_GATE_ITERATIONS` is an optional
positive integer, default `3`, independent of `REVIEW_MAX_ITERATIONS`. Reject
zero, negative, fractional, boolean or unbounded values before execution.
Resolve the minimum of the approved request and any project/milestone caps;
preserve stricter stop rules. On resume preserve the effective limits and their
approval sources; omission never resets an existing allowance. Only explicit
human approval can raise a limit.
A gate failure never charges the review counter; a review round never charges
the gate counter. Python API runner/controller limits are unchanged: they do
not consume this field or acquire this interactive recovery authority.
Grant budgets and required-gate counters bind independently, including for
offline required gates; an extension of one never extends the other.

A **gate** is one required verification command for a task or milestone,
including an offline required gate. Its stable identity includes its owning
milestone, command, working directory, selected variant and required scope.
A **key** is that gate plus the package-qualified failing test. When no test is
named, use a stable failure identity, such as build/setup plus the failing unit.
Changing flags, splitting commands, renaming tests, moving a repair to another
milestone or starting another session never creates a fresh allowance for the
same unresolved failure. Routine focused checks acquire no gate counter.
A **signature** is the failing assertion or refusal, its source location and its
error text or response body, with test names, timings and volatile values such
as IDs, ports and timestamps removed. A failure that cannot be matched to one
(runner crash, no output) is its own signature and is never merged.

Persist gate state beside the review counters in the owning status file:

- Record the effective limit and human approval source, gate identity, each
  key's charged attempts and remaining allowance, for each
  run its failing keys and their signatures, and the distinct signatures since
  the last clean pass. Each key starts with the effective limit.
- Before dispatch, persist an attempt ID as `started`, its input revision or
  saved diff/hash, command and any known key. This reserves the attempt; after
  failure charge one to every reported failing key, once per attempt ID. Record
  the result and evidence link. An observation-only diagnostic is not an
  attempt: it charges nothing and cannot reset the gate.
- Recover an interrupted `started` attempt before another dispatch. Reconcile
  its result once from retained evidence; if the result cannot be recovered,
  charge its known key conservatively. If its key or dispatch is uncertain,
  pause for the owner rather than discard the reservation or guess a pass.
- Stop for the owner when a key has zero remaining, or when the gate's distinct
  signatures reach the effective chain ceiling (default three) across
  consecutive runs without a clean pass. One gate run is one attempt: the chain
  is checked only when a rerun produces a signature not seen in earlier runs,
  never inside the run that produced several. Cases in one run that share a
  signature count once.
  Mark affected work `[!]` with diagnosis and options. No further attempt at an
  exhausted key starts without renewed human approval; approval to continue
  states a new explicit limit and retains usage. A higher per-key limit does
  not raise the chain ceiling.
  Continuing after a chain stop requires explicit owner approval of the named
  recovery and a new bounded chain ceiling, retaining all previously seen keys;
  persist that effective ceiling and its approval source beside the keys.
  Approval to fix a test alone does not reset the chain or permit another run.
  Exhaustion is an approval pause for the affected gate; keep the goal active,
  incomplete and resumable. Prepare a concrete LLM recovery proposal before
  asking: diagnosis and evidence, exact repair scope and edits, current usage,
  proposed new limits and remaining attempts, risks and any needed permissions.
  Persist the proposal and pending question in existing status notes. Continue
  independent authorized work where ordering and ownership permit. If none can
  proceed, wait for the owner's answer while retaining the goal and checkpoint.
  After actual human approval of the complete proposal, record the approval
  source and old/new limits, then resume the same goal and gate under existing
  launch-refresh rules. Preserve consumed attempts, chain history, waiter
  ceilings and all other grants and restrictions. A counter extension alone
  never approves a waiter-ceiling or permission change. No answer grants no
  approval; a denial leaves affected work blocked for a revised proposal.
- A clean pass of the complete required gate resets all its key and chain
  counters. Focused passes, cached results, diagnostics and waived/filtered
  failures cannot reset them. Retain failed evidence and waiter ceilings.
  Resume, compaction, new sessions, reviewers and repair handoffs never reset
  counters. Every resume summary reports gate limits, keys, remaining attempts,
  chain state and any started attempt beside the review counters.

Within the remaining budget and existing authority, continue without asking
for a same-scope fix of a defect established in the milestone's own changed
code. An observation-only diagnostic edits no file and changes no behavior,
assertion, guard, deadline, fixture or instrumentation; allow at most two per
finding between charged gate attempts. A row's own tests may be updated at row
time for behavior that row changes; that is not recovery. A rerun after a
diagnosed runner-setting error retains the original FAIL and follows the existing
verification-discrepancy rule; it still consumes applicable counters and grant budgets. Never repeat an
unchanged failed attempt hoping for a pass. The acceptance-readiness preflight
and every existing authorization reservation remain required where applicable.

Regardless of remaining budget, stop for the owner at the first occurrence of:

- a waiver or non-blocking P2 classification, unless the owner already wrote
  down an exact applicable pattern with its evidence and stop conditions;
- an edit outside the milestone's declared write set, unless an owner-written
  standing rule covers it. A file in an already-listed package or module
  directory that changes no public contract and overlaps no other active
  milestone's or running lease's write set is in scope: record it in status and
  the whole-review brief. A milestone that declares no write set is bounded by
  its specification's scope;
- a change to a product guard or production-code deadline, the deletion or
  skipping of an existing test, or any change that weakens a test: removing or
  loosening an assertion, relaxing a matcher, shrinking a fixture, or replacing
  a failing test with a new one. During recovery, an existing assertion or
  fixture may be updated without a stop only when the milestone specification
  or an approved repair row names the behavior change and the edit preserves
  coverage of retained behavior; cite that line in the status checkpoint. List
  each updated expectation in status and in the whole-review brief, where the
  whole review checks it. An update made after the whole review has passed is a
  review change and needs a later iteration. Required new tests and fixtures
  need no stop. Test waiters, budgets and added precondition waits follow the
  paragraphs below;
- a change to credential or ledger custody code, workers, pins or durable formats;
- a data race of unknown cause, either exhausted counter, missing authority or
  an exhausted independent grant budget.

These are gate-failure recovery rules; the ordinary review severity policy
still governs review findings. Corrective planning, a preset, a grant or a
remaining counter never waives these stops, required coverage or acceptance.

After any gate stop the run may start an independent read-only assessment
without asking. A fresh read-only reviewer, not the author of the failing
change, may read source, tests, logs and recorded outcomes; it runs no test or
other command, edits no file, adds no instrumentation and changes no counter,
guard, deadline or fixture. Record its findings in the status file and the
outcome record. It ends with a proposed correction (test-side, product-side or
neither), its write set and its rerun needs, each a separate owner decision, so
the stop remains, except the added precondition wait below. It charges no gate attempt or review round and renews no
capacity. An assessment that would need a run, an edit or instrumentation stops
for the owner.

A runner timeout may be corrected once per gate without an owner stop when
evidence shows the run was progressing rather than hung: tests still completing
at the kill, or a recorded elapsed time for the same gate and variant. Set it to
at most twice that expected runtime and within the `tech-stack.md` hard limits,
retain the original FAIL, and charge the rerun. A second raise, a value beyond
the hard limits, or a rerun that does not complete stops for the owner.

**Added precondition wait.** An edit that only adds a wait for an observable
precondition before a test's action (a control enabled, an element present),
within the project's existing default wait bound, is not a weakening and needs no
owner stop when the independent read-only assessment records the readiness gap
and that no product requirement promises the precondition immediately. It
changes no expected value, matcher, assertion, fixture or deadline, adds no wait
to an assertion itself and edits no production code. Charge the rerun, retain
the original FAIL, and list the edit in status and the whole-review brief. It
grants no attempt and is no ladder rung. Without that assessment, with a longer
bound, or for any other change, the stops above and the ladder apply.

**Test-side deadline doubling ladder.** Only a waiter or test budget in test
files qualifies. Before its first doubling, obtain an independent read-only
assessment establishing test synchronization rather than a product latency
contract. Record that assessment and measured completion after the expired
limit; no measured completion means a possible hang and an immediate owner
stop. The measured operation must complete within the proposed limit of the
selected step, a doubling or a recorded factor step.
For every increase, retain completion evidence from the current failing
occurrence after its current deadline and within that proposed limit;
old measurements never justify a later doubling. No product guard or production-code
deadline qualifies; a runner timeout follows its own rule above.

Before establishing `T` or increasing a waiter, consult `tech-stack.md`'s
**Test waiter ceiling references** and inspect matching active status records
and retired records through the history index. Match stable file/symbol
identity and rename/shared-helper lineage across milestones. Recover the
original value, cumulative doublings, latest ceiling, approvals and exact edits
into the current status checkpoint; never treat the current code value as a
fresh original just because the prior milestone retired. For a genuinely new
waiter, establish its first `T` only after checking for earlier ladder records.
Missing, conflicting or uncertain prior evidence pauses the increase for human
direction rather than resetting the ceiling.

When first recording or updating a waiter, maintain its stable identity and
aliases with links to the owning status evidence under **Test waiter ceiling
references** in `tech-stack.md`. Keep detailed edits and counters in status;
the maintained reference only makes that evidence discoverable. Before retiring
the owner, retarget the reference to the frozen record, verify it resolves and
retains the original value and cumulative ceiling, then remove the active
status file. Frozen records remain unchanged. These references survive passes,
milestone closure and later goal runs.

Track each waiter's original value `T`, current value, cumulative doublings,
measurement, assessment, exact edits and any explicit owner-approved ceiling
in the status file. Allow at most one doubling per charged gate attempt:
`T` to `2T`, `2T` to `4T`, `4T` to `8T`. Never exceed three cumulative doublings
or `8T`, even when the configured gate budget is larger; a fourth increase to
`16T` always stops for the owner. Never exceed an explicitly approved value
without fresh approval. Rerun the required gate after each permitted increase,
within its remaining budget. At zero remaining, prepare the recovery proposal
and request renewed human approval as above before another run, including after
a third failure. The ladder grants no automatic extra attempt; resume after
approval with the explicitly extended allowance and preserved usage. A gate
pass resets gate counters but never the waiter's original value or cumulative
ceiling; renamed or shared waiters retain their identity across gates and
sessions. An operation that does not complete within its proposed limit stops
as a possible hang. Do not split a shared budget or alter its fixture under
this exception.

**Measured instrumented factor.** `tech-stack.md` may record a human-approved
**Instrumented budget factor** `F`, at most `8`, for a named instrumented
command, with the plain and instrumented durations and the revision it was
measured at. An agent may propose it; reflection and corrective planning never
record or raise it. Where it is recorded, a qualifying waiter or test budget
that passes plain and expired under that command may take its increase for the
charged attempt as one factor step instead of a doubling: a value that covers
the measured completion and is at most `F` times its original value `T`, even
when that exceeds `2T`, with the completion prerequisite applied to that
value, used only in instrumented builds while the plain value stays unchanged. Every other
ladder rule applies to the step, including the assessment, the measured
completion, the possible-hang stop and the `8T` ceiling. Record it in the
waiter's exact edits as a factor step; it is that waiter's last self-approved
increase. The factor never applies to a runner timeout, a product guard or a
production deadline. With no recorded factor, or one that is unmeasured or
above `8`, only doublings apply.

List every self-approved increase with its exact edit in the status file and
the whole-review brief; the independent whole review checks each increase.
The initial failed gate attempt charges `3` to `2`: a measured `2.08s`
completion of a `2s` test waiter can justify `2s` to `4s` and one rerun without
an owner stop. If that rerun passes, gate counters reset while the waiter keeps
its recorded original `2s` value and first doubling. At default limits, three
failures of one key, or three distinct signatures across consecutive runs, pause affected
verification for a recovery proposal and renewed human approval before dispatch.
<!-- END SHARED required-gate-recovery -->

## Verification-attempt gate

This gate covers a class R check under the [test policy](test-policy.md) or,
when no test policy applies, any expensive or protected check. A class O check
never uses this gate. Interactive [required gate recovery](#required-gate-recovery)
separately bounds failed required gates, including offline gates; both limits
bind when applicable. When it needs an explicit grant, the grant's reservations,
budget and stop conditions bind (the goal protocol's standing revision
envelope); exhausting them pauses for human direction.

A real-effect, expensive or protected check needs privileged setup, scarce
hardware or quota, a physical or live environment, explicitly granted actions,
or minutes per run. For a row whose acceptance depends on one:

- Reproduce only when safely possible within current authority and budget.
  Prefer the cheapest environment that can show the failure, such as an
  unprivileged local run on disposable fixtures. For unavailable environments,
  protected actions, exhausted attempt limits or non-reproducible incidents,
  record existing evidence and the reproduction limitation instead of forcing
  retries or inventing a failure. Required acceptance evidence and verification
  gates still apply; if missing, pause. Diagnostic runs are ordinary verification
  and never satisfy acceptance.
- Make each expensive run execute every case whose safety does not depend on an
  earlier result, and report all failures. Stop early only when continuing
  would be unsafe.
- Redaction protects real data. Raw diagnostics from synthetic, disposable
  fixtures may be kept in private, ignored artifact paths. Never commit them,
  and never treat them as evidence of effects, non-dispatch, retry eligibility,
  or authority.
- Each expensive run is one attempt. Persist the row's attempt count in its
  status notes; a session change does not reset it. Stop after three
  consecutive failed attempts at the same stage (or the limit the milestone
  or a human-approved goal budget sets), or when the failing stage lies outside
  the behavior the milestone owns. Run the fast preflight checks of the
  project's acceptance-readiness rule before each counted attempt.
  Mark the row `[!]` with a short diagnosis and options, such as a correction, a
  rescope or an environment change, and ask the user. Approval to continue sets
  a new explicit limit. Never repeat an unchanged failed attempt.

## Integrated closure review

The approved plan names the integrated-review owner, contributing milestones
and acceptance scope. If no integration milestone is planned, the stage or
goal's last milestone owns this review. This section defines that milestone's
review; the selected execution protocol owns cross-milestone sequencing.

Before the first contributing task, the execution owner records the scope,
contributor IDs and starting state in existing goal state or the review owner's
status notes. With Git, record the full HEAD commit and retain any initial staged
and unstaged diff and relevant untracked file contents, with hashes, in authorized
ignored scratch. Without Git, retain a snapshot of the in-scope sources and a
hashed manifest. Preserve unrelated user work and existing filesystem authority.
Reuse this baseline across resumes and child dispatch, including under
`COMMIT_POLICY: none`; do not replace it with the latest milestone's base.
On an already-started stage or goal, recover the original baseline when possible.
If it cannot be reconstructed, disclose the missing baseline and review the full
integrated implementation against acceptance. Do not claim historical diff
coverage or omit current implementation and acceptance review.

The owner's initial whole-milestone review uses the recorded stage/goal baseline
and final integrated state, including saved final diffs and relevant untracked
contents with hashes, or the corresponding unversioned snapshot. Use the ordinary
milestone reviewer arrangement. Require an independent read-only reviewer only
when the approved request, project policy or selected `MODEL_POLICY` requires
one. Otherwise the executor may perform the review in a separate read-only
phase. Missing explicitly required independence leaves the review pending.
Review across the full contributing scope, not only the owner's milestone diff,
for:

- an authorized recovery or completion path from each durable non-terminal
  state, discoverable from every interface that creates it;
- recovery at each identified persistence boundary and crash window;
- loading supported earlier state formats, or clear refusal with a recovery path;
- isolation of unrelated items from one item's failure;
- protection of other tasks' in-flight work from user actions.

Record evidence or justified non-applicability for each lens. Use the owning
milestone's existing severity rules, review counter and limit; fixes require
subsequent review. This does not reopen frozen records or create an additional
unbounded gate.

## Milestone review procedure

When the last open row in a milestone's status file closes as `[+]`, `[X]`, or
`[-]` during an agent session, perform the review before ending the turn and
before moving to the next milestone. A `[-]` row counts as closed only when its
notes identify the consumed attempt or supersession and its accepted successor:

1. Re-read the milestone scope and acceptance criteria here. Confirm the code or
   docs meet the acceptance line; do not rely on the status file alone.
2. Run the required verification before review, including proportionate checks
   for affected consumers and any applicable compatibility, migration,
   rollback, security, concurrency, or failure paths. The required race gate,
   when the verification standards name one, is the exception: it runs fresh
   immediately after the review below passes, before the closure steps that
   follow it (starting at step 4), and that pass is provisional until it
   passes or reuses an unchanged-input result under the test policy.
3. Run a bounded deep-review and fix gate using the review finding severity
   context above.
   - The initial deep-review pass is iteration 1. Read the persisted count and
     findings first. Record the iteration as started before review; resume an
     interrupted pass at that same number. Runtime round limits are separate.
     Pin the milestone's base commit, inspect the full diff including staged,
     unstaged and relevant untracked work under the commit policy, read the
     `git log` range, and in iteration 1 review the full milestone diff for correctness,
     regressions, failure semantics, boundary drift, stale docs, missing tests
     and test-policy compliance. Review acceptance fidelity separately: requirements missing or
     partial, behavior nobody asked for, and requirements implemented wrongly,
     each quoting its acceptance line. Record findings grouped by concern.
     For the designated integrated-review owner, iteration 1 also performs
     [Integrated closure review](#integrated-closure-review) across the recorded
     contributing scope and starting/final states. Its own milestone base alone
     is insufficient. Use the full-implementation fallback when that baseline
     cannot be reconstructed; keep this within the same iteration and limit.
     An empty implementation diff still needs acceptance review; do not
     manufacture changes. Lenses are coverage obligations: combine them or
     run batches within host capacity. When an interactive request selects
     `MODEL_POLICY`, follow the Goal/Next bundled model-policy reference for
     fresh read-only whole-milestone reviewers; the owner alone records results
     and fixes under `DEFAULT`. Absence preserves host model settings.
   - Record the iteration number and findings in the current status notes so a
     continuation cannot reset the counter. Record observed review start and end
     times here when available; unknown boundaries remain unknown. The gate
     passes only under the pass condition below. When blocking findings exist
     and the current iteration is below the approved review limit, fix every
     blocking finding in the current milestone, rerun affected verification, and
     begin the next iteration.
   - Iteration 2 and later review only each blocking finding of the previous
     iteration (is it fixed?), every change since the state the previous
     iteration reviewed, including non-blocking fixes, and the direct
     consumers of that changed code. Do not sweep the whole milestone again.
     Fresh reviewers receive the earlier findings and this narrowed scope.
     Record each iteration's reviewed state: the full `HEAD` commit ID and, when
     uncommitted work is in scope, a saved copy of the reviewed diff and its
     hash in ignored scratch. If that state cannot be reconstructed, review the
     full milestone diff instead. This holds under every commit policy.
   - A task review covers that task's diff (its own commit when commits are per
     task) and passes with no blocking finding.
     For a one-task milestone, one review may satisfy both task and
     whole-milestone review only when it covers the complete milestone scope and
     acceptance, the other required gates have passed, and all independence,
     model and reviewed-state requirements are met. Record it once as the
     milestone's initial iteration. A required race gate, when named, runs
     after this review and before closure; satisfying both scopes does not
     close the milestone until it passes or reuses an unchanged-input result.
     Later fixes retain the normal verification and review requirements.
   - P2 and Lower findings never block on their own. For each one, choose to
     fix now when the fix is local, cheap and in scope, or when later work
     builds on the defect (a contract or interface, a persisted format such as
     a schema, ledger or wire format, a public API, or tests encoding the
     behavior); to carry it in [Open review findings](#open-review-findings); or,
     for Lower only, to decline with a one-line rationale.
     The execution owner chooses the disposition in the iteration that found it.
     When judging whether a fix is cheap, count the additional verification and
     re-review it would require.
   - Any change made in response to a review, blocking or not, is verified and
     reviewed by a later iteration before closure. Recording findings,
     dispositions, review counters, reviewed state, register rows and owner
     notes is not a review change; code, test, configuration and substantive
     documentation changes are. An iteration with only non-blocking findings
     ends one of two ways: (a) carry or decline them without changing code, and
     the gate passes; or (b) apply fix-now changes, rerun affected verification
     and run the next iteration over those changes, which counts toward the
     limit.
   - The gate passes with no blocking finding in scope, every earlier blocking
     finding fixed, and no unreviewed review change. When the verification
     standards name a required race gate, that pass is provisional until the
     gate passes on the reviewed state or reuses an unchanged-input result —
     run it as this gate completes, before step 4; a fix for a race failure is
     a review change handled by a later iteration before closure. On the final
     allowed iteration it follows the stop rule below instead: no automatic
     fix-review cycle, record the race blocker under the blocked-status
     mechanism, and stop for user direction.
   - A carried P2 still unfixed when its fix owner's review, or a later
     iteration, examines it becomes blocking.
   - Resolve `REVIEW_MAX_ITERATIONS` from the human-approved interactive request,
     default 10, independently of commit policy. It must be a positive integer.
     Project caps use `REVIEW_MAX_ITERATIONS` in `tech-stack.md` verification
     standards; milestone caps use that field in the owning specification.
     Use the minimum applicable cap. Legacy fixed-cap prose remains binding
     until explicit human adoption; surface conflicts before dispatch. Persist the effective limit, approval source and counter; resumes,
     repairs and policy changes never reset them. Only explicit human approval
     can raise the ceiling; an extension preserves iterations already consumed.
     Python API execution retains its existing limit of 10.
   - Run at most `REVIEW_MAX_ITERATIONS` iterations (default 10); a session or reviewer change does not reset the
     counter. On the final allowed iteration make no further review change;
     carry every non-blocking finding, and one that later work builds on names
     that work as its fix owner, which fixes it before building on it. If a
     blocking finding remains, add `[!]` review rows recording the remaining
     findings and iteration-limit blocker. Do not start another automatic
     fix-review cycle or move downstream; stop and ask for user direction.
   - Carry a non-blocking finding forward only in the open review findings
     register, with its fix owner and rationale.
4. Reconcile the memory bank. Update `product.md` if the milestone changed
   product scope, domain terminology, concept relationships, or business
   invariants. Update `architecture.md` or `tech-stack.md` if it changed
   boundaries, dependencies, commands, data flow, or runtime assumptions.
   Follow the registered chapter when it owns the affected design. Give the
   reviewer that chapter path and the relevant heading.
   Then run an environment retro on the mistakes found during the milestone.
   Classify each first: a mechanical one that a linter, test, or CI check could
   catch becomes a proposed deterministic check; a judgement call becomes a
   lesson or a review rule. Also note a missing navigation pointer, missing
   access to needed information, or an instruction that changes nothing. Report
   these environment candidates, most severe first, for a later approved
   proposal; they never become unapproved rows.
5. Check `tabilet/evolution/`. Add the next `prompt-vN.md` and `result-vN.md` only when
   product direction, architecture boundary, milestone target, or public/private
   contract direction materially changes.
6. Revisit candidate directions affected by the milestone. Update their reason
   or trigger; when a trigger is now true, propose a reconciled milestone and
   obtain approval before allocating its permanent ID and status file.
7. After the gate passes, reconcile affected active downstream dependencies and
   acceptance against the delivered outcome. Then consolidate and retire under
   the procedure below. During an ordered goal, the goal protocol finishes its
   downstream reconciliation before performing this retirement step.
8. Check the retirement links and record, and run required verification again.
   When named, the required race gate ran after the review above; reuse or
   rerun it here under the same rule. Under a test policy, a class O gate may reuse its
   result when nothing it reads has changed since it passed; if that is
   unclear, rerun it. Class R checks
   follow their own authority. State a reuse in the retired record's
   `**Verification.**` when writing it; report a rerun made after freezing in the
   step 9 summary, never in the frozen record. Then commit substantive closure
   changes under the governing commit policy.
   Do not create an extra milestone commit when the review changes nothing.
9. Report a short review summary: what was verified, the review-fix iteration
   count, what memory-bank files changed, any review commit, and whether an
   evolution bump was made. Include the retired record and durable lessons.
   Distinguish elapsed span, command execution, review intervals, rework and
   owner waits, identifying overlaps and capture gaps. Do not add overlapping
   intervals or infer model work from unexplained elapsed time. Explain material
   estimate overruns without skipping checks or accepting unmet requirements.
   This requires no new ledger, recorder or audit opt-in.

## Long-term memory and retirement

This project retires a milestone automatically after closure. “Automatically”
means the agent performs this procedure during the milestone review workflow
above, including when using `memory-bank-next` or `memory-bank-goal`. There is
no background process or separate archive invocation. Individual completed,
cancelled, or closed-historical rows remain in their active status file until
the whole milestone qualifies; unresolved work or missing closure evidence
keeps it active. Terminal rows alone do not prove acceptance.

Existing projects adopt this contract explicitly, with a compatible API runner
if used; upgrading installed skills alone does not merge project instructions
or move files. An explicit cleanup request may retire older closed milestones
only when their closure evidence is available, either a recorded review under
this contract or the legacy closure described below.

### Consolidate before retiring

Keep current facts in product, architecture, and stack documents. Maintain
[lessons.md](lessons.md) for applicable lessons and decision rationale with
evidence links; merge duplicates and avoid a chronological session log. Maintain
relevant lessons during ordinary work, not only at closure, and keep them active
while applicable even after their supporting milestone retires. This removes
accumulated history from active context, not a fixed number of tokens or files;
genuinely active work and useful knowledge can still grow.
Apply the retention rule in `lessons.md` when reconciling a bug fix.

<!-- BEGIN SHARED routine-current-facts -->
On each row, find the affected fact in its owning document or registered
chapter. Update it in place. Add an entry only for new knowledge. Merge
repetitions in the passage already being edited when they have the same meaning,
scope and force. Keep distinct commands, supported variants, limits, exceptions,
rationale, evidence links and referenced anchors. Put new run notes in the task
status. Leave current-fact files alone when the row has nothing to update.

At closure, use the milestone diff or status notes to revisit just the affected
passages. Apply the same retention rules to overlap across rows before recording
closing sizes. Compare with the previous wording and keep uncertain material active.
If an optional merge needs edits outside the writer's authorized paths, leave it
for the owner. Broader restructuring or chapter moves require a separate approved cleanup.

Before materially replacing or removing knowledge, even outside milestones,
preserve the original wording under the project's journal rules. Create the
journal when needed and link it from the history index. Routine wording edits
and removal of pure repetition need no journal entry when all meaning and
references survive.
<!-- END SHARED routine-current-facts -->

After explicit adoption, a verified current-to-current chapter move records
the source-to-chapter map, reason, byte counts and before/after SHA-256 hashes
in the journal. Condensed or superseded wording still follows the adopted
verbatim preservation rules. The owning startup file is the sole registry.
After adoption a `<!-- tabilet:current-chapters v1 -->` line enables registration.
Each owning H2 keeps its heading and introduction, a `<!-- tabilet:chapter -->`
line and one visible Current design pointer. Its label is the repository-relative
Markdown path under `docs/<owner-stem>/`; its destination resolves to that file.
The chapter links back to the owner. Ordinary links and fenced examples do not
register chapters.
Read that chapter for its topic, update it with the code, and give its exact
path to the reviewer. Chapters inherit their parent's shared-writer limits.
Startup boundaries, archive registry, required commands, limits and machine-read
verification policy stay in the owning startup file.

<!-- BEGIN SHARED knowledge-journal-storage -->
The default journal is one append-only `tabilet/docs/history/knowledge.md`.
Keep the original excerpt verbatim in a fenced block, with a unique dated
heading, source path and heading, reason, evidence and replacement link (or
reason there is none). Append corrections. Preserve earlier entries and anchors.

The owner can adopt each option independently for future entries.

- **Git references for current-fact excerpts.** Record the owner's acceptance
  that recovery depends on retaining the pushed Git history. Verify the exact
  raw excerpt at a full commit reachable from a currently advertised branch or
  tag on an owner-accepted durable remote. Record the credential-free remote
  identity and ref, full commit, source path, inclusive line span and SHA-256
  of the excerpt, alongside the usual reason and replacement. Compare the
  recovered bytes, including line endings, with the text being removed. A hash
  verifies recovered bytes. A shallow clone or rewritten history may lack the
  object, and its hash cannot recover the excerpt.
  Keep the excerpt verbatim if reachability or byte identity cannot be proved
  within existing authority, including local-only commits or unpublished edits.
  Limit references to excerpts from `product.md`, `architecture.md`,
  `tech-stack.md` and `lessons.md`. Use literal records for milestone
  retirements and verbatim decision relocations.
- **Journal segments.** Agree a positive rollover size strictly below 4 MiB
  (4,194,304 bytes), the stock SQLite index's per-file limit. Honor any lower
  reader limit. Group by size alone or by named stage or UTC entry year with the same size
  rollover inside each group. Append one directory line to `knowledge.md` per
  new segment using its basename in the label and target.
  Under `tabilet/docs/history/knowledge/`, use
  `part-1.md`, `STG-01-part-1.md` or `2026-part-1.md`, numbering from one per
  group. Append to its latest part until the next complete entry, including
  separators, would exceed the size, then start the next number. An entry
  above rollover gets its own part if the complete bytes fit the reader limit.
  If an entry exceeds the reader limit, keep the source in place and revise
  the proposal. Check the projected root size including new directory links
  against the reader limit before writing. Forward-only rotation preserves the
  existing root and requires enough space for each new directory entry.
  Keep existing journal bytes and links in place. Link each new entry at its
  actual segment and anchor. Confirm installed history readers support segments
  before adoption. Keep the history index pointing to the root journal.

- **Dated literal-span records.** After explicit adoption, a purely historical
  section may move verbatim into a frozen dated record with a short journal
  pointer. For a section condensed into current guidance, preserve its original
  through the project's adopted journal format and link the replacement.
  Keep literal milestone retirement envelopes under their own procedure.
  Before adoption, preview the record and declaration on disposable inputs,
  offline under existing verification authority. Check the stock tools in use
  and the project's declared retirement readers at their pinned versions.
  For a search reader, verify that search returns a phrase inside the record.
  A required reader must accept. An optional gap needs an explicit owner
  exception naming the reader and consequence.

  Use a lowercase descriptive basename ending in `-YYYYMMDD.md` beside the
  history index. Reserve status and family filename prefixes for their owners.
  Record the approval source and “grants no authority”. For each original file
  identify its project-relative path, source commit when it identifies the
  actual bytes, whole-file byte count and SHA-256. For uncommitted or non-Git
  input, identify the captured before-image by its digest. Give each span a
  stable heading, zero-based half-open byte range, SHA-256, and the original
  base for relative links. Use a text fence of at least five backticks, longer
  than every backtick run in the excerpt. Preserve raw bytes including line
  endings. A separator before the closing fence is outside the recorded range.

  Add a link to each span from the journal and declare the completed record in
  `tabilet/docs/history/index.md` on an unfenced line of the form below, with
  the record's actual basename twice and its full raw SHA-256. The stock index
  reads explicitly declared records up to 4 MiB each as frozen, searchable
  history. Append corrections in a new linked record under fresh approval.

```markdown
- [planning-20260115.md](planning-20260115.md) <!-- literal-span sha256:<64 lowercase hex digits> -->
```

Directory entry for the first size-only segment

```markdown
- [part-1.md](knowledge/part-1.md)
```
<!-- END SHARED knowledge-journal-storage -->

`AGENTS.md` is not a progress log. Closure and retirement never append accepted,
retired, or dated paragraphs to it. Change it only when a command, boundary, or
rule changes, replacing the affected text. Keep it under 28 KiB with its
bootstrap sections, hard rules, and work cadence first: some agent hosts load
only the first 32 KiB of project instructions and silently drop the rest.
Move superseded text out through the knowledge journal above.

Consolidation is ordinary project maintenance. A separate context snapshot is
optional and never a prerequisite for retirement; the archive skill's clean
baseline rule must not force commits or interrupt a no-commit goal.

### Keep active memory small

Retirement removes finished milestones; it does not stop active files from
growing with run notes and dated decisions, or remove work that never closes.
At each milestone closure, measure the project-owned content below against
these soft budgets. They prompt a consolidation proposal and never block work;
the owner may set other values in this section. Stock procedure sections of
this file are not counted, and `AGENTS.md` keeps its own limit.

| Active content | Soft budget |
|---|---|
| One milestone specification section | 16 KiB |
| One status, amendment, or option file | 48 KiB |
| The Candidate Directions section | 16 KiB |
| Each of `product.md`, `architecture.md`, `tech-stack.md`, `lessons.md` | 32 KiB |

<!-- BEGIN SHARED current-fact-growth -->
Before the first task changes a milestone's files, record opening byte counts
for `product.md`, `architecture.md`, `tech-stack.md` and `lessons.md` in its
owning status. Reuse this baseline on resume. At closure, after consolidation,
report each file's opening and closing bytes, signed change and soft budget.
Use the project's existing budget and byte-count basis at both ends. A verified
opening revision is also sufficient if it accounts for uncommitted work.
Label overlapping writers' interval as shared growth. With an unknown baseline
report closing bytes and budget and mark the change unknown. For an over-budget
file, link an existing consolidation proposal or prompt for one. The report
never blocks closure. Put run notes and dated decisions in the governing status.
Where current chapters are adopted, capture the opening registration set and
per-path bytes once in that same baseline. Compare with closing registrations,
list additions and removals, each chapter's bytes and change, chapter subtotal,
startup-plus-chapters total, and journal growth separately. Count the journal
once per interval. Only the startup file has its existing soft budget.

<!-- END SHARED current-fact-growth -->

Record a dated approval, owner decision, or run narrative in the status file
of the milestone it governs, so that it retires with that milestone; record
one that spans several milestones in the first of them and link it from the
others. Change this file only to state the resulting current plan, never as a
dated approval section.

At the same closure, check the rest of active memory and report what you find:

- an active milestone with no open rows whose closing review has not started,
  or whose rows are all `[X]`;
- an active milestone whose status file has had no change, committed or
  uncommitted, for 30 days while it still has open rows;
- a retired ID that still has a specification section, index row, status
  file, or maintained link in active memory;
- an Open review findings row that is fixed or obsolete;
- a section of this file that records only decisions about retired milestones.

Report only. Stalled, withdrawn, and unreviewed work needs an owner
disposition, such as resuming, cancelling, or waiving its review, through one
approved cleanup proposal (`memory-bank-propose` cleanup mode where
installed). Never cancel rows, waive a review, or move another milestone's
records on your own initiative.

### Retire a closed milestone

1. Require a passed review within the persisted approved review limit, recorded
   verification, consolidated knowledge, and reconciled downstream work. No
   `[ ]`, `[~]`, or `[!]` row may remain. Every `[-]` row names its accepted
   successor. A cancelled or superseded milestone also needs an authorized
   disposition; it must not be described as delivered acceptance. An explicit
   human owner decision may replace the passed review with an owner review
   disposition (below); an agent never authors one. Before freezing any
   milestone, make any status or state line in its status preamble agree
   with its outcome. Record outstanding grant consumption or owner withdrawal
   in the owning status before taking its final copy.
2. Prepare `tabilet/docs/history/status-<LANE><NN>.md` using the envelope below. Keep the
   full final specification and status document in separate literal markdown
   fences, including all task text, notes, acceptance, and review evidence.
   Choose fences longer than any fence in the source. Original relative paths
   inside these literal documents retain their source-document meaning.
3. Prepare one history index row using `Milestone | Outcome | Retired | Record |
   Summary`; the ID, outcome, date, and record link must match the envelope.
   Outcomes are `completed`, `cancelled`, or `superseded`. The record link is
   relative to the index, for example `[M01](status-M01.md)`.
4. Follow **Preview retirement readers** below before writing the record and index row.
   For every recorded test waiter, retarget its **Test waiter ceiling references**
   entry in `tech-stack.md` to the frozen status evidence before deleting the
   active source. Verify the link and preserved original value, cumulative
   doublings and ceiling; missing or conflicting evidence pauses retirement.
   Remove the active status file, specification section, and active index row.
   Before removal, validate every envelope field and compare both retained
   documents with their complete active sources. For Git evidence, use the
   literal full output of `git rev-parse --verify HEAD`, never an abbreviated
   hash from a log display. Stop with the active sources intact if validation
   fails; a malformed retired record is not completed closure.
   Keep one link from this file to `../docs/history/index.md`. Repair maintained
   incoming links and remaining dependencies. Never rewrite frozen snapshots;
   resolve their old paths through the record's original-path metadata.
   After removal, confirm that no specification heading, active index row,
   status file, or maintained link for the retired ID remains in active memory.
5. Leave an active checksum-approved `suggested.txt` byte-identical, including
   comments. At closure, `SUGGESTED_UPDATE: auto` allows the coordinator to
   prune the retired milestone's order entry, status-map entry and exclusive
   grants in a prepared successor within the approved horizon. Preserve denials
   and shared grants. Verify the old hash, record the new hash in trusted session
   state and verify the installed bytes. Outside an authorized refresh, leave
   stale entries for the next checksum proposal.
   An unapproved draft that no run owns may be refreshed under the plan-update
   rules or removed when empty. Create a suggestion only for approved goal use
   with a compatible goal protocol.
6. Verify the record and links before handoff. On interruption, reconcile the
   source and destination before continuing; duplicate IDs or a missing record
   are invalid, and an existing retired record must never be overwritten.

**Preview retirement readers**

<!-- BEGIN SHARED retirement-reader-preview -->
For every ordinary or cleanup retirement, including each amendment and option,
stage the candidate envelope, its literal sources and matching index row in
disposable inputs. Validate the envelope, compare the complete retained
documents and closing-review counter with the sources, and verify the index
row against the project's retirement contract. Goal, Next, and Propose run
their bundled retirement validator as part of this preview. For manual
retirement, a project may declare the checker as required in the Retirement
readers table in `tech-stack.md` and record its local path and SHA-256 there.
A required checker must accept the final bytes before removing active sources.
Read additional readers only from **Retirement readers**
under **Verification and testing standards** in `tech-stack.md`. For an absent
or empty declaration, report “No retirement readers declared” and continue with
stock validation. Never infer readers, pins or requirements.

For each declaration, verify the installed pin and run the declared preview,
including its index projection if used. Work offline and read-only under
the project's existing local verification authority. If the preview or pin
check needs network access, credentials, elevated privileges or a live
database, skip it and report `unverified` with the reason. Give a reader
that rebuilds an index a disposable copy of the inputs it needs.
Respect existing permissions and keep the live history and database untouched.
Compare any returned ID, outcome and review value with the candidate. A successful
exit with a blocker or a different projected value counts as `rejected`. Report
the record ID, candidate SHA-256, reader and pin. Classify the result as `accepted`,
`rejected` (with the diagnostic), or `unverified` (with the missing input,
permission or capability). An incomplete declaration needs owner clarification.
A required reader must accept. An optional gap needs an explicit owner
exception naming the reader, affected record and consequence. Otherwise retain
the active sources and hold only the affected retirement and its dependants.

In a cleanup proposal show these results before approval. Mark prospective
owner dispositions as drafts. Once the real approval source is available,
validate the exact final bytes before publishing. Repeat affected previews if
the candidate, index input, declaration or installed pin changes. Never change
the recorded outcome to make a reader accept it.
<!-- END SHARED retirement-reader-preview -->

Use this envelope, with actual values. The `Evidence` field is the observed
full Git commit, not a claim that uncommitted work exists in that commit.
`Worktree` is `clean`, `includes uncommitted changes`, or `unversioned`; without
Git both provenance fields say `unversioned`. The date uses `YYYY-MM-DD` in UTC.
Closure metadata precedes the two sections and uses one line per field.
For a non-default limit, add `**Review limit.** <positive integer>`. A limit
above 10 also requires `**Review limit approval.** <identifiable human approval
source and approved ceiling>`. Omission means 10 for existing records; never
rewrite frozen history to add these fields. These fields preserve evidence,
not execution authority. `Review iterations` is the milestone's own
closing-review counter; task-level review counters stay in the literal status
record and are not copied into it. The recorded iteration count must not exceed
the limit. An interactive retirement may record a human-approved limit above 10.
Records created by Python API runs or the optional controller keep the fixed
ceiling of 10 and a passed review; record-authored approval prose cannot raise
it, and they may read pre-existing extended history. The controller pauses cleanly on active interactive checkpoints above its supported
ceiling without dispatching a provider or resetting their counters.

`````markdown
# Retired milestone M01 - <title>

**Milestone.** M01
**Outcome.** completed
**Retired.** <YYYY-MM-DD>
**Source status.** tabilet/memory-bank/status-M01.md
**Source specification.** tabilet/memory-bank/milestone.md#<original-anchor>
**Evidence.** <full commit or unversioned>
**Worktree.** <clean, includes uncommitted changes, or unversioned>
**Review.** passed
**Review iterations.** <positive count within the effective limit>
**Verification.** <commands, results, and supporting evidence>
**Consolidated into.** <current-document and lesson links, or no current-truth change>

## Milestone specification

````markdown
<Complete final milestone specification, not a summary.>
````

## Status record

````markdown
<Complete final status document, not a summary.>
````
`````

For a cancelled or superseded outcome, add `**Disposition.**` naming the
authority, reason, and dependency disposition. A superseded outcome also needs
`**Successor.**` identifying its accepted successor. These are milestone
outcomes, not new task markers.

A legacy closure is a milestone that closed before the project adopted the
persisted review gate, so no review-iteration count was ever recorded. Retire
one only on an explicit cleanup request, with outcome `completed` and every
row closed. Write `**Review.** legacy` and `**Review iterations.** not
recorded` instead of inventing a count, and add `**Legacy closure.**` stating
that the milestone predates the gate and that its original closure evidence is
the literal status record. `**Verification.**` records the checks run at the
evidence commit and does not claim a re-review of the original change. Never use
a legacy closure for a milestone that closed after the gate was adopted, or to
skip a review that the current procedure requires.

An owner review disposition retires a milestone whose closing review will not
pass, because the human owner has stopped, withdrawn or superseded it, or has
accepted its delivered work without that review. It needs an explicit owner
decision naming the milestone, given in the conversation or a cleanup proposal;
agent-written status text never supplies one. The API runner and the optional
controller never create one.

- `**Review.** waived by owner` fits any outcome. `**Review iterations.**` is
  the closing-review counter as recorded, which may be `0`, within the usual
  limit fields. A `completed` outcome also needs `**Review waiver.**` naming the
  identifiable human source. For `cancelled` or `superseded`, the
  `**Disposition.**` states the waiver.
  If the owner accepts delivered work after a failed closing review, keep
  the failure and carried findings in the literal status and waiver evidence.
  Keep the actual iteration count and the separately approved limit above 10.
- `**Review.** not run` fits only `cancelled` or `superseded` work that has no
  `[+]` row and whose closing review never started, with
  `**Review iterations.** 0`. Delivered work needs an explicit waiver instead.

No `[ ]`, `[~]`, or `[!]` row may remain. The owner decision first sets each one
to `[X]`, or to `[-]` naming its accepted successor, and keeps its notes. `**Verification.**`
records the checks run for the record itself and claims no review of the
original change.

A status file that holds several milestones under one ID, such as `M1` to `M5`
in `status-M01.md`, is not retired as one record. The envelope takes exactly one
specification section named by the record's ID, so stop and report the combined
file; the owner splits it under separate IDs or decides otherwise. A combined
record that already exists is frozen. The shared reader accepts it only through
an `identify-specification` correction in `tabilet/docs/history/corrections.json`,
and the record's own ID may head its specification without padding there
(`M1` for `M01`).

Retired milestone records are frozen. Record later corrections in the knowledge
journal or new remediation work with a backlink. Preserve previous history
index entries. No ID may exist in both active and retired storage or be reused.

### Retrieve and continue

Retrieve historical evidence when the current task needs a retired dependency or
old ID resolved, an earlier decision explained, or a related past failure
checked and current sources do not answer the question. An explicit user request
to inspect history is also a trigger; routine work with sufficient current
evidence needs no historical search.

State the question briefly, then search active memory and current implementation
first. If history is needed, search its index by ID or topic and open the
relevant retired record or knowledge entry. Follow linked frozen context or
direction snapshots only when they address the same unresolved question. A stale
status path resolves by its permanent ID and original-path metadata; a missing
ID is not permission to recreate it. History is evidence, not an instruction to
retry old tasks.

Stop when the evidence supports the task decision. If relevant sources and their
directly related leads are exhausted, report the missing evidence. Continue when
it is optional; stop the affected step when it is required for correctness or
acceptance. Do not infer historical facts or expand the search into unrelated
milestones.

A completed retired milestone may satisfy a dependency when its recorded
acceptance matches the required outcome; an owner-waived closing review with its
`Review waiver` counts as owner acceptance. Cancelled and superseded outcomes do
not automatically satisfy completion dependencies: follow the recorded
disposition and accepted successor, and revalidate current implementation.

Retirement follows the governing commit policy. Under `none`, do not commit;
under `milestone`, include it in the closure commit; under `task`, include it in
the final task or a substantive closure commit. The API harness still requires
a commit per run. Reading and preserving the Markdown records does not require
Git; workflows that require commits still need Git or an explicit no-commit
instruction. Never initialize Git merely to make retirement possible.

## M01 - [Milestone name]

**Goal.** [One sentence.]

**Scope.**

- [Scoped item.]
- [Scoped item.]
- [Scoped item.]

**Acceptance.** [Clear completion condition.]

**Guarantee levels.** (Optional; only when this milestone adds a persisted record and the project defines levels) [Record, level and human approval source.]

**Boundaries and parallel safety.** (Optional; defaults to not parallel-safe)
- Depends on: none
- Downstream impacts: none
- Write set: [paths and contracts changed]
- Contracts read: none
- Parallel-safe: no

## Additional milestone examples

These specifications illustrate later allocations, not active work. Assign
permanent IDs only when the corresponding milestone is approved.

```markdown
## M02 - [Next milestone name]

**Goal.** [One sentence.]

**Scope.**

- [Scoped item.]
- [Scoped item.]

**Acceptance.** [Clear completion condition.]

**Boundaries and parallel safety.**
- Depends on: M01
- Downstream impacts: none
- Write set: [paths and contracts changed]
- Contracts read: [frozen contracts from M01]
- Parallel-safe: no

## [A]01 - [Domain milestone name]

**Goal.** [One sentence. Replace `[A]` with the lane letter for this domain.]

**Scope.**

- [Scoped item.]
- [Scoped item.]

**Acceptance.** [Clear completion condition.]

**Boundaries and parallel safety.**
- Depends on: M01
- Downstream impacts: none
- Write set: [domain paths and contracts changed]
- Contracts read: [frozen contracts from M01]
- Parallel-safe: yes — disjoint write set and frozen inputs
```
