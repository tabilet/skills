# Tabilet API controller

The optional `tabilet` command plans a bounded memory-bank horizon, asks for
one exact confirmation, and executes approved task rows in local Docker
containers. The existing API runner remains a separate host-shell workflow.
The seven skills also work without this controller.

The controller executes its approved horizon serially. The v2.5 goal
sub-agent protocol is used through a hosting agent with delegation capabilities;
it does not add a parallel scheduler to this command. The controller's receipt
and host-commit rules govern execution. Provider prompt caching follows the
shared runner's [caching behavior and settings](https://github.com/tabilet/skills/blob/main/docs/EXECUTION.md#prompt-caching-and-context).
Progress lines and `tabilet status` show running token totals (input, cached,
cache-write, output; `unknown` when a provider does not report one). They are
reporting only and never affect limits or gates.

The controller uses the canonical Init, Propose, or Reconcile skill bundle as
its planning contract. Planning tools are read-only. Direct skill invocations
remain planning-only; the controller's `confirm` is a separate authorization
for the exact displayed planning diff and one bounded local horizon.

For adopted chapters, row and closure writes require the exact chapter path in the approved scope. The reviewer follows the startup stub to inspect the changed rule.

## Install and prepare Docker

Use Linux, Python 3.9 or later, Git, and a local Docker daemon reached through a
Unix socket. Remote Docker contexts and daemon override variables are rejected.
The Engine must support `bind-recursive=disabled`.

From a skills source checkout, install the executable, its runtime modules, and
the seven verified skill bundles:

```bash
python3 harness/tabilet_install.py --source skills --controller-source harness
export PATH="$HOME/.local/bin:$PATH"
```

The installer writes `tabilet` to `~/.local/bin`, controller modules to
`~/.local/lib/tabilet/controller`, and the generated skill hash manifest under
`${XDG_DATA_HOME:-~/.local/share}/tabilet/skill-bundles`. It does not write to a
project. The runtime verifies the complete bundle inventory before planning and
does not need the source checkout or network.

Prepare the image locally. For example:

```bash
docker pull python:3.12-slim
```

The controller resolves the local image to an immutable ID before provider
dispatch. It never pulls or builds an image. The image needs `/usr/bin/env`,
`/bin/sh`, and any tools required by approved verification commands.

## Commands

Start an interview:

```bash
tabilet chat /absolute/path/to/project --image python:3.12-slim
```

The command asks whether this is Init, Propose, or Reconcile and asks what to
deliver. Use `--operation` and `--request` to provide those answers on the
command line. Provider configuration follows the runner's environment names,
including `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `OPENAI_API_KEY`, and
`ANTHROPIC_API_KEY`.

Before asking for `confirm`, Tabilet shows the exact planning diff, the selected
image ID, milestone and task scope, planned commits, external actions, and every
numeric limit. Defaults are 5 rows, 100 provider attempts, 40 model turns per
row, 15 commits, and two hours from approval. Docker is limited to 4 CPUs, 8 GiB
memory, 512 processes, and 300 seconds per command. These are operational caps,
not a promised dollar cost. You can reject the proposal with feedback to revise
scope or caps. No project file or receipt is written before exact `confirm`.

The confirmation covers the planning commit and bounded local execution through
verified milestone closure. It does not authorize a merge, push, deployment,
publication, or other external action. Such actions are recorded for separate
handling. Required manual evidence pauses the horizon until supplied during a
later resume. Model review is recorded as model evidence, not human evidence.

Milestone `AUTHORIZATION_REQUIREMENTS` and goal `AUTHORIZATION_GRANTS` do not
expand this confirmation. The Python controller does not consume goal grants;
it excludes external actions even when project text contains them. Use the
[goal authorization guide](goal.md#authorization-requirements-and-grants) for
human-approved interactive goal execution.

Read current project and receipt state without writes:

```bash
tabilet status /absolute/path/to/project
```

Reconcile a saved receipt and continue from a proved checkpoint:

```bash
tabilet resume /absolute/path/to/project
```

If multiple horizons are open, add `--receipt UUID`. To raise a reached cap,
make a separate confirmation with a strictly higher value:

```bash
tabilet extend-limit /absolute/path/to/project \
  --limit max_provider_attempts --value 120
```

Limit extensions preserve cumulative usage and the approval clock. They require
a clean checkpoint and a new exact `confirm`.

## Receipts and recovery

Receipts are private JSON files under
`${XDG_STATE_HOME:-~/.local/state}/tabilet/receipts/`, outside the project,
with mode `0600`. Their states are `approved`, `running`, `paused`,
`needs_review`, and `completed`. Status reads current Markdown before receipt
summaries and never writes to the project, receipts, or the optional audit DB.

When a required correction or journal entry needs a path outside the approved
scope, the controller pauses and identifies the missing path in the receipt.
Approve a new proposal to expand scope. A clean stop leaves the row or closure
phase open. Partial edits stay available for manual review. An optional merge
can wait for closure while the source passage remains accurate and intact.

Before a review pass, the controller records its started iteration and prior
findings in the active status file, then updates the result after review. The
fields are `**Review gate.** active|passed`, `**Review iterations.** N`, and
`**Review findings.**` followed by a JSON array. Direct-agent sessions share
this checkpoint; a new controller receipt continues an active gate's count.

The controller applies its own deterministic review gate. It runs its own full
milestone review, and any P0, P1 or P2 finding reported in that review blocks
retirement and starts another full review. An interactive review pass does not
replace it, and the controller does not read the project's open review findings
register, so milestones it runs keep P2 blocking even in a project that adopted
the convergent gate for interactive runs. Keep the v2.38.0 closing batch
outside the controller horizon. Plan that milestone for interactive Goal
or Next so the human can decide on carried findings before qualification.
A clean controller review cannot establish that the register is settled.

**Controller limitation.** The planning instructions tell the model to exclude
interactive closing milestones and inactive conditionals. The controller
does not enforce the dispatch declarations at proposal approval, execution or
resume. Check the proposed horizon against the current specifications before
confirmation. Reject a plan containing excluded work and stop an existing
run for replanning if eligibility changes.
If the only milestone needs interactive closure, the planner stops before
proposing a horizon. Use the direct planning skill and interactive Goal or
Next. The controller requires a nonempty executable horizon. Never invent
extra tasks to fill it.

Recovery records operation intent and usage before dispatch. It can continue a
clean prepared checkpoint or record an exact candidate commit whose parent,
tree, patch, message, paths, row transition, workflow snapshot, and verification
evidence match the receipt. A dirty or uncertain partial operation enters
`needs_review`. It is never reset, discarded, or replayed automatically. A
provider request that may have run without a provable result also requires
manual review, even when Git reports a clean worktree.

Ctrl-C stops and removes the active container. A separate host cleanup monitor
also stops and removes it if the controller process exits unexpectedly. A clean
checkpoint becomes `paused`; dirty or uncertain work becomes `needs_review`.
The shared project lock protects Tabilet launchers only and does not coordinate
interactive agents.

## Sandbox and Git boundary

Each command receives a fresh networkless container with a read-only root, a
private writable `/tmp`, bounded CPU, memory, process count, and command time.
Only the project is mounted writable; its in-tree `.git` directory and existing
`tabilet/audit.sqlite3` database and sidecars are mounted read-only.
Provider credentials, host home, and the Docker socket are not
mounted into the container. The daemon must be local.

This release supports standard repositories with an in-tree `.git` directory.
It rejects linked worktrees, submodules, external Git directories, nested host
mounts, and active custom clean/process filters. Host Git calls disable hooks,
fsmonitor, external diff, and signing, and reject repository settings that can
launch commands. Git attributes that invoke clean/process filters are checked
before staging. Built-in text normalization remains available.

The controller checks changed paths against the approved scope and validates
task/status transitions and required commands before a host commit. A path
allowlist cannot prove that a code change is semantically limited to the task;
review the actual diff and test evidence as part of normal code review.

## Exit codes

Controller-specific exits are listed with the runner codes in
[Execution](https://github.com/tabilet/skills/blob/main/docs/EXECUTION.md#tabilet-controller-exit-codes): `16` means a confirmed
cap paused the horizon, `17` means setup, required manual evidence, or a
separately handled external action paused it, `18` means approval inputs are
stale, `19` means the shared launcher lock is held, `24` means pre-commit
validation failed, and `25` means recovery needs manual review.

## Optional audit

When the user manually enables audit for the project, the controller owns the
audit lifecycle for its horizon. The standalone runner or skill recorder must
not create a duplicate run. Since v2.6.0, storage is fixed at
`tabilet/audit.sqlite3`; no database-path flag or environment override remains.
Enable or disable it manually with `tabilet-audit audit enable PROJECT` or
`tabilet-audit audit disable PROJECT`. Index sync preserves that setting.
Commit the setup ignore file before launching a clean-Git workflow.
Audit failure is reported as a gap and does not change receipt state,
verification, or exit status. Markdown and private receipts remain the
controller's workflow sources.

## Acceptance

Credential-free fake-provider and Docker suites run locally or in separate CI
jobs. The Docker job requires a local image but no provider credentials. Any
paid live-model acceptance is a separate manual invocation with an enforceable
provider budget; it never runs automatically on pull requests. See
[model evaluation](https://github.com/tabilet/skills/blob/main/docs/MODEL_EVAL.md#tabilet-controller-live-acceptance).
