# Test policy

This policy governs all tests and checks. It grants no authority and never
removes an acceptance requirement, a review or a grant's limits. Commands and
budgets live in [tech-stack.md](tech-stack.md). The numbers here are defaults.

**Reuse cached test results only for qualified units with unchanged inputs.**

Where pending project text or a brief prescribes a method this file forbids,
this file wins on method and the acceptance outcome stays. Frozen records stay
as written.

## Three checks

| Check | When | What runs |
|---|---|---|
| **Focused** | While editing | The test for the change. Not recorded. |
| **Row check** | Before a row is done or reviewed, and after each fix | Build, static checks, then the fast suite. Add the UI check when the UI changed. |
| **Milestone check** | Once, after the whole review passes, on the reviewed state | The full suite, then each slow suite. Skip what still has a valid pass. |

- **The fast suite has a budget**, 2 minutes by default. When the whole suite
  fits the budget, it is the fast suite. Otherwise speed up or split a test that
  does not fit, or leave it to the full suite.
- **Use native discovery** for each build, option set and tier. Cover each
  selected unit once. Build-only units keep build and static checks but earn
  no test credit. Keep no manual inventory or result ledger.
- **With a result cache**, run new, unqualified or uncertain units fresh
  whenever their check runs. Reassess affected units when inputs or coverage
  change. Keep equivalent commands stable. Fresh tests may reuse permitted
  builds. Preserve required cold builds.
- **Audit inputs.** Keep tests with hidden inputs fresh even on a hit. Check direct
  and transitive inputs, including external files, processes, environment,
  identity, permissions and time. New reuse needs owner approval and an
  authorized isolated comparison showing an unchanged hit, immediate rerun
  after a benign tracked change the test observes, an unaffected cached control
  and a net wall-time saving worth the cost. Otherwise stay fresh.
- Without a result cache, run the units that changed since the last pass and
  everything that depends on them, or the whole suite when you cannot tell.
- **Place a check by what it finds.** When a slow suite keeps finding product
  defects, move the part that finds them into the fast suite.
- **Stage close:** the milestone that completes a stage runs its whole milestone
  check once from scratch, without cached results or `INSTRUMENTATION_SCOPE`
  exclusions. It also repeats that way every suite that used those exclusions
  earlier in the stage, covering all the units and build options of those runs,
  whatever milestones the list assigns it to.

When the milestone check fails, follow
[Milestone check](milestone.md#milestone-check): let the rest finish, fix,
review only the fix, and run suites without a valid pass. That section also says
when a pass is still valid and when to stop and ask the owner.

## Slow suites

`tech-stack.md` lists each slow suite and what only it proves. Common ones are
race or sanitizer builds, integration, browser and end-to-end tests, and extra
build variants or platforms. A project with none skips this section.

- Run them only in the milestone check, and one the list assigns to named
  milestones runs only there, apart from the stage exception above. The one early
  use is to reproduce a failure they reported.
- The full suite leaves these out, so no test runs twice in the same build.
- Run each on the units it can tell something about. For a race detector, that is
  every unit that can reach concurrent code through its own code, its tests or
  its dependencies. The project's own build options always apply. Include a unit
  that only another option selects when that option belongs to a suite due in this
  milestone or to the stage exception above. Read this from the dependency graph
  of that same build, not from whether the unit itself starts concurrent work.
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
  Higher-level tests prove only the wiring. Extend an existing test before
  adding one.
- **A deadline only catches a hang.** Set it to at least 10 times the normal time
  in that build, and start it after setup. One shared helper raises it for
  slower builds such as race. Test speed only where speed is an acceptance line.
- **A variant runs only the tests it can change.** Keep tests that need a special
  build, flag or platform in their own unit. A test may skip a variant when its
  plain run still proves the behavior; write the reason in the skip, and never
  add one to get past a failure. Never skip a test in the only variant that can
  prove it.
- **Tests own their state**, so they can run in parallel where the framework
  supports it. Build an expensive read-only fixture once and share it.
- **Use the project's own language and test tools.** Another language, a wrapper
  or a supervising controller needs recorded human approval. The test itself
  decides PASS or FAIL, never a wrapper, controller or helper.

## Offline and real-effect checks

- **Class O (offline)** is the default: fakes, disposable stores, loopback
  fixtures and local sandboxes, with no credentials and no external network.
- **Class R (real effect)** touches a live service, credentials, real user data, a
  physical browser or real profile, typed human input, privileged operations,
  metered quota or the external network. It needs separately named human
  authority and follows the
  [verification-attempt gate](milestone.md#verification-attempt-gate). Only a
  class R run may end UNKNOWN, while a real effect may remain.
- What matters is whether a run can have a real effect, not which tool it uses.
- Required sandboxes, pinned artifacts and product limits stay on. Use the real
  built artifact where a specification asks for qualification. Remove only what
  the run owns, and never download a missing tool or input.

## Record

Write one line per row check, and one per suite in the milestone check, in the
status file: command, commit or saved diff hash, PASS or FAIL, time, and log path.
A suite without a valid pass says `pending` until it ends; the others keep their
lines. Under the Python API runner, a line from before the run stays and the new
one goes below it. Only class R may record UNKNOWN. Keep the milestone's count of
failed milestone checks beside them. No attempt history, manifest or ledger. Time
is a measurement, not a limit.

## Reviewing against this policy

Review tests with their code. Runs need no separate review or approval. For affected
changes flag duplicated test methods, unapproved serial or freshness rules,
unqualified reuse, launcher drift and unreported doubling of suite time.
Respect approved exceptions. Also report a behavior proved twice, a deadline
that slow hardware could miss, a test removed, skipped or loosened without a
cited specification line, a result reused after its inputs changed, a cached
result for a test whose inputs the cache cannot see, an unapproved tool, and a
class O result that is UNKNOWN or was decided by something other than the test. An
acceptance line that rests on such evidence is unproven, which is P1.

## Project specifics

- **Toolchain**: [Languages and the test entry points that run them.]
- **Class R checks**: [Named real-effect checks and owning milestones, or "none".]
- **Approved other-language tools**: [Tool, scope, approval source, reason, or "none".]
