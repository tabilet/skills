# Execution Harness

An execution harness is the repeatable way to run a project under conditions
that matter. It is usually a program, script, test target, Docker Compose file,
or CI job.

Markdown does not execute the harness. Markdown tells humans and agents how to
run it, what services it starts, what evidence it produces, and which failures
are known or expected.

## Examples

- A `make test` target that runs all unit tests.
- A `make integration` target that starts PostgreSQL and MySQL containers, runs
  database tests, then stops the containers.
- A Go test package that uses `testcontainers-go` to launch real services.
- A script that builds a CLI, runs it against fixture inputs, and diffs the
  generated output.
- A CI workflow that runs the same commands on every pull request.

## Where It Fits

- `AGENTS.md` lists the essential harness commands agents should run.
- `tabilet/memory-bank/tech-stack.md` records prerequisites, environment variables,
  Docker images, ports, and command names.
- `docs/` holds long-form setup, teardown, and troubleshooting notes.
- `tabilet/memory-bank/milestone.md` can make a harness pass part of acceptance.
- The matching `tabilet/memory-bank/status-<LANE><NN>.md` file records whether
  harness-related rows are pending, in progress, complete, blocked, cancelled,
  or closed historical evidence.

## Action authorization

Optional milestone `AUTHORIZATION_REQUIREMENTS` declare conditions, never
permission or scheduling. Human-approved goal requests may carry scoped
`AUTHORIZATION_GRANTS`; [the goal guide](goal.md#authorization-requirements-and-grants)
describes resolution, policy conflicts, child subsets, and resume boundaries.
Requirements and proposed grants cannot establish approval. Ordinary local
implementation/verification excludes installs, elevated privileges, arbitrary
network activity, remote commands, and live browser actions. Protected actions
need the appropriate scoped human authority before execution.

This is instruction-level guidance, not tool-level or OS enforcement.
Host/tool controls still apply. The Python API runner and controller do not
consume goal grants, persist them as approval, or perform external actions on
their basis. The controller excludes external actions even when project text
contains grants; its own receipt and limits remain its authority. The
standalone runner retains its existing host-shell acknowledgment and commit
gates. Goal commit policies cannot override either API path.

## Agent Execution Harness

The included [harness/tackle-memory-bank-api-loop](../harness/tackle-memory-bank-api-loop)
is an agent execution harness.

It:

- calls an OpenAI-compatible chat-completions API, or the Anthropic Messages
  API when `LLM_PROVIDER=anthropic`,
- embeds the memory-bank task instruction directly in the API call,
- gives the model a shell command protocol,
- discovers every `tabilet/memory-bank/status-<LANE><NN>.md` lane file and reports each
  lane's actionable, in-progress, blocked, and closed-historical row counts to
  the model,
- resumes the sole eligible `[~]` in-progress row and pauses on an excluded
  claim, or stops before the API call for multiple claims,
- excludes interactive closing milestones, API handoffs and inactive
  conditionals before provider dispatch and checks the resulting transition,
- warns about blocked rows and stops when no eligible work remains,
- refuses actionable work until the user acknowledges that model commands run
  in an unsandboxed host shell,
- passes a minimal environment to shell commands and requires explicit opt-in
  for additional project variables,
- requires the target path to be the git worktree root,
- checks for a clean git worktree before each run,
- requires the model to commit exactly one completed, blocked, or
  closed-historical actionable row,
- permits separate review commits but rejects history rewrites,
- stops if the model leaves uncommitted changes,
- stops if the model makes no commit,
- retries transient API failures, reports normalized provider usage including cache hits, and limits loop turns
  and conversation size.

After a project adopts retirement, the agent performs it as part of the closing
run, following the project's milestone procedure after review, verification,
knowledge consolidation, and downstream reconciliation pass. The runner does
not independently archive files or schedule a background cleanup. Individual
completed rows remain active until the whole milestone qualifies; unresolved
work or missing closure evidence keeps it active. Updating the installed skills
alone neither adopts these rules nor upgrades a separately installed API runner.

Interactive Goal/Next may opt into `MODEL_POLICY` for ordinary work and fresh
read-only whole-milestone reviewers; see [the model-policy guide](goal.md#optional-model-policy).
The standalone runner and controller retain their existing provider/model
selection and do not consume this policy or schedule these reviewers. Their
shared defect guidance prefers safe reproduction within authority and budget;
unavailable environments, protected actions, exhausted attempts and incidents
that cannot be reproduced require an honest evidence/limitation record.
Required acceptance evidence and verification remain mandatory.

The agent retains current facts and useful learning in the memory bank, including
`lessons.md`, and moves the complete milestone specification and status to
`tabilet/docs/history/status-<LANE><NN>.md`. It adds the record to the history index and
removes the active status file, specification, and index row. Before materially
superseding current knowledge, it preserves the previous wording and its
provenance and replacement in the journal rooted at `tabilet/docs/history/knowledge.md`, even when no
milestone is closing. Adopted segments are indexed and checked for append-only
changes. New Git references require a verified pushed ref. Routine wording edits need no journal entry.

The runner rejects malformed task markers, empty/unreadable active status files,
invalid active IDs, and indexed or specified milestones without status records
before declaring no work, including before the first retirement. Required
project instructions must remain readable after every run. It validates the envelope,
literal source documents, history index,
closed rows, and removal of the active specification/index row. It follows the same
row identity across that move and preserves earlier rows, notes, and frozen
records. It parses only the envelope's Status record document; examples inside
the preserved specification never count as tasks.

When retiring in an API run, retain the earlier status prose and rows; append
closure evidence and change only the selected row. Preserve the original
specification in the retired document, or retain its literal wording in a new
knowledge-journal entry when a material specification change supersedes it.

This is structural verification, not an independent review of the agent's
acceptance claims or evidence. History is never scheduled. A valid all-retired
project exits without an API call; the API runner still requires a Git worktree.
Exit `0` can also mean all remaining active rows are terminal; it proves neither
milestone acceptance nor that older milestones were retired. Legacy cleanup needs a separate request with
closure evidence. A completed milestone that predates the persisted review gate
retires with `Review: legacy`, `Review iterations: not recorded`, and a
`Legacy closure` note; the runner rejects any other combination.
When task rows are terminal but milestone review or closure was interrupted,
finish that closure in an agent session using the project procedure. The API
runner gates on actionable rows and cannot execute a closure-only recovery run;
its no-work exit is not evidence that the review passed.

For v2.38.0 planning, record the applicable declaration on its own line
under the milestone's `## M01 - Title` heading in `milestone.md`, substituting
the actual ID. An amendment uses its own file. Keep trigger evidence separate.

| Declaration | Standalone runner behavior |
|---|---|
| `**Stage completion.** interactive` | Reserve the whole milestone for interactive Goal or Next. |
| `**Conditional trigger.** absent` | Skip the pending milestone without changing its rows. |
| `**Conditional trigger.** met` | Allow normal selection subject to evidence and dependencies. |
| `**Conditional trigger.** unknown` | Hold for interactive resolution, as for conflicting declarations. |

The runner accepts a period or colon inside or outside the bold label,
a list marker, nested list content, capitalization differences, backticks
around the value and a trailing period. Code examples and comments do not
declare scheduling. The first word after the **Stage completion** label
must be `interactive` to reserve the milestone. Other uses, including
an empty label above a list or a description of an interactive test,
produce a warning and keep their existing schedule.

Unclear conditional values, extra text after `interactive`, or multiple
dispatch declarations hold the lane with a file and line number.
An H2 starts a new section. If a heading inside `## M01` starts with another
active milestone ID, such as `### M02 - Closing`, a following declaration
holds both possible owners until the heading is corrected. A heading like
`### P95 latency` has no effect unless P95 is an active milestone. Indented
list comments and fenced examples do not create owners. Outside a valid section,
a declaration under `### M01` or `## M01: Title` holds the named lane.
A declaration with no identifiable owner stops the loop before dispatch.
Repeated `## M01` headings hold the lane only with a dispatch declaration.
Retirement still requires a unique specification.

**Use `## M02 - Closing` for a root milestone.** Put the plain ID immediately
after `## `. Nested headings such as `### Milestone M02 - Closing` and
`### **M02** - Closing` are unsupported. A declaration under either heading
can apply to the preceding milestone, leaving M02 eligible for unattended
execution.

The loop checks these lines before each run. Amendments inherit parent
exclusions. Other eligible work can run unless an excluded row already owns
the ledger. If only absent triggers remain, the loop exits 0. If interactive
work or blocked rows remain with no eligible work, it exits 3. Neither exit
proves stage acceptance.

The post-commit gate stops with exit 8 if a run changes an excluded row,
adds, changes or removes an active dispatch declaration, or clears an API
handoff. Moving a declaration down the file without changing its owner or
text is harmless. Valid retirement may remove the retiring specification.
The runner leaves the commit in place. Inspect and correct any unauthorized
change before restarting.

Refresh trigger evidence and declarations through approved planning before
unattended use. The runner cannot evaluate arbitrary conditions or infer
them from a goal's `?` suffix. Undeclared legacy lanes keep their previous
scheduling. Only the standalone API loop may hand off an unmarked closer
when the project has adopted the interactive closing batch in `milestone.md`.
Race qualification alone is insufficient. Block the selected existing row
with Notes beginning `API handoff:`. On a blocked row the label excludes
the lane when it starts the note, a new sentence or a new line after
`<br>`, `<br/>` or `<br />`. Case, Markdown emphasis
and backticks can vary. A mention inside a sentence, such as
`Blocked on the partner API handoff: contract unsigned`, leaves other
pending rows eligible. Never add a separate blocked row
in an API run. Interactive Next runs the approved closer directly.
Interactive Goal or Next restores an unstarted row to pending only when the
handoff is its sole blocker. Preserve the evidence and verify it normally.

Routine retirement needs no separate `memory-bank-archive` run; context snapshots
remain a different workflow. The API runner still requires a commit per run.
The file contract and retrieval workflow are documented in
[long-term memory](../README.md#keep-long-term-memory-without-growing-the-active-plan).

`ALLOW_UNSANDBOXED_SHELL=1` or `--allow-unsandboxed-shell` acknowledges host
access; it does not create isolation. Commands can read host files and processes
and use the network. Run the harness inside a disposable sandbox against a
repository you can restore. Provider credentials are not copied into the child
environment, and extra project variables require `TOOL_ENV_ALLOW`, but neither
measure turns the host shell into a security boundary. The dangerous-command
denylist is only a bypassable guardrail.

Operational limits are configurable with `LLM_API_TIMEOUT` (default `600`
seconds, long enough for a full non-streaming reply), `LLM_MAX_RETRIES` (default `2`
retries after the first attempt, for transient HTTP statuses including Anthropic's 529
and for connection, TLS and truncated-response errors), and
`MAX_HISTORY_CHARS` (default `500000`). `MAX_TOOL_OUTPUT` remains the combined
stdout/stderr character budget for each command.

### Changes since v2.4.0

The v2.5 goal protocol describes delegation and approved concurrent leases
for agents that can create and manage sub-agents. It is an instruction protocol;
the Python API paths have no native sub-agent scheduler:

- The standalone runner invokes `one_agent_run` serially, starts a fresh
  conversation for each row, and preserves its one-row transition and commit
  gates. Goal `COMMIT_POLICY: none` does not remove its commit requirement.
- The controller executes approved rows serially, with separate planning,
  task, and closure conversations. Receipt limits, host commits, and review
  gates govern it. It still rejects linked worktrees and cannot execute the
  goal protocol's concurrent worktree leases.

Use the [goal protocol and sub-agent guide](subagents.md) through a capable
hosting agent when requesting delegation. Those instructions do not turn an
ordinary API-loop invocation into a goal run.

Since v2.6.0, audit storage and activation also changed. Each
repository manually enables `tabilet/audit.sqlite3`; linked worktrees share the
primary checkout's database and setting. Database-path flags and environment
overrides are removed. Reinstall the toolkit modules together; updating the
skills alone does not update installed executables. The controller installer
updates its separate runtime modules. Existing controller audit files and
SQLite sidecars are mounted read-only in Docker alongside `.git`.

Historical lookup compatibility can improve index completeness without changing
frozen Markdown. The execution runner's status and retirement validation stays
strict. Published v2.4.0 and v2.5.x tags retain their released behavior; the
audit redesign requires the v2.6.0 toolkit.

The plugin, source checkout and separately installed API executables can be at
different versions. Updating skill instructions does not update a copy in
`~/.local/bin`. Reinstall the runner/parser, audit modules and any installed
Explorer files together from one release, using the
[toolkit installation](sqlite.md#install-and-use-the-optional-toolkit).
Interactive skill execution needs neither API path. The obsolete
`TABILET_AUDIT_DB` variable has no effect in the current toolkit and does not
enable recording; older external databases remain untouched.

For an Anthropic-compatible gateway, the runner reads `LLM_PROVIDER=anthropic`,
`LLM_MODEL` (or `--model`) and `LLM_API_BASE` (or `--api-base`), with
`ANTHROPIC_API_KEY` as the provider key fallback. Custom names such as
`DS_ANTHROPIC_MODEL` and `DS_ANTHROPIC_BASE_URL` need explicit mapping to those
settings. Supply the API prefix without `/messages`, which the runner appends.
Keep credentials out of project launch input. These settings do not select
interactive goal models or change the API paths' authorization boundaries.

### Prompt caching and context

Tabilet sends HTTP requests to the configured provider. It has no local model
response cache and stores no model KV cache in SQLite. Provider prompt caching
reuses processing of a matching prefix while generating a new response. Every
call is still a fresh model decision: cache hits count as provider attempts and
turns, and never bypass limits, verification, or commits.

**Request layout.** Each mode puts text that is identical from request to
request first and text that changes after it. In the standalone runner the
first message is the embedded instruction followed by the repository path, run
counter, lane counts, and row selection, so consecutive runs share roughly
1,500 to 2,200 tokens of prefix (depending on the provider's tokenizer) instead
of about 250. Within a row, messages are only
appended, so each turn extends the previous request byte for byte. A new row
starts a fresh conversation. Standalone execution, controller planning, and
controller task and closure runs keep separate prefixes with their own
authority rules; the harness never merges them to gain cache hits.

| Provider | Behavior |
|---|---|
| OpenAI | Caching is automatic for supported models once a prompt reaches the provider's minimum length (1,024 tokens for GPT-5.6 and later). The harness adds no cache fields. See [official OpenAI documentation](https://developers.openai.com/api/docs/guides/prompt-caching). |
| DeepSeek | Caching is automatic; the stable prefix is the whole benefit. No request change. See [DeepSeek's guide](https://api-docs.deepseek.com/guides/kv_cache/). |
| Direct Claude API | Caching needs `cache_control`. For the official `api.anthropic.com` host the harness places up to two breakpoints: one at the end of the stable prefix (when that prefix is long enough to cache) and one on the newest message, which moves forward each turn. See [Claude's guide](https://platform.claude.com/docs/en/build-with-claude/prompt-caching). |
| Other compatible servers or gateways | The request is unchanged unless you opt in below; API compatibility does not establish identical cache support. |

`LLM_PROMPT_CACHE` is `auto` (default: markers on the official Anthropic host
only), `on` (send markers to a gateway you know supports them), or `off`.
`LLM_PROMPT_CACHE_TTL` is `5m` (default) or `1h`. Writes cost about 1.25x the
normal input price for `5m` and 2x for `1h`; reads cost a small fraction of it,
so two requests in a row already pay off at `5m`. A single-request call pays
the write premium without a read. The default `TOOL_TIMEOUT` of 300 seconds
equals the default five-minute lifetime, so one long command can let a
conversation's cache expire; set `1h` only if commands routinely run that long.
Either setting only applies when the provider is `anthropic`; an invalid value
exits with code `2`. Minimum cacheable prefixes differ by model, from 512 to
4,096 tokens, and a shorter prefix silently caches nothing.

**Reporting.** Each response's usage is normalized to total input, cached
input, cache writes, and output tokens, and printed per turn as
`LLM usage: input=…, cached=…, cache_write=…, output=…`, with a total line for a
multi-turn run. A count the provider did not report prints as `unknown`, never
`0`. OpenAI's nested `prompt_tokens_details.cached_tokens`, DeepSeek's
hit/miss counters, and Claude's cache fields are all read; Claude's own
`input_tokens` excludes cached tokens, so the total adds them back. OpenAI
reports no write count. This needs no SQLite. The controller adds the same
totals to its progress line and keeps four running integers under `usage.tokens`
in the receipt; they are reporting only, and no limit, gate, or recovery check
reads them. When audit is enabled, the runner and controller also record the
run's totals once as a `usage_observed` event (counts only, `null` for an
unreported field, plus the turn count; see [SQLite](sqlite.md)). Whether a real
cache hit occurred is shown only by what the provider reports.

SQLite audit records do not carry token counts, and fresh contexts and SQLite
lookup refresh serve different purposes from provider prompt caching.

### Exit Codes

The harness signals every outcome through its exit code. Codes 3 through 7 are
normal stopping conditions, not crashes: they mean the loop deliberately handed
control back to a human.

| Code | Meaning |
|---|---|
| `0` | No actionable rows remain, including a valid all-retired project. |
| `1` | An unexpected internal harness failure occurred. |
| `2` | `LLM_MODEL` is unset, `LLM_PROVIDER` is not `openai`/`anthropic`, or `LLM_PROMPT_CACHE`/`LLM_PROMPT_CACHE_TTL` has an unsupported value. |
| `3` | An ownerless dispatch declaration, an excluded claim or only blocked or interactive work remains. |
| `4` | The worktree was dirty before a run. Commit or stash first. |
| `5` | The agent left uncommitted changes. |
| `6` | The agent made no commit. Stops a spin loop. |
| `7` | `MAX_RUNS` was reached. |
| `8` | The committed result violated dispatch, one-row transition or retirement preservation rules, or left required project instructions unavailable. |
| `9` | The agent rewrote history or moved away from the original branch. |
| `10` | No `AGENTS.md` in the target repository. |
| `11` | Missing or invalid status/history state: unavailable required instructions, no memory bank, a milestone without its status record, no active or valid retired milestones, or inconsistent retirement records/index. Missing `AGENTS.md` at startup uses `10`. Unrecognized review wording in a literal retired record is a printed warning, not this exit; see [historical record compatibility](history-corrections.md). |
| `12` | The target is not a git worktree root. |
| `13` | Git `HEAD` could not be read. |
| `14` | Actionable work was not given unsandboxed-shell acknowledgment. |
| `15` | More than one general `[~]` row is in progress across the active ledger. |
| `19` | Another Tabilet launcher already holds the shared project lock. |
| `20` | The API returned an HTTP error. |
| `21` | The API could not be reached. |
| `22` | The API response did not match the expected shape. |
| `23` | The model refused or returned no usable text. |
| `26` | The shared project lock could not be prepared safely (a read-only or missing state directory, or an invalid `XDG_STATE_HOME`). Distinct from `19`, which means the lock is held, not broken. |
| `27` | The repository's local Git configuration is unsafe for host operations, such as an active clean/process filter (for example, a locally enabled Git LFS install). Remove or disable it before running the harness. |
| `30` | The model used `MAX_TURNS` without finishing a row. |
| `31` | The conversation exceeded `MAX_HISTORY_CHARS`. |
| `130` | The run was interrupted from the terminal. |

Codes `10` through `15` are target or authorization setup problems. Code `19`
is the shared Tabilet launcher lock collision; the lock is released when the
launcher exits and does not coordinate interactive coding-agent sessions. Codes
`20` through `23` are provider or network problems, not project problems.

### Run Report

Set `RUN_REPORT` to an absolute file path and the runner appends one JSON line
when it exits, whatever the exit code, so evals can score failed runs too. It is
off by default and best effort: a relative path, a path inside the repository
(its untracked file would stop the next run at the dirty-worktree gate), or a
write failure prints a warning and never changes the exit code. One line describes one runner
invocation:

```json
{"schema": "tabilet.run-report/v1", "exit_code": 7, "runs": 1, "turns": 2,
 "usage": {"input_total": 20, "cached_read": null, "cache_write": null, "output": 8},
 "duration_sec": 4.2, "provider": "openai", "model": "...",
 "transition": {"item": "Implement feature", "from": "pending", "to": "completed"},
 "commits": 1, "worktree_clean": true}
```

A usage field the provider did not report stays `null`, never `0`. `commits` counts commits
since the first run's starting `HEAD`, and `worktree_clean` is read at exit; both are `null`
when the run stopped before a starting `HEAD` was read, and `worktree_clean` is also `null` when
`git status` itself fails. The controller does not write reports.

### Tabilet Controller Exit Codes

The optional `tabilet` controller adds planning and bounded-horizon execution
around the shared runner core. Exit `0` means a command completed; for an
execution command, it means required milestone closure passed and the horizon
was marked completed. Exit `2` retains the usage/configuration meaning above.
The standalone runner keeps its post-commit gate meanings and precedence.

| Code | Meaning |
|---|---|
| `16` | Controller paused because a confirmed row, attempt, turn, commit, or elapsed-time limit was reached. |
| `17` | Controller paused for setup, required manual evidence, or a separately handled external action. |
| `18` | The approval is stale because the branch, lineage, source hashes, IDs, or approved file actions changed. |
| `19` | A Tabilet launcher could not acquire the shared project lock. |
| `24` | Controller pre-commit row or required-verification validation failed; no host task commit was made. |
| `25` | Dirty or uncertain recovery needs manual review; the controller will not reset or replay it automatically. |

Codes `20` and `21` retain their provider HTTP/network meanings in the standalone
runner and are not reused for controller gates. The project lock coordinates
Tabilet launchers only; interactive agents do not participate in it.

## Tabilet API Controller

The optional `tabilet` controller adds read-only planning, one exact approval,
receipt-bounded execution in local Docker, and automatic completion after
verified milestone closure. It is separate from the standalone runner, whose
post-commit gates and host-shell behavior remain unchanged. See the
[controller guide](tabilet-controller.md) for installation, sandbox boundaries,
receipts, and operator commands.

### Tabilet Controller Exit Codes {#tabilet-controller-exit-codes}

The controller preserves runner codes and adds `16` for a reached confirmed
limit, `17` for setup, required manual evidence, or a separately handled
external action, `18` for stale approval inputs, `19` for the shared launcher
lock, `24` for failed pre-commit validation, and `25` for dirty or uncertain
recovery that needs manual review. Exit `0` from an execution command means
verified closure passed and the receipt is `completed`.

## Optional SQLite audit and lookup

The runner remains a single-file installation when auditing is disabled. To opt
in, install the [optional toolkit](sqlite.md#install-and-use-the-optional-toolkit)
and run `tabilet-audit audit enable PROJECT` manually for each project.
The fixed database is `tabilet/audit.sqlite3`; index refresh never enables audit.
`--audit-capture metadata` is the default; `relevant` also stores the selected
host-observed output. The recorder captures task transitions, successful commits,
validation evidence, and terminal outcomes, then refreshes the Markdown index.

Audit or index failure is reported as a gap and preserves the runner's exit-code
and commit rules. A committed blocked row records a blocked result; historical
closure is not successful acceptance. No new snapshots are captured. Legacy
`--audit-archives` requests stop with a replacement instruction before execution.
The [CLI lifecycle and query commands](sqlite.md#record-a-host-workflow) also serve
interactive hosts. Live Markdown must be reread before acting on indexed results.

## DSH runtime integration

The optional [v1.4.0 companion](DSH.md#install-the-dsh-companion) adds a read-only
project dashboard and request previews. It never executes a workflow or changes
the project's ledger. A prepared request runs only after the user sends it in
the existing conversation; its skills retain their normal approval gates.
Its Node/Web checks live in the companion repository. They do not add Node to
this repository's default Python verification or portable runner.

[DSH](DSH.md) is a separately installed runtime for the same six skill bundles.
`memory-bank-upgrade` adopts new project workflow rules through an approved
merge; it does not update the separately installed API executable or execute
tasks. See [project upgrades](../README.md#upgrade-an-existing-project).
Its Web and headless profiles use DSH tools and permissions; the Python API
runner's provider loop, commit requirement, and exit-code table do not govern
those sessions. Do not run both launchers against the same active ledger.

Run `npm ci --prefix tests/dsh --ignore-scripts --no-audit --no-fund` and
`npm test --prefix tests/dsh` for the pinned, credential-free loader and
installation checks. `python3 check.py` remains dependency-free. These tests
prove runtime integration surfaces, not the model's workflow acceptance.
Required live evidence, cost controls, and observed results are in the
[DSH acceptance guide](DSH.md#acceptance-evidence). Paid tests are explicitly
invoked, never automatic on pull requests.

A DSH question or incomplete milestone can remain after a successful process
exit. Inspect project state, actual verification, and the persisted review
counter. Runtime round limits, native todos, and goal completion are separate
from milestone acceptance. Missing approval, files, commands, or permission
stops affected work without granting broader authority.

## Docker-Backed Services

For tests that need services such as MySQL or PostgreSQL, prefer disposable
containers over required local service installs.

Typical flow:

1. Start service containers with Docker Compose, `testcontainers`, or a harness
   script.
2. Wait until health checks pass.
3. Run the integration tests.
4. Collect logs on failure.
5. Stop and remove containers.

This keeps local developer machines and CI environments closer to each other.

## Documenting A Harness

For each execution harness, record:

- command,
- scenario,
- required services,
- environment variables,
- fixture or seed data,
- expected passing output,
- artifact and log locations,
- CI job name,
- known limitations or blocked rows.

The active command list belongs in `tabilet/memory-bank/tech-stack.md`. Longer
operational details belong in `docs/`.

## Skill instruction loading

Init, archive, and reconcile inspect their write contracts before requesting
proposal approval. They continue through approved writes and checks without
asking again for those same actions. Uncovered changes require a revised proposal.
Resolve discoverable inputs through safe inspection; stop the dependent step
when a required capability or decision remains unavailable. Headless completion
never supplies an answer or approval. Optional native-goal help lives in the
complete goal bundle and is read only when needed.

## Amendments and deferred options

Keep the original delivery outcome stable. Put substantial required repairs in
`amend-M53-01.md` and optional work in `option-M53-02.md`, sharing one permanent
sequence. Each child declares `Parent: M53` and owns its specification and tasks.
The parent finishes independent work, waits for required amendments, then resumes
its deferred checks and final review. Mocks cannot pass missing real acceptance.
External testing-tool repair is optional by default; only an explicit owner
decision can make it a blocking amendment, even under automatic corrective planning.

`OPTION_POLICY: confirm` is the default: leave options alone during parent work,
then consolidate them and ask once after parent closure. Recommend yes, but wait
for an actual answer. `OPTION_POLICY: ignore` suppresses option refinement,
prompts and execution for the whole goal; finishing the goal does not activate
them. Selected options need an approved horizon and do not reopen their parent.
These settings grant no additional action authority or budgets.

The selected goal protocol owns family sequencing and strict-order validation;
see the [stock protocol](https://github.com/tabilet/skills/blob/main/GOAL.md#milestone-families).
Priority dispatch preserves family priority without adding dependency edges;
independent ready work can proceed when the family is blocked. Existing root-only
plans retain their behavior. Retire child records with their original
filenames and parent links; deferred options can outlive a retired parent.

The optional API controller binds a child through its actual `amend-` or
`option-` file in the approved task and closure paths. An option is actionable
only when explicitly included in the approved receipt and its parent has closed.
It does not consume `OPTION_POLICY` from untrusted project text or automatically
expand an approved horizon. To authorize a suspended parent row, its approved
task may include `"resume_after": ["M53-01"]`, declaring those amendments as its
sole blockers. The controller requires their verified closure and all ordinary
dependencies before restoring the row. Without this explicit receipt condition,
a blocked row still stops. An existing Goal approval does not supply this receipt.
