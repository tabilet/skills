# Cleanup mode

Cleanup turns an owner's request to shrink or tidy the memory bank into one
approved proposal, then applies only the approved retirements, row
dispositions, and relocations. It never implements, commits, launches
execution, or decides an owner disposition by itself.

Use it for `--cleanup`, or for an equally explicit plain-English request to
clean up the memory bank or dispose of stalled, withdrawn, or unreviewed
milestones. A request to plan new work is not a cleanup request.

## Preconditions

- The project is initialized, and its `tabilet/memory-bank/milestone.md` has
  adopted the long-term memory and retirement contract, including owner review
  dispositions and the "Keep active memory small" checks. Otherwise stop and
  route to `memory-bank-upgrade`; cleanup never adopts that contract as a side
  effect, and never proposes a disposition the project's own rules do not allow.
- No other session is writing the active ledger. If a goal or Next run owns it,
  stop and report; that run's owner decides when to pause for cleanup. A `[~]`
  row held by a running session is never touched.
- Read the project's "Keep active memory small", "Retire a closed milestone",
  owner review disposition, Open review findings, and knowledge-journal rules
  before proposing. The project's own rules win over this reference.

## Phase 1 - Inventory (read-only)

Apply the project's active-memory checks and record evidence for each item,
including each affected milestone's `amend-*` and `option-*` children (see
[the milestone-family contract](milestone-families.md)) and the active
milestones that depend on it:
file and section sizes against the soft budgets; each active milestone's row
states, recorded closing-review counter, and last status-file change; retired-ID residue;
fixed or obsolete findings rows; sections that record only decisions about
retired milestones; and dated approval sections. Report existing history
records that the shared reader rejects; their correction needs its own
approval under the history-corrections rules and is not part of cleanup.

If `tabilet/memory-bank/suggested.txt` exists, inventory retired IDs in its
order, status map, impacts and grants. For live grants check the owning status
for consumption or owner withdrawal, including grants still marked `[ ]`.
Match grant ID, scope and remaining uses against active or retained status.
Report ambiguous matches, shared grants still in use, and denials for retention.
A marker or a retired milestone alone cannot establish that a shared grant is spent.

A status file's last change is its latest commit (`git log -1 --format=%cs --
<file>`), or today when `git status --porcelain -- <file>` shows uncommitted
edits, as under a no-commit goal; without Git, use its modification time. Never
call a milestone stalled from commit age alone.

Sort the items:

1. **Already settled.** Residue of an ID already in history, fixed or obsolete
   findings rows, and a closed milestone with a passed review that awaits
   ordinary retirement. These still appear in the proposal, but need no new
   owner decision.
2. **Owner disposition needed.** For each stalled, withdrawn, conditional, or
   unreviewed milestone, recommend one outcome and state the evidence:
   - keep it active, optionally with a named resumption step;
   - cancel its open rows and retire it as `cancelled`;
   - retire delivered work as `completed` with `waived by owner`;
   - retire it as `superseded` by a named accepted successor, whose rows take
     over its open rows; or
   - convert an unstarted conditional milestone into an unnumbered Candidate
     Direction and retire its ID as `cancelled`.

   For `cancelled` or `superseded`, record `not run` only when no row is `[+]`
   and the closing review never started (0 iterations); otherwise record
   `waived by owner`.

   Dispose of a milestone's family with it. Never retire a parent ahead of a
   required amendment's acceptance: an unfinished required `amend-*` child is
   cancelled, or superseded by an accepted successor, and retired with or
   before its parent. A declined rowless `option-*` retires as `cancelled`
   with Review `not applicable`. For each active milestone that depends on a
   cancelled or superseded one, propose how the dependency is reconciled:
   point it at the accepted successor, remove it, or revise its acceptance.
3. **Relocations.** Move a dated approval or decision section verbatim to the
   knowledge journal when every milestone it governs is retired, or to the
   status file of the active milestone it governs. A section that still
   governs active work stays unless the owner chooses to move it.
4. **Follow-up.** Knowledge files over budget need their own consolidation
   proposal: current facts stay, superseded wording goes to the journal. Include
   that work only when the owner asks for it in this cleanup.

## Phase 2 - Propose

Present one complete approval request. Number every item and give its
evidence, recommendation, the decision needed, and exact file actions: the
history records, index rows, and journal entries to create; the active
sections, rows, and files to remove; each row to change to `[X]`, or to `[-]`
naming its accepted successor row, with its reason; each child disposition and
downstream dependency change; and each status preamble to align with its
outcome. Show the expected
size change, the counters and grants that are preserved, and what stays.

Preview every proposed retirement under the project's **Preview retirement
readers** procedure, including child records and index projections. An older
project with no reader declaration reports “No retirement readers declared”
and uses its existing structural checks. Show stock validation and each
declared reader's result before asking for the numbered items.
An owner disposition may be previewed with a clearly marked draft
source. Obtain any optional-reader exception separately and explicitly in the
same proposal. A required reader gap holds that retirement and its dependants.

Make launch tidying a separately selectable item in the same proposal. Show the exact
removals, their status evidence, and old and proposed raw SHA-256. Preserve
denials, live scope and remaining budgets. Keep the active launch file intact
while any run still owns it, including a paused run awaiting resumption. Its
owner must hand off the launch or authorize the successor transition. If
deleting an empty launch is proposed, show the old hash and deletion
explicitly. After partial selection,
recompute the diff and proposed hash. Obtain approval for that revision
before replacing the file if the selected bytes differ from those approved. Approval of retirements alone leaves it in place.

Owner dispositions need an explicit answer that names their items, for example
"yes to 1-5, keep 6". Never infer one from silence, from a broader approval, or
from agent-written status text. Record the approval source (who, when, and
the reply, including any relaying session) for the records' `Review waiver`
or `Disposition` fields.

## Phase 3 - Apply

Immediately before writing, re-read every affected file and confirm the
inventory still holds. Drift, a new writer, or an ID collision needs a revised
proposal. Recheck the final retirement bytes with the real approval source
before changing active files or publishing history. If a reader now rejects
or is unverified, apply its required/optional rule before proceeding.
Then apply only the approved actions:

- Change only rows named in the approval. `[ ]`, `[!]`, and idle `[~]` rows may
  become `[X]`, or `[-]` naming the accepted successor row when the approved
  outcome is `superseded`; keep their task text and notes and append the
  owner's reason.
  Never change `[+]`, `[X]`, or `[-]` rows, task text, or counters.
- Retire each approved milestone through the project's retirement procedure and
  envelope, with the owner review disposition the approval names, retiring
  its required `amend-*` children with or before it and applying the approved
  downstream dependency changes. Keep the
  complete literal specification and status, validate before removing active
  sources, and repair maintained links.
- Move text verbatim, through the knowledge-journal format, with a link back.
  Never discard content: everything removed from active files is preserved in
  a retired record, the knowledge journal, a status file, or, for a fixed or
  obsolete findings row, the fixing task's status record. Never rewrite frozen
  records.
- Remove fixed and obsolete findings rows; keep open and deferred rows and the
  last used ID.
- Recheck the current launch hash before any approved replacement or deletion.
  Unknown drift or a resumed writer stops the affected change. Apply the
  [plan-update rules](plan-update.md). Cleanup approval activates no grants.

Run the project's structural checks: no ID in both active and retired storage,
every new record and index row agreeing, and links resolving. Report the before
and after sizes, every retired, cancelled, and moved item, the remaining
budget overruns, and checks that could not run. Do not commit; the owner or a
separately authorized workflow does.
