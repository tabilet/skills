# Memory-Bank Write Contract

Read this reference during Phase 2, before proposing file actions. Apply its
writes only after the user approves the complete proposal.

## Contents

- [Apply safe file actions](#apply-safe-file-actions)
- [Write the project files](#write-the-project-files)
- [Handle the stock goal protocol](#handle-the-stock-goal-protocol)
- [Write the disposable launch reference](#write-the-disposable-launch-reference)
- [Write status tables](#write-status-tables)
- [Preserve long-term memory](#preserve-long-term-memory)
- [Check the output](#check-the-output)
- [Hand off](#hand-off)
- [Runtime capability contract](#runtime-capability-contract)

## Apply safe file actions

Follow the approved create, merge, preserve, and omit decision for every
destination. Never silently overwrite an existing file.

- Merge the memory-bank read order, essential commands, boundaries, hard rules,
  and work cadence into an existing `AGENTS.md` while preserving its applicable
  project instructions and removing only approved duplication.
- Projects do not receive a protocol copy. Preserve an existing `tabilet/GOAL.md`
  and classify it with the bundled `goal-protocol.json`, as the goal protocol's
  Protocol Resolution And Identity section describes: report a stock-identical
  copy as removable, report a modified full protocol copy as needing reduction to
  its project-specific part before goal use, and keep anything else as the
  project addendum. Remove or rewrite it only with explicit approval; never write
  a merged protocol. Resolve `GOAL_PROTOCOL` selection first: a file explicitly
  selected as the full alternative protocol is preserved in that role, not
  reduced or removed as an addendum; record `selected-protocol sha256:<hash>`
  for that package and its actual path/hash as the governing identity.
- Create `tabilet/memory-bank/suggested.txt` only when the user approves goal use and
  the selected governing protocol is available and compatible. Otherwise omit the launch reference and
  every optional goal-protocol paragraph or pointer from generated `AGENTS.md`
  and `tabilet/memory-bank/milestone.md`; do not generate a request that names a
  missing protocol.
- When `tabilet/evolution/` already contains numbered direction history, preserve it and
  use the next unused version for the approved initial memory-bank snapshot.
- When an approved archive preflight exists, merge its current observed facts
  from `tabilet/memory-bank/product.md` and `tabilet/memory-bank/architecture.md`. Preserve every
  verified `tabilet/docs/archive-<LANE><NN>.md` byte-for-byte. Treat archive lanes and
  IDs as an independent namespace that never enters milestone indexes, status
  files, or goal launch input.
- Stop and ask before any collision whose safe merge was not approved.

## Write the project files

Create or merge the approved project-specific content for:

```text
AGENTS.md                        what an agent reads first
tabilet/GOAL.md                  existing project addendum only; never generated
tabilet/stages.md                optional overview when multiple stages are approved
tabilet/memory-bank/product.md           product, users, workflows, domain model, non-goals
tabilet/memory-bank/architecture.md      layout, data flow, ownership, public contracts
tabilet/memory-bank/tech-stack.md        stack, dependencies, harnesses, commands
tabilet/memory-bank/test-policy.md       stock test policy plus project specifics
tabilet/memory-bank/lessons.md           applicable reusable lessons and evidence
tabilet/memory-bank/milestone.md         active index, acceptance, candidate directions
tabilet/memory-bank/status-<LANE><NN>.md one per active milestone, one row per task
tabilet/memory-bank/suggested.txt        optional; only when goal use is approved
tabilet/evolution/prompt-v1.md           initial direction, or next unused version
tabilet/evolution/result-v1.md           current state, or next unused version
```

Write only applicable sections. Remove optional template sections that do not
apply instead of inventing behavior or writing `N/A`. Never leave bracketed
placeholders.

When stages are approved, follow the bundled
[stage contract](stages.md) to create or merge `tabilet/stages.md`. A future
stage may remain a preliminary idea. Record the current stage's ID in each
relevant active milestone specification. An absent stages file means one
implicit stage; do not add stage pointers to a project without that file.
Do not copy every preliminary stage into Candidate Directions or require it to
have a promotion trigger.

Keep `AGENTS.md` short: what to read and in what order, essential commands,
boundaries, hard rules, and work cadence. Point at the memory bank rather than
restating it. Keep it under 28 KiB with those sections first, because some agent
hosts load only the first 32 KiB of project instructions (Codex
`project_doc_max_bytes`, default 32,768). When merging into an existing
`AGENTS.md`, place each rule in its matching section, never below accumulated
history, and never append dated notes.

Where the project has adopted current chapters, follow the owning startup stub
and propose factual corrections at the authoritative chapter path. The archive
lane registry and index stay in `architecture.md`.

When verified archives exist, keep their registry in `architecture.md` and add
the archive lifecycle rule to `AGENTS.md`: archives are frozen evidence at their
recorded baseline, while current product and system truth stays in `product.md`
and `architecture.md`. Agents read a linked archive only when historical
baseline evidence is relevant and never update it with later code changes.

In `tabilet/memory-bank/product.md`, write the canonical product and business
terminology as a domain model. For each material concept, capture its meaning
and the relationships or invariants that constrain it, including ownership,
parent/child structure, cardinality, lifecycle, and state transitions when they
matter. Keep technical storage and implementation details in `architecture.md`
or the registered design chapter that owns them.
Do not create a parallel `context.md` or duplicate the domain model elsewhere.

Create `tabilet/memory-bank/test-policy.md` from the template. Keep the stock
rules and fill only its `Project specifics` section from discovery: the
toolchain and test entry points, the row checks, the required whole-unit gates, any stage qualification, any named class
R checks with their owning milestones (or "none"), and approved other-language
tools (or "none"). Never invent a class R check. Declare its path in the
`AGENTS.md` Hard Rules bullet so standalone Next and the API runner find it, and
emit `TEST_POLICY: <resolved path or none>` in launch references. Also emit
`INSTRUMENTATION_SCOPE`, pre-filled as `testing-profiles.md` says, or `none`.

In `tabilet/memory-bank/tech-stack.md`, define the language floor, tools, dependencies,
commands, runtime assumptions, and execution harnesses.
Under `## Verification and testing standards`, include an optional
`### Retirement readers` table with columns `Reader | Pinned version |
Read-only preview invocation | Required or optional`. Leave it empty unless
the owner declares rows and classifies each one. Preserve project declarations.
Keep a `Risk-scaled verification contract` entry, default `none` unless a
project contract has been approved, plus optional advisory `Milestone time
estimates` and a `Gate maintenance threshold`, default `none`. Preserve their
measurement basis and scope; estimates never alter limits or acceptance.
Accept `--test standard` (the default when omitted), `browserlight`, `golight`,
`rustlight`, `tslight`, `jslight` or `pythonlight`. Follow the bundle-local
[testing profiles](testing-profiles.md) for selection, budget defaults and
language-specific fixtures. `standard` records existing commands without extra
light-profile constraints. Light profiles generate `## Verification and testing standards`
with separate focused, full-regression and race/UI budgets: 30-second focused
target / two-minute cap, 20-minute full-suite cap and five-minute race/UI cap,
subject to explicit project limits. Do not impose a 30-second full-suite ceiling.
Keep compilation and test execution timing distinct. Required physical evidence
gets a named final gate and explicit handoff in the approved plan.

For projects adopting the stock test policy, include this common preflight in
the proposed `tech-stack.md` verification standards, separately from the
light-profile defaults and preserving approved project restrictions:

<!-- BEGIN SHARED verification-environment-preflight -->
`standard` adds no light-profile constraints. Independently adopted stock
test-policy requirements, including this environment preflight, apply under
every profile.

Before costly verification, inspect the applicable toolchain pin, required
offline caches, private temporary-path suitability and permissions, umask, disk
capacity and selected concurrency. Check inherited environment and configuration
precedence that could override offline or isolation settings. Use invocation-local
corrections or refuse an unsafe setup; do not change global configuration, expose
secrets, download missing inputs or broaden authority. Reuse the check while
relevant environment inputs remain unchanged. Preserve the existing preflight
before every counted protected attempt.
<!-- END SHARED verification-environment-preflight -->

For a light profile, include these rules in the proposed verification
standards and assign the required evidence to the relevant milestone owners.
`standard` adds none of them and keeps the project's existing commands:

- **Execution cadence.** Run the row check before a row is done or a task review;
  run the full suite fresh once per unchanged closure candidate and race/UI checks
  when the change touches concurrency or UI and at required closure; rerun the
  affected checks after every review fix. When the approved risk-scaled
  verification contract records an instrumented check as heavy, with its command
  and measured cost, a row that would add that check keeps the plain row check
  and notes `instrumented check deferred to <gate>`. The named required gate then
  runs it once on a state that contains every such row: before the whole review,
  except a deferred race check, whose required gate runs after the whole review
  passes, before the closure steps that follow it. Until that gate passes, row
  and milestone notes say
  `instrumented gate pending`, claim no instrumented verification, and do not
  close the milestone on a provisional review pass.
- **Replacement coverage.** When retiring an implementation, preserve meaningful
  success and failure coverage for retained behavior through its successor.
  Distinguish executed behavior, mocks, compile-only checks and deferred
  integration proof; claim only what the evidence demonstrates.
- **Acceptance readiness.** Identify missing final-acceptance inputs, capabilities
  and authority early through permitted inspection. Prepare concrete approval
  scope while independent authorized work continues. Keep deferred verification
  with its named owner and gate, preserving dependencies, intermediate acceptance
  and action limits. Use existing records. Run a fast preflight of fixtures,
  schemas and launchers before each counted attempt of a check that uses the verification-attempt gate.

When a non-standard profile is chosen, add a rule under `AGENTS.md` Hard Rules:
`- Follow the verification and testing standards defined in tabilet/memory-bank/tech-stack.md.`

In `tabilet/memory-bank/milestone.md`:

- index exactly the approved active milestones and link each to its one status
  file;
- state their dependency order, acceptance, and downstream relationships;
- for acceptance that depends on a class R (real-effect) check, cover only
  behavior the milestone owns, proved with the smallest workload; leave real
  producer or consumer pairing to the adopting milestone; give needed host
  capabilities a cheap readiness probe as the first row; and name an uncounted
  local diagnostic loop (the class O loop);
- when the project has a test policy, name each milestone's required
  whole-unit gates and their check class without restating a test method, and
  carry no controller, receipt or other-language method forward from earlier
  stages or milestones;
- define optional boundaries and parallel safety (depends on, downstream
  impacts, write set, contracts read, and parallel-safe defaulting to no);
  never prune downstream impacts to force parallel-safe status; and
- place later work in an explicitly unnumbered `Candidate Directions` section
  with columns for direction, why it is deferred, and its promotion trigger.
- when stages exist, reference each active milestone's stage by its stable ID
  and keep future-stage sketches out of the active index.

Include the automatic closure, consolidation, retirement, and retrieval contract
below. Keep only active specifications and index rows in `milestone.md`; create
one link to the history index when history exists. Preserve permanent IDs across
active and retired records. Do not create empty history files during init.

Include a `Review finding severity` section in `milestone.md`. Explain that P1
and P2 are engineering review priorities rather than product-domain terms,
milestone execution priority, or status markers. Define their default context,
typical examples, and gate effect (P1 blocks; P2 does not block under the
adopted gate and is fixed now or carried in `Open review findings`; Lower is
fixed, carried or declined with rationale); let project-specific definitions in
`AGENTS.md` or a linked review policy override those defaults. Classification
must follow impact, likelihood, and affected scope rather than fix size. Include
the template's `Safe capacity refusals` and `Advisory records` paragraphs, which a
project's own severity definitions may override, and its `Guarantee levels`
section with `Project levels: none` unless the user chose levels. Include the template's `Open review findings` register
with `Last used ID: none` and its `capacity limit` note, and its execution-path
note that the optional `tabilet` controller keeps P2 blocking.

Include the template's `Tool limits`, `Verification discrepancies` and `Test
programs` rules, plus `Diagnosis before repair`, preserving project overrides
and required acceptance evidence. For shared concurrency surfaces changed by
multiple milestones, put the race watch list in the final integration
milestone's verification section with named tests and instrumented execution
evidence; create no separate ledger. When no integration milestone is planned,
use the last milestone that owns integrated closure review.

Include a separate `New review intake` procedure for reviews received after the
harness exists. It must require current-state revalidation, preserve both source
and local severity, and obtain approval for dispositions and file actions before
writing. Confirmed work fits an open or pending owner when in scope; completed
history is never reopened, so later defects get a remediation milestone with
lineage. P1/P2-or-higher findings enter the dependency-closed active horizon;
optional lower findings stay in Candidate Directions. Only when an intake was
explicitly requested as the next pass of an already active adopted gate, apply
that gate's blocking criteria and iteration scope, and dispose of non-blocking
findings through the `Open review findings` register. Record portable review
provenance in affected milestone/status notes without adding a review copy or
ledger. An intake review counts as a bounded-gate iteration only when it was
explicitly requested as the next pass of an already active persisted gate.

Include a milestone review procedure with a bounded review-fix gate. The
initial deep-review pass is iteration 1 and covers the full milestone diff.
After every blocking fix, rerun affected verification and run the next
iteration, which covers the prior blocking findings, the change since the
recorded reviewed state and its direct consumers. Any review change is itself
reviewed, and the gate passes only when no blocking finding remains and no
unreviewed review change remains. Limit it to `REVIEW_MAX_ITERATIONS` iterations (default 10) without
resetting across sessions or reviewers, and persist each iteration number in the
current status notes or equivalent active goal state. If the final allowed iteration still
finds a blocking issue, leave the milestone incomplete and record the findings
with the project's blocked-status mechanism.

Candidate directions are not milestones. Do not assign them lane letters or
status IDs, create status files for them, or include them in an execution order.
Record work the user rules out of the project as an Out of scope entry with its
reason. It gets no ID, never promotes, and returns only through a new approved
direction, so the same idea is not re-proposed as a candidate.
When a trigger becomes true, reconsider the candidate and obtain approval
before allocating the next unused permanent ID.

<!-- BEGIN SHARED review-limit-planning -->
Preserve explicit `REVIEW_MAX_ITERATIONS` in launch references; emit `10` when
absent in a new launch. It is a positive integer independent of commit policy.
A value above 10 requires explicit human approval of that ceiling at execution;
planning approval alone does not activate it. Preserve stricter project caps and
existing run limits/counters. Never raise this limit through a preset or an
automatic repair. Existing projects adopt configurable caps explicitly; surface
conflicts with an older fixed cap instead of silently rewriting restrictions.
Use the resolved value in every launch template, never a literal default over an
explicit value. Apply the minimum of declared project/milestone caps; legacy fixed
prose remains binding until explicit human adoption resolves the conflict.

Preserve explicit `REVIEW_MAX_GATE_ITERATIONS`; emit `3` only for a new launch
when absent. This positive integer is independent of the review-round limit.
Preserve gate keys, charged/started attempts, chain state and each waiter's
original value and cumulative ceiling through launch refresh, resume and repairs.
Never infer fresh allowances or recovery authority from a preset. Offer the
required-gate recovery contract and its test-side doubling ladder as explicit
adoption for existing projects; show conflicts with existing class O no-counter
rules or stricter stops for human resolution. Preserve Python API limits.
<!-- END SHARED review-limit-planning -->

<!-- BEGIN SHARED scope-control-planning -->
Carry the stock integrated-closure, durable-state-exit, repair-sizing and
performance-disposition rules into applicable milestone specifications. Identify
their owners, dependencies and required evidence during planning; do not
allocate duplicate gates or weaken existing acceptance. If no integration
milestone is planned, the stage or goal's last milestone owns integrated closure
review after all contributing milestones. Preserve the stock reconsideration
trigger of the same class of consumer or reader gap found again in a later
review round, unless the project explicitly overrides it; add no numeric size
threshold.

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

Record the integrated-review owner, contributor IDs and acceptance scope in the
owner's specification. Plan baseline capture by the execution owner before the
first contributing task, including uncommitted or unversioned starting state;
the closing milestone alone cannot recover that state later. Preserve explicit
reviewer independence requirements; otherwise use the ordinary reviewer
arrangement. Keep dependency declarations in the plan; the selected execution
protocol owns sequencing. An unavailable historical baseline requires the
full-implementation review fallback, never omitted acceptance review.

Keep each planned milestone to what its stage can reach and what its acceptance
needs:

- Do not plan fixtures, shadow systems or measurement for a path the stage cannot
  reach. Defer them until it can.
- An integration or final qualification milestone maps its list to existing tests
  and adds new ones only for real gaps. It does not repeat coverage that owning
  milestones already provide.
- Prefer one check that refuses every unsupported case over logic that keeps rare
  cases working, unless acceptance requires them. A rare path the owner needs may
  stay, in one interface.
- When a milestone adds a persisted record and `milestone.md` lists project
  guarantee levels, propose the record's level in the milestone specification and
  show it in the approval request. The user approves it; an agent never assigns
  one. Without that approval, including under standing corrective approval, the
  record keeps its ordinary treatment and no level. A project whose `Project
  levels` line says `none` gets no question about them.
- Defining or changing the project's levels is a human decision shown in its own
  approved proposal, never under standing corrective approval. Propose is the route
  in an initialized project; a project without the section adopts it through
  Upgrade first.
<!-- END SHARED scope-control-planning -->

## Handle the stock goal protocol

The stock goal protocol ships with the skills. This bundle carries `GOAL.md` and
its fingerprint registry `goal-protocol.json` beside the parent
`memory-bank-init/SKILL.md`; resolve them relative to that directory, which is
the same in plugin and plain-file installs. Do not depend on provider-specific
plugin-root environment variables, and do not copy the protocol into the
project.

Use the bundled files for stock selection. Preserve an explicit
`GOAL_PROTOCOL` alternative and inspect its actual file before proposing launch
input. An alternative does not require the stock runtime to be its governing
protocol. If the selected protocol is unavailable or incompatible, report the
gap and omit new launch input; preserve any existing input pending resolution.
Never approximate a protocol or silently replace the selection. One-row work
remains available without a goal protocol.

Tell the user the launch reference is optional and can be deleted at any time.
The goal protocol is one way to run several active milestones in order, not a
requirement of the memory bank. A project-specific restriction for goal runs
belongs in a short `tabilet/GOAL.md` addendum, which narrows the stock protocol
and never restates it.

## Write the disposable launch reference

Always include `CORRECTIVE_PLANNING` in generated launch input. For Init,
`--environment dangerous` forces `CORRECTIVE_PLANNING: auto` in the emitted
launch reference; sandbox and least emit `CORRECTIVE_PLANNING: confirm` when
no approved value exists. Explicit human policy overrides the preset. Explain that approval of the later execution request supplies
standing authority for necessary corrective planning within its original
delivery outcome, existing action scopes and limits. Creating or approving
these planning files never starts execution or activates action grants.
Do not put an email recipient in project launch input by default; `--email`
belongs to the later explicit Goal/Next invocation.

Author optional `AUTHORIZATION_REQUIREMENTS` in each owning milestone
specification when protected actions are relevant; do not duplicate them in
status files. `via` is `goal-policy` or `explicit`; only local commits and
ordinary local implementation/verification may use `goal-policy`. Other listed
actions require explicit human authority. Declare conditions, not permission
or scheduling, and resolve exact target context by read-only inspection.

Any `AUTHORIZATION_GRANTS` included in launch input must be clearly labeled
PROPOSED — NOT APPROVED. Map exact milestone keys, package-qualified for
cross-package goals, to lists with `grant_id`, `action`, `executor`, and `scope`. Never
claim that planning approval activates grants. Effective grants need separate
explicit human approval of concrete scope with no unresolved placeholders,
wildcard targets, blanket booleans, or credentials. Preserve commit, integration,
external-mutation, and project restrictions; show conflicts for clarification.
Do not create approval state, require auditing, or launch protected actions.
Missing fields preserve legacy behavior without automatic migration.

Always emit `AUTHORIZATION_GRANTS`, even when empty: `AUTHORIZATION_GRANTS: {}`
means no explicit grants and is the default. Requirements stay in the owning
milestone specifications; do not copy them into launch input. A nonempty grant
mapping still contains only unapproved proposals until scoped human approval.

Executors are `coordinator` or `assigned-agent`. Each requirement has `via`,
`executor`, and any necessary `scope`. This template lists supported
actions; include only applicable entries in a milestone. It grants no
authority and schedules no action:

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

When goal use is approved and the selected governing protocol is available and compatible, derive
`tabilet/memory-bank/suggested.txt` only from the approved active horizon. It is advisory
launch input, not project truth. Do not add it to `AGENTS.md`'s required read
order or the milestone index. Tell the user to delete it after launching the
goal or whenever it becomes stale. When no compatible protocol exists, omit
`tabilet/memory-bank/suggested.txt` and report one-row execution as the available path.

Use this shape with project values, never the example values:

Use the commit policy approved for future execution. A no-commit restriction
during initialization does not prohibit commits in a later authorized run.
Creating launch input does not start that run. Preserve its explicit policy;
the goal protocol defines its precedence during execution, while the suggested
order remains disposable. Do not invent a standing policy conflict from an init-only
restriction.

This example shows sandbox defaults. Apply the isolation planning block
below to replace defaults and the grant map before computing the checksum.

```text
# Disposable multi-milestone launch reference.
# Reconcile this suggestion against milestone.md and the current status files.
# Delete it after launching the goal, or whenever it becomes stale.
# Any AUTHORIZATION_GRANTS below are PROPOSED — NOT APPROVED.
# Planning approval and reading this file do not activate grants.
# Decision markers: [ ] = need authorization, [+] = approve, [-] = deny, [~] = auto.
# Verify sha256 matches human approval before activating grants.

Using the memory-bank goal protocol, execute this loop.

STATUS_ORDER:
M01 -> M02

STATUS_FILE_MAP:
M01 = tabilet/memory-bank/status-M01.md
M02 = tabilet/memory-bank/status-M02.md

DOWNSTREAM_IMPACTS:
M01 -> M02

TEST_POLICY: <resolved path or none>
ISOLATION_POLICY: project
INSTRUMENTATION_SCOPE: <resolved options or none>
COMMIT_POLICY: task
SUGGESTED_UPDATE: confirm
CORRECTIVE_PLANNING: confirm
REVIEW_MAX_ITERATIONS: <resolved positive integer; default 10>
REVIEW_MAX_GATE_ITERATIONS: <resolved positive integer; default 3>
OPTION_POLICY: confirm
OPTIMIZE_POLICY: none
EXTERNAL_MUTATIONS: none
AUTHORIZATION_GRANTS: {}

GOAL_IDENTITY:
- protocol: stock sha256:<hash>
- <package>: none

Completion condition: every required status is complete, every triggered
conditional status is complete, and every milestone's documented verification
passes.
```

Resolve `OPTION_POLICY` from explicit owner instructions, defaulting to `confirm`;
use that resolved value in the launch example above. Later refreshes must preserve
it, including an existing `ignore`.

Use CRLF-to-LF normalized protocol/addendum fingerprints from the governing
protocol; version labels are diagnostic metadata. Keep launch approval checksums
as raw-byte hashes.
The example selects stock. For stock selection, fill `GOAL_IDENTITY` from the
bundled `goal-protocol.json`: its `version` and `sha256` for the protocol line.
For an explicit alternative, retain `GOAL_PROTOCOL: <path>`, replace the stock
invocation with an invocation of that selected protocol, and record
`protocol: <path> sha256:<hash>` from its actual bytes. In both cases list every
participating package's applicable addendum hash, `ignored-stock sha256:<hash>`, or
`none`. Preserve explicit selection and surface any proposed switch for human
approval. A package-local protocol file is never required for stock use.

Include `MODEL_POLICY` only when requested. Preserve an existing explicit
policy and its user-selected role models and optional effort settings; omission
preserves host model settings. Planning approval does not activate model routing
for a paused run. Follow the stock protocol's Optional Model Policy section;
no provider or model is required, and no environment preset chooses one.
Explain that unavailable explicit host settings pause affected execution.

Map every active status in `STATUS_ORDER` to exactly one file. Include known
active downstream consumers; the goal loop will discover more. Use
`DOWNSTREAM_IMPACTS: none` when there are none.

Include `SUGGESTED_UPDATE: confirm` by default, or `SUGGESTED_UPDATE: auto` when
the user authorizes the orchestrator to refresh remaining milestones without
prompting for fresh authorization.

<!-- BEGIN SHARED isolation-planning -->
Accept one optional `--isolation project|auto|rootless` independently of
`--environment` and `--test`. Reject invalid or repeated selectors. In a new
launch proposal emit the explicit choice, otherwise use these defaults:

| Environment | ISOLATION_POLICY |
| --- | --- |
| dangerous | auto |
| sandbox | project |
| least | project |

`project` keeps the project mechanism. `auto` prefers qualified rootless,
then only an already authorized equivalent meeting every requirement.
`rootless` requires successful rootless qualification. Keep stricter local
requirements and surface conflicts before approval. In verification standards
identify the project launcher, mappings, permitted inputs and writes, private
scratch, network, credential and capability limits, cleanup and synthetic
evidence needed. Report missing prerequisites. Never promise host setup.

For a new `--environment dangerous` proposal, replace the example defaults
and empty grant map with these shared fields (local-only example,
PROPOSED — NOT APPROVED). Resolve `CORRECTIVE_PLANNING` separately by skill
as described below. Merge other concrete grants by stable ID.

```text
ISOLATION_POLICY: auto
SUGGESTED_UPDATE: auto
SCOPE_POLICY: workspace-contained
COMMIT_POLICY: task
EXTERNAL_MUTATIONS: none
AUTHORIZATION_GRANTS:
  GLOBAL:
    - [~] grant_id: global-local-verify
      action: cli.local
      executor: assigned-agent
      scope:
        task: declared-implementation-and-verification
```

Explicit choices override defaults independently. Changing isolation alone
never adds a grant. Preserve denials, pending decisions, narrower scopes and
milestone restrictions. Do not insert a conflicting grant or duplicate an ID.
Before hashing, verify the local entry is present exactly once when applicable.
An empty map never implies it. A denied local action stays denied. Neither
workspace membership nor a global grant expands assignment or write ownership.

On refresh preserve `ISOLATION_POLICY`, including legacy omission, unless the
owner explicitly approves a change. Reconcile preserves existing authority.
Never backfill grants from other policies or a missing selector. Show a
missing requested grant as a separate proposed change for human approval.
Keep approved launch bytes until an authorized transition. Isolation confers
no authority. Require human launch approval and checksum verification before
using the proposed automatic grant. Never activate pending grants this way.

`SCOPE_POLICY: workspace-contained` and effective `global-local-verify`
enable the goal protocol's standing revision envelope for unprivileged
workspace-local verification. For a declared retry loop, add an explicit
`standing` block (schema in `GOAL.md`) only for local disposable `cli.local`
checks, marked `[~]` under dangerous with a budget at most 3. Keep privileged
operations (`sudo`, `ssh`, live browser) pending or omitted unless explicitly
authorized, then use an exact-command grant without a `standing` block.
Under dangerous, propose one `[+]` grant per intended push target within
the approved workspace, with a concrete repository, remote and ref subject
to separate human approval and the push checks below. Pushes to repositories
or remotes outside the approved workspace stay `[ ]` or omitted unless an
explicit human modifier authorizes that exact target. An in-workspace checkout
does not cover a foreign remote. Preserve denials in every case.

Runner flags in launch comments (`# Recommended harness flags: ALLOW_UNSANDBOXED_SHELL=1`)
concern only separately authorized host-shell runs. They cannot provide isolation.

For Init, Propose, and Reconcile, `--environment dangerous` forces
`CORRECTIVE_PLANNING: auto` in the emitted launch reference, and sandbox or
least mode emit `CORRECTIVE_PLANNING: confirm` when no approved value exists.
Explicit human policy in the same request overrides the preset. An omitted
selector preserves the existing approved policy, defaulting to `confirm`.
An explicit sandbox or least selection likewise preserves an approved value
unless the proposal approves changing it. Changing that policy on refresh
requires human approval, even inside an automatic correction.
<!-- END SHARED isolation-planning -->

<!-- BEGIN SHARED continuous-launch-planning -->
Keep the active checksum-approved launch byte-identical, including comments.
Record grant consumption and withdrawal in the owning status and consult it
on resume. At closure, `SUGGESTED_UPDATE: auto` lets the coordinator prune
the retired milestone's order entry, status-map entry and exclusive grants
in the prepared successor within the approved horizon. Preserve denials,
shared grants and remaining budgets. Verify the old hash, record the new hash
in trusted session state and verify the installed bytes. Outside an authorized
refresh, leave tidying to the next checksum proposal. Show exact removals and
old/new raw SHA-256. If partial selection changes the bytes, show the revised
diff and obtain matching approval.

Before calculating the launch checksum, check proposed grants against global and
milestone-local policies. For dangerous mode's intended pushes, propose narrowly
scoped `EXTERNAL_MUTATIONS: {grant_ids: [<push grant IDs>]}` references to the
concrete per-repository grants, rather than duplicating their targets; never leave an effective push grant paired with
`EXTERNAL_MUTATIONS: none`. Preserve an explicit prohibition: surface the conflict
for human resolution or omit the conflicting effective grant, identifying a
required push as pending approval while allowing authorized local work.
For each proposed push, resolve the protocol's `scope.content`: `exact-commit`
with a full `commit`, or explicitly proposed `accepted-goal-commits` with a full
`baseline` captured before approval. Resolve each target separately, including
sibling repositories; do not invent wildcard targets or a future baseline.
The checksum-approved proposal must disclose successive-push intent, including
plan-only human commits whose complete diff matches the approved planning evidence. Legacy or
explicitly pinned grants are never silently broadened. These planning changes
activate no grants and do not alter host/tool permission controls.

When the user requests continuous or unattended work and has not explicitly
chosen otherwise, propose `OPTION_POLICY: ignore` to defer optional discoveries,
and `STATUS_PRIORITY` when dependencies alone define the required sequence.
Preserve an explicit `confirm` or strict `STATUS_ORDER`; never change approved
selection or policies merely because execution is blocked. The dangerous preset
alone does not change option or ordering policy. Prefer an authorized ignored
workspace scratch location over requesting permission for a default external
temporary path; verify symlink containment and preserve unrelated files.
<!-- END SHARED continuous-launch-planning -->

Under `--environment sandbox` (the default when omitted), synthesize standard fail-safe policies:
`SUGGESTED_UPDATE: confirm`, `SCOPE_POLICY: strict`, and `AUTHORIZATION_GRANTS: {}` (or proposed
grants, including any explicit `standing` block for local verification, marked `[ ]`). Under `--environment least`, synthesize strict least privilege:
`SUGGESTED_UPDATE: confirm`, `SCOPE_POLICY: strict`, and `AUTHORIZATION_GRANTS: {}`, requiring
manual approval for all actions; a modifier-added grant, `standing` or not, is proposed as `[ ]`. Modifier expressions like `but <action> in milestone <ID>`
attach milestone-specific policy overrides in `milestone.md`.
Synthesize proposed `AUTHORIZATION_GRANTS` from
active milestone `AUTHORIZATION_REQUIREMENTS` when present. Mark safe local commands
under goal policy as `[~]`, and operations requiring explicit human approval as `[ ]`.
High-level `GLOBAL:` grants declare common authorities across milestones. Never claim that
planning approval activates grants; execution requires explicit human approval
matching the file's SHA256 checksum. Missing fields preserve legacy behavior.

A trailing `?` is allowed only for a conditionally required status inside the
active horizon. Document its concrete project-state trigger in
`tabilet/memory-bank/milestone.md`, and include the suffix only when the approved next
delivery outcome requires that status if the trigger is true. Put discretionary
later work in Candidate Directions instead. Never put a candidate direction in
`suggested.txt`.

## Write status tables

Create one table for every active milestone. Use an initial `[!]` row only for
an approved non-fundamental blocker with a named owner or source, missing input,
impact, and unblock condition. All other unfinished rows start pending.
Do not precreate rows for hypothetical later failures, such as an exhausted
review gate. Record such a blocker only when it actually occurs.
Keep implementation, tests, and corrections to invalidated current memory-bank
facts in the same row; a later documentation row cannot defer those corrections.

The backticks around every marker are required by the API harness parser:

```markdown
# Status M01 - <milestone title>

**Acceptance.** <commands and other evidence, and what they must show>

| Item | State | Notes |
|---|---|---|
| <task> | `[ ]` | <constraint, edge case, or decision from the interview> |
```

Markers: `` `[ ]` `` pending, `` `[+]` `` completed, `` `[~]` `` in progress,
`` `[!]` `` blocked, `` `[X]` `` cancelled, and `` `[-]` `` closed historical
evidence. A `[-]` row is a consumed failed attempt or superseded row retained
for audit; it is never retried and does not block its accepted successor. Its
notes record the outcome and name that successor.

Across the active ledger, zero or one general row may be `[~]`. An operational
launcher additionally requires its exact authorized operation row to be `[~]`
before invocation; the marker records selection and does not grant missing
external-mutation authority.

In the status instructions, record grant consumption and owner withdrawal in
the owning status with grant ID, scope and evidence. Check it on resume.
Leave the active checksum-approved launch bytes intact, including comments.

## Preserve long-term memory

Create `tabilet/memory-bank/lessons.md` as a curated reference of applicable lessons:
each names its scope, lesson, rationale, and source evidence. State explicitly
when no lessons are established. Do not invent lessons or repeat the domain
model, architecture contracts, or commands. The read order consults relevant
topics before substantial changes; it does not read the whole history on boot.

Generate the distinction between knowledge learned to solve the problem
(type 1) and knowledge learned while fixing earlier code (type 2). Keep
evidence-linked trade-offs and judgement calls active. Direct the fix
narrative to its task status and Git. Once the fix is enforced by code and
tests, rephrasing it as a rule does not give it a place in active memory.

Generate these retirement rules in `tabilet/memory-bank/milestone.md`:

- After the review gate passes within its persisted approved review limit, verification
  passes, current facts/lessons are consolidated, and downstream work is
  reconciled, automatically retire the milestone. Terminal markers alone are
  insufficient; unresolved or conditional pending work stays active.
- Retain full final specifications and status documents, not summaries, in
  `tabilet/docs/history/status-<LANE><NN>.md`. Preserve every earlier row and note. Use
  separate `## Milestone specification` and `## Status record` sections, each
  containing exactly one literal fenced `markdown` document. Choose fences
  longer than those inside the source, preserving original path context.
- Before those sections, put single-line fields in `**Field.** value` form:
  `Milestone` (ID), `Outcome` (`completed`, `cancelled`, or `superseded`),
  `Retired` (UTC YYYY-MM-DD), `Source status` (original memory-bank path),
  `Source specification` (original milestone path and heading anchor),
  `Evidence` (bare full Git commit or `unversioned`), `Worktree` (`clean`,
  `includes uncommitted changes`, or `unversioned`), `Review` (`passed`),
  `Review iterations` (1 through 10), `Verification` (commands/results/evidence),
  and `Consolidated into` (current-document/lesson links or explicit
  `no current-truth change`). A completed legacy closure that predates the
  persisted review gate instead uses `Review` (`legacy`), `Review iterations`
  (`not recorded`), and a required `Legacy closure` field, as defined in the
  milestone retirement procedure. Without Git, both provenance fields are
  `unversioned`; never claim an earlier commit includes uncommitted work.
  Obtain the full Git evidence ID with `git rev-parse --verify HEAD`, never a
  shortened log-display hash. Before removing active sources, validate all
  envelope fields and compare the complete retained source documents; a failed
  validation keeps the milestone active and stops retirement.
- Cancelled/superseded outcomes also need `Disposition` naming authority,
  rationale, and dependency disposition. Supersession needs `Successor`.
  Neither automatically satisfies a completion dependency. Every historical
  `[-]` row must name its accepted successor in its retained notes.
- Create `tabilet/docs/history/index.md` only on first use. Its table columns are
  `Milestone | Outcome | Retired | Record | Summary`; use bare IDs and dates,
  matching the record metadata, with a relative link to that ID's status file.
  Remove the retired status file, active index row, and specification together;
  leave only a history-index link in `milestone.md`. Repair maintained incoming
  links. Frozen archives and evolution snapshots retain their original paths,
  resolved through record provenance. Stop on collisions or incomplete moves.
- Freeze retired records and preserve index entries. Resolve IDs through both
  active and retired locations; never reuse an ID or reinitialize an all-retired
  project. Read historical records only for relevant dependencies or questions.
  Later corrections use new linked knowledge or remediation records.
- Include routine upkeep in generated projects, with literal single-file journal
  storage by default. Record optional settings only when the owner chooses them.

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

- Follow the governing commit policy, including no commits under `none`.
  Retirement requires no separate archive invocation or clean baseline.
  Keep the active launch intact between authorized refreshes. At closure,
  `SUGGESTED_UPDATE: auto` allows the coordinator to prune the retired
  milestone's order entry, status-map entry and exclusive grants in the
  prepared successor within the approved horizon. Preserve denials and shared
  grants, verify the old hash, record the new hash in trusted session state
  and verify the installed bytes. Propose standalone tidying with the next
  checksum. An unapproved draft that no run owns may be refreshed under the
  plan-update rules or removed when empty. Create a suggestion only for
  approved goal use with a compatible goal protocol.

Include the stock **Keep active memory small** closure check so a newly
initialized project can request cleanup. Report stalled work, retired-ID
residue, settled findings and dated decisions. Use soft budgets of 16 KiB per
specification or Candidate Directions section, 48 KiB per status or child
file, and 32 KiB per current-fact file unless the owner sets others. Measure
project content. Overruns prompt a proposal and never block closure.

Include the following measurement rule in the closure procedure and point
the status-file opening instructions to it.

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

Include the following preview procedure in the generated retirement rules.
For delivered work explicitly accepted after a failed review, retain
`Outcome` = `completed`, `Review` = `waived by owner`, the actual closing
count, the human waiver source and, for a limit above 10, its separate approval.
Preserve the failure and carried findings in the waiver evidence and literal
status. An explicit owner disposition can use `not run` only for cancelled or
superseded work with no completed row and zero closing iterations. Include the
owner's source in the disposition. New API and controller retirements still
require a passed review.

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

Existing projects adopt the contract through an explicit migration. An explicit
cleanup request may retire old closed milestones only with adequate closure
evidence; installing updated skills alone never moves existing files. The
optional API runner still requires Git; ordinary Markdown maintenance can follow
a permitted no-commit workflow without initializing Git.

## Check the output

Before reporting completion, verify all of the following:

1. Every marker is wrapped in backticks.
2. At most one general row is `[~]`; every `[-]` row names its accepted
   successor and is non-actionable.
3. Every status filename is `status-<LANE><NN>.md` with a positive number of at least two digits, without extra leading zeros.
4. The milestone index lists exactly the active status files that exist, and
   every link resolves.
5. Candidate directions have no lane letters, IDs, status files, or launch
   entries, and each has a reason and promotion trigger.
   Provisional stages may have `STG-` IDs but no milestone or status IDs, task
   rows, or launch entries. Every active milestone's stage ID resolves when
   `tabilet/stages.md` exists.
6. When `suggested.txt` exists, it maps every active ordered ID to exactly one
   existing status file; its order and impact map match the approved active
   graph. When it is omitted, no generated pointer tells the user to read it.
7. The approved file actions were honored and no existing content was silently
   overwritten.
8. No bracketed placeholder or unexplained `N/A` remains.
9. Every repository fact in the memory bank agrees with its current source.
10. Domain terminology is consistent across the generated files, and every
   material concept relationship or business invariant discovered during the
   interview appears in `product.md`.
11. When an archive preflight exists, every selected context is `verified`, its
    link resolves, verified archives are unchanged, and no archive ID appears in
    the milestone index, a status file, or `suggested.txt`.
12. Lessons have evidence, history is read on demand, and the generated closure
    and retrieval contract agrees with the retirement envelope above. No
    project-specific retired records or empty history directories were created.

For an existing project, run the documented verification command when it is
safe and available to prove the command is real. If no such command exists yet,
make creating it the first active status row as approved.

## Hand off

Report what was created, merged, preserved, or omitted; the selected delivery
boundary and active horizon; candidate directions; verification performed; and
anything still blocked or unavailable.

Explain how to continue using the form the installation accepts. Plain English
works everywhere: *"tackle next pending item in memory bank"* for one task.
Plugin installs use `/memory-bank:memory-bank-goal` in Claude Code and
`$memory-bank:memory-bank-goal` in Codex. Plain-file installs use
`/memory-bank-goal` and `$memory-bank-goal`, respectively. DSH filesystem
installs use `/memory-bank-goal` or an ordinary-language request. Use its Web
session for unresolved approvals and headless only with a complete authorized
request or a safe stop; session exit alone is not acceptance.

When `tabilet/memory-bank/suggested.txt` exists, explain that running the goal skill with
no arguments reconciles it and shows the complete resolved request for
confirmation. For built-in `/goal` in Claude Code or Codex, show the complete
reference-based objective from the goal skill rather than asking the user to
reconstruct maps by hand. Explain that built-in `/goal` keeps the objective
active while `tabilet/GOAL.md` supplies the execution protocol. When the launch
reference was omitted, explain how to run one row and why ordered execution is
unavailable until a compatible protocol is installed or approved.

## Runtime capability contract

Include in the generated project instructions:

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

Runtime round limits do not reset the persisted milestone review counter.
Read its stored count and findings before each review; persist the iteration as
started before reviewing and resume an interrupted pass at that same number.
Terminal task rows do not prove acceptance: resume incomplete milestone review
and closure before selecting new work.
