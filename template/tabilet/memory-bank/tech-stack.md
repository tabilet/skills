# Tech Stack

## Language and runtime

- **Language/runtime**: [version or range].
- **Platform**: [server/library/CLI/browser/mobile/etc.].

## Direct dependencies

| Module | Version | Role |
|---|---|---|
| `[dependency]` | `[version]` | [Role.] |
| `[dependency]` | `[version]` | [Role.] |

## Dependency rules

- Prefer the language's native core/standard library before adding dependencies
  or project-local helpers. Use core packages and built-ins directly when they
  fit, and keep trivial comparisons or transformations inline when that is
  clearer than introducing a wrapper abstraction.
- Add third-party dependencies only when the core library does not provide a
  reasonable, maintainable solution for the project requirement.

## Common commands

```bash
# Build
[build command]

# Test
[test command]

# Lint / vet
[lint command]

# Format
[format command]
```

## Runtime assumptions

- [Required service, sibling checkout, environment variable, or tool.]
- [Required generated artifact or external system.]

## Execution harnesses

| Harness | Command | What it proves | Requirements |
|---|---|---|---|
| Unit tests | `[test command]` | [Fast local correctness.] | [Runtime/tool.] |
| Integration tests | `[integration command]` | [Behavior with real services.] | [Docker/service/env.] |

## Verification and testing standards

- **Test policy**: every test follows [test-policy.md](test-policy.md); this section holds the commands and budgets it refers to. Run each command as written here.
- **Testing profile**: `[standard | browserlight | golight | rustlight | tslight | jslight | pythonlight]`.
- **Focused tests**: [Command form for one test or unit; light-profile default: 30-second target / 2-minute cap].
- **Fast suite (row check)**: [Build, static checks, then the test command: the whole suite when it fits the budget, otherwise its fast part. Budget, default 2 minutes. UI check command when the UI changes, or "none"].
- **Full suite**: [Test command for everything except the slow list].
- **Slow list**: [Each slow suite, such as race, sanitizer, integration, browser or build-variant tests: command, the units it covers and how that set is derived, what only it proves, the milestones that run it, default every milestone, and last measured time; or "none"].
- **Result cache**: [The toolchain's test-result cache and the option that bypasses it; or "none", with the command that runs changed units and their dependents].
- **Always-run tests**: [Tests that read inputs a result cache cannot see; or "none"].
- **Stage qualification**: [End-to-end command with real pinned artifacts and the milestone that completes the stage; or "none"].
- **Time limits**: [One limit per command, at least 3 times its last measured time without cached results; raise it when it falls below that, within any approved cap].
- **Shared deadline helper**: [The helper that sets hang deadlines in tests and raises them for slower builds; or "none"].
- **Milestone time estimates**: [Optional advisory estimates, their measurement basis and timing scope; default none. These do not alter execution limits or acceptance].
- **Budget precedence**: [Explicit project limits and smaller tool/authorization caps win; standard adds no extra constraints].
- **Harness boundaries**: [e.g., Use in-memory/loopback mocks; no external supervisor daemons or multi-GB disk snapshots; defer physical/browser e2e to final release smoke tests].
- **Replacement coverage**: [When retiring an implementation, preserve meaningful success and failure coverage for retained behavior through its successor; remove a test only once its behavior has moved or been removed].
- **Acceptance readiness**: [Identify missing final-acceptance inputs, capabilities and authority early; run a fast preflight of fixtures, schemas and launchers before each counted attempt of a check that uses the verification-attempt gate].

<!-- BEGIN SHARED verification-environment-preflight -->
`standard` adds no light-profile constraints. Independently adopted stock
test-policy requirements, including this environment preflight, apply under
every profile.

Before costly verification, inspect the applicable toolchain pin, required
offline caches, private temporary-path suitability and permissions, umask, disk
capacity and selected concurrency. Check inherited environment and configuration
precedence that could override offline or isolation settings. Use invocation-local
corrections or refuse an unsafe setup; do not change global configuration, expose
secrets, download missing inputs or broaden authority. Reuse the check while
relevant environment inputs remain unchanged. Preserve the existing preflight
before every counted protected attempt.
<!-- END SHARED verification-environment-preflight -->

**Verification isolation** — [For each affected gate name the approved
launcher and entry point, required isolation, identity mappings, read-only
inputs, owned outputs, private temporary storage, network, credential and
capability limits, synthetic preflight and cleanup checks. Identify any
approved equivalent and the evidence required before use. Keep stricter rules
under every `ISOLATION_POLICY`. Record qualification separately from test results.]

### Retirement readers

The owner may declare additional readers of retired records here. Leave the
table empty until the owner names a reader, its pin, its offline, read-only
preview invocation (including its index projection if used), and its requirement.

| Reader | Pinned version | Read-only preview invocation | Required or optional |
|---|---|---|---|

## Model eval harnesses

| Eval | Command | What it measures | Requirements |
|---|---|---|---|
| Prompt regression | `[eval command]` | [Quality against golden cases.] | [Model/provider/key.] |
| Candidate comparison | `[eval command]` | [Baseline vs candidate score.] | [Dataset/grader/model.] |

## CI and tooling

- [CI workflow location.]
- [Required local tools.]
- [Generated files and regeneration command, if any.]

## Recovering project history

Search current memory first. For retired tasks, look up the permanent milestone
ID in `tabilet/docs/history/index.md`, then read its full specification and status
record. Start at `tabilet/docs/history/knowledge.md` for superseded lessons
and facts. Follow its segment links when present. Literal excerpts use original
paths. Recover an opted-in Git reference at its recorded commit and verify the excerpt hash.
The history index links the knowledge journal when present. Search by ID or
topic and open only relevant records, not all historical documents on each run.
An old task is evidence, not an instruction to retry it; revalidate historical
knowledge against the current implementation before using it.

When Git exists, use it for intermediate edits and exact prior file versions:

```bash
git log --follow -- tabilet/docs/history/status-A03.md
git log --all -- tabilet/memory-bank/status-A03.md tabilet/docs/history/status-A03.md
git log -S 'phrase from the old knowledge' -- memory-bank docs/history
```

Retirement combines two documents, so rename detection by `--follow` is only a
convenience. Use both original and retired paths when it cannot follow the move.
