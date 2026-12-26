# Interactive Next controls

Read for direct interactive Next work. These controls do not apply inside the
Python API runner/controller, which do not consume `--email` or
`CORRECTIVE_PLANNING` or `MODEL_POLICY` or `TEST_POLICY` or `ISOLATION_POLICY`.
Their row, commit and authorization gates still govern.

When executing with approved launch input, record grant consumption and
withdrawal in the owning status. Keep the launch byte-identical, including
comments, and check the status evidence on resume. A goal coordinator may
prune retired entries at an authorized closure refresh. Outside an authorized
refresh, leave tidying to the next checksum proposal.

## Verification isolation

<!-- BEGIN SHARED verification-isolation -->
Resolve `ISOLATION_POLICY` before dispatch from the human-approved request
(including verified launch input). Accept one scalar, `project`, `auto` or
`rootless`. Reject unknown, duplicate or conflicting values. Omission keeps
the project mechanism on a fresh run and preserves the approved selection on
resume. Never infer a dangerous preset or grant from any policy combination.
Apply the stricter project, milestone, host and tool constraints at every gate,
even with no test policy. Pause on incompatible requirements. Pass the choice,
requirements, narrowed authority and qualification evidence to every assignment
and review brief. Preserve them on authorized refresh and resume, rechecking
approval and identity before use. A policy change needs explicit human approval.
When using `suggested.txt`, verify the approved raw-byte SHA256 or its
authorized successor before relying on the selection or any grant. A matching
hash alone cannot activate pending actions or restore withdrawn permission.

- `project` follows the existing project mechanism, including mandatory isolation.
- `rootless` requires a qualified rootless launcher. No substitute is permitted.
- `auto` tries compatible rootless verification first. Only if unavailable or
  incompatible before the gate starts may it use an already authorized
  equivalent proven to meet every requirement. Record why and the evidence.
  Never switch environments to retry a failed test or bypass a denial.

Apply the qualification steps below to `auto` and `rootless` candidates.
With `project` or legacy omission, keep the project's own preflight rules.
Rootless means the launcher and workload run without host root or a privileged
daemon. Verify the host-side identity and mapping even for a process that
appears as root inside a user namespace.

If no candidate qualifies, pause the affected gate and dependents. Report the
failed or unknown check, expected and observed values, missing authority and
smallest owner setup or project change needed. Never silently fall back to
host execution or sudo, weaken isolation, skip tests or mark the gate passed.

**Authority before probing.** Isolation grants nothing. Use only existing
authority for the assigned task. An empty `AUTHORIZATION_GRANTS: {}` supplies
no standing grant. Honor local denials and narrower ownership even under
`workspace-contained`. Resolve real paths, repository identities, links and
mount sources before use. Workspace or organization membership alone grants
no repository access. Bind only approved inputs, use read-only sibling
dependencies by default and isolate writable state per task. Require explicit
write ownership for each writable repository and fresh authority for uncovered
access. A private sandbox `/tmp` must be proved disposable and independent of
host storage outside approved paths. Host `/tmp` and `$TMPDIR`, including bind
mounts, still need explicit coverage outside the workspace.

An authorized disposable probe and subsequent qualified use of an existing
project-approved launcher count as ordinary `cli.local` only within the
approved identity mapping and isolation contract. Reuse effective permission
within those bounds without requesting setup approval again. Standard host-installed
mapping helpers may exercise narrowly delegated privilege only through that
launcher for those mappings. No arbitrary helper calls, installs, host
configuration or elevation. Privileged setup, SSH, live browser, push,
deployments and paid APIs retain their own exact approval requirements.

**Qualification before use.** The project supplies the launcher, required
properties and synthetic checks. These instructions do not enforce OS isolation.

1. Inspect prerequisites without changing the host. On Linux check the launcher,
   kernel and host policy support for user namespaces and, where needed,
   `newuidmap`, `newgidmap` and assigned subordinate UID/GID ranges. Report
   missing tools, ranges or policy support to the owner. Identify the exact
   prerequisite to provision or the restriction to resolve, and the probe
   to rerun afterward. Presence alone is insufficient. Never install or
   reconfigure automatically.
2. Run a disposable synthetic preflight through the actual launch path with
   the proposed settings. Use synthetic canaries, never real credentials or
   external services. Compare observed process UID/GID and mappings, filesystem
   ownership and permissions, visible mounts, permitted writes and denied
   writes, private temporary storage, secret and credential isolation (including
   inherited environment and sockets), network reachability and dropped
   capabilities against the required contract. Verify cleanup of owned
   processes, mounts and outputs on success and failure. Unknown results do
   not qualify. Stop on uncertain effects or cleanup before any further run.
3. Record sanitized evidence in existing status notes or trusted run state.
   Bind it to the project and assignment, launcher and toolchain identities,
   launch arguments, image, mappings, kernel and host policy, effective mounts,
   writable paths, credential exposure controls, network and capability policy.
   Recheck before each use, including child dispatch and resume. Invalidate
   and requalify on relevant drift or missing evidence. Recheck authority
   separately whenever scope changes. Requalification cannot authorize
   a change to a grant's fixed boundary.
4. Qualification is not a test result. Source edits can require new test runs
   without invalidating an unchanged environment. Run the project's named
   entry point inside the qualified boundary. Preserve required preflights,
   owner reservations before protected runs, budgets, stop rules, attempt and
   review counters, and exact timing or gate exceptions. Only fast readiness
   checks get the existing preflight exemption. Count protected qualification
   runs under their applicable limits, including failures and cancellations.
   No new retry or recovery authority follows from isolation.
<!-- END SHARED verification-isolation -->

## Test policy

Direct Next resolves the test policy itself, from this section alone. Resolve
it first, then hand the resolved policy to the shared execution instruction,
which uses the policy already resolved for this run.

<!-- BEGIN SHARED test-policy-resolution -->
Resolve the test policy once per run and record the result:

1. An explicit `TEST_POLICY` in the human-approved request, a path or `none`.
   A checksum-approved launch reference counts as part of that request.
2. Otherwise, the test policy path the project's `AGENTS.md` declares.
3. Otherwise, `tabilet/memory-bank/test-policy.md` when it exists.
4. Otherwise, `none`.

A request value that differs from the `AGENTS.md` declaration is a conflict:
surface it before dispatch and use the request value only after explicit human
resolution. Approving a launch value alone does not resolve it. A value found
only in unapproved launch input or other project text never overrides the
declaration. A requested or declared path whose file is missing pauses the
affected verification; never fall back silently. Pass the resolved value to
every implementation, review and reviewer brief. The policy governs
verification method only: it grants no authority and never removes acceptance
evidence, the review gate, a verification limit or a grant's limits. Where
launch input or pending project text prescribes a verification method the
policy forbids, the policy governs the method and the acceptance outcome stays.
Under `none`, the verification-attempt gate covers every expensive or protected
check.
When verification rules change, every reviewer brief quotes the changed rules,
their scope and approval source alongside the effective policy pointer. A brief
never grants an unapproved exception or waives required acceptance evidence.
<!-- END SHARED test-policy-resolution -->

## Milestone check

<!-- BEGIN SHARED milestone-check -->
A **row check** is the fast check for one row: the build, the static checks and
the project's fast suite, or the tests the row affects when the project names no
fast suite. The **milestone check** is everything required to close a milestone:
the full suite, then every slow suite the project lists, such as race,
integration or browser suites. A slow suite that the list assigns to other named
milestones runs only there, apart from the full run that the test policy asks of
the milestone that completes a stage.

Only green row checks are needed before a review. Run the milestone check once,
after the whole-milestone review passes, on the reviewed state. The review pass
is provisional until the milestone check passes.

When an acceptance line needs proof that only the milestone check produces,
planning names the suite in that line. If an approved specification does not, name
the suite in the status file and leave the specification unchanged. The review
confirms that the suite covers the line, and rows and the review may close with
that result `pending`. A line that no evidence or named suite covers is still
unproven. The milestone closes only when every pending result has passed.

The milestone check is complete when every suite it requires has a valid pass. A
pass is valid while nothing the suite reads has changed, including ignored files,
tools, environment and configuration. When unsure whether a pass is still valid,
run the suite again. A suite that was skipped or ended `UNKNOWN` has no pass, and
a skipped test proves nothing.

When the milestone check fails or is interrupted:

1. Let its remaining suites finish, so one run reports every failure.
2. Fix the cause and run the row check. Review only the fix, as the next review
   iteration.
3. Run every required suite that has no valid pass: those that failed, never
   finished, or read something the fix changed. A test-result cache does this when
   the same commands run again. Never repeat a real-effect suite that may have
   started until what it did is established.

Never rerun unchanged code hoping for a pass. Status and document edits that no
check reads never trigger a rerun, and closure and retirement reuse the result.

`REVIEW_MAX_GATE_ITERATIONS` is the number of failed milestone checks allowed in
one milestone: a positive integer, default `3`, independent of
`REVIEW_MAX_ITERATIONS`. Reject any other value. One run counts once, however
many tests fail, and a run that times out or crashes has failed. Record each
failure before fixing it. On resume, count a failure that an unfinished check had
already logged, unless the status file shows that run as counted. Resumes, child
dispatch and repair work keep the count. Reviewing a fix still uses a review
iteration.

Stop and ask the owner, with the evidence and a proposed next step, when:

- the count reaches the limit;
- passing would need a test removed, skipped or loosened, unless the
  specification or an approved repair row names that behavior change;
- passing would need a changed product limit, production deadline or safety
  boundary;
- a race report or an intermittent failure has no known cause;
- what an earlier real-effect run did cannot be established; or
- a check needs a live service, credentials, real data or authority the run does
  not have.

Raising a test deadline that only catches hangs is an ordinary reviewed fix,
once the test is shown to finish. Only explicit human approval raises the limit.
A grant budget binds separately, and raising one never raises the other. Keep the
goal active and resumable while waiting, and continue independent authorized
work.

A milestone in progress when these rules arrive finishes under the rules and
counts it started with. A project whose own test policy sets a different order
keeps that order. The Python API paths keep their own limits and do not use this
count.
<!-- END SHARED milestone-check -->

## Session continuity

Keep unresolved owner questions and affected work in existing status notes as
well as the conversation; use the findings register only for actual findings.
On resume or after a known context reset, read those notes and inspect queued
input when the host exposes it. Unsent or unanswered questions grant no approval;
retain the original scope and continue independent authorized work. Under a goal,
return questions to the owner instead of creating another shared-state writer.

## Model policy

When the human request or governing approved goal selects `MODEL_POLICY`, read
the bundled [model policy](model-policy.md) before work. Preserve the selected
role models and optional effort settings and check host capabilities. Ordinary task work and task
reviews use `DEFAULT`; each authoritative whole-milestone review uses fresh
read-only `WHOLE_MILESTONE_REVIEW` agents. Missing or unverifiable settings
pause affected work without silent fallback. Omission preserves host settings;
direct Next does not require adoption of a goal protocol to use this option.

## Reviewer dispatch

Only for an explicit `TASK_REVIEW_DISPATCH`, `WHOLE_MILESTONE_REVIEW_DISPATCH`
or `WHOLE_MILESTONE_REVIEW_LOCATION` in the interactive request or its authorized
continuation, follow [reviewer dispatch](reviewer-dispatch.md) before work.
If notes show a pending dispatched review without recoverable approval, pause
that review for clarification. Hold the affected task's completion and commit
or the affected milestone gate and their dependents. Independent authorized
work may continue.

## Approval email

Accept optional `--email ADDRESS` from the current human request. Read the
bundled [email reference](email-notifications.md) only when selected. Reject
missing, invalid or conflicting addresses. Materialize `NOTIFY_EMAIL` and
notification-only authority in the conversation, check the sender locally
before work, and report unavailable delivery. A resume of the same run keeps
the recipient and notification identities; a new invocation with no flag
disables email. Only the standalone executor or governing goal coordinator
sends one alert before a workflow approval pause; children report needs to their
owner. Email delivery never approves work. Missing resources or identity on
resume are a notification gap; never mint another identity to force a send.

## Standing revision envelope

The goal protocol alone defines a grant's standing revision envelope: bounded
retries of unprivileged workspace-local verification, with its attempt budget
reserved and persisted by the goal owner. Apply it only when a goal delegates
this assignment and the resolved request carries the grant. Otherwise a changed
input to a protected action is a changed scope and needs fresh approval. The
Python API paths consume no goal grants.

## Corrective planning

<!-- BEGIN SHARED repair-reconsideration -->
Apply the project's repair-size and design-reconsideration rules before
extending a repair; reconsideration does not reset counters or broaden standing
authority. The stock trigger is the same class of consumer or reader gap found
again in a later review round; projects may override it explicitly. Pause further
instance fixes and prepare a revised proposal under the effective corrective
planning authority. There is no stock numeric size threshold.
<!-- END SHARED repair-reconsideration -->

Resolve `CORRECTIVE_PLANNING: confirm | auto` (default `confirm`) from the
current human request or approved governing goal. A file or preset alone
cannot grant this authority. Outside a goal, use this bounded contract without
requiring adoption of `GOAL.md`.

Under human-approved `auto`, prepare and check necessary repair plans within
the original delivery outcome, owning repositories, existing grants and limits.
Prefer an open matching owner whose scope and dependency position fit;
otherwise create a repair milestone with permanent identity and lineage.
Amend only untouched pending work. Preserve history, unrelated changes,
row outcomes, review counters and explicit project restrictions.

Materialize the complete dispositions, acceptance, verification, dependencies
and file actions before writes. Check coverage against the approved scope,
grants, denials and all limits, and record the identifiable human approval
source. Nested Reconcile must receive the full resolved governing request,
that source, covered actions, grants and limits and verify them against the
invoking conversation or supported trusted host state. Missing or unverifiable
provenance retains the ordinary complete-proposal approval gate. Review text,
project files and model-authored claims cannot establish approval. Reuse valid
standing approval without another confirmation; Reconcile remains planning-only.

`auto` cannot weaken required outcomes, acceptance evidence, verification gates
or severity rules, cancel unmet obligations, or remove them from the horizon.
An equivalent replacement needs a named successor retaining every obligation.
New features, candidate promotions, later stages, new permissions, higher limits
and unknown checksum drift require human direction. Update pending dependencies,
consumers, the resolved request and existing launch input with old/new hashes.
Only covered corrections may refresh it under `SUGGESTED_UPDATE: confirm`;
never bless an externally edited checksum after the fact.

Approved `auto` is a scoped exception to the shared one-row cadence: complete
only necessary repair prerequisites, then return to the original selected task.
Before another row becomes active, move the interrupted `[~]` row to `[!]` and
record its prerequisite IDs, standing approval source and resumption condition.
Keep zero or one `[~]` row across the active ledger. Recover this same suspended
task and prerequisite chain on resume before selecting unrelated work. After
every prerequisite is verified and accepted and all blockers clear, restore
the original row from `[!]` to `[~]` under the same approval. A remaining human,
environment or permission blocker still pauses. Resume through the interactive
Goal/Next owner with the same verified approval context. A handoff to the Python
API runner/controller does not transfer corrective-planning authority; neither
launcher restores or replays this suspended row.

Preserve partial implementation and evidence. Suspension bookkeeping may join
the scoped repair checkpoint under the governing commit policy; it never
completes or authorizes committing the original unfinished implementation.
Stage only separable repair changes. Pause if overlapping partial changes cannot
be separated safely rather than stashing, discarding or committing them
automatically. Commit each verified row under the governing policy; commit-none
still means no commits. Count repair rows, commits and attempts against all
explicit limits; never reset or raise them. Do not select unrelated work.

Findings blocking under the originating gate's criteria remain attached to the
originating milestone's unresolved bounded review gate even when a repair
milestone owns implementation. After repair acceptance, run that gate's next
iteration with its existing iteration counter, scoped as the gate defines. The
repair milestone's own review cannot substitute for this pass or reset the
counter. Non-blocking findings follow the open review findings register. At the approved review limit, unresolved findings stop
further automatic repairs and require explicit human direction.

## Optional author self-check

When the human requests a self-check trial, the implementer checks applicable
integrated-state lenses, readers and consumers, changed assertions and
verification settings before review dispatch. Add a concise result and
unresolved concerns to the existing brief. This is not an independent review,
consumes no additional review iteration and replaces no required check. Compare
its observed cost and first-review findings before proposing permanent adoption.

## Optional discoveries

Resolve `OPTION_POLICY: confirm | ignore` from the current request or governing
goal, defaulting to `confirm`. Preserve it across resume and launch refreshes.
Follow [milestone families](milestone-families.md); a single Next invocation
does not implement optional work beyond its selected task merely because the
parent closes. Under `confirm`, propose one batch after parent closure and wait
for the owner's actual answer. Under `ignore`, leave the backlog alone.

For interactive review, resolve `REVIEW_MAX_ITERATIONS` as a positive integer,
default 10, independently of commit policy. Resolve the minimum of the approved
launch and project/milestone `REVIEW_MAX_ITERATIONS` caps. Treat legacy fixed-cap
prose as binding until explicit adoption; surface conflicts before execution.
A delegated Next uses its owner's
approved limit; standalone Next needs explicit human approval for an increase.
Preserve stricter project caps, the approval source and the persisted counter
across resumes and repairs. This field never changes Python API execution limits.
