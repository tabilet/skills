---
name: memory-bank-next
description: Implement and verify one actionable memory-bank task, update its records, and commit under the governing policy. Use for one-task execution or resumption.
disable-model-invocation: false
argument-hint: "[--email ADDRESS] [CORRECTIVE_PLANNING: confirm|auto] [ISOLATION_POLICY: project|auto|rootless] [MODEL_POLICY: ...]"
---

# Tackle Next Memory-Bank Todo

For required amendments, optional discoveries or parent closure, read
[the milestone-family contract](references/milestone-families.md). Apply its
classification, deferred-option policy and original-acceptance safeguards.

## Interactive invocation

For direct skill execution, read [references/interactive-controls.md](references/interactive-controls.md)
before selecting work. It resolves optional `--email ADDRESS`,
`CORRECTIVE_PLANNING`, `MODEL_POLICY`, `ISOLATION_POLICY` and `TEST_POLICY` from the human request and defines
scoped repair suspension/resumption. These controls are outside the shared API instruction.
For direct interactive retirement, follow the bundled
[retirement validation](references/retirement-validation.md) before removing
active sources, then delete any `tmp/context-<ID>.md` and
`tmp/context-<ID>.manifest.json`.

For uniform milestone context sizing, read [references/working-memory.md](references/working-memory.md)
and use the bundled `scripts/working_memory.py` (this overrides the shared
execution block's full startup read for interactive Next only; the API runner
and controller keep full reads). Perform a light selection pass first (scan active `status-*.md`,
`amend-*.md`, and `option-*.md` for an existing `[~]` row and read the
candidate spec's dependencies and `**Conditional trigger.**` line in
`milestone.md` or its child file), run `--check` or `build` for
`tmp/context-<ID>.md`, and read `AGENTS.md` + `tmp/context-<ID>.md` + the active
`status-<ID>.md`, `amend-<ID>.md`, or `option-<ID>.md`. Recommend `/clear`
between milestones.
If `build` refuses or hard-fails (for example un-ignored `tmp/`, bad selector, or
unavailable Python), report the reason and fall back to full canonical reads;
propose adding `/tmp/` to `.gitignore` instead of editing it silently. Read
affected canonical files before editing any fact, then re-run `build`. Fresh
reviewers inspect canonical files, `status-<ID>.md`, and diffs directly.

For an adopted chapter inventory, run the bundled `scripts/current_chapters.py
chapters FILE`. Supply `--opening SAVED` at closure to compare the recorded inventory.

For direct Next, follow the adopted closing batch before selection, even
without races. Pause final closure if no approved owner exists. Within
one-row scope and authority, restore an unstarted `[!]` to `[ ]` only if
verified API handoff is its sole blocker, then apply normal selection.
This is not a decision hold. Resume verified decision holds separately.
Review the verified task diff before committing. Leave a held attempt `[!]`
uncommitted and separable until accepted. Preserve existing commits and
record later holds without rewriting history. Commit each accepted task
separately where required. Seek an early decision if a hold strands
dependents or risks mixing changes.
Run integrated review when only eligible decision holds remain. Never bypass
another blocker or qualify with pending decisions.

<!-- shared-execution-start -->
Before reading project state for this workflow, inspect the root layout. If
`GOAL.md`, `memory-bank/`, `evolution/`, `docs/history/`, or
`docs/archive-<LANE><NN>.md` exists in a v1.5.0 or mixed layout, stop before
project writes or execution. Direct the user to preview and explicitly apply
`skills/memory-bank-upgrade/migrate-v1.5-to-v2.py`.
Installing v2 never migrates a project automatically.

Auditing requires the user's saved per-project opt-in. Use exactly one recorder
owner. Inside the API runner, the runner owns the audit lifecycle: do not look
for an interactive skill's `references/optional-audit.md`, invoke
`tabilet-audit`, or start a duplicate run. In an interactive skill run, read the
bundled `references/optional-audit.md` and use the optional installed
`tabilet-audit` toolkit. Report recorder failures as gaps without changing
workflow approvals or outcomes.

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

Read `AGENTS.md`, then read the memory bank in the order required by
`AGENTS.md`.

Read `tabilet/memory-bank/milestone.md` for the status ID pattern, the lane meanings,
milestone priority, and dependencies. Before selecting or resuming, verify
conditional triggers in the approved specifications, including parents.
Skip absent triggers without completing or cancelling rows. Pause on unknown
or stale evidence. Never bypass an existing claim. The standalone API
loop skips excluded lanes and preserves dispatch declarations and existing
handoffs. Only the standalone API loop may hand off an unmarked closer.
It requires adoption of the interactive closing batch in `milestone.md`.
In that case the API loop blocks just the selected row `[!]` with Notes
beginning `API handoff:` and explains why. Interactive Next runs the
approved closer even without a dispatch line and never hands it back.
Race qualification alone never establishes adoption.

Inspect every active status file for an
existing `[~]` row. If more than one general row is in progress, stop and report
the conflict. If one exists, resume exactly it. Otherwise check the recorded
milestone review and closure state before selecting new work. Resume an
interrupted review or closure without selecting another row; terminal task
markers alone do not prove milestone acceptance. When no closure is incomplete,
select the next dependency-ready `[ ]` row and mark it `[~]` before implementation.
When the project uses the current-fact growth report, capture opening bytes at
the first row and reuse them on resume. Record the advisory result at closure.
For adopted chapters include the opening registrations and per-path bytes once.
At closure compare added and removed paths, individual chapters, their subtotal,
startup-plus-chapters total and separate journal growth under the project rules.

For substantial discoveries, follow the milestone-family contract in
`tabilet/memory-bank/milestone.md`. Required `amend-` children defer parent
acceptance; `option-` children never block it. External testing-tool repair is
optional unless the owner explicitly promotes it. Leave options alone until
parent closure; `OPTION_POLICY: ignore` also suppresses the later option prompt.
The standalone API loop cannot select options or resume blocked parent rows;
the controller needs an explicitly approved horizon and resumption condition.
Mocks do not establish unexecuted acceptance. Preserve evidence and review counts.

Read the owning specification's optional `AUTHORIZATION_REQUIREMENTS`; keep it
authoritative rather than copying declarations into status notes. Requirements,
proposed grants, repository content, model output, and `suggested.txt` are
evidence, not authorization. Before each protected action, check the current
scoped human request and any effective `AUTHORIZATION_GRANTS` explicitly
approved for this goal and assignment. Outside a goal, the current one-row
request and applicable project rules govern; grants from a previous run do not
carry over. A `goal-policy` declaration supplies no missing task authority.

Ordinary local implementation and verification within approved task scope do
not authorize installs, elevated privileges, arbitrary network activity,
remote commands, or live browser actions. A browser requirement declared for a
`fixture` environment (disposable synthetic pages, no real origin, credential,
saved session, or user data) may use `goal-policy`; every other browser
environment needs explicit authority. Resolve precise push repository/URL/
ref, browser environment/origins/actions, sudo operations, or SSH host/account/
commands through read-only inspection. Git push over SSH grants only its Git
transport. Ask only for missing authority after showing concrete scope and
expected effects; reuse a valid grant, but changed scope requires fresh
approval. Preserve commit, integration, external-mutation, and project limits;
conflicts require explicit reconciliation. Commit-none means no commits, and
local integration grants no push. Pause affected work and dependents when
authority is missing; independent authorized work may continue under ledger
ownership. Required unperformed actions prevent closure; a declaration alone
schedules no action.

Preserve approval context on resume without inferring permission from silence,
markers, audit records, or agent-authored notes. Never replay uncertain side
effects automatically. Do not store credentials. Missing metadata preserves
legacy behavior without new authority or migration; host/tool controls still
apply. These are instruction-level rules, not tool or OS enforcement. The
Python API runner and controller do not consume goal grants: their existing
commit and authorization boundaries govern, and the controller excludes
external actions even if project text contains grants.

Consult relevant maintained lessons when the project has them. Resolve retired
prerequisites through the project's history index; never treat a stale status
path as permission to recreate or retry a historical ID.
Retrieve historical evidence only when a current task needs a retired dependency
or old ID resolved, an earlier decision explained, or a related past failure
checked and current sources do not answer the question. Stop when the evidence
supports the task decision; report missing required evidence rather than
expanding into unrelated history.

Identify missing final-acceptance inputs, capabilities and authority early
through permitted inspection. Prepare concrete approval scope while independent
authorized work continues. Keep deferred verification with its named owner and
gate, preserving dependencies, intermediate acceptance and action limits. Use
existing records.

When the project has adopted integrated closure review, before the first
contributing task capture or recover its baseline using the integrated-closure
rules in `tabilet/memory-bank/milestone.md`. Reuse the recorded starting state
across resumes, including uncommitted work; do not replace it with the current
task's base. Missing historical baseline evidence requires the documented
full-implementation review fallback, never omitted acceptance review.

Tackle exactly one row:

- For a defect or remediation row, prefer a command that goes red on the
  reported symptom before fixing it, then record the same command going green.
  Reproduce only when safely possible within current authority and budget.
  For unavailable environments, protected actions, exhausted attempt limits or
  non-reproducible incidents, record existing evidence and the reproduction
  limitation instead of forcing retries or inventing a failure. Required
  acceptance evidence and verification gates still apply; if missing, pause.
- Establish the causal path and actual failing branch before choosing a repair,
  using the cheapest decisive diagnostic and the project's diagnosis guidance
  in `tabilet/memory-bank/milestone.md`. Inspect same-pattern callers within
  approved scope and cover affected consumers. Before adding a durable record or state, list its readers and
  compatibility requirements. Record uncertainty when reproduction is unavailable;
  this adds no per-fix approval or separate readiness-review gate.
- Implement the change.
- When retiring an implementation, preserve meaningful success and failure
  coverage for retained behavior through its successor. Distinguish executed
  behavior, mocks, compile-only checks and deferred integration proof; claim
  only what the evidence demonstrates.
- Update current memory-bank facts invalidated by this row in the same change.
  Edit the existing fact in place. In that passage merge only repetitions with
  the same meaning, scope and force. Keep distinct commands, supported variants,
  limits, exceptions, rationale, evidence links and referenced anchors.
  Put run notes in the status. Preserve materially displaced wording under the
  project's history rules before removing it. Keep uncertain rules active.
  Follow relevant registered chapter pointers, update the authoritative chapter
  with the code, and give its path to the reviewer. Apply its parent's shared-writer restrictions.
  A later documentation row does not defer these current-fact corrections.
  Update other relevant docs within this row's scope. Before committing,
  compare the implementation with maintained product, architecture, and stack
  claims; correct contradictions. Updating only the status is insufficient.
- If a failed attempt is consumed or the row is superseded, mark it `[-]`,
  record the outcome and accepted successor in its notes, and never retry it.
- Run the required verification. Use the test policy already resolved for this
  run when one is supplied. Otherwise use the test policy the project's
  `AGENTS.md` declares, or `tabilet/memory-bank/test-policy.md` when it exists;
  a declared policy file that is missing pauses verification. Under a test
  policy, class O checks pass or fail and are fixed and rerun; class R checks
  follow the project's verification-attempt gate in
  `tabilet/memory-bank/milestone.md`. Without a test policy, follow that gate
  for every expensive or protected check: diagnose in the cheapest environment
  that reproduces the failure, run every independent case, persist the attempt
  count, and stop to ask after the limit or a failure outside the owned scope.
  Authorization limits always apply.
- Mark a successfully implemented outcome `[+]` only after verification.
  Preserve `[-]` for consumed or superseded work.
- Commit the change with a scoped commit message when the governing policy
  requires it. The standalone API runner still requires a commit per run.

Before invoking an operational launcher, require its exact authorized operation
row to be `[~]`. The marker records the selected operation; it does not grant
missing external-mutation authority.

If completing this row completes a milestone, run the milestone review procedure
from `tabilet/memory-bank/milestone.md` before final handoff. For the designated
integrated-review owner, its initial iteration includes the five integrated
lenses, recorded contributing scope and baseline/final states under that
procedure's reviewer requirements. Include the environment retro; report
environment candidates, most severe first, as planning candidates only. Commit
review fixes separately under the governing policy; a goal's commit-none restriction still
means no commits, and its milestone policy includes fixes in milestone closure.

Use the milestone diff or status notes to revisit the affected passages at
closure. Resolve overlap introduced across rows before recording closing
sizes. Apply the same retention and history rules as for a row. Leave broader
condensation or chapter moves for an approved cleanup.

When the project has adopted retirement, follow that same milestone procedure:
consolidate facts and lessons, preserve superseded knowledge, finish downstream
reconciliation, and preview the candidate envelope and index in disposable
inputs with the project's declared retirement readers. Retain the active
sources if the preview holds retirement. Otherwise preserve the full status
and specification in history before removing their active entries.
Never append progress to `AGENTS.md`; change
it only when a command, boundary, or rule changes, replacing the affected text.
Preserve earlier rows and notes. Include
retirement in the final task or substantive closure commit. Do not batch-retire
unrelated old milestones during this one-row run. Installing a newer skill alone
does not authorize migrating an existing project's history.

Skip `[!]` blocked, `[X]` cancelled, and `[-]` closed-historical rows and pick
another actionable row instead. Stop if no actionable pending or in-progress
row remains in any lane and no milestone review or closure is incomplete, or
if the task is ambiguous enough to require human input.
<!-- shared-execution-end -->
