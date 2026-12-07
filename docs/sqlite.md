# SQLite audit and Markdown lookup

## Authority and scope

Markdown remains authoritative for active milestones, tasks, retired history,
knowledge history, evolution, optional stages, and optional context archives. SQLite contains
an opt-in durable audit and a disposable current-source index. It never selects
or authorizes a task, changes a marker, or replaces milestone acceptance.

The durable audit, rebuildable index, and local Explorer share one project
SQLite database. Audit records are retained while index tables can be rebuilt.
This keeps installation and backup simple, but a large index shares the audit
file and its writer lock; an index refresh must never rewrite audit evidence.

New history/evolution/archive snapshot capture is deferred. Existing snapshots
and run observations remain readable, exportable, and recoverable. Git and the
Markdown files retain document history; current indexed text is replaceable.

## Storage and migration

Each project has one database, always at `tabilet/audit.sqlite3`. Registered
linked Git worktrees resolve to the primary checkout's file and share its saved
enabled setting; separate clones and submodules remain separate projects.
There is no database-path option or environment override. Existing
`TABILET_AUDIT_DB` exports have no effect.

The user manually runs `tabilet-audit audit enable PROJECT` for each project.
This saves `audit_enabled=1` in SQLite metadata. A missing setting or database
means disabled; creating or refreshing an index never enables audit. `audit
status PROJECT` is read-only, and `audit disable PROJECT` saves disabled without
removing evidence. Setup preserves `tabilet/.gitignore` and appends
`/audit.sqlite3*`, excluding the database, sidecars, and initialization files, and
`/memory-bank/suggested-harness-update.md`, the offline-reflection proposal.
Commit the ignore file before launching a workflow that requires clean Git.
Unix database files are created with mode 0600; Windows uses the directory's
inherited access controls. Existing parent permissions are unchanged.

The database identity is `tabilet.audit/v4`, with SQLite `user_version=4`.
Writers validate identity, version, required column constraints, uniqueness,
indexes, integrity, and foreign keys before changing existing storage. Transactional
v1/v2/v3-to-v4 migration adds provenance, coverage, and separated message content
while preserving durable records, message bytes, and snapshot bytes. Readers can
open known older databases without writing; an explicit writer open performs the
transactional migration. A failed migration rolls back the schema marker and
leaves the earlier database readable.
Writable databases bind to one project and retain workspace membership after
temporary worktrees are removed. New defaults do not select old account-wide
or external databases. Existing low-level readers can still inspect old storage
for agent-assisted extraction; no automatic history import is performed.
Copying a database to a different repository root does not rewrite its binding;
start fresh or extract history explicitly when moving a project.

Unknown or newer databases are rejected. The toolkit modules carry one
interface version: the CLI reports an incompatible installation clearly, while
the API runner reports an audit gap and preserves its task outcome. Backups and
recovery use new external destinations and never overwrite existing files. A database backup is validated
in private staging storage before its destination name is published. Take an explicit backup before
upgrading an existing database when independent rollback is required.

## Durable records

`workspaces` identifies canonical checkout/worktree roots; `runs` identifies
operations, parent runs, capture policy, timestamps, Git provenance, and results.
`events` holds immutable observed task details and versioned JSON evidence.
`captured_messages` is the immutable message envelope; v4 stores its selected
visible bytes in `captured_message_content`, with hashes and lengths retained on
the envelope. `run_provenance` identifies the invoking instruction set and host,
and `coverage_observations` records what conversation evidence was available.
`message_content_tombstones` records explicit logical purges. Legacy `snapshots`
and `run_snapshots` retain their existing data, without new automatic captures.

The event envelope remains `tabilet.audit.event/v1`; details require
`{"schema":"tabilet.audit.details/v1"}`. Operations are init, archive, propose,
reconcile, next, goal, and upgrade. Results are completed, blocked, failed,
cancelled, interrupted, or unknown. Milestone acceptance, retirement, cancellation,
and supersession can be recorded explicitly; terminal row markers alone do not
prove acceptance. Timestamps use UTC RFC 3339.

Caller-supplied run, event, and message IDs support retries. Identical retries
return the original record, including generated timestamps and sequence values;
conflicting reuse fails. Events require their run's workspace and operation;
parent runs must exist in the same project database, including linked worktree
operations. Sequence allocation and terminal
updates are serialized transactions. Audit references never point to disposable
index rows, so edits or retirement cannot reattribute earlier evidence.

The lookup index contains current Markdown text even when audit message capture
is metadata-only. Default audit capture is metadata. `relevant` capture permits selected requests,
approvals, clarifications, and outputs; it excludes hidden reasoning and unrelated
sessions. Exact text requires host capture. Agent-produced summaries are labelled
summarized or incomplete. Capture source and fidelity are claims of the submitting
host, not cryptographic proof. Do not submit credentials or unrelated private text.
Each recorded message is limited to 1,024 characters. For longer visible text,
write a concise agent summary of the request/decision, scope, constraints, and
observed outcome; mark it `summarized`. A deliberately bounded extract is marked
`incomplete`; the recorder rejects oversized text rather than silently truncating
or relabelling it exact.
Exports include immutable message envelopes but omit message content and snapshot
bytes unless explicitly requested. Purged content is never returned.
Event summaries may themselves contain private material; review exports before sharing.

The loaded-resource digest is an **instruction-set fingerprint**.
Resources are logical names and SHA-256 hashes only; the recorder never searches
projects or installations for `SKILL.md` and never stores absolute paths. Fidelity
is `exact`, `partial`, or `unavailable`; only a host that knows every loaded
resource may claim exact. Coverage observations use scope
`skill_conversation` or `api_runner_conversation`, coverage
`not_requested`, `complete`, `partial`, or `missing`, and content state `none`,
`available`, `partially_purged`, or `purged`.
A v4 run without a provenance submission displays `provenance not supplied`;
`legacy` is reserved for pre-v4 runs, and `fingerprint unavailable` applies to a
submitted provenance record with unavailable fingerprint fidelity.

Purge is explicit and local-only:

```bash
tabilet-audit audit purge-message MESSAGE_ID --reason TEXT --confirm MESSAGE_ID
```

It retains the envelope, hash, length, references, tombstone, and purge event,
but removes content from this database. `--include-content` never returns purged
text. Secure deletion is enabled before migration or purge deletes text. After a
committed purge, compaction and WAL truncation are attempted and each result is
reported separately. Old database pages or WAL may remain recoverable if cleanup
fails; backups, prior exports, replicas, filesystem snapshots, and storage copies
are outside this command’s reach.

Events may carry an optional `details.explorer` object with schema
`tabilet.audit.explorer/v1`. Its `phase` is one of `request`, `proposal`,
`approval`, or `applied`; `message_refs` names selected messages from the same
run with purpose `request`, `clarification`, `approval`, or `output`; and
`artifact_refs` names observed or proposed milestones, tasks, archives,
evolution records, or documents. Artifact paths are project-relative and each
reference may include a source line, hash, label, and before/after state. The
relationships `created`, `changed`, and `retired` are valid only in the
`applied` phase; earlier phases use `proposed`, which never proves a mutation. The
recorder validates workspace/run ownership before storing normalized references
in `event_explorer`, `event_message_refs`, and `event_artifacts`. Missing
captures remain missing; the extension never fabricates a request or treats a
proposal as proof of a file write.

## Rebuildable index

| Table | Current derived content |
|---|---|
| `index_state` | Published generation, refresh/Git context, last attempt, diagnostics, search capability |
| `index_documents` | Workspace/path/kind, SHA-256, file metadata, current text |
| `index_sections` | Heading, anchor, source line range, section text |
| `index_milestones` | Permanent ID, active/retired location, specification, recorded outcome/review |
| `index_tasks` | Milestone, label/state/notes, document hash and line, existing explicit ID |
| `index_relationships` | Explicit dependencies/successors, archive lineage, evolution pairs |
| `index_search` | Searchable document, section, and task entries |
| `index_milestone_projection` | Display order, summary, acceptance, review/closure evidence, and source hash |
| `index_task_dependencies` | Explicit task dependencies with source location and unresolved targets |

Index only declared v2 Markdown under `tabilet/`: current memory-bank documents,
active statuses, retired records/indexes, knowledge history, evolution pairs,
optional `tabilet/stages.md`, and optional archives. A stage is searchable text
and sections; its tentative dependencies do not create executable task edges.
Do not traverse arbitrary project docs, caches, or vendor
folders. Read bounded UTF-8 files without symlink traversal and confirm stable
metadata before and after reading. Reconcile the full inventory on each refresh,
including deletion, retirement, and branch changes; reuse parsing only for matching
hashes. Publish each workspace generation atomically. Failed refreshes preserve
the previous generation and expose diagnostics; callers must inspect freshness.

Milestone identity is workspace plus permanent ID; archive IDs occupy a separate
namespace. Tasks without explicit IDs are versioned observations at a source
location. Do not infer permanent identity through renames, duplicates, or moves.
In an `Item | State | Notes` ledger, an item starting with its owning milestone
and numbered task ID, such as `M01.2 — Verify`, supplies that explicit ID.
An item naming another milestone does not. Duplicate IDs remain ambiguous and
cannot satisfy a prerequisite.
Use established Markdown and retired-record parsing semantics, including escaped
pipes and fences. Index explicit relationships only; retain unresolved references
as diagnostics. Do not infer acceptance from completed or cancelled markers.

FTS5 provides text search when available; otherwise use a labelled literal-text
fallback. Results include workspace, path, line, indexed hash, and refresh time.
Read commands never refresh implicitly. Execution always rereads the live ledger.
Rebuild deletes derived data only, preserving audit and old snapshot evidence.

The read-only `tabilet_index.readiness(connection, workspace_id, project_root)`
projection validates the live declared inventory and hashes before grouping evidence.
It returns `resume`, `ready`, `waiting`, `blocked`, and `needs_review` groups,
with source references and reasons. Multiple in-progress rows, stale or
unavailable sources, unresolved dependencies, and index diagnostics are explained
in the groups. There is no
`recommendations` field or execution signal; the function never edits Markdown
or grants execution authority. A pending task is grouped as ready only when its
explicit dependencies are completed and no sole in-progress row owns the ledger. Terminal rows do not
establish milestone acceptance.

## Interfaces and failures

The optional `tabilet-audit` CLI supports `audit begin|event|message|coverage|purge-message|finish`,
`audit runs|events|export`, `index sync|status|search|show`, and `backup|restore`.
`explorer` serves the local read-only interface.
Commands return JSON; errors go to stderr with nonzero status. The former
`--event` host submission remains an alias. Lifecycle calls work from a fresh
database and support all seven operations and parent/child goal runs.

The API runner and controller add one `usage_observed` event per run, before
`run_finished`, with `details.usage` holding `input_total`, `cached_read`,
`cache_write`, `output` (each `null` when the provider did not report it) and
`turns`. It carries token counts only, never prompts or responses, and nothing
reads it to gate work. It needs toolkit interface 4: the runner refuses to
record against older audit modules with the usual reinstall-together message.

Enabled API and skill workflows record observed evidence and request index refresh
on completion. Skill instructions use an independently installed optional toolkit;
missing tools or failed logging produce visible gaps without changing approvals,
workflow outcomes, commits, or task state. Exact raw conversation capture requires
a host supplying the text; installing a skill does not add host transcript hooks.
Audit failures never repeat work. Interrupted runs without terminal evidence remain
unfinished/unknown rather than being declared successful.

The runner remains installable as one file when auditing is disabled. The toolkit
is Python standard library only. It needs Python 3.9 or later with the `sqlite3`
module built against SQLite 3.24.0 or later; FTS5 is optional. Writer and reader
opens check the SQLite version first, and the CLI reports a missing module as one
error with exit status 2. When either is missing, the runner and skills record
an audit gap and continue unchanged. Legacy snapshot-capture options are rejected
with an explanation before project execution. The optional explorer consumes
these interfaces; no project-format migration is needed.

## Install and use the optional toolkit

Run from a checkout containing the SQLite feature:

```bash
export PATH="$HOME/.local/bin:$PATH"
(
  set -e
  mkdir -p ~/.local/bin
  if [ -L "$HOME/.local/bin/tackle-memory-bank-api-loop" ]; then
    test harness/tackle-memory-bank-api-loop -ef "$HOME/.local/bin/tackle-memory-bank-api-loop"
  else
    install -m 755 harness/tackle-memory-bank-api-loop ~/.local/bin/
  fi
  install -m 644 harness/tabilet_audit.py harness/tabilet_index.py harness/tabilet_reflect.py ~/.local/bin/
  install -m 755 harness/tabilet_explorer.py ~/.local/bin/
  install -d ~/.local/share/tabilet/explorer
  install -m 644 harness/explorer/index.html harness/explorer/explorer.css harness/explorer/explorer.js ~/.local/share/tabilet/explorer/
  install -m 755 harness/tabilet_audit_host.py ~/.local/bin/tabilet-audit
)
```

The symlink check leaves a runner linked to this checkout intact. If it fails, the
block stops before copying the other files, because the link points at another
checkout; inspect it with `ls -l ~/.local/bin/tackle-memory-bank-api-loop`, then
relink it or replace it with a standalone copy and run the block again.

The CLI works with Python 3.9+ and SQLite 3.24.0+ on Linux, macOS, and
Windows. An existing runner symlink pointing to this checkout is preserved.
Without a shell launcher, run the existing source directly:

```bash
python3 /path/to/skills/harness/tabilet_audit_host.py audit enable /path/to/project
```

On Windows, use the Python launcher (quote paths containing spaces):

```powershell
py -3 "C:\path\to\skills\harness\tabilet_audit_host.py" audit enable "C:\path\to\project"
```

Use the same entrypoint for `audit status`, `audit disable`, and index commands.
The native audit CLI is independent from the Linux-only Docker controller.

```bash
tabilet-audit audit enable /absolute/project
tabilet-audit audit status /absolute/project
tabilet-audit audit disable /absolute/project
```

Only the explicitly selected project's saved setting changes. From another
folder, pass the project argument or global `--project /absolute/project`.
`audit begin`, `index sync`, and `index status` return `database_path`.
Audit queries cover registered linked-worktree runs; `--workspace-id` narrows
results. Index and Explorer projections remain scoped to the selected checkout.

```bash
tabilet-audit index sync /absolute/project
tabilet-audit index search /absolute/project 'authentication' --kind task
tabilet-audit index search /absolute/project --milestone M01 --state pending
tabilet-audit index show /absolute/project tabilet/docs/history/status-M01.md
tabilet-audit index status /absolute/project
tabilet-audit index sync /absolute/project --rebuild
tabilet-audit explorer /absolute/project --port 8000
```

The explorer opens Overview, Timeline, and To-do on a loopback-only server.
Overview groups active milestones and tasks, retired outcomes, archive lanes,
and evolution pairs. Timeline groups goal children and drills from the captured
request and result into recorded changes and resolved current state. Its date,
operation, milestone, outcome, ordering, pagination, search, and selected-detail
state is bookmarkable. Search, To-do, and run-detail page positions are included
in that URL, and each detail URL names one selected record. Source links show a
numbered excerpt around their exact line. To-do explains resume, ready, waiting, blocked, and
review-required evidence with prerequisite and dependent links. Refresh is explicit,
migrates supported older databases, and writes the project database. Initial setup also adds its Git exclusion.
The groups remain advisory when freshness or closure evidence needs review.
Follow-up buttons require an unambiguous task or review milestone and revalidate
current source hashes before preparing text for copying. Their prompts ask the
agent to verify the live ledger, dependencies, and accepted successors; they do
not launch an agent, edit Markdown, or create task rows.
Use `ssh -N -L 8000:127.0.0.1:8000 user@host` for a remote server and browse to
`http://localhost:8000/`. Missing captures, stale hashes, malformed sources,
and unavailable indexes remain visible as diagnostics. The live ledger governs
execution decisions.

The server rejects non-loopback `--host` values. Its per-port HttpOnly cookie
authenticates same-origin browser requests; explicit `X-Tabilet-Token` headers
remain supported. It sends frame-denial, content security, and `nosniff` headers,
and caps concurrent request threads. Run detail reads only the requested message
page and two selected summary messages from SQLite. An existing v1, v2, or v3 database
can show recorded audit runs before migration; Overview explains that its project
projection needs refresh. API collections use bounded pagination, and timestamps
are compared at normalized UTC microsecond precision even when older records omit
fractional seconds. To-do groups have independent offsets and totals. Timeline
goal children are bounded, with the complete child list paged through run detail.
Each migrated workspace publishes its own projection-version marker before
unchanged source rows may be reused.

`complete` describes the last refresh, not continuous observation of disk.
Read commands report the indexed generation, source hashes, and refresh time;
they do not watch files or validate that the source is still current. Run sync
after manual edits or branch changes. Read live Markdown before acting on results.
The read-only `audit status` and `index status` commands also show the current
checkout's HEAD, whether it differs from the indexed HEAD, and the latest
refresh error if the attempt failed. Explorer's Overview and To-do show both
conditions. To-do also checks live source hashes for uncommitted changes.
`audit status` omits the full index diagnostics list. Use `index status` for
that list. In `audit status`, `index.error` reports a failed health lookup and
appears alongside the saved `enabled` setting. In `audit finish`, the same field
reports a failed refresh.
SQLite may create WAL coordination sidecars when a read-only open finds them
absent.

Status reports the embedded reader's SHA-256 and parser interface. The optional
pilot manifest is `<bin>/../manifest.json`, where `<bin>` is the directory of
the reader file after symlinks are resolved. It uses schema
`tabilet.audit-toolkit-manifest/v1`. The
`reader.sha256` string must match the embedded reader's SHA-256 for status to
include `reader.base_release_tag` and `reader.base_release_commit`, which are
strings naming the stock tag and commit. A missing manifest or a mismatched
schema or hash leaves those two fields absent.

Malformed statuses or interrupted reads retain the last published generation with
`complete=false` and diagnostics. Repair the source and sync again. A rebuild
reparses all current sources; it never clears audit or legacy snapshots.

### Recover a failed retirement index

Older audit toolkit installations may report
`expected one fenced markdown document` or
`expected Milestone specification and Status record sections` when indexing
frozen retirement records. The affected historical formats use unlabelled outer
code fences, `## Status`, or `## Full status document` instead of
`## Status record`. Current canonical retirement records do not need this
compatibility handling.

Update your `skills` checkout to a revision containing the retirement-index
compatibility fix. If the checkout is clean and tracks `origin/main`, use
`git pull --ff-only`; if it fails or you have local changes, preserve those
changes and resolve the checkout update before installing. Updating the memory-bank
plugin alone does not replace the optional toolkit in `~/.local/bin`.

From the updated `skills` checkout, reinstall the runner/parser and audit
modules together, then rebuild the affected project's index:

```bash
export PATH="$HOME/.local/bin:$PATH"
(
  set -e
  install -d "$HOME/.local/bin"
  if [ -L "$HOME/.local/bin/tackle-memory-bank-api-loop" ]; then
    test harness/tackle-memory-bank-api-loop -ef "$HOME/.local/bin/tackle-memory-bank-api-loop"
  else
    install -m 755 harness/tackle-memory-bank-api-loop "$HOME/.local/bin/"
  fi
  install -m 644 harness/tabilet_audit.py harness/tabilet_index.py harness/tabilet_reflect.py "$HOME/.local/bin/"
  install -m 755 harness/tabilet_audit_host.py "$HOME/.local/bin/tabilet-audit"
)
tabilet-audit index sync /absolute/path/to/project --rebuild
tabilet-audit index status /absolute/path/to/project
```

Refresh selects `tabilet/audit.sqlite3` and leaves its enabled setting unchanged.
Older external databases are not selected or modified.
Verify that status reports `complete: true`. Completion refers to
this refresh; review any remaining diagnostics separately and reread live Markdown
before acting. Reinstall the explorer module and assets using the installation
instructions above if you use the browser explorer.

The index reads these historical envelope variations in memory, preserving source
bytes, task line numbers and durable audit records. It still rejects invalid
metadata, broken fences and malformed task markers. The execution runner
keeps its stricter canonical retirement validation, including terminal task states. No database reset, frozen-record
edit or project migration is required for this indexing fix. Refresh the index
directly; do not replay completed work or finish an old run again to trigger it.
If refresh still fails, inspect its diagnostic and the installed toolkit revision;
retain the database and frozen evidence while diagnosing the remaining problem.

For a structurally valid retired record with `Outcome: completed` and
`Review: passed`, the lookup reader also recognizes exact backticked lowercase
`[x]` task-state cells as historical completion. It adapts only those cells in
memory and emits a diagnostic for each physical source line. Indexed documents,
hashes, task locations, notes, and search text preserve the literal source.
This rule does not apply to active tasks, non-backticked markers, legacy reviews,
or cancelled/superseded milestone outcomes. Uppercase `[X]` remains cancellation;
other malformed markers still fail refresh and retain the previous generation.
The execution runner continues to reject lowercase `[x]`. A normal refresh with
the updated toolkit reparses earlier projections automatically; no database
schema change or audit-run replay is needed.

Review tables headed `Iteration | State | Findings` describe review passes, not
tasks. Their textual states (such as `passed` or `findings fixed`) and even task-like
markers do not create tasks or malformed-task errors. Task tables still require
the documented backticked markers; the shared runner and index use the same rule.

A structurally valid frozen record may contain an inconsistent unfinished task
marker. The lookup index preserves that marker and publishes a path/line diagnostic
instead of preventing unrelated current documents and audit runs from being indexed.
`complete: true` means the lookup refresh succeeded, not that the historical
milestone was accepted. Its recorded outcome remains historical evidence; an
unfinished retired row never appears as executable work and the milestone cannot
satisfy a current milestone dependency. Dependent work requires review. The runner
still rejects that retirement record, and no index option changes execution gates.
Review the original evidence when resolving the discrepancy; never rewrite a frozen
record or mark a task complete merely to silence a lookup warning.

The 2026-10 retirement-state fix is separate from the earlier envelope-heading
compatibility and frozen sibling-dependency lookup fixes. Reinstall all toolkit
modules together and run the rebuild above; updating only the plugin cannot update
the installed Python tools. A projection-version change also reparses unchanged
documents on the next normal refresh. No audit-run replay or database deletion is
needed. Failed structural validation now identifies the retired filename.

Search filters include `--kind`, `--milestone`, and `--state`, with `--limit`
(1–10000) and `--offset`. Kind `task` returns task rows; `section` returns headings;
document kinds include `active_status`, `history_status`, `history_index`,
`knowledge_history`, `evolution_prompt`, `evolution_result`, and `context_archive`.
FTS5 queries support its expression syntax. `index sync --literal` selects a
literal substring search; this is also the fallback when FTS5 is unavailable or
a query has malformed FTS syntax. Search results label the query mode.
An empty query lists entries matching the filters. `show` returns the indexed
text, tasks, sections, milestone metadata, and explicit relationships.

### Resolve historical sibling dependency warnings

An index can report `complete: true` together with an
`unresolved depends_on: milestone:M79` diagnostic. Older retirement records may
name another repository's milestone without the owner and sibling-record link
that the parser recognizes. IDs are repository-local: finding `M79` in another
workspace alone does not establish which dependency the record means.

The current parser recognizes labeled fields such as `**Dependencies.**` at
the start of a line (including list items). Narrative references to
"dependencies" inside scope or acceptance text do not create prerequisite
edges. Installing this parser automatically reparses older cached projections
on the next sync; it does not change the database schema or Markdown.

Inspect the complete historical record and the owning repository's ledger first.
For verified historical references, the toolkit accepts an explicit lookup map
outside the project. It changes only derived dependency edges for the exact
retired file hash. Active dependencies, milestone acceptance, execution gates,
frozen Markdown and durable audit records remain unchanged. The index does not
load the sibling repository or verify its acceptance through this mapping.

For example, save this JSON as a private `dependencies.json`, replacing the
source hash with the SHA-256 of the complete current retirement file:

```json
{
  "schema": "tabilet.index.external-dependencies/v1",
  "references": [
    {
      "source_path": "tabilet/docs/history/status-M01.md",
      "source_sha256": "REPLACE_WITH_64_LOWERCASE_HEX_CHARACTERS",
      "dependency_id": "M79",
      "package": "apitools"
    }
  ]
}
```

```bash
sha256sum /absolute/project/tabilet/docs/history/status-M01.md
tabilet-audit index sync /absolute/project --external-dependencies /absolute/private/dependencies.json
tabilet-audit index status /absolute/project
```

`source_path` is relative to the project and must name a retired status file.
Use one entry per source file/dependency pair. `package` is a lowercase logical
repository identifier, for example `apitools` or `w8m-browser-operations`.
Unknown fields, duplicate entries, undeclared dependencies and conflicts with
an already named owner are rejected. The existing generation and mapping survive
a failed replacement. A changed or missing historical file produces a stale-map
diagnostic; its correction is not applied to the new bytes. Review it again
before supplying a replacement hash.

A successful sync saves the map as workspace-scoped index configuration in the
existing project SQLite database, atomically with the new generation. Ordinary
refreshes, audit completion and `--rebuild` retain it. Retain the JSON separately
if you want to recreate the configuration in a new database. A new
`--external-dependencies` file replaces the complete map. To remove it and
reconstruct the original dependency edges:

```bash
tabilet-audit index sync /absolute/project --clear-external-dependencies
```

The mapping cannot authorize a sibling task, merge ledgers or satisfy an active
dependency. Active external dependencies still require manual reconciliation
against their own source/status records. No database schema or project migration
is needed. Reinstall the optional toolkit using the commands above if your
installed `index sync` does not recognize these options.

## Record a host workflow

After the user manually enables the project, the API runner automatically records its own runs.
The seven interactive skills use the optional CLI when available, following their
bundled audit reference. This is an instruction-driven integration, not an
installed host transcript hook. Native goal protocols can use the same CLI.
Do not record an API-runner operation a second time through a skill hook.

```bash
tabilet-audit audit begin /absolute/project propose --run-id proposal-001
tabilet-audit --project /absolute/project audit event --input /absolute/observed-event.json
tabilet-audit --project /absolute/project audit finish proposal-001 completed
```

Begin returns `run_id`, `workspace_id`, and `database_path`. Event input uses the v1 envelope and
requires `details.capture_source` (`host`, `agent`, or `import`) and
`details.fidelity` (`exact`, `redacted`, `summarized`, or `incomplete`). Agent
submissions cannot claim exact host capture. Include a stable `event_id`; if
`recorded_at` is omitted, retries with that ID reuse its original value.
Omit unknown `occurred_at`. Event details may include `verification`,
`file_actions`, `commit_sha`, approval summaries, and other observed evidence.
The subject may include milestone ID, observed task label, original status path,
and old/new states. Use a JSON file or stdin; never interpolate chat into shell code.

Relevant message capture requires `audit begin --capture relevant` (or
`TABILET_AUDIT_CAPTURE=relevant`). Submit selected text through `audit message`
using `--input FILE` or stdin. The JSON fields are `run_id`, `message_id`, `role`,
`text`, `capture_source`, and `fidelity`, with optional `redaction_note`,
`captured_at`, and `sequence`. Metadata runs reject message capture. Only
host-provided text may claim `exact`; an agent's summary must say `summarized`
or `incomplete`. No host integration automatically captures your whole chat.
`text` is capped at 1,024 characters. When a visible message is longer, submit
an agent-authored <=1,024-character summary of the evidence needed for this run,
or a clearly `incomplete`/redacted extract. The CLI rejects oversized input.

Record instruction provenance at begin and coverage afterward when an interactive
skill is enabled:

```bash
tabilet-audit audit begin /absolute/project next --run-id RUN_ID \
  --provenance provenance.json
tabilet-audit --project /absolute/project audit coverage --input coverage.json
```

Interactive skills use `instruction_driven` and report unavailable fingerprints
unless their host supplies complete resource hashes. The API runner supplies
`automatic` provenance for its own harness, provider, and model. Its current
instruction fingerprint is `partial` because it hashes `EMBEDDED_TASK` but not
all runner instructions. Instruction-set and host versions are unset. The runner
does not record a duplicate interactive run.

## Capture selected visible messages

Raw conversation capture is deliberately host-supplied and selective. The
recorder does not capture hidden reasoning, credentials, unrelated sessions, or
every tool exchange. For an API host that owns the conversation, start the run
with relevant capture enabled, then submit each permitted visible message while
the run is open:

```bash
tabilet-audit audit begin /absolute/project next \
  --run-id openudon-next-001 --capture relevant
tabilet-audit --project /absolute/project audit message --input /absolute/message.json
tabilet-audit --project /absolute/project audit finish openudon-next-001 completed
```

`/absolute/message.json` contains one selected message:

```json
{
  "run_id": "openudon-next-001",
  "message_id": "openudon-next-001-user-001",
  "role": "user",
  "text": "The visible user message supplied by the host",
  "capture_source": "host",
  "fidelity": "exact"
}
```

Submit the assistant's visible answer in the same way with `role` set to
`assistant` and a different `message_id`. Use `fidelity: "summarized"` or
`"incomplete"` for agent-produced summaries. Exact fidelity is valid only for
host-supplied text. Keep credentials and unrelated private material out of the
payload, and retain stable message IDs if delivery is retried. Every `text`
value is limited to 1,024 characters; provide a concise `summarized` record or
an explicitly `incomplete`/redacted extract when the source is longer.

The bundled API runner owns its own run lifecycle. With
`TABILET_AUDIT_CAPTURE=relevant`, it records only the selected visible messages
that it explicitly supplies; it is not a full transcript hook for the outer
user conversation. To preserve an exact visible API conversation, let the host
own the API call and use the explicit begin/message/finish lifecycle above, or
add a host integration that supplies the text and the run ID to the recorder.
If the host cannot provide the text, record a summary with `summarized` or leave
the evidence missing. When an automatically supplied runner message exceeds
1,024 characters, it stores a clearly marked `incomplete` bounded extract
rather than raw text beyond the limit.

Retain IDs across retries. A conflicting payload fails; identical retries return
the original record. A goal can use `--parent-run-id` for its child runs.
Finish results are `completed`, `blocked`, `failed`, `cancelled`, `interrupted`,
and `unknown`. Abrupt termination may leave a run with no terminal result.
Finish updates its result and terminal event in one transaction, then refreshes
the index. A refresh gap does not change the recorded workflow outcome.

```bash
tabilet-audit audit runs --project /absolute/project --operation next --limit 50
tabilet-audit --project /absolute/project audit events --run-id RUN_ID --offset 0 --limit 100
tabilet-audit audit runs --project /absolute/project --milestone M01 --task 'Observed task label'
umask 077
install -d -m 700 /absolute/private-external-directory
tabilet-audit audit export --project /absolute/project > /absolute/private-external-directory/tabilet-audit-export.json
```

Runs and events accept workspace/project, operation, milestone, exact observed
task label, inclusive `--since`/`--until` UTC RFC 3339 filters, and v4 run filters
for instruction set/version, host, model, capture method, and coverage. Exports are
complete rather than limited to one page. `--include-content` additionally includes
available message content and base64 legacy snapshot bytes; envelopes, provenance,
coverage, and purge tombstones are included without that flag. Exports can contain
sensitive metadata and event summaries even without content; keep the directory
private and review the file before sharing. CLI errors exit 2 and write a
message to stderr; audit/index failures never change the API runner's established
exit codes, task markers, or commit policy.

## Backup and recovery

To discard damaged local storage, stop all of this project's agents and Explorer.
Disable audit when the database is readable, then delete the database and sidecars:

```bash
tabilet-audit audit disable /absolute/project
rm -f /absolute/project/tabilet/audit.sqlite3 /absolute/project/tabilet/audit.sqlite3-wal /absolute/project/tabilet/audit.sqlite3-shm /absolute/project/tabilet/audit.sqlite3-journal
```

PowerShell uses the same disable command through `py -3`, followed by:

```powershell
Remove-Item -LiteralPath "C:\path\to\project\tabilet\audit.sqlite3", "C:\path\to\project\tabilet\audit.sqlite3-wal", "C:\path\to\project\tabilet\audit.sqlite3-shm", "C:\path\to\project\tabilet\audit.sqlite3-journal" -ErrorAction SilentlyContinue
```

If corruption prevents `audit disable`, deleting storage still leaves audit off.
For linked worktrees, use the primary checkout path reported by `audit status`.
Markdown and frozen records stay intact. Rebuilding the index does not restore
deleted audit history or re-enable recording; use `audit enable` explicitly to
start a new audit. No audit history is replayed automatically.


```bash
tabilet-audit backup /absolute/external-backup.sqlite3
tabilet-audit --project /absolute/project restore /absolute/recovered.sqlite3
tabilet-audit restore /absolute/recovered-record.md --snapshot-id SNAPSHOT_ID
```

All destinations must be new external files, with no symlink components. Database
backups include messages and old snapshot bytes; keep them private. Restoration
never edits original project Markdown. Inspect recovered legacy records separately.
Read commands accept known v1, v2, and v3 audit databases without migrating them;
index queries require the explicit writer migration and sync. Writer opens
migrate known v1/v2/v3 storage transactionally. Older writers reject v4 databases,
so retain a backup if rolling back the toolkit. The obsolete `--audit-archives` option and
`TABILET_AUDIT_ARCHIVES=1` stop before execution with a replacement instruction.

## Current chapters

Projection v14 and runner parser interface 5 enroll Markdown files explicitly
registered by a marked H2 in an adopting startup file. Sync indexes chapter text
and sections under the owning kind. For example, a search with
`--kind architecture` returns the chapter path and `index show` reads it at
that path. FTS and literal search use the same inventory. Invalid registrations,
backlinks, unsafe files or documents over 4 MiB fail the refresh and retain the
last published generation. A valid removal drops the chapter at the next sync.
Ordinary neighboring documentation contributes no rows or dependencies.

## Acceptance

Verify clean copied installations, fresh host lifecycles, storage failures,
concurrent writers, retries, ownership, filters/pagination, complete exports,
legacy snapshot preservation, and separate-destination recovery. Index tests must
exercise real Markdown edits, deletion, reorder/rename/duplicates, retirement,
branch switching, interrupted reads, malformed records, all-retired and archive-only
projects, and fallback search. Record scale evidence around 120 status files.

Required final gates: `python3 check.py`, credential-free DSH tests, the
repository-only Playwright Chromium suite in `tests/browser`,
`mkdocs build --strict`, and `git diff --check`. Implementation remains on `sqlite`;
merging, pushing, publication, and marketplace changes are separate actions.

### Measured acceptance fixture

`python3 -B tests/benchmark_sqlite.py` creates an external disposable fixture with
120 status files across 17 lanes and 2,400 task rows, plus retired history, an
archive, an evolution pair, 250 parent audit runs, and 25 child runs. On the
development host (Python 3.14.4, SQLite 3.46.1), the latest run measured a
382.77 ms initial sync, 314.94 ms unchanged-source sync, 5.36 ms median across
100 FTS5 searches, 119.25 ms readiness classification, 273.53 ms Overview,
17.62 ms for a 50-entry timeline page, 9.68 ms run detail, and 107.74 ms for
a 50-of-2,400-entry To-do page. Peak JSON response size was 170,349 bytes. These
are local observations, not performance guarantees.

The explorer's browser assets are served from the copied toolkit without a build
step; missing assets produce a clear local error. Isolated DOM tests and real
Chromium journeys cover desktop and narrow navigation, filtering, details,
follow-up prompts, clipboard fallback, focus restoration, and polling. Copied
canonical templates pass indexing. Additional read-only inspection of
neighboring projects found pre-existing unpadded milestone headings and invalid
retirement envelopes; structured refresh correctly reports these as validation
failures. It does not normalize IDs or rewrite frozen source records. Those
projects need their format discrepancies reviewed before structured indexing.
