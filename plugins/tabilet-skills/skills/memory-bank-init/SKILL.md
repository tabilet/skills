---
name: memory-bank-init
description: Initialize a memory bank through project discovery and an approved milestone plan. Use when no milestone/status harness exists, including after a completed archive preflight.
disable-model-invocation: false
argument-hint: '"[--stages] [--environment dangerous|sandbox|least [modifiers]] [--isolation project|auto|rootless] [--test standard|browserlight|golight|rustlight|tslight|jslight|pythonlight]"'
---

# Initialize A Memory Bank

Before reading project state for this workflow, inspect the root layout. If
`GOAL.md`, `memory-bank/`, `evolution/`, `docs/history/`, or
`docs/archive-<LANE><NN>.md` exists in a v1.5.0 or mixed layout, stop before
project writes or execution. Direct the user to preview and explicitly apply
`skills/memory-bank-upgrade/migrate-v1.5-to-v2.py`.
Installing v2 never migrates a project automatically.

For optional interactive auditing, read the bundled
`references/optional-audit.md` and use the optional installed `tabilet-audit`
toolkit. Report unavailable logging as a gap without changing workflow approvals
or outcomes. Inside the API runner, its recorder owns the lifecycle; do not start
a duplicate audit run.

Three phases: **grill**, **propose**, **write**. Write no file until phase 3.

Resolve missing information through safe inspection first. If required files,
bundled resources, verification commands, permissions, or user answers are unavailable,
stop the affected workflow step and report what is missing. Continue independent
work within the authorized scope; a write-gated workflow still makes no writes
before approval. Do not invent evidence, bypass permissions, or infer approval
from silence or process exit. Resume the blocked step when its capability is
restored or the required answer or approval is supplied. In a non-interactive
run, report unresolved questions and incomplete work.

Keep one execution owner for the active ledger across sessions and launchers.
Native todos, session completion, and native goal state do not replace milestone
acceptance or authorize concurrent ledger writers.

The output is a memory bank the user owns outright. It has no link back to
wherever this skill came from, and nothing will update it but them.

For required amendments, optional discoveries or parent closure, read
[the milestone-family contract](references/milestone-families.md). Apply its
classification, deferred-option policy and original-acceptance safeguards.

## Phase 1 - Grill

Map the project as a **design tree**: decisions branch into the decisions that
depend on them. Settle decisions needed for the current delivery outcome;
record preliminary later-stage ideas without interviewing them into a complete
roadmap. Read [references/stages.md](references/stages.md) when the project has
or may need stages.

### Gate broad existing packages

Start with applicable agent instructions, the README, source layout, and any
existing milestone or archive index. Use this cheap topology pass to identify
the selected boundary before extensive discovery or interviewing. An existing
`tabilet/stages.md` alone does not make a project initialized. New projects
and existing packages whose selected boundary can be evidenced reliably in one
initialization pass proceed normally.

For a large existing package, require `memory-bank-archive` first when the
selected boundary spans several stable product-domain or ownership contexts, or
when compressing its independent contracts, flows, and evidence into one pass
would omit a material context. Explain the observed topology that triggered the
gate and stop before interviewing or writing. Do not invent a numeric file or
line-count threshold, invoke the other skill automatically, or make archive
preflight mandatory for a small coherent package.

Evaluate the selected delivery boundary, not only the next requested feature.
Several independent stable contexts within that boundary trigger the gate even
when their current implementations are short. A shared test command or product
name does not merge independent ownership and contracts into one context.

A completed archive preflight may already have created
`tabilet/memory-bank/product.md` and `tabilet/memory-bank/architecture.md`; their presence alone
does not mean initialization is complete. Read the archive registry and every
linked `tabilet/docs/archive-<LANE><NN>.md` as commit-anchored evidence. Continue only
when every context in the selected boundary is `verified`. Any proposed,
partial, blocked, missing, or unresolved context stops initialization until the
archive is completed. Preserve verified archives: they are frozen baselines,
not current truth or executable work.

If a project already has an initialized `tabilet/memory-bank/milestone.md` and active
status files or an indexed retired history, do not reinitialize it. A project
whose milestones are all retired remains initialized. Reconcile and evolve
the existing memory bank instead; reserve IDs across active and retired files.

### Inspect before asking

Deepen inspection where the selected boundary needs evidence: manifests and CI
for build constraints, interfaces and schemas for contracts, tests for existing
behavior, and deployment files for operational assumptions. Reuse facts and
decisions already present in the conversation. Inventory destination files such
as `AGENTS.md`, `tabilet/GOAL.md`, `tabilet/evolution/`, current memory-bank files, and archives
so the proposal can identify each create, merge, preserve, or omit action.
Include `tabilet/stages.md` when it exists.

Keep a working **evidence ledger** and work the **whole frontier** of the
**design tree**. Read [references/discovery.md](references/discovery.md) when
moving beyond the cheap topology gate. It carries the shared inspection,
question, and completion technique. Init still uses the coverage roots below
and asks for a structured discovery confirmation before proposing files.

### Grow the design tree

Use these as coverage roots, not a fixed sequence or ceiling:

- **Delivery boundary:** what this is, who owns and uses it, the outcome it
  produces, primary workflows, and real non-goals.
- **Domain model:** canonical domain and business terminology, plus the
  relationships, cardinality, lifecycles, and invariants between concepts.
- **Current and target state:** existing capabilities, known gaps, and what the
  next delivery outcome changes.
- **System shape:** layout, data flow, ownership boundaries, integrations,
  public contracts, and compatibility obligations.
- **Constraints:** chosen stack rules, runtime and operational assumptions,
  dependencies, hard rules, and risky-change procedures.
- **Evidence:** runnable build/test/lint/format commands, integration harnesses,
  model evals when applicable, and any named manual acceptance evidence.
- **Work graph:** feature areas, dependencies, downstream impacts, sequencing,
  and the boundary between active work and later direction.

Grow conditional branches when the project calls for them: persistent data and
migrations; authentication, security, privacy, or compliance; distributed
failure and observability; UI accessibility and visual review; model behavior,
evaluation, cost, and provider failure; deployment and rollback; multi-repo or
external-system authority; or public API and file-format compatibility.

One memory bank covers one coherent product, ownership, and verification
boundary. If the repository contains independent delivery units, ask the user
to select one. Treat the others as external dependencies or initialize them
separately; do not turn lanes into separate products merely because they share a
repository.

For a broad project, map the whole selected boundary breadth-first, then deepen
the branches needed to define the next reliable delivery outcome. Optional
Candidate Directions need a reason and a promotion trigger, not speculative
task lists.

Assess project size and planning uncertainty from the selected boundary and
confirm that assessment with the user. For a medium or large project, ask at
least one explicit staging question covering the first delivery outcome and any
later-stage ideas the user already has. Reuse answers already supplied instead
of repeating the question. Offer stages to a small project when its future is
uncertain. A later stage can begin with only a tentative name and one-sentence
intent; do not grill the user for its contracts, tasks, or acceptance. Suggest
other useful context from available evidence and label assumptions provisional.
If the user has no later-stage ideas, do not invent a stage count or force a
`tabilet/stages.md` file.
A preliminary stage is not automatically a Candidate Direction. Reserve that
section for distinct optional directions with a known deferral reason and
promotion trigger; a stage sketch need not have those fields.

### Complete the grill

Do not defer a decision that defines the current outcome's scope, ownership, a
public contract, or acceptance. A narrower current-stage unknown may become blocked work only when it has a named
owner or source, missing input, impact, and unblock condition.

The grill is complete when the frontier is empty and the evidence ledger can
populate every applicable output section without guessing. Present a structured
confirmation covering the delivery boundary, users and workflows, domain model
and business invariants, non-goals, current and target state, architecture and
contracts, constraints, verification, active delivery outcome, later
directions, any provisional stages, and current-stage blockers. Do not proceed until the user confirms the shared
understanding.

*(Interview technique adapted from the `grilling` skill in
[mattpocock/skills](https://github.com/mattpocock/skills), MIT.)*

Where the project has adopted current chapters, follow the owning startup stub
and propose factual corrections at the authoritative chapter path. The archive
lane registry and index stay in `architecture.md`.

## Phase 2 - Propose

Include the future execution policy `CORRECTIVE_PLANNING`: dangerous forces
`auto` in the emitted launch reference, while sandbox and least emit `confirm`
when no approved value exists; explicit human policy wins.
Explain necessary in-scope corrective planning without new action authority or
higher limits. This initialization proposal still needs approval before writes
and does not launch a goal.

Include optional milestone `AUTHORIZATION_REQUIREMENTS` where relevant, under
the write contract. An optional environment selector is `--environment dangerous`,
`--environment sandbox` (the default when omitted), or `--environment least`, optionally
modified by expressions such as `plus <action>`, `minus <action>`, or `but <action> in milestone <ID>`.
Under `dangerous`, the proposed launch reference synthesizes hands-free defaults (`SUGGESTED_UPDATE: auto`,
`SCOPE_POLICY: workspace-contained`, `COMMIT_POLICY: task`, and ambient `GLOBAL:` grants with `[~]`
and `[+]`), while destructive actions (`sudo`, `ssh`, live browser, external pushes outside the
workspace) remain ungranted unless an explicit modifier authorizes them.
Accept `--isolation project|auto|rootless` independently. Apply the isolation
planning block in the write contract. Propose `auto` for new
dangerous launches and `project` for sandbox or least. Preserve existing
choices and denials. Isolation adds no authority.

An optional test profile selector is `--test standard` (the default when omitted),
`--test browserlight`, `--test golight`, `--test rustlight`, `--test tslight`,
`--test jslight`, or `--test pythonlight`. These configure verification and testing
standards in `tabilet/memory-bank/tech-stack.md` and `AGENTS.md` from day one.
For a light profile, read [references/testing-profiles.md](references/testing-profiles.md):
focused tests target 30 seconds with a two-minute cap, and the fast suite has a
two-minute budget. Slow suites have no fixed cap. Preserve explicit project
budgets; `standard` adds no extra constraints.
Every new project also receives the stock `tabilet/memory-bank/test-policy.md`, whatever the profile.
Any launch `AUTHORIZATION_GRANTS` in `suggested.txt` are proposed,
carrying decision markers (`[ ]` need authorization, `[+]` approve, `[-]` deny, `[~]` auto)
and optional `GLOBAL:` scope. Matching the SHA256 checksum against human approval
is required before activating grants. Planning approval alone never activates them.
Preserve human, project, and policy boundaries.

Read [references/write-contract.md](references/write-contract.md) completely
before presenting the file-action proposal, so the proposal uses the actual
generated file set and `tabilet/memory-bank/status-<LANE><NN>.md` paths (for example,
`tabilet/memory-bank/status-M01.md`). Reading the contract grants no writing authority.

Present the breakdown and file actions. **Write nothing to disk yet.**

Define the **active horizon** as the smallest dependency-closed sequence of
vertical milestones that reaches the next user-verifiable delivery outcome.
Keep it within the current stage; it may cover less than the whole stage. Assign
permanent status IDs only inside that horizon. An approved multi-stage overview
is a distinct file action, not a reason to allocate future milestone IDs.

Show:

1. The selected delivery boundary and next delivery outcome.
2. Lane letters and meanings earned by active work. Start with `M`; open a
   domain lane only when that long-lived domain has enough active work to drown
   out other work or needs its own review cadence. A different acceptance method
   alone does not earn a lane.
3. Every active milestone's goal, scope, acceptance evidence, dependencies,
   downstream impacts, and complete set of commit-sized rows.
4. The execution order and exact status-file map.
5. The current stage and any preliminary later stages; omit `tabilet/stages.md`
   when a one-stage project has no use for it.
6. Later **candidate directions**, each unnumbered and carrying its reason for
   deferral and promotion trigger, and any work the user rules **out of scope**,
   with its reason.
7. Every destination file action: create, merge, preserve, or omit.
   In a Git repository where `/tmp/` is not ignored, propose adding `/tmp/` to
   `.gitignore` for disposable working-memory briefs (never edit it silently).

When an archive preflight exists, include the seeded product and architecture
merge plus preservation of every verified archive in the file actions. Archive
IDs and lanes are independent from status IDs and lanes; never place an archive
in the active horizon or disposable goal input.
A matching archive and status lane/number is not an ID collision and does not
justify renaming an existing status ID.

<!-- BEGIN SHARED milestone-sizing -->
Group related implementation tasks into one milestone, typically 6–10 tasks
or more when technically coherent. Use smaller milestones only when
dependencies, risk, independent deliverability or verification costs justify
them. Never add work or split a coherent milestone just to hit a task count.
<!-- END SHARED milestone-sizing -->

Only for projects with race suites, propose **Risk-based race** by default
and show the schedule and fallback for approval.

Include these rules in the new project's milestone procedure and register.
Keep one permanent FND ID per finding with carry reason, severity, originating
milestone and iteration, fix owner and disposition. Assign the first later
active task touching the code or `unassigned`. Qualify cross-package IDs.
Record `open (escalated)` in Disposition. Retain impact, reason and follow-up
in Finding after retirement. Link the ID in both reviews. Preserve approvals and the last ID. At every
milestone closure remove fixed and obsolete rows with evidence in task notes.
A task passes only without blockers, holds or unresolved escalations.
Horizon closure means acceptance of the approved closing milestone.
Use a `[!]` review row after tasks close. Under the standalone API runner
block the selected existing row instead. Resume the same gate interactively.
Stage closure requires every finding fixed, obsolete with evidence or
explicitly deferred by a human.

<!-- BEGIN SHARED review-disposition -->
The execution owner chooses the disposition in the iteration that found it.
Below the limit, fix blockers. Assess each new P2 separately. Carry it only
if acceptance holds and repair can precede dependent use. Otherwise fix now.
With rounds left the executor may fix a local, cheap, in-scope P2 now.
Count live use of public APIs, contracts, persisted
schemas, ledgers, wire formats and tests encoding the defect as reliance.
At the limit, record any P2 unsafe to carry and hold for human direction.
Treat non-blocking P3 as Lower. Only Lower may be
declined with a one-line reason before carry-forward. Never start a round
for optional improvements alone.
During required repairs include only related low-risk, low-cost extras.
Count the additional verification and re-review. Carry the rest with owner
and rationale in Open review findings. Fix before dependent use.

Escalate an unresolved carried P2 at its fixing task's review or stage close,
never merely on an earlier re-review. Recheck safety before dependent use.
It stays P2 but blocks autonomous completion. Never carry it again. Within
authority and remaining rounds the executor may repair it without waiting.
Require repair or explicit human deferral
per ID with approval source, impact, reason and follow-up. Defer only with
intact acceptance and evidence and safe dependent work. Deferral cannot
waive P1 or higher, mandatory checks or stricter rules. Even at the review
limit, a decision on the unchanged reviewed state costs no iteration.
Require a recorded disposition for every finding before passing. Pending
decisions require `[!]` with IDs and resume condition even below the limit.
After approval, clear only the matching hold and resume that gate.
Further fixes require an available round.
<!-- END SHARED review-disposition -->

<!-- BEGIN SHARED stage-completion -->
For the approved final horizon, including an implicit stage, reuse a suitable
final integration milestone or plan a normal closing milestone. It is
unconditional, depends on every other milestone in the stage and owns
integrated review and qualification. Even without races, record **Stage
completion** in its acceptance and verification with the batch, human
decision and checks. Run this milestone through interactive Goal or Next
outside API and controller horizons. Put `**Stage completion.** interactive`
on its own specification line. The standalone runner excludes the milestone.
Only interactive Goal or Next may restore an unstarted `[!]` row to `[ ]`
after verifying API handoff is its sole blocker. Retain evidence and apply
normal selection and checks. Handoff never counts as a verified attempt.

In each conditional specification record `**Conditional trigger.** absent`,
`met` or `unknown` on its own line with evidence separately. Recheck and
refresh under planning authority before dispatch. Skip absent triggers,
pause unknowns and never infer authority from this field.
Recheck conditional triggers before closure. A documented absent trigger
satisfies only the stage ordering edge. Leave that milestone pending.
Required prerequisites and triggered milestones still need acceptance.
Never infer closure from partial plans. If final work lacks an approved
owner, pause closure for planning.
Transfer ownership by approved replanning if cancelled, replaced or followed
by more stage work.

Before selecting the first closing task, reconcile Open review findings
once. Verify fixes and obsolescence with evidence. Under corrective planning
group remaining repairs into one batch in that milestone. Give each unowned
open P2 a task. Keep ordinary task checks and reviews. Plan eligible rows
for repair or explicit human disposition. After green checks and task review
leave an eligible unresolved attempt `[!]` by finding ID, pending decision.
If a hold blocks unfinished dependents or changes cannot stay separate,
seek the human decision immediately. Keep dependents stopped until safe.
Start integrated review when only these decision holds remain, never with
other unfinished work. Never claim a fix or pass unmet requirements.

After integrated review and before qualification, present all open residuals
including escalated P2s together for one human decision. Show each ID,
impact, reason to defer and follow-up. Record each approval source. Mark a
held task `[+]` only when its approved terms are met, recording any deferral.
Silence leaves the finding open and blocks qualification. Repair requests retain
review limits. Never automatically create another milestone for optional
findings. On resume reuse the batch and decisions. Submit new or changed
risks for decision before closure.
<!-- END SHARED stage-completion -->

In Tabilet controller planning, exclude interactive closers and inactive
conditionals from the executable horizon. If no executable milestone
remains, including a sole closing milestone, use the `stop` tool with
reason `insufficient_evidence` and explain that no controller horizon
is available. Direct the user to interactive planning and Goal or Next.
Never propose an empty horizon or invent work to fill it.

<!-- BEGIN SHARED race-planning -->
For Risk-based race, preserve stricter checks.
In the Slow list record the approved schedule, selection, commands and prior
coverage as fallback. Until adoption and an approved closing milestone, keep
prior coverage (default every milestone), including for implicit stages and
partial horizons. Never infer closure from the last active milestone.

When planning the final horizon, name the closing milestone and all required
race variants in Stage qualification.
The owner is unconditional and depends on every other milestone in the stage.
Put **Stage completion** in its acceptance and verification. Require the
complete, fresh, fully instrumented race suite on the reviewed integrated
state within its milestone check. Use normal suite evidence and retirement
rules. If cancelled, replaced or followed by more work in the stage, transfer
the obligation by approved replanning. Unresolved coverage blocks stage
completion.

Apply the adopted test policy. Concurrency impact is plausible when a
supported path through the change or its consumers could alter shared access,
synchronization, ordering, lifetimes or cancellation. Include tests and dependencies.
Package reachability alone does not imply impact. An independent release
ships or deploys the milestone's result for use before stage completion.
Record the reasons and due scope in verification. Plan affected races for
plausible concurrency impact and a fresh instrumented regression for race
fixes. Keep named watches and earlier acceptance proof with their owners.
Require full races for independent releases and explicit full gates. Keep
the prior early-run triggers until explicit adoption of the revision.
Under the revised schedule, investigate uncertainty first. For any other early
full run the executor must first document the concrete concurrency risk,
blocked downstream work and why targeted races cannot resolve it. Existing
authority suffices. Stop affected work if safety remains unclear. Never add
a race suite to apply this rule.
<!-- END SHARED race-planning -->

Rules:

- A milestone is a narrow, complete, independently verifiable vertical slice.
- A row is one commit and fits in one fresh context window.
- When a refactor cannot safely fit into one bounded green change or needs a
  compatibility transition, plan expand–contract: add the new form, migrate
  callers in green batches with one row each, then remove the old form.
  A broad mechanical rename that is safely atomic may stay one bounded row;
  do not add compatibility scaffolding solely because many call sites change.
- Keep implementation, its tests, and corrections to current memory-bank facts
  it invalidates in the same row. Separate documentation rows cover additional
  reference work, not deferred corrections to current truth.
- Acceptance names real commands and any required manual or model-eval evidence;
  it never refers to an interview question number.
- Every indexed milestone gets one status file. A candidate direction gets no
  lane, ID, status file, or disposable launch entry.
- A provisional stage gets a stable `STG-` ID but no status file, task row, or
  disposable launch entry.
- A promotion trigger causes a fresh approved proposal, not automatic scheduling.
  Allocate an ID only after the promoted breakdown is approved.

Ask the user, as a numbered frontier round, whether the boundary and delivery
outcome are right, whether milestone granularity and dependencies are right,
whether the horizon ends in the right place, whether candidates should move in
or out, and whether every file action is safe. Iterate until approved.

## Phase 3 - Write

Only after the complete proposal is approved, follow the already-read
[write contract](references/write-contract.md) to write.
It owns the file actions, generated file set, stock goal
protocol rules, status tables, disposable launch reference, output checks,
and final handoff.
Continue through those checks and handoff; ask again only for conflicts or file
actions outside the approved proposal.
