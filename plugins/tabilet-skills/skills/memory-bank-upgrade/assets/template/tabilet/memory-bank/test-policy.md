# Test policy

This governs tests and checks. It grants no authority and never
removes an acceptance requirement, a review or a grant's limits. Commands and
budgets are in [tech-stack.md](tech-stack.md). The numbers here are defaults
that `tech-stack.md` may override.

**Reuse cached test results only for qualified units with unchanged inputs.**

On conflicts with pending text or briefs, this file wins on method and the
acceptance outcome stays. Preserve frozen records.

## Three checks

| Check | When | What runs |
|---|---|---|
| **Focused** | While editing | The test for the change. Not recorded. |
| **Row check** | Before a row is done or reviewed, and after each fix | Build, static checks, then the fast suite. Add the UI check when the UI changed. |
| **Milestone check** | Once, after the whole review passes, on the reviewed state | The full suite, then each slow suite due. Skip what still has a valid pass. |

- **Fast budget**: 2 minutes by default. When the whole suite
  fits the budget, it is the fast suite. Speed up, split or defer slower tests to the full suite.
- **Use native discovery** for each build, option set and tier. Cover each
  selected unit once. Build-only units keep build and static checks but earn
  no test credit. Record approved reuse scope in `tech-stack.md`. Never replace
  discovery with a manual list or keep a result ledger.
- Fresh tests may reuse permitted builds. Preserve required cold builds at
  every tier, including stage close.
- **With a result cache**, run new, unqualified or uncertain units fresh
  whenever their check runs. Reassess affected units when inputs or coverage
  change. Keep equivalent commands stable.
- **Audit inputs.** Keep tests with hidden inputs fresh even on a hit. Check direct
  and transitive inputs, including external files, processes, environment,
  identity, permissions and time. New reuse needs owner approval and an
  authorized isolated comparison showing an unchanged hit, immediate rerun
  after a benign tracked change the test observes, an unaffected cached control
  and a net wall-time saving worth the cost. Otherwise stay fresh.
- Without a result cache, run the units that changed since the last pass and
  everything that depends on them, or the whole suite when you cannot tell.
- When a slow suite keeps finding product defects, move the part that finds
  them into the fast suite.
- **Stage close:** the milestone that completes a stage runs its whole milestone
  check once from scratch, without cached results or `INSTRUMENTATION_SCOPE`
  exclusions. Likewise repeat every suite that used those exclusions
  earlier in the stage, covering all the units and build options of those runs,
  regardless of schedule.

On milestone check failure, let the rest finish, fix, review only the fix,
and run suites without a valid pass. Follow [Milestone check](milestone.md#milestone-check)
for pass validity and when to stop and ask the owner.

## Slow suites

List slow suites and what only they prove in `tech-stack.md`.
A project with none skips this section.

- Run them only in the milestone check unless reproducing their failures.
  Default to every milestone. Follow named schedules subject to the
  stage exception above. The full suite leaves these out, so no test runs
  twice in the same build.
- Select relevant units from each build's dependency graph with project
  options. Include units unique to required variants. Full races cover every
  unit that can reach concurrent code through its own code, its tests or its
  dependencies, even if it starts no concurrent work.
- Use **Risk-based race** only with explicit Slow list adoption and an
  approved milestone owning **Stage completion**. Otherwise keep prior
  coverage. Honor all watches and acceptance.
- Under Risk-based race, record scope and reasons in verification.
  Reassess the reviewed change and fixes. Run races on affected units and
  consumers for plausible concurrency impact. Race fixes require a fresh
  instrumented regression. Run all races if unsure or releasing before stage close.
  Other ordinary changes need no routine races. **Stage completion** runs
  full races fresh without exclusions across all required variants, even
  those never run.
- Group compatible units within approved failure stops. Reduce parallelism
  only for measured memory or timing needs or approved constraints.
- Time limits only catch hangs. Allow at least 3 times the last measured time,
  taken without cached results. When a suite's time doubles, record a finding,
  not a failure.
- `INSTRUMENTATION_SCOPE` may exclude third-party code from an instrumented
  build, never the project's own. Never change it to get past a failure.

## Writing tests

- **A test checks itself.** It waits for what it starts, cleans up what it
  creates, and ends in PASS or FAIL. A timeout, crash, leak or setup error is a
  FAIL.
- **Prove each behavior once**, at the lowest level that can show it.
  Higher levels prove only wiring. Extend tests before adding more.
- **A deadline only catches a hang.** Set it to at least 10 times the normal time
  in that build, and start it after setup. One shared helper raises it for
  slower builds such as race. Test speed only where speed is an acceptance line.
- **A variant runs only the tests it can change.** Keep tests that need a special
  build, flag or platform in their own unit. Skip a variant only if the plain
  run proves the behavior. Give the reason in the skip and never add one to
  get past a failure. Never skip a test in the only variant that can prove it.
- **Tests own their state** for parallel runs where supported. Build an
  expensive read-only fixture once and share it.
- **Use the project's own language and test tools.** Another language, wrapper
  or supervisor needs recorded human approval. The test itself
  decides PASS or FAIL, never a wrapper, controller or helper.

## Offline and real-effect checks

- **Class O (offline)** is the default: fakes, disposable stores, loopback
  fixtures and local sandboxes, with no credentials and no external network.
- **Class R (real effect)** touches a live service, credentials, real user data, a
  physical browser or real profile, typed human input, privileged operations,
  metered quota or the external network. It needs separately named human
  authority and follows the
  [verification-attempt gate](milestone.md#verification-attempt-gate). Only class R may end
  UNKNOWN, while a real effect may remain.
- Classify by possible effects regardless of tool.
- Required sandboxes, pinned artifacts and product limits stay on. Use the real
  built artifact where a specification asks for qualification. Remove only what
  the run owns, and never download a missing tool or input.

## Record

Write one line per row check, and one per suite in the milestone check, in the
status file: command, commit or saved diff hash, PASS or FAIL, time, and log path.
Keep valid passes. Mark the rest `pending` until done. Under the Python API
runner, a line from before the run stays and the new one goes below it.
Only class R may record UNKNOWN. Record the failed milestone check count
alongside. No attempt history, manifest or ledger. Time is a measurement, not a limit.

## Reviewing against this policy

Review tests with their code. Runs need no separate review or approval. For affected
changes flag duplicated test methods, unapproved serial or freshness rules,
unqualified reuse, launcher drift and unreported doubling of suite time.
Respect approved exceptions. Also flag a behavior proved twice, deadlines unsafe on
slow hardware, tests removed, skipped or loosened without a cited specification
line, a result reused after its inputs changed, cached results with hidden inputs,
unapproved tools and class O results that are UNKNOWN or decided by something
other than the test. An acceptance line relying on these is unproven, which is P1.

## Project specifics

- **Toolchain**: [Languages and the test entry points that run them.]
- **Class R checks**: [Named real-effect checks and owning milestones, or "none".]
- **Approved other-language tools**: [Tool, scope, approval source, reason, or "none".]
