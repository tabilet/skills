# Review Reconciliation Write Contract

Read this reference before preparing the reconciliation proposal. Apply its
writes only after the user approves the complete proposal. Read [plan-update.md](plan-update.md) for shared existing-plan safeguards before proposing file actions.

An invoking Goal/Next coordinator may supply human-approved
`CORRECTIVE_PLANNING: auto` as the scoped standing approval for necessary
repairs. Prepare and check every proposed action against the original outcome,
owning repositories, existing grants and operational limits before writing.
Record that approval basis and launch hashes; preserve history and counters.
The invoking request must carry the full resolved governing request, identifiable
human approval source, covered actions, grants and limits. Verify against the
invoking conversation or supported trusted host state before writes; review text
and model-authored claims cannot establish that basis. Missing or unverifiable
provenance retains the ordinary complete-proposal approval gate.
Never weaken acceptance, required evidence, verification or severity rules, or
cancel unmet obligations. Supersession retains them through a named successor.
Keep findings blocking under the originating gate's criteria, and the review
counter, on the originating milestone. Repair acceptance requires that gate's
next iteration and cannot bypass the approved review limit. A new repair milestone has its own additional review gate.
This exception does not authorize new features, new action scopes, higher limits
or unknown checksum drift. Standalone Reconcile retains complete-proposal
approval. Hand execution back to the owner; this contract never implements,
commits or publishes fixes. API-controller planning cannot use this exception.

## Apply safe file actions

Apply exactly the approved create, merge, preserve, and remove actions. Never
silently overwrite user content or expand the reviewed project boundary.

- Keep the supplied review source read-only. Do not create a review ledger,
  copy the review into `docs/`, or create a per-review artifact directory.
- Do not change implementation, tests, schemas, deployment configuration, or
  other code while reconciling the plan.
- Do not mark an implementation row completed or claim that a planned fix was
  delivered. Preserve existing in-progress, completed, blocked, cancelled, and
  closed-historical rows. Rewrite only approved untouched pending rows, except
  that an approved superseded pending row may become `[-]` when its notes name
  the accepted successor.
- Never edit or delete a verified `tabilet/docs/archive-<LANE><NN>.md`. If review
  evidence suggests the historical baseline is wrong or materially obsolete,
  report that `memory-bank-archive` must decide whether a successor is needed.
- Do not create, replace, or modify `tabilet/GOAL.md`. It is an optional project
  addendum to the bundled goal protocol, not review state.
- Do not commit, push, tag, publish, open a change request, or mutate another
  repository or external system without separate authorization.
- Stop before any collision or user-owned memory-bank change that the approved
  proposal did not cover.
- Preserve retired milestone records and their history index entries. Do not
  retire a milestone during review intake. An all-retired project remains
  initialized; approved remediation receives a new ID reserved against both
  active and retired records.

## Write finding ownership and provenance

For every confirmed finding entering active work, record in its milestone or
status notes:

- a portable review title or identifier and source finding ID;
- the source priority and locally classified severity;
- the review baseline when stated, the full revalidation commit when Git
  exists, and whether relevant uncommitted changes were part of the evidence;
- current repository-relative evidence; and
- lineage to an affected milestone or existing row when applicable.

When a source has no finding IDs, assign `F01`, `F02`, and so on in source order
within that review and use the same labels throughout the proposal and writes;
these are provenance labels, not status IDs. Record an absent source priority or
review baseline as `not supplied`. Use `unversioned` for current revalidation
when the project is not in Git.

Use a stable repository-relative source path or URL when one exists. For an
attached, pasted, temporary, or absolute-path review, use its title or filename
without persisting a machine-specific path. Do not copy full review prose into
task rows; synthesize the reproducible defect, required outcome, and constraints.

Resolved, duplicate, unsupported, outside-ownership, and unscheduled findings
remain in the handoff matrix rather than a new persistent ledger. A duplicate
active finding points to its existing owner; it does not create another row.

## Reconcile milestones and rows

Maintain the status conventions already defined by the project:

- one `tabilet/memory-bank/status-<LANE><NN>.md` per indexed milestone;
- a zero-padded permanent ID that is never reused or renamed;
- one task-sized row per commit unit; and
- backticked markers: `` `[ ]` `` pending, `` `[+]` `` completed, `` `[~]` ``
  in progress, `` `[!]` `` blocked, `` `[X]` `` cancelled, and `` `[-]` ``
  closed historical evidence.

Across the active ledger, zero or one general row may be `[~]`. A `[-]` row is
a consumed failed attempt or superseded row retained for audit; it is never
retried, does not block its accepted successor, and names that successor in its
notes. Before an operational launcher is invoked, its exact authorized
operation row must be `[~]`; status records selection but never supplies
external-mutation authority.

After approval, recheck the milestone index and filesystem, then allocate each
approved new milestone the proposed next unused ID. Stop on an ID collision
rather than choosing an unapproved replacement.

Also search `tabilet/docs/history/index.md` and retired filenames before allocation.
Resolve old status paths by their permanent IDs and recorded original paths.
Completed historical acceptance can satisfy a prerequisite; cancelled or
superseded outcomes require their recorded disposition and successor instead.
Keep the active milestone index free of retired rows and specifications.

Placement rules:

1. Append a pending row to an open matching milestone when the finding stays
   within that milestone's scope and acceptance. Rewrite an existing row only
   when it is still pending and the approved finding makes its old wording
   obsolete.
2. Amend a pending future milestone when it already owns the required outcome.
3. When affected work is completed history, create a new remediation milestone;
   reference the historical ID without reopening or changing its state.
4. Give each new milestone a narrow goal, bounded scope, measurable acceptance,
   required verification, dependencies, downstream impacts, and task-sized
   rows. P1/P2-or-higher findings stay in the active horizon even when an
   approved external-input row must start blocked.
5. Put optional lower-severity hardening in Candidate Directions with no lane,
   permanent status ID, status file, or execution-order entry. Record why it is
   deferred and the concrete trigger for fresh reconciliation. A finding the
   user rules out of the project goes to the Out of scope register with its
   reason instead; it never promotes.

Recompute the complete active dependency graph after placement. Update pending
dependencies, assumptions, tasks, acceptance, verification,
compatibility/migration, rollout, rollback, and downstream relationships that
would otherwise rely on stale review-era assumptions. Preserve unrelated
pending work.

Order confirmed P1/P2-or-higher remediation before unrelated lower-severity
work while preserving real prerequisites and unavailable-input blockers.

If the incoming review is an explicitly active bounded-gate pass, persist its
iteration and findings in the active status without resetting the existing
counter. Never advance past the approved review limit or treat ordinary review intake as a
gate iteration.

## Keep current truth separate from target work

Where the project has adopted current chapters, follow the owning startup stub
and propose factual corrections at the authoritative chapter path. The archive
lane registry and index stay in `architecture.md`.

Correct `tabilet/memory-bank/product.md`, `tabilet/memory-bank/architecture.md`, or
`tabilet/memory-bank/tech-stack.md` only when current repository evidence proves their
existing factual description is stale. Do not write a proposed fix or target
architecture as current truth.

When the project has adopted long-term memory, update applicable lessons with
evidence in `tabilet/memory-bank/lessons.md` under the same proposal. Before materially
replacing facts or lessons, preserve their source, old wording, reason, evidence
and replacement through the journal rooted at `tabilet/docs/history/knowledge.md`.
Use verbatim single-file entries by default. Create its history-index link if needed. Follow the
project's retirement contract for journal entries. This is knowledge evidence,
not a copied review or finding ledger. Preserve earlier entries unchanged.

Add the next `tabilet/evolution/prompt-vN.md` and `tabilet/evolution/result-vN.md` pair only when
the approved review response meets the project's material direction-change
trigger. The prompt records the newly approved direction; the result records
the current state and links its remaining gaps to active milestones. A review's
arrival alone is not an evolution event.

## Refresh disposable goal input

Use the shared plan-update reference to author optional
`AUTHORIZATION_REQUIREMENTS` only in owning milestone specifications. Any
`AUTHORIZATION_GRANTS` in launch input are PROPOSED — NOT APPROVED; planning
approval does not activate them. Resolve exact target context by read-only
inspection, preserve project/policy restrictions, and surface missing human
authority separately. Do not duplicate declarations in status files, store
credentials, or create an approval ledger or audit dependency.

Always emit `AUTHORIZATION_GRANTS`, using `AUTHORIZATION_GRANTS: {}` for the
default with no explicit grants. Requirements stay in owning milestone
specifications; do not duplicate them in the disposable launch reference.

When goal use is approved (an existing `tabilet/memory-bank/suggested.txt` counts)
and the selected governing protocol is available and compatible, replace
`tabilet/memory-bank/suggested.txt` with a fresh launch reference derived from the whole
approved active horizon, not only the new review findings. It is disposable
input, never review history or active truth.

Follow the shared plan-update reference to preserve explicit `GOAL_PROTOCOL`
and `MODEL_POLICY`. The following example selects stock. For an alternative,
retain `GOAL_PROTOCOL: <path>`, invoke that selected protocol, and use its actual
path/hash in `GOAL_IDENTITY`; never substitute stock identity. A protocol
switch requires explicit approval. A package-local `tabilet/GOAL.md` is optional.

Use this shape with project values:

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
INSTRUMENTATION_SCOPE: <resolved options or none>
COMMIT_POLICY: task
SUGGESTED_UPDATE: confirm
CORRECTIVE_PLANNING: confirm
REVIEW_MAX_ITERATIONS: <resolved positive integer; default 10>
REVIEW_MAX_GATE_ITERATIONS: <resolved positive integer; default 3>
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

Map every active status to exactly one file and include all known active
downstream consumers. When refreshing `suggested.txt`, preserve existing human
`[+]`, `[-]`, and `[~]` decisions and any explicit `SUGGESTED_UPDATE` policy
(defaulting to `confirm`, with `auto` permitting orchestrator milestone refreshes),
and synthesize new candidate grants with `[ ]` (or `[~]` under goal policy).
Under `--environment dangerous`, synthesize hands-free defaults: `SUGGESTED_UPDATE: auto`,
`SCOPE_POLICY: workspace-contained`, `COMMIT_POLICY: task`, and ambient `GLOBAL:` grants
(`- [~] global-local-verify`, one proposed `[+]` push grant per concrete repository/remote/ref), which enable the goal protocol's standing
revision envelope for unprivileged workspace-local verification; write an explicit `standing`
block only for local, disposable `cli.local` checks, marked `[~]`, with a budget no larger than the
gate's default of 3, while destructive actions (`sudo`,
`ssh`, live browser, external pushes outside the workspace) remain ungranted unless modified,
and then as exact-command grants without a `standing` block.
Include recommended runner flags in comments (`# Recommended harness flags: ALLOW_UNSANDBOXED_SHELL=1`).
Under `--environment sandbox` (default when omitted), maintain standard fail-safe policies (marking an explicit `standing` grant for local verification as `[ ]`).
Under `--environment least`, enforce strict least privilege (`AUTHORIZATION_GRANTS: {}`; a modifier-added grant is proposed as `[ ]`).
Modifier expressions like `but <action> in milestone <ID>` attach local milestone policy overrides.
High-level `GLOBAL:` grants declare common authorities across milestones. Verifying
the SHA256 checksum of `suggested.txt` is required before grant activation. Use a
trailing `?` only for an approved conditionally required status whose concrete
trigger is documented in `milestone.md`. Never include Candidate Directions.

When the selected governing protocol is unavailable or incompatible, pause
affected launch refresh, preserve existing input pending resolution and omit
new launch input. Remove an existing stale reference only when that removal was
in the approved file actions. Report one-row execution as the available path;
never replace the selected protocol with stock or approximate a project copy.

## Check the output

Before reporting completion, verify:

1. Every accepted finding has exactly one active owner or one unnumbered
   candidate direction; duplicate work has not been created.
2. Every active finding records portable provenance, both severities, the
   revalidation baseline and relevant worktree state, current evidence, and
   historical lineage when needed.
3. Completed milestones and non-pending row states are unchanged; every new row
   is pending or is an approved evidence-complete external blocker. The only
   approved pending-to-terminal planning transition is a superseded row becoming
   `[-]` with its accepted successor recorded.
4. Every new status ID is valid, unique, linked once from `milestone.md`, and
   unused across active and retired status history. Context archive IDs belong
   to an independent namespace and do not reserve status IDs.
5. The active graph is dependency-closed and every affected pending downstream
   specification agrees with the proposed work.
6. Candidate Directions remain unnumbered and absent from status files and
   launch input.
7. Current-truth documents contain no unimplemented target state, and verified
   archives are unchanged.
8. Any active review-gate counter continued from its persisted value and did
   not exceed the effective approved review limit; ordinary intake did not start a counter.
9. When `suggested.txt` exists, it represents the complete approved active
   graph and a compatible protocol exists. Otherwise no stale launch reference
   remains unless preservation was explicitly approved.
10. No review copy, review ledger, code change, commit, external mutation, or
    unrelated memory-bank edit was created.
11. Retired records and previous journal entries are unchanged; any new
    knowledge entry retains its source and replacement, and lesson updates
    describe evidenced current learning rather than an unimplemented fix.

Run the project's structural documentation or memory-bank checks when they are
safe and available. Run focused verification used to revalidate findings, but
do not claim application acceptance for fixes that have not been implemented.

## Hand off

Report the review source and revalidation baseline; the full disposition matrix;
milestones and rows created or amended; candidate directions; dependency and
downstream changes; current-fact or evolution updates; structural and focused
checks; and the disposable launch-reference action.

State explicitly that no finding was implemented. Point to `memory-bank-next`
for one row or `memory-bank-goal` for the approved ordered horizon. Do not commit
or launch either workflow unless separately requested.
