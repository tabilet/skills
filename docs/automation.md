# Autonomous Goal Execution and Authorization Boundaries

This guide describes how to achieve end-to-end autonomous execution across
multiple milestones under the [goal protocol](../GOAL.md), and defines the
deliberate safety boundaries where human intervention remains strictly enforced.
For an exhaustive catalog of every manual authorization checkpoint and decision
marker, see [Milestone Authorizations](authorizations.md).

---

## 1. The Autonomous Execution Model

Under the goal protocol, an orchestrating agent (such as `agy`, Claude Code, or Codex) can
theoretically execute an entire multi-milestone project roadmap from beginning
to end without intermediate human pauses, provided that required permissions
have been pre-authorized and policy configurations allow autonomous progression.

The execution engine sequences milestones, resolves dependencies, dispatches
isolated worker agents (sequentially under Tier 0 or concurrently via external
worktree leases under Tier 1), enforces review gates, and retires completed
milestones into long-term history automatically.

```mermaid
flowchart TD
    Launch["Goal Launch (Approved SHA256 + Grants)"] --> Milestone["Active Milestone Execution"]
    Milestone --> ReviewGate{"Review-Fix Gate (approved cap; default 10)"}
    ReviewGate -- "Blocking findings (P1)" --> Fix["Apply Fixes & Run Row Check"]
    Fix --> ReviewGate
    ReviewGate -- "Passed" --> MilestoneCheck{"Milestone Check (full and due slow suites, once)"}
    MilestoneCheck -- "Failed" --> Fix
    MilestoneCheck -- "Passed" --> Reconcile["Reconcile Downstream Milestones"]
    Reconcile --> Retire["Retire Milestone to docs/history/"]
    Retire --> Refresh{"SUGGESTED_UPDATE Policy"}
    Refresh -- "auto" --> CheckDone{"Remaining Milestones?"}
    Refresh -- "confirm (default)" --> Pause["Pause for Human Approval"]
    CheckDone -- "Yes" --> Milestone
    CheckDone -- "No" --> GoalComplete["Goal Complete"]
```

---

## 2. Configuration for Maximum Autonomy

To enable zero-touch execution across milestone boundaries, three configuration
mechanisms must be established at launch:

### A. Autonomous Launch Reference Refresh (`SUGGESTED_UPDATE: auto`)

By default, `SUGGESTED_UPDATE: confirm` pauses execution whenever
`suggested.txt` changes (such as when a milestone closes, prunes completed rows,
and advances to the next milestone), requiring the human to approve the updated
SHA256 checksum before proceeding.

Setting `SUGGESTED_UPDATE: auto` explicitly authorizes the orchestrator to:
- Prune completed milestones upon verified closure;
- Recompute downstream dependency order;
- Activate triggered conditional (`?`) milestones within the approved horizon;
- Smoothly continue execution without pausing for human re-confirmation.

```yaml
COMMIT_POLICY: task
SUGGESTED_UPDATE: auto
EXTERNAL_MUTATIONS: none
AUTHORIZATION_GRANTS: {}
```

> [!IMPORTANT]
> `SUGGESTED_UPDATE: auto` is strictly bounded to refreshing milestone state
> within the approved active delivery horizon. It cannot promote unapproved
> grants, add external commands, or expand scope outside the approved horizon.

### B. High-Level Ambient Authority (`GLOBAL:` Grants)

Rather than declaring identical grants repeatedly for each milestone, high-level
`GLOBAL:` grants apply ambient authority across all tasks and milestones in the
goal:

This example requires explicit approval of successive pushes and replacement of
the baseline placeholder with the inspected full commit ID before launch.

```yaml
EXTERNAL_MUTATIONS: {grant_ids: [global-git-push]}

AUTHORIZATION_GRANTS:
  GLOBAL:
    - [~] grant_id: global-local-test
      action: cli.local
      executor: assigned-agent
      scope:
        task: declared-implementation-and-verification
    - [+] grant_id: global-git-push
      action: git.push
      executor: coordinator
      scope:
        repository: /workspace/project
        remote: https://github.com/example/project.git
        ref: refs/heads/main
        mode: fast-forward
        content: accepted-goal-commits
        baseline: <full approved baseline commit>
```

Child workers inherit matching `GLOBAL:` grants narrowed to their assigned
milestone, eliminating authorization pauses during worker dispatch.

### C. Approved Decision Markers (`[+]` and `[~]`)

Grants proposed in launch references use checkbox decision markers:
- `[+]` (**Approve**): Explicitly activated for execution upon matching checksum verification.
- `[~]` (**Auto**): Pre-approved operations covered by governing goal policy (e.g. declared local verification and task commits).
- `[ ]` (**Need authorization**): Unapproved grants that will pause execution for runtime confirmation if encountered.
- `[-]` (**Deny**): Explicitly forbidden actions.

Approved `[+]` or `[~]` grants avoid repeated permission prompts only within their
concrete scopes and governing policies. A marker cannot resolve a conflicting ban.
For successive pushes, explicitly approve `scope.content: accepted-goal-commits`
and a full baseline; exact-commit grants stay pinned. See the
[continuation rules](goal.md#continuing-approved-launch) for authorized launch
refreshes and scoped pushes.

### D. Declarative Planning Stance (`--environment` Option)

Rather than manually configuring `SUGGESTED_UPDATE`, `SCOPE_POLICY`, `COMMIT_POLICY`,
and `GLOBAL:` grants in `suggested.txt`, planning skills (`memory-bank-init`,
`memory-bank-propose`, and `memory-bank-reconcile`) accept an `--environment` option:

- **`--environment dangerous`**: Configures maximal hands-free execution from day one:
  - Sets `SUGGESTED_UPDATE: auto`;
  - Init, Propose, and Reconcile force `CORRECTIVE_PLANNING: auto` in the emitted launch reference; an omitted selector preserves an existing approved corrective policy, defaulting to `confirm` when absent;
  - Sets `SCOPE_POLICY: workspace-contained` (only for assigned repositories within approved write ownership, with exact push targets);
  - Sets `COMMIT_POLICY: task`;
  - Resolves any proposed push against `EXTERNAL_MUTATIONS` before checksum approval, preserving explicit prohibitions;
  - Proposes `[~]` for local verification (`global-local-verify`) and one `[+]` grant per concrete push target within the approved workspace.
  - Keeps pushes to outside repositories or foreign remotes pending (`[ ]`) or omitted unless an explicit modifier authorizes the exact target. Privileged commands and live browser actions also require explicit approval.
  - Recommends harness flags in comments (`# Recommended harness flags: ALLOW_UNSANDBOXED_SHELL=1`).
- **`--environment sandbox`** (Default): Init, Propose, and Reconcile emit `CORRECTIVE_PLANNING: confirm` when no approved value exists. Standard fail-safe mode (`SUGGESTED_UPDATE: confirm`, `SCOPE_POLICY: strict`, proposed grants marked `[ ]`).
- **`--environment least`**: Init, Propose, and Reconcile emit `CORRECTIVE_PLANNING: confirm` when no approved value exists. Least-privilege mode (`SUGGESTED_UPDATE: confirm`, `SCOPE_POLICY: strict`, all actions require manual confirmation `[ ]`, `AUTHORIZATION_GRANTS: {}`).

Natural English modifiers allow fine-grained adjustments:
- **`plus <action>`** (e.g. `--environment dangerous plus sudo`): Adds explicit approval for `<action>` in the milestones/tasks requiring it.
- **`minus <action>`** / **`deny <action>`** (e.g. `--environment dangerous minus git.push`): Sets `<action>` to `[-]` (denied).
- **`but <action> in milestone <ID>`** (e.g. `--environment least but cli.local in milestone status-X00.md`): Attaches a milestone-specific policy override directly to the milestone specification in `tabilet/memory-bank/milestone.md` without polluting global launch input.

Choose [verification isolation](goal.md#verification-isolation) independently
with `--isolation project|auto|rootless`. New dangerous proposals default to
`ISOLATION_POLICY: auto`, sandbox and least to `project`. Explicit choices,
denials and stricter project requirements still govern. Isolation grants
nothing. An empty grant map never implies `global-local-verify`.

The Python runner and Docker controller ignore this interactive setting.
In the standalone runner (`harness/tackle-memory-bank-api-loop`), passing `--environment dangerous` automatically satisfies the host shell access gate (`ALLOW_UNSANDBOXED_SHELL=1`), while `--environment least` disallows unsandboxed shell execution.

---

## 3. Strict Human-in-the-Loop Boundaries

Even when full ambient authority and `SUGGESTED_UPDATE: auto` are granted, the
protocol enforces non-bypassable safety circuits that will pause execution:

### 1. Forced Human Actions & Credentials
- **Secrets & Passwords**: The protocol strictly forbids hardcoding passwords,
  API tokens, or private SSH keys into grant scopes or prompts. Actions
  requiring real-time secret entry must pause for human input.
- **Interactive Browser Operations**: Two-factor authentication (MFA/2FA),
  CAPTCHAs, hardware security keys, or interactive login forms require direct
  human presence.
- **External Real-World Commitments**: Payment authorizations, production
  deployments with external consequences, or legal terms agreement.

### 2. Bounded Milestone Review Gate (Default 10-Iteration Limit)

`REVIEW_MAX_GATE_ITERATIONS` defaults to 3: the number of failed milestone checks
allowed in one milestone, independent of review rounds. Resumes and repairs keep the
count. See [the goal guide](goal.md#test-policy-and-real-effect-checks) for when a run
stops. Python API limits stay unchanged.

`REVIEW_MAX_ITERATIONS` defaults to 10 independently of commit policy. A higher positive integer requires explicit human approval; resumes and repairs preserve the consumed count.

- When a milestone completes implementation, it must pass a rigorous
  verification and multi-perspective review gate.
- If defects classified as **P1** (blocking acceptance/integrity) are found, the
  agent must fix them and re-verify. Under the revised gate, carry a P2 only
  when acceptance holds and repair can precede dependent use. Local inexpensive
  fixes remain available with review rounds left. Escalate unresolved carried
  P2s at their fixing task's review or stage close. An escalated
  P2 requires repair or explicit human deferral with safe dependencies and
  intact acceptance and evidence. Projects without the open review findings
  register keep P2 blocking. Later reviews cover prior blockers, changes
  and direct consumers.
- If the final allowed iteration still contains a blocking issue, the gate **exhausts its approved limit**.
  The milestone is marked `[!]` (blocked), downstream reconciliation is halted,
  and the agent must stop for human direction rather than looping indefinitely.

### 3. Product and Design Ambiguity
- When downstream reconciliation discovers an architectural contradiction,
  conflicting invariants, or missing requirements that cannot be resolved from
  existing project documentation, the agent is forbidden from guessing or
  silently expanding product boundaries. It must halt and ask for guidance.

### 4. Integration Conflicts in Parallel Leases (Tier 1)
- Under Tier 1 parallel execution, concurrent milestone leases execute in
  isolated external worktrees (`../<repo>.goal/<ID>`) and integrate via linear
  rebase and fast-forward (`git merge --ff-only`).
- If an integration branch encounters a git rebase conflict that cannot be
  cleanly and deterministically resolved, the orchestrator stops immediately
  to prevent repository corruption.

### 5. Controller Caps (when running via `tabilet`)
- If using the optional `tabilet` execution controller, hard resource caps
  (e.g., maximum 5 status rows, 40 turns per row, 15 commits, or 2 hours)
  automatically pause execution at a clean checkpoint to prevent runaway spend
  or infinite loops. Extending limits requires an explicit human `confirm`.

---

## 4. Complete End-to-End Autonomous Launch Template

Below is a complete, copyable launch input block demonstrating full end-to-end
autonomy for a multi-milestone goal:

```markdown
Run milestones M01, M02, and M03 to completion under the memory-bank goal protocol:

COMMIT_POLICY: task
INTEGRATION: local-rebase-ff
SUGGESTED_UPDATE: auto
SCOPE_POLICY: workspace-contained
CORRECTIVE_PLANNING: auto
ISOLATION_POLICY: auto
EXTERNAL_MUTATIONS: {grant_ids: [global-repo-push]}

AUTHORIZATION_GRANTS:
  GLOBAL:
    - [~] grant_id: global-local-verify
      action: cli.local
      executor: assigned-agent
      scope:
        task: declared-implementation-and-verification
    - [+] grant_id: global-repo-push
      action: git.push
      executor: coordinator
      scope:
        repository: /workspace/my-project
        remote: https://github.com/my-org/my-project.git
        ref: refs/heads/main
        mode: fast-forward
        content: accepted-goal-commits
        baseline: <full approved baseline commit>
```

With this block approved:
1. The orchestrator runs milestone `M01`, commits each task under `COMMIT_POLICY: task`, passes the review gate, and retires `M01` to `docs/history/`.
2. Because `SUGGESTED_UPDATE: auto` is set, `suggested.txt` is updated to reflect `M02` and `M03` remaining, without prompting the user.
3. The orchestrator immediately begins `M02`, inheriting the `GLOBAL:` verification and push grants.
4. Execution proceeds seamlessly until all milestones are retired or a true safety boundary is encountered.
