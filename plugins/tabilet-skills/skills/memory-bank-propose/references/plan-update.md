# Safe update of an existing plan

Where adopted, follow the startup stub to the registered chapter that owns a
current design fact. Include its exact path in any proposed correction and review.

## Authorization declarations and proposed grants

Keep optional `AUTHORIZATION_REQUIREMENTS` in the owning milestone
specification; status guidance points there without duplicate declarations.
Requirements describe conditions, not permission or scheduled actions. `via`
is `goal-policy` or `explicit`; only local commits and ordinary local
implementation/verification may use `goal-policy`. Other listed actions need
explicit human authority. Inspect exact targets read-only before proposing
scope, preserve project and request restrictions, and surface conflicts.

Any `AUTHORIZATION_GRANTS` in disposable launch input must be labeled
PROPOSED — NOT APPROVED. Map exact milestone keys (package-qualified across
packages) to lists with `grant_id`, `action`, `executor`, and `scope`. Planning approval
alone never activates them. Effective grants require explicit human approval
of concrete scope, with no unresolved placeholders, wildcard targets, blanket
booleans, or credentials. Missing fields preserve legacy behavior without new
authority or migration. Create no approval ledger or audit dependency; do not
launch execution. Grants cannot expand Python API authorization boundaries.

Always emit `AUTHORIZATION_GRANTS` in refreshed launch input, using
`AUTHORIZATION_GRANTS: {}` for the default with no explicit grants.
Refresh launch input, always at `tabilet/memory-bank/suggested.txt` and never at the
project root or in `tabilet/`, only when goal use is approved (an existing
`suggested.txt` counts as goal-use intent, never execution approval) and the
selected governing protocol is available and compatible. Preserve explicit
`GOAL_PROTOCOL` selection and its actual path/hash. For stock selection, name
the memory-bank goal protocol and use this bundle's `goal-protocol.json`
`version` and `sha256`. For an alternative, retain `GOAL_PROTOCOL: <path>` and
record `protocol: <path> sha256:<hash>` from the actual selected file, without
requiring a package-local `tabilet/GOAL.md` or substituting stock metadata.
Use the protocol's CRLF-to-LF normalized fingerprints; keep version labels as
descriptive metadata, never identity keys. Launch approval checksums still use
raw bytes. An older launch without identity needs the protocol's explicit
legacy-launch transition, not a silent refresh that activates grants.
Always emit a matching `GOAL_IDENTITY` with every participating package's
addendum hash, `ignored-stock sha256:<hash>`, or `none`. If a package file itself is
the selected alternative protocol, record `selected-protocol sha256:<hash>`
instead of applying it twice as an addendum. Keep invocation and addenda
consistent with the selected protocol. A protocol switch requires explicit
approval; a missing or incompatible selection pauses affected launch refresh
and preserves existing input for resolution instead of silently replacing it.
Never copy the protocol into a project or write a merged protocol. Requirements
stay in the milestone specification; do not duplicate them in `suggested.txt`.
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

Preserve explicit `MODEL_POLICY` on refresh. Omission preserves host model
settings; add a policy only when requested, as a proposal for future execution,
never as a preset or an effect of planning approval.
Proposed grants in `suggested.txt` carry decision markers: `[ ]` (need authorization),
`[+]` (approve), `[-]` (deny), and `[~]` (auto). High-level `GLOBAL:` grants declare
common authorities across milestones. When refreshing `suggested.txt`, strictly preserve
existing human `[+]`, `[-]`, and `[~]` decisions on existing grants, and propose `[ ]`
(or `[~]` for safe local commands under goal policy) for new grants. Preserve any
explicit `SUGGESTED_UPDATE` policy (defaulting to `confirm`). Preserve the
resolved `OPTION_POLICY: confirm | ignore` on every launch refresh; omission
in an update request retains the existing value, never resets `ignore`.
Fresh launches default to `OPTION_POLICY: confirm`; environment presets do
not change it. Keep an ordinary-prose option deferral when a retained protocol
does not support the structured field; do not silently switch protocols.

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

Under `--environment sandbox` (default when omitted), synthesize standard fail-safe policies:
`SUGGESTED_UPDATE: confirm`, `SCOPE_POLICY: strict`, and `AUTHORIZATION_GRANTS: {}` (or proposed
grants, including any explicit `standing` block for local verification, marked `[ ]`).
Under `--environment least`, synthesize strict least privilege: `SUGGESTED_UPDATE: confirm`,
`SCOPE_POLICY: strict`, and `AUTHORIZATION_GRANTS: {}`, requiring manual approval for every action;
a modifier-added grant, `standing` or not, is proposed as `[ ]`.
Modifier expressions like `but <action> in milestone <ID>` attach local milestone policy overrides
directly in `tabilet/memory-bank/milestone.md` without polluting global launch references. Goal execution
requires verifying that the SHA256 checksum of `suggested.txt` matches human approval
before activating grants.
Accept `--test standard` (default when omitted), `browserlight`, `golight`, `rustlight`,
`tslight`, `jslight`, or `pythonlight` when newly proposed or remediation milestones require
updating the verification standards in `tabilet/memory-bank/tech-stack.md` and `AGENTS.md`.
Use the bundle-local [testing profiles](testing-profiles.md) for shared light-profile
budgets and language-specific fixtures. An omitted selector preserves existing
project profiles and budgets. Propose any acceptance handoff or budget change
explicitly; a profile never waives required proof or grants external authority.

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

## Approved plan edits

Under a governing Goal or Next request with human-approved
`CORRECTIVE_PLANNING: auto`, its coordinator may prepare and check complete
necessary repair actions and apply them using standing approval. This exception
is limited to the original delivery outcome, approved owning repositories,
existing grants/denials and operational limits. It covers pending amendments,
new repair IDs, dependency updates and corresponding launch/hash refreshes;
ordinary edits outside that correction still follow `SUGGESTED_UPDATE`.
Record the approval basis and before/after hashes in conversation or existing
trusted host state. Do not approve unknown checksum drift, new action grants,
higher limits, new features, candidate promotions or later stages. Preserve
history and active review counters. Standalone Reconcile still needs complete
proposal approval and never starts implementation; nested Reconcile hands
execution back to the existing owner. Children only report needed repairs.

Read when preparing file actions. Apply its writes only after the user approves the complete proposal. Preserve the project's local rules, unrelated content, permanent IDs, non-pending row outcomes, review counters, and frozen archives and retired records. Search both active statuses and the history index before proposing a new ID. Do not reopen completed history. Add approved work to an existing pending owner when its scope and acceptance fit; otherwise propose a new pending milestone or row. An approved superseded pending row may be retained as `[-]` only when its notes name the accepted successor. Changes to in-progress, blocked, completed, or cancelled work need separate handling, not a silent rewrite.

Only in `memory-bank-propose`, for an explicit approved stage rescope, an
untouched `[ ]` row may instead
become `[X]`. Preserve its identity and original task text; add the approval
authority, withdrawal reason, destination `STG-` ID, and dependency disposition
to its notes. The cancelled row proves no delivered outcome. A later replacement
gets a newly approved identity and records lineage to the cancelled one.
Withdraw or amend pending dependents in the same proposal, or retain the
prerequisite in the active horizon; never leave a required dependency pointing
at a cancelled outcome. Preserve non-pending rows and active review counters.
An interrupted or underway row needs its own recovery decision, not this
pending-only rescope. An entire withdrawn milestone keeps its original active
record until ordinary review, disposition, and retirement close it.

For a milestone whose acceptance depends on a class R (real-effect) check, or on an expensive or protected check when no test policy applies, apply the milestone file's real-effect check rule: acceptance covers only behavior the milestone owns, proved with the smallest workload; real producer or consumer pairing belongs to the adopting milestone; needed host capabilities get a cheap readiness probe as the first row; and an uncounted local diagnostic loop is named. Review intake must not move downstream pairing evidence into such a milestone. When the project has a test policy, a new or amended milestone names its required whole-unit gates and their check class without restating a test method, and carries no controller, receipt or other-language method forward from earlier stages or milestones. Pre-fill `INSTRUMENTATION_SCOPE` as `testing-profiles.md` says only in a new launch proposal. When refreshing any existing launch, including an unapproved draft, preserve its resolved value, including an implicit `none`, unless the owner explicitly approves a change. Preserve an explicit `TEST_POLICY` on launch refresh and emit `TEST_POLICY: <resolved path or none>` in a new launch reference. Ordinary review intake is unchanged. When an intake is an adopted active gate's next pass, apply that gate's blocking criteria and iteration scope; approved file actions may add, update or deduplicate rows in the milestone file's Open review findings register, which is approved planning state and not a review copy.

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

When a refactor cannot safely fit into one bounded green change or needs a compatibility transition, plan expand–contract: first add the new form beside the old, migrate callers in green batches with one row each, then remove the old form once no caller remains. A broad mechanical rename that is safely atomic may stay one bounded row; do not add compatibility scaffolding solely because many call sites change.

Record work the user rules out of the project in the milestone file's Out of scope register with its reason. It gets no ID, never promotes, and returns only through a new approved direction; do not re-propose it as a candidate.

Keep the active dependency graph closed and update affected pending downstream scope and acceptance; never prune downstream impacts to force parallel safety. When proposing new milestones, identify write sets and contract boundaries; parallel-safe defaults to no. Candidate Directions remain unnumbered and absent from launch input. When `tabilet/stages.md` exists, keep it aligned with current milestone stage references; stage ideas do not enter launch input. Put intended behavior and durable rationale in milestone/status records; current product, architecture, and stack documents describe only evidenced present facts. Add an evolution pair only when the project's existing material direction-change trigger is met. Refresh `tabilet/memory-bank/suggested.txt` for approved goal use with an available compatible governing protocol and the whole active horizon, following the selection and identity rules above. A package-local `tabilet/GOAL.md` is optional. Preserve unresolved existing launch input; propose removal of a stale copy only as an explicit file action. Never create or modify `tabilet/GOAL.md` as a planning side effect.

Immediately before writing, re-read affected files, relevant worktree changes, status IDs, and retired identities. Compare an interrupted diff with the exact approved proposal. Continue approved compatible edits while preserving unrelated changes. A material change, collision, or uncovered file action requires a revised proposal and approval. Run available structural checks after writing; report verification gaps plainly. Planning writes do not implement work, prove acceptance, commit, retire milestones, launch execution, or mutate external systems.
