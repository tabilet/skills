---
name: memory-bank-upgrade
description: Upgrade an existing memory bank's workflow rules through approved merges, preserving project plans, local policies, and history. Use after installing newer skills.
disable-model-invocation: false
argument-hint: "[workflow changes to adopt]"
---

# Upgrade An Existing Memory Bank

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

Propose exact file actions and apply only approved changes. Never complete tasks, replan or retire milestones.
Inspect safely. If required files, bundled resources, verification commands,
permissions, or user answers are unavailable, stop the affected workflow step,
report gaps and unfinished work and resume once resolved. Continue independent
authorized work. Never write before approval, invent evidence, bypass permissions
or infer approval from silence or process exit.

Keep one execution owner across sessions and launchers. Native todos, session
completion and native goal state do not replace milestone acceptance or authorize
concurrent ledger writers. Stop ledger execution before applying upgrades.

For required amendments, optional discoveries or parent closure, read
[the milestone-family contract](references/milestone-families.md). Apply its
classification, deferred-option policy and original-acceptance safeguards.

## Inspect and compare

Read project rules and memory bank. Require `tabilet/memory-bank/milestone.md`
with active status files or valid indexed retired history. An all-retired
project remains initialized. Route new projects to initialization and raise
partial or inconsistent state for repair. Never overwrite it.

Resolve resources relative to this skill's directory. The complete
[bundled template](assets/template/) is the target contract, not a scaffold to
copy over the project. Read its [agent rules](assets/template/AGENTS.md),
[milestone rules](assets/template/tabilet/memory-bank/milestone.md),
[status rules](assets/template/tabilet/memory-bank/status-M01.md), and
[lessons convention](assets/template/tabilet/memory-bank/lessons.md) and
[test policy](assets/template/tabilet/memory-bank/test-policy.md) before proposing.
Consult other bundled files only when their contract is relevant. Never apply
example tasks, example IDs, or bracketed placeholders as project content.

Inventory the current facts, custom rules, actual verification commands, active
specifications and row states, permanent IDs in both locations, candidate
directions, archives, knowledge journal, and optional goal protocol and launch
reference. Record file hashes or equivalent read-only evidence for the proposed
write set and protected state. Preserve unrelated uncommitted changes; do not
stash, discard, commit, or require a clean worktree just to inspect.

Compare behavior, regardless of wording or version.
Identify missing capabilities, compatible local equivalents, deliberate local
overrides, and conflicts needing decisions. In particular, check the
requested-change procedure, curated lessons, knowledge preservation, retirement
provenance and literal records, reserved IDs, all-retired identity, six task
markers, sole in-progress ownership, current-fact maintenance, and the persisted
ten-iteration review gate. Never reset an active
review count or reinterpret cancellation/supersession as delivered acceptance.
The optional stage rules may be adopted without creating `tabilet/stages.md` or
replanning delivery. Preserve an existing stage overview and its stable IDs;
Init or Propose owns any new stage structure and approved pending-work rescope.

For API projects check retirement support in the actual runner or documented
version. If compatibility cannot be established, block retirement adoption
and name the required check or update. On review adoption verify the installed
runner's `--help` lists `dispatch-declarations-v1`. Missing or unverified
support blocks API use pending reinstall and recheck. Never update personal
executables, plugins, credentials or runtime configuration.

Offer the retirement preview for ordinary closure and cleanup, and the
status-file rule for grant consumption and withdrawal. Preserve declarations
in the owner's `tech-stack.md` Retirement readers table, including pins and
required/optional decisions. An absent table means no additional readers
declared. Offer an empty table on adoption and never populate it by discovery.
Installation alone changes neither retirement policy nor approved launch bytes.

Offer the closure byte-growth report and, separately, forward-only journal
storage options. Default to verbatim entries in one journal. For Git references
record owner acceptance of the durable remote and history-retention dependency.
For segments record the chosen grouping, byte limit and evidence that the
project's installed readers (including its runner and indexer if used) support
them. Preserve existing journal bytes, links and open milestone baselines.
Include in-place updates of affected facts and closure review of the touched
passages in the proposed cadence. Preserve local journal and ownership rules.
Offer current-chapter adoption explicitly, including retrieval, shared writing,
growth reporting, and the journal exception for verified moves. Inspect existing
registrations with `python3 -I scripts/current_chapters.py chapters FILE` from
this bundle. Report invalid stubs, backlinks and reader incompatibilities before
approval. Leave chapter relocation and registration of existing unmarked stubs
to separately approved Propose edits.

A rule merge never consolidates current facts or rotates a journal itself.

Offer dated literal-span records separately. Preview a disposable record and
its declaration offline with the stock tools in use and declared retirement
readers at their pinned versions. Demonstrate a hit inside the record for
each search reader. Apply the required/optional reader rules before adoption.
Keep existing dated files and declarations intact. Enroll existing files
only with individual approval.

## Propose and obtain approval

Offer the standing corrective-planning and optional approval-email guidance in
the approved rule merge. Preserve existing explicit policies; an absent
`CORRECTIVE_PLANNING` remains `confirm`. Installation never opts a project into
`auto`, configures a sender or supplies an email recipient. Existing launch
input may display the preserved corrective policy, while email opt-in belongs
to a later human Goal/Next request. The API paths consume neither feature.

Present each difference, evidence, impact, proposed rule or retained equivalent
and every create, merge, preserve or remove action. Show focused diffs and new
text, summarize unchanged files and surface all conflicts. Finish the complete
proposal across responses before requesting approval. Write nothing yet.

Prefer a scoped merge into `AGENTS.md` and the workflow sections of
`tabilet/memory-bank/milestone.md`. Preserve project-specific scope, acceptance,
dependencies, candidate directions, commands, and policies. Existing status
files may receive approved rule/preamble updates; their task tables, row notes,
markers, and persisted review evidence remain unchanged, except an individually
approved method-only rewrite of a pending row or pending specification under the
test-policy adoption below. Allocate no status ID.

Merge rules into matching `AGENTS.md` sections without dated notes. Measure it.
Some hosts read only 32 KiB (Codex `project_doc_max_bytes` defaults to 32,768).
Above 28 KiB or with dated acceptance, retirement or release prose, offer a
one-time restructure as an individually approvable item. Keep bootstrap, hard rules and cadence first.
Journal displaced prose verbatim with replacement links in
`tabilet/docs/history/knowledge.md` under project journal rules. Preserve
link targets or repair links together. Never restructure automatically and
never move text out of frozen records.

Honor exclusions across repeat runs. Never import unused runner, goal or
evolution obligations. Descriptive mentions and cosmetic differences do not
require adoption or defeat a no-op.

Offer authorization guidance only as explicit adoption: optional milestone
`AUTHORIZATION_REQUIREMENTS` and human-approved request `AUTHORIZATION_GRANTS`
(including the goal protocol's optional grant `standing` revision envelope).
Absence grants no new authority and triggers no automatic migration. Preserve
project restrictions and existing scoped human policies; reconcile conflicts
in the complete proposal. Keep requirements in milestone specifications and
status preambles as pointers. Do not add duplicate declarations, invent grants,
mark proposed grants effective, or use upgrade approval as execution authority.
Preserve approval context only in the conversation or existing trusted host
state where supported; create no repository approval ledger or audit dependency.
Installing or adopting this guidance does not add grant consumption to the
Python API runner/controller or remove the controller's external-action ban.

Create `tabilet/memory-bank/lessons.md` only when approved and absent. Preserve an
existing lessons file; propose a compatible structure without deleting its
learning. Do not invent lessons: an explicit statement that none are established
is sufficient. Keep current facts and frozen history intact; if resolving a
conflict would materially supersede knowledge, propose that separate maintenance
work rather than silently changing it as an upgrade.

Compare the project's lessons convention with the bundled type 1 and type 2
distinction. Offer the missing rule as an approval item and preserve
compatible local wording. Report existing bug-fix material as a cleanup
candidate. Moving or rewriting existing entries requires its own approved
cleanup scope.

The goal protocol now ships with the skills: this bundle carries the stock
[GOAL.md](GOAL.md) and its fingerprint registry `goal-protocol.json`, and
projects no longer keep a copy. A project's `tabilet/GOAL.md`, when present, is a
project addendum that narrows the stock protocol at run time. Classify an
existing file with the registry, using its CRLF-to-LF normalized fingerprints
as the stock protocol's Protocol Resolution And Identity section describes, and
include the result in the complete proposal. Version labels are descriptive;
compare hashes and classifications. Launch checksums remain raw-byte hashes:

Resolve explicit `GOAL_PROTOCOL` selection first. Preserve a file selected as
the alternative full protocol; do not classify it as an addendum to truncate
or remove. Its package identity is `selected-protocol sha256:<hash>`.

- byte-identical to a released stock copy: propose removing it, since the
  bundled protocol supersedes it;
- a full protocol copy with local edits: show the local differences against the
  closest released copy and propose reducing the file to those project-specific
  rules; the user decides, and goal runs stop on it until it is reduced;
- anything else, including a project record: keep it as the addendum, and flag
  any rule in it that would weaken a stock gate.

If a maintained manual describes a previous installed bundle version as
current, offer to replace that installation observation with a direction to
resolve the installed bundle and registry at launch or resume. Preserve
intentional version pins, owner-approved protocol hashes and historical
approvals. Show the proposed wording for approval.

Never write a merged protocol, synthesize one from memory, or execute it during
upgrade. Rewrite `AGENTS.md` and `milestone.md` pointers that describe
`tabilet/GOAL.md` as the protocol so they name the bundled goal protocol and the
optional addendum. Offer the template's Out of scope register as explicit
adoption.

Before removing or reducing a stock protocol file, inspect maintained incoming
links throughout the project, including guidance outside `AGENTS.md` and
`milestone.md`. Include each required reference repair in the approved proposal.
Current execution pointers name the bundled protocol and optional addendum.
An unfrozen historical reference may become an explicitly labelled historical
source reference with its recorded revision/path; never substitute current
protocol semantics for an earlier approval. Preserve frozen records byte-for-byte
and resolve their literal paths in the original source-commit context. If a
required reference cannot be preserved or resolved, preserve the protocol file
pending an approved solution instead of leaving an unexplained broken link.

When existing `tabilet/memory-bank/suggested.txt` is found and the selected
governing protocol is available and compatible, include its refresh in the same proposal.
Preserve explicit `GOAL_PROTOCOL` selection and its actual path/hash; use the
bundled registry's version/hash only for stock selection. Keep the invocation,
`GOAL_IDENTITY` and applicable package addenda consistent with that selection.
A protocol switch requires explicit approval; unavailable or incompatible
selection pauses affected launch refresh and preserves existing input.
Do not remove or truncate a file currently selected as the alternative full
protocol merely because the stock addendum classifier would reject it.
When updating launch guidance, preserve the original approval and any verifiable
authorized refresh context. Never invent a refresh chain or broaden legacy push
grants. Propose explicit push content scope and coherent external-mutation
policies only in the visible upgrade proposal; retain denials and exact pins.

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
when absent. This positive integer limits failed milestone checks and is
independent of the review-round limit. Preserve its count through launch refresh,
resume and repairs, and never raise it through a preset. Offer the test policy
and milestone check to an existing project as explicit adoption; a milestone in
progress finishes under the rules and counts it started with. Show conflicts with
stricter project rules for human resolution. Preserve Python API limits.
<!-- END SHARED review-limit-planning -->

Offer the stock test policy and convergent review gate as **explicit
adoption** in the complete proposal, never as an automatic migration. Until a
project adopts them, its stricter text stays binding. The proposal:

- Compare the active instructions (`AGENTS.md` and linked guides), declared
  policy, `tech-stack.md`, milestones, status guidance and launch references
  with build entry points and nested scripts. Read the bundled
  [verification standards](assets/template/tabilet/memory-bank/tech-stack.md)
  and apply their environment preflight to equivalent checks. Compare actual
  flags, private paths and cache lifetimes. Treat unqualified tests as fresh
  under the proposed policy. Build reuse alone proves no test result. Compare
  the `Build cache` and `Result cache` entries separately, including cold
  requirements, native discovery, qualified scope, evidence and fresh fallback.
- Show each conflict once in a table with sources, effective behavior,
  authority evidence, proposed disposition and owner decision. Distinguish
  obsolete stock, drift and approved safeguards. Keep unresolved rules binding.
  Preserve approved safeguards verbatim unless the owner explicitly changes
  them, including tier differences, first-failure stops, temporary caps,
  digest checks, cold builds and independent review. Preserve superseded text
  under the adopted journal rules. Report implementation gaps to project owners.
  Never edit launchers or run qualification experiments during Upgrade.
- Creates `tabilet/memory-bank/test-policy.md` from the bundled asset. If an
  equivalent project rule file exists, propose reducing it to `Project
  specifics`, or declaring its path in `AGENTS.md`.
- Merge approved bundled rules into older stock `test-policy.md` and keep
  `Project specifics`. List each rule the project changed and ask which to keep.
  Unless the race revision is approved, retain prior early-run text verbatim
  even for unmodified stock. Record the effective triggers in the Slow list.
- Separately offer explicit adoption of batched stage repairs with human P2
  disposition and the revised early full race rule, even for prior adopters.
  Preserve old rules until approved, including uncertainty triggers. Recheck
  the Slow list, register and closing procedure on repeat runs.
- For race suites offer Risk-based race separately. Keep prior coverage unless
  the owner explicitly adopts it in the Slow list and an approved, unconditional
  milestone owns Stage completion and depends on every other milestone in the
  stage. On repeat runs recheck ownership, fallback, variants and closing
  acceptance. Leave pending rescope to planning. Prior cadence remains compatible.
- On every adoption or repeat run, even with a current `test-policy.md`,
  compare behavior across the following files. Accept equivalent local rules
  and preserve approved overrides and project severity definitions.
  - In `tech-stack.md` check `Build cache`, `Result cache`, `Always-run tests`
    and the verification environment preflight against the bundled standards.
  - In `milestone.md` check `Verification discrepancies` including policy
    review, `Milestone check`, review order, closure reuse of the result and
    the safe capacity refusal rule with its `capacity limit` register note.
    Compare `Review dispositions` and the stage-completion block under
    `Open review findings` by content regardless of step number.
  - Check the status-file preamble for one check record per suite.

  A project missing required behavior is not already compatible, so a repeat
  run is not a no-op for it. Propose only the missing changes for approval.
- Retires the older gate machinery only on approved adoption. Removes the retired
  entries from `tech-stack.md` (`Row checks`, `Full regression`, `Race/UI checks`,
  `Timing and repetition`, `Execution cadence`, `Risk-scaled verification
  contract`, `Gate maintenance threshold`, `Test waiter ceiling references` and
  `Instrumented budget factor`) and carries their commands into `Fast suite`,
  `Full suite`, `Slow list`, `Build cache`, `Result cache`, `Always-run tests`
  and `Time limits`.
  Moves `Row checks`, `Required gates` and `Stage qualification` out of an older
  `Project specifics` into the matching `tech-stack.md` entries.
  Retire obsolete freshness rules only with explicit owner approval. When the
  two files disagree, show both and ask which to keep. After the upgrade, each
  command lives only in `tech-stack.md` unless an approved exception applies.
  Removes the `Required gate recovery` section from `milestone.md` and the gate
  checkpoint from the status preamble. Update active links to the renamed
  `Milestone check` section. Keep waiter originals, gate counters and other old
  records as written, in active and frozen files. Never drop an approved project
  contract, a deliberate override or an owner-set limit silently: show it and ask.
- A milestone in progress finishes under the rules and counts it started with.
  Propose applying this change after it closes. If the owner wants it sooner,
  name the commit that holds the old text in that milestone's status notes.
- Guarantee levels never count toward compatibility. Mention the `Guarantee levels`
  section, its specification line and the `Advisory records` paragraph only in a
  proposal that already has other changes, including first adoption, as their own
  decision. A project with nothing else to change stays a no-op.
- The optional repeated-invariant trigger and early representative consumer
  check do not count toward compatibility. Preserve the project's chosen
  trigger and verification plan. Offer either practice when relevant in an
  otherwise needed proposal, or when requested. For an approved trigger
  extension, record `Repair reconsideration trigger: acceptance invariant`
  under `Diagnosis before repair` in the project's `milestone.md`, or retain
  its approved equivalent. For an approved early check, name the consumer in
  the owning task's verification plan.
- Compare the project's rules for the verification and re-review cost of a fix.
  Propose changes for missing behavior and recognize equivalent local rules.
- Include the bundled `Tool limits`, `Verification discrepancies`, `Test programs`
  and `Diagnosis before repair` rules in the explicit adoption comparison, along
  with the integration race watch list. Preserve project overrides and stronger
  gates. Show any acceptance or timing-policy conflict for individual approval;
  never downgrade old failures, rewrite frozen evidence or infer acceptance from
  absent race reports. Reviewer briefs quote changed rules with their scope and approval
  source. No additional ledger or automatic protocol-identity approval is created.
- Compare integrated lifecycle review, durable-state exits, repair sizing,
  environment preflight and timing reporting explicitly. Show changed gates,
  ownership, performance dispositions and protocol identity in the proposal. Preserve project overrides, active
  counters and frozen evidence; installation never activates adoption or resumes
  work. Include the last milestone's integrated-review ownership when no
  integration milestone is planned, the overridable repeated reader/consumer-gap
  reconsideration trigger, and optional advisory `Milestone time estimates`. Add
  no numeric repair-size threshold. Offer the author self-check only as a
  human-requested optional trial.
  Include baseline capture before the first contributing task, resume reuse,
  the full-implementation fallback for an unrecoverable historical baseline,
  and the ordinary milestone procedure's integrated-review hook. Preserve
  explicitly required reviewer independence; do not impose delegation on hosts
  without such a requirement. A P2 disposition cannot pass a failed check.
  Keep stock test-policy preflight separate from light-profile-only additions.
- On review adoption merge `Review dispositions` and the stage-completion
  block under `Open review findings` with their links and review procedure.
  Otherwise preserve the old review sections and targets as a unit.
  Keep closing batches outside API and controller horizons. Flag missing
  Stage completion ownership for approved replanning even without races.
  Review fallback never assigns stage ownership. Flag missing dispatch
  declarations for planning before API use.
  Include pre-commit task review and held-attempt rules in status preambles.
  Preserve register IDs and contents. Never infer deferral approval.
- Within approved scope merge into `milestone.md` the severity table, review
  procedure, attempt gate, `Open review findings` register and execution-path
  note, and safe capacity refusal paragraph with its `capacity limit` register
  note. Add the `tech-stack.md` pointer and verification entries, status-file
  preamble and `AGENTS.md` pointers. Add `TEST_POLICY` to an existing launch
  reference.
- Includes a compatibility assessment: if the project runs milestones through
  the optional `tabilet` controller, state that those milestones keep P2
  blocking, because the controller's own full review reports P2 findings and
  it does not consult the register.
- Lists every place in pending milestone specifications, status rows,
  `tech-stack.md` and launch input that prescribes a method the test policy
  forbids, with a proposed rewrite that keeps the acceptance outcome and shows
  it through self-checking tests. Each rewrite is method-only, touches only
  pending rows and specifications, and is written only after its individual
  approval; acceptance, authorization, scope, IDs, markers, counters, non-pending
  evidence and frozen records stay as they are. It leaves
  leftover sandbox resources alone unless a label or temp root shows the project's
  own test runs created them, and reports the rest.
- Preserves recorded review counters, effective limits, grant budgets and
  reservations, class R attempt usage, frozen history and project restrictions.
  Earlier UNKNOWN, aborted and failed class O records stay literal and do not
  block new runs.
- Keeps an in-flight gate's counter. Its next iteration narrows only if the
  prior reviewed state is recorded; otherwise it is a full pass. Never silently
  downgrade or carry an escalated P2. Preserve a register location declared
  in a linked review policy.

Preserve explicit `MODEL_POLICY`; omission preserves host model settings.
Propose the optional policy only when requested, without activating it on a
paused run. A fresh legacy launch without `GOAL_IDENTITY` follows the protocol's
legacy-launch transition: show the resolved identity and obtain missing identity
approval, preserving grants and limits; launch writes still require approval.
For legacy goals lacking `GOAL_IDENTITY`, compare the previously
approved protocol path/hash with the proposed resolution, show the transition,
and obtain approval for a changed or uncertain identity. Preserve grants,
denials, review counters, attempt usage and operational limits; installing or
adopting an upgrade never silently resumes a goal. Reconcile
the whole current approved active horizon, permanent IDs, status paths,
dependencies, conditional triggers, and downstream impacts before rewriting.
Preserve explicit selection (`STATUS_ORDER` or `STATUS_PRIORITY`), commit,
integration, external-mutation, launch-update (`SUGGESTED_UPDATE`), and user scope policies;
surface conflicts instead of resetting them to example defaults. Remove stale historical launch
entries only after reconciling their disposition. Keep valid unapproved grant
proposals labeled PROPOSED — NOT APPROVED; do not copy previous-run approval
as effective authority. Proposed grants in `suggested.txt` carry decision markers:
`[ ]` (need authorization), `[+]` (approve), `[-]` (deny), and `[~]` (auto), with optional
`GLOBAL:` grants for high-level scopes; goal execution requires matching SHA256 checksum.
Preserve `ISOLATION_POLICY` and legacy omission. Offer adoption only by
explicit proposal, retaining stricter project isolation and launcher checks.
Never infer the dangerous preset or insert `global-local-verify` on upgrade.
Preserve denials, ownership limits, reservations and consumed budgets. Require
the governing protocol to support any selected isolation policy.
Always emit `AUTHORIZATION_GRANTS: {}` when there are
no proposed explicit grants, or the concrete proposed mapping when present.
Requirements stay in milestone specifications and never become duplicate
declarations in launch input. Preserve an absent launch reference; this upgrade
does not create one by default. If the selected governing protocol is unavailable
or incompatible, preserve the launch reference pending resolution and explain
the blocker; any removal must be an explicit approved file action. An all-retired project gains
no executable IDs. Upgrading these files never activates grants or launches a
goal, and a repeat run with compatible files is a no-op.

Do not create history directories, retire completed milestones, rewrite retired
records/index entries or knowledge history, or create a migration ledger/version
stamp. Existing completed work stays where it is. Record an evolution change
only if the project's documented trigger applies and that action is approved.

Compare `AGENTS.md` `Start Here` with the template's conditional brief pointer
and propose `/tmp/` in `.gitignore` if missing (never edit it silently); leave
paused legacy goals untouched until resumed/approved.

Obtain approval for the complete proposal before writing. A request to upgrade
or a blanket approval of unseen changes is not approval of its specific merge.
A headless continuation needs the exact previously approved proposal and scope;
silence or an earlier session's completion is not consent.

## Apply and verify

Recheck files and protected state before writing. For drift or new conflicts
stop the affected merge and revise the proposal. Apply approved actions only,
preserve unrelated content and local policies and verify without reapproval.
After interruption compare the diff with approval and original evidence before
resuming. Never overwrite partial merges. When already compatible report a no-op.

Verify the resulting diff against the approval and original evidence:

- active IDs, task tables/notes, specifications, acceptance, candidate directions,
  and review counts are unchanged, except individually approved method-only
  rewrites of pending rows and specifications that keep their acceptance,
  authorization, scope, IDs, markers and counters;
- frozen archives, retired records/index entries, and knowledge history retain
  their original bytes, and an all-retired project stays initialized;
- new rules point to existing project files, omitted optional features leave no
  dead links, and no unfilled project placeholder or example task was introduced;
- no protocol copy or merged protocol was written into the project, an approved
  `tabilet/GOAL.md` removal or reduction matches the proposal, and the resolved
  commit policy remains explicit; maintained incoming links resolve, and any
  historical source reference is identified with its original context;
- an existing refreshed launch reference matches live project truth, preserves
  explicit policies, includes `AUTHORIZATION_GRANTS` even when empty, and marks
  proposed grants as unapproved; absent optional files remain absent unless an
  approved file action creates them; and
- applicable structural and project verification passes, with unavailable checks
  reported as incomplete rather than passed.

When the upgraded project has the template's active-memory checks, run them
read-only and report what they find with a suggested `memory-bank-propose
--cleanup` request. Upgrade never cancels rows, waives reviews, retires
milestones, or moves records to act on that report.

Do not implement tasks, commit, tag, push, publish, install personal skills,
fetch remote reviews, or launch another workflow without separate authorization.
Report the adopted rules, preserved overrides, exact files changed, verification,
and remaining incompatibilities. Point out any separate runner update or later
retirement request still needed. An upgrade is complete only for the approved
scope whose compatibility and checks are established.
