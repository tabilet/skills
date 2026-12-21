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

A significant share of active memory devoted to earlier bug fixes (type 2) is
a cleanup candidate, including in files within their soft budgets. If useful, report
type-2 bytes divided by total active bytes in the inspected files. Name the
files, count each source byte once, and identify mixed or unclassified spans.
An estimate is sufficient if labelled. The share prompts a proposal and grants
no authority to move text.

Measure the root journal with `journal-size tabilet/docs/history`. At or above 3 MiB
(75% of the stock index's 4 MiB per-file limit), report its bytes and remaining
headroom. For a single journal, point to segment adoption through Upgrade.
For segmented storage, include proposed root directory lines in the preview.
Count their actual separator bytes and apply any lower project reader limit.
If the root already exceeds the limit, say that forward-only segments cannot
make it indexable again. Preserve existing entries and report the reader gap.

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
   knowledge journal when every milestone it governs is retired. If the
   project has adopted dated literal-span records, a purely historical ledger
   section may instead use one with a journal pointer. For a section governing
   an active milestone, its status file is the relocation destination. A section that still
   governs active work stays unless the owner chooses to move it.
4. **Follow-up.** Knowledge files over budget, or devoting a significant share
   to earlier bug fixes, need their own consolidation proposal: current facts
   stay, superseded wording goes to the journal. Include that work only when
   the owner asks for it in this cleanup.

### Consolidate current facts on request

For an explicit file or section request, inventory the requested scope in
`product.md`, `architecture.md`, `tech-stack.md` or `lessons.md`. Report opening
bytes, budget and a size table with line spans, heading level, direct bytes
and subtree bytes. Sum only direct bytes for the file total. Identify repeated facts,
dated decisions and run notes. List the constraints, commands, applicable
lessons, evidence and link targets that must survive. Mark uncertain wording
for retention. An over-budget report alone does not authorize edits.
For adopted chapters, follow the owning startup stub and include relevant
registered files in retrieval and duplicate searches. Name each write path in
the proposal. A named heavy request also follows [heavy cleanup](heavy-cleanup.md).

Within the requested scope, classify each assertion as knowledge learned to
solve the problem (type 1), knowledge learned while fixing earlier code
(type 2), or a historical record such as a past qualification result. Split a mixed
entry into its assertions. For each proposed move, name the source span and
history destination. For every surviving rule, name the enforcing code and
regression test or the current file and heading where a person will find it.
Keep an unenforced constraint or judgement active, including when its source
entry moves. Keep uncertain material active for review. Preserve the exact
removed wording under the adopted journal rules. Use a dated literal-span
record and journal pointer only where adopted and eligible. Verify against the
before-image in each approved batch.

A date or retired milestone in a heading establishes its context. For every
section proposed for removal, map each still-binding rule to a current file
and heading, or show the sentence to carry forward and its implementation or
governing policy evidence. Keep uncertain rules active. The independent
reviewer answers current-behavior questions from current files and historical
questions through the history links.

Inventory matching headings across the four current-fact files with
`duplicates BANK_DIR`. Compare their bodies, propose a current home for each
shared fact, and preserve a meaningful anchor at each approved source.
Similar headings are candidates for inspection. Include additional files in
the approval before touching them.

Put frequently needed current material at the top of the file. Report active
bytes saved separately from observed reads. If an already-authorized audit
contains tool-call evidence, optionally summarize full reads, line ranges,
head reads and searches with the observation window and session coverage.
Unknown read patterns stay unknown. This inventory grants no new capture or
transcript access. Estimate tokens only for the content actually loaded.

Offer selected sections or a whole-file outline with a soft byte target for
either choice. For sections, the owner can
approve named sections together. For a whole file, show the proposed headings,
coverage of the source sections and journal destinations. For either scope,
list bounded batches and the independent reviewer. One approval covers the
outline and batches. Include the source digest and intended link repairs. Use the project's
adopted storage rules. Propose any opt-in settings separately and show their
recovery implications. Changing project workflow rules belongs to Upgrade.

Before each batch recheck the last accepted bytes and the single-writer
condition. Retain an exact recoverable before-image for the reviewer, including
uncommitted source text, within authorized scratch space. Preserve superseded
text or verify its approved reference before removing it. Apply only the
batch, validate links and anchors, and measure the remaining bytes.
For selected sections and whole files, an independent read-only reviewer compares
the before/after text with the approved scope after **every batch, including the final
batch**. Account for each constraint, lesson, command, evidence link and
incoming anchor. Preserve stable anchors or repair maintained links in scope.
Resolve omissions and recheck that batch before the next one. If independent
review is unavailable, pause consolidation. On resume reconcile
the actual file and journal bytes with the last reviewed batch to avoid
duplicate entries. Drift or changes to the approved outline, files or scope
need a revised proposal. Stop once within target, or explain the remaining
size required by current facts. Report before/after bytes and review results.

Run the bundled read-only [batch comparisons](batch-verification.md) for
exact edits, anchor counts and local link changes. The reviewer checks that
surviving anchors lead to the intended current answer or historical excerpt.
Run the removed-rule audit in [batch verification](batch-verification.md)
whenever an ordinary consolidation batch removes or rewrites current or mixed
knowledge. Review every disposition against the pinned original scope.

The bundled [read-only helper](../scripts/consolidation.py) can calculate
direct and subtree sizes for ATX headings (`sections FILE`, with other heading styles inventoried manually) and the next journal path
(`segment HISTORY_DIR ENTRY_BYTES LIMIT [--group STAGE_OR_YEAR]`). Run it
with Python 3. For opted-in Git references, first confirm the remote's actual
destination is the durable repository accepted by the owner and that a
read-only query is authorized. Use `reference FILE FIRST LAST COMMIT REMOTE REF`
with the one-based inclusive **committed** line numbers and a full branch or tag
ref. When an earlier batch shifted the excerpt, add `--working-lines FIRST LAST`
for its current position. Verify immediately before removal against the actual
working bytes. The returned locator always names the committed span. The
remote check is noninteractive and verifies the advertised tip and ancestry.
Add the credential-free repository identity, reason and replacement to the
entry. On failure use the verbatim excerpt. Never push, fetch missing objects,
create a tag or request broader access to make a reference eligible.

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
readers** procedure, including child records and index projections. Run the
bundled [retirement validation](retirement-validation.md) even for an older
project with no reader declaration. In that case report “No retirement readers
declared”. Show stock validation and each declared reader's result before
asking for the numbered items.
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
using the [retirement validation](retirement-validation.md) before changing
active files or publishing history. For a reader error or blocker in
retained text, follow [Correct a rejected candidate](retirement-validation.md#correct-a-rejected-candidate)
within the scope of the approved cleanup. If an additional reader now rejects or is
unverified, apply its required/optional rule before proceeding.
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
- Move dated decision sections verbatim with a link back. For approved
  current-fact consolidation, preserve each removed excerpt using the
  project's adopted knowledge-journal format.
  Where adopted, move purely historical sections to a dated literal-span
  record, declare its digest in the history index and append a journal pointer.
  For condensed current guidance, keep the original under the adopted journal
  policy. Verify each literal span against the exact before-image.
  Never discard content: everything removed from active files is preserved in
  a retired record, the knowledge journal or its declared literal-span records,
  a status file, or, for a fixed or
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
