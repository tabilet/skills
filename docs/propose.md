# Propose

Use **Propose** when an initialized project needs a new feature, promotion of a
Candidate Direction, or a change to future direction. It plans the requested
outcome; it does not implement or accept it. For a new engineering review, use
[Reconcile](reconcile.md). For a project without an initialized active or retired
status ledger, use [Init](init.md).

| Agent | Request |
|---|---|
| Claude Code plugin | `/memory-bank:memory-bank-propose <requested outcome or candidate direction>` |
| Codex plugin | `$memory-bank:memory-bank-propose <requested outcome or candidate direction>` |
| DSH | `/memory-bank-propose <requested outcome or candidate direction>` |

For stage work, add `--stages` to propose an overview or `--stage STG-02` to
focus on a specific existing stage. These are request words understood by the
skill, not shell options. Naming `tabilet/stages.md` or a stage ID explicitly in
plain English also works. For example:

```text
/memory-bank-propose --stages Divide this project into stages.
/memory-bank-propose --stage STG-02 Develop this idea further.
/memory-bank-propose --stage STG-02 Plan its next milestones.
```

A later stage may have only a tentative name and brief intent. Developing its
context does not schedule milestones. The stage ID remains stable when the name
or order changes. An initialized project can adopt stages without restarting
Init; Propose places its existing approved horizon in the current stage by
default.

Before a new stage gets milestones, the proposal includes a scope pass. It lists
each guarantee the stage would carry, with a keep, simplify or defer
recommendation sized to the project's real risk. You decide, and "no change" is a
valid one-line outcome. Planning also leaves out fixtures and measurement for
paths the stage cannot reach, and a final qualification milestone maps to
existing tests instead of repeating them.

A project may define guarantee levels for its persisted records, so that a
rebuildable hint does not get the full durability set. Propose then shows each new
record's level in the approval request, and you approve it. An agent never assigns
one.

Choose [verification isolation](goal.md#verification-isolation) separately with
`--isolation project|auto|rootless`. New dangerous proposals default to `auto`,
sandbox and least to `project`. A refresh preserves existing choices and denials.

## Corrective-planning preset

For future execution, `--environment dangerous` proposes
`CORRECTIVE_PLANNING: auto`; sandbox and least propose `confirm`. Explicit human
policy overrides the preset, and an omitted selector preserves an existing
explicit policy. The approved execution request can cover necessary repair
planning within its original outcome, grants and limits, including new repair
milestones. Propose itself still requires complete proposal approval and never
launches execution. See [standing corrective planning](goal.md#standing-corrective-planning).

## What happens

Propose reads the relevant project memory, code, tests, pending work, candidate
directions, and retired IDs. It separates your decisions from observed facts and
assumptions. It asks only consequential questions; a clear small addition to a
pending milestone goes directly to a concise proposal.

The single approval request names the intended outcome, owner milestones and
rows, acceptance and planned verification, priority and dependencies, downstream
changes, and exact files to create or edit. An existing pending owner is reused
when it fits. A duplicate request creates no second row. Candidate promotion
requires a fresh decision about its trigger, dependencies, and acceptance; it is
never automatic. Requested features are ordered by approved priority and
prerequisites, without engineering defect severity labels.

After approval, Propose checks affected files, worktree changes, and active and
retired IDs again. It applies only the approved planning edits. A material
change or ID collision calls for a revised proposal. It preserves current row
outcomes, counters, local policies, and frozen history. Planned behavior stays
in milestone/status records until implementation makes it current fact.

Under the revised review rules, reuse a suitable final integration milestone
or plan an ordinary closing milestone for the final horizon, even with one
implicit stage. It depends on all other stage milestones and owns the
corrective batch, integrated review, human disposition and qualification.
Name **Stage completion** in its acceptance and verification even without
races. Use interactive Goal or Next for it. At closure, an untriggered
conditional stays pending and satisfies only stage ordering. Required
prerequisites still need acceptance.

For standalone scheduling, put `**Stage completion.** interactive` on its
own line in the closing specification. For a conditional milestone write
`**Conditional trigger.** absent`, replacing `absent` with `met` or `unknown`
as appropriate. Keep the evidence separate and refresh it before dispatch.

Under [risk-based race scheduling](goal.md#test-policy-and-real-effect-checks),
cancelling or replacing the closing milestone or adding work after it requires
an approved transfer of **Stage completion** and its full race coverage. Keep
the previous race schedule if no approved milestone owns the job. Finishing
the active horizon alone does not close a stage.

If you want to defer already approved pending work, ask for an explicit stage
rescope. Propose shows the exact untouched rows to cancel, their destination
stage, and the affected dependencies. Approval changes those rows to `[X]`
with their original identities and withdrawal reason preserved. A future
replacement needs fresh planning and a new identity; cancelled work does not
prove delivery. Work already underway needs separate handling.

A material change of direction may add an `tabilet/evolution/` pair under the project's
existing trigger. When goal use is approved, an existing
`tabilet/memory-bank/suggested.txt` launch reference may be refreshed. Neither is automatic for an
ordinary feature or candidate promotion.

Propose ends with a planning handoff and explicit verification gaps. Request
[Next](next.md) or [Goal](goal.md) separately to implement approved work.

## Clean up the memory bank

Retirement removes a milestone only after it closes. Work that stalls, is
withdrawn, or is delivered without its closing review stays active, and active
files keep growing. At each closure the project reports these items and any
files over its soft size budgets. To act on them, ask for a cleanup:

```text
/memory-bank-propose --cleanup
```

Propose inventories the memory bank without changing it, then presents one
numbered proposal. Settled items, such as leftovers of already retired IDs or
fixed findings, need no new decision. For each stalled, withdrawn or
unreviewed milestone, you choose an outcome: keep it, cancel and retire it,
retire delivered work with its closing review waived, supersede it with a named
successor, or turn an unstarted conditional milestone back into a Candidate
Direction. Answer each one explicitly, for example "yes to 1-5, keep 6".

Before approval, Propose uses its bundled Python validator to check each
candidate envelope. The preview also checks the index row and shows how
the record fared with the readers you declared under **Retirement readers** in
`tech-stack.md`. Give each reader's name, pinned version, read-only invocation,
and your choice of `required` or `optional`. Ordinary closure uses the same
preview. Each invocation runs offline under the project's existing local
verification authority. A reader that needs network access, credentials,
elevated privileges or a live database is reported as `unverified`.
An empty or absent table leaves stock validation in place. A required
reader must accept. To proceed with an optional reader that rejects the
record or cannot be verified, explicitly accept the named compatibility gap.
The final record is checked again when the approval changes its bytes.
A preview also checks the projected values. For example, a reader can exit
successfully yet index a recorded waiver as `unverified`.

If `suggested.txt` exists, cleanup can propose removing retired status-map
entries and grants whose use or withdrawal is evidenced in status. Denials and
shared grants still in use stay in place. You see the exact changes and both
raw SHA-256 hashes. Selecting only some removals gives you a revised checksum
to approve. Retirement approval by itself leaves the launch file in place.

After approval, Propose rechecks the files, then retires the approved
milestones with their complete records, changes only the named open rows to
`[X]` (or, when you approved a successor, to `[-]` naming it), and moves dated
decision sections verbatim to the journal or, where adopted, a dated record
with a journal pointer. Whatever leaves the active
files is kept in history, the journal or a status record. It keeps counters and
grants and does not commit. Cleanup stops while another session is running the
active ledger, and a project that has not adopted these rules is sent to
[Upgrade](upgrade.md) first.

For a v1.5.0 project, first [migrate the project layout](upgrade.md#migrate-a-v150-project-to-v2).
Then use [Upgrade](upgrade.md#upgrade-workflow-rules) if the project's
instructions have not adopted the requested-change procedure. Installing
Propose does not change existing project records.

### Consolidate a current-fact file {#consolidate-current-facts}

For example, request `/memory-bank-propose --cleanup consolidate architecture.md`.
Propose shows each heading's direct bytes and total including subsections,
the facts and links to preserve, and a soft byte
target. Choose sections together or approve one outline for the whole file.
For either scope an independent reviewer checks every batch, including
the last, for lost constraints, lessons and broken links before work advances.
A closure report shows opening bytes, closing bytes, signed change and budget
for each current-fact file. Shared intervals and unknown baselines are labelled.
Over-budget files prompt a proposal and work can continue.

For a mixed lesson, the proposal identifies each surviving rule, its current
home or enforcing test, and where the original wording can be recovered.

For each section marked for removal, the proposal shows where every live rule
will be found afterwards. A reviewer must be able to answer current-behavior
questions from the current files. The bundled `duplicates` command compares
matching headings across the four files and reports each source anchor and
whether their bodies match. Put frequently consulted material first. Report
bytes saved separately from any read or search patterns observed in existing,
authorized audit data.

The read-only `verify` command recovers literal spans from their destination
fences and compares the whole edited file with the approved replacements.
`anchors` compares fragment names and occurrence counts. `links` reports added
links and newly broken local links across the project. Compare with a local
commit or a saved before-image when the batch starts from uncommitted work.

By default superseded text goes verbatim into one journal. With explicit
adoption, new entries may cite an exact excerpt at a commit verified reachable
from an owner-accepted remote branch or tag. The excerpt hash checks recovered
bytes. Recovery depends on retaining the Git history. Unverifiable and
local-only excerpts stay verbatim. Separately, new entries may roll over by
byte size, optionally grouped by stage or year. Earlier entries and anchors
stay at their original locations, and `knowledge.md` links to the segments.

Projects may separately adopt frozen, dated records for purely historical
sections. Each journal pointer links to the preserved span. The history index
lists each approved record by filename and SHA-256. The stock index can then
find a phrase inside the record. Keep each record within the 4 MiB per-file
limit and any lower reader limit. When a live rule is condensed, preserve its
original through the project's adopted journal format.

Cleanup warns when the root journal reaches 3 MiB (75% of the stock index's
4 MiB per-file limit). Upgrade can adopt forward-only segments while the root
still has room for links. Set rollover below 4 MiB. An entry larger than
rollover can occupy its own part up to the reader limit. If it exceeds that
limit, keep the source and revise the proposal. Rotation cannot shrink an
already oversized root.

If you use the audit toolkit, update it and the API runner together when the
parser interface changes, including for single-file journals. The toolkit rejects
a runner with a different parser interface.

### Heavy cleanup of a named file {#heavy-cleanup}

Use heavy cleanup when one current-fact file has accumulated enough material
to benefit from a topic-by-topic review. In the project, request:

```text
/memory-bank:memory-bank-propose --cleanup heavy tech-stack.md   # Claude Code plugin
$memory-bank:memory-bank-propose --cleanup heavy tech-stack.md   # Codex plugin
/memory-bank-propose --cleanup heavy tech-stack.md               # DSH or plain-file install
```

Choose one file per request. You can name `architecture.md`, `product.md`,
or another current-fact file instead. These options are part of the skill
request in your agent conversation. They are not shell flags.

Propose inventories the file and presents a topic map, source baseline, journal
destinations and bounded batches for your approval. For example, a repeated
test command in `tech-stack.md` can be consolidated while retaining supported
platform variants, limits and evidence. Materially superseded wording is
preserved under the project's adopted journal rules. Approve the proposed
outline and batches before edits begin. An independent reviewer checks each
batch, including the last. Heavy cleanup grants no commit authority.

Review each batch's coverage,
removed-rule dispositions, inbound anchors and current homes. If the reviewed
file still exceeds its soft target, Propose reports the residual. Once chapter
support is adopted, you can separately approve relocation of named, self-contained
design chapters against those reviewed bytes. An already reviewed chapter can go
directly to a relocation proposal.

The startup H2 keeps its introduction and one registered link into
`docs/architecture/`. The chapter links back. An independent reviewer checks
the actual patch result, every body byte and the journal append after each
batch, including the last. A verified move records its map, reason, sizes and
hashes. Condensation preserves the original wording through the adopted journal
rules. Startup-wide boundaries, archive registries and required verification
policy stay in their owning files. Two failed heavy reviews pause the batch.
