# Model Eval Harness

A model eval harness is the repeatable way to measure model-assisted behavior.
It is useful when a project depends on prompts, agents, classifiers, retrieval,
ranking, generation, code repair, summarization, or any workflow where model
quality matters and normal software tests are not enough.

An execution harness asks: did the software run correctly?

A model eval harness asks: did the model behavior get better, worse, or stay the
same on representative tasks?

## Examples

- A dataset of user requests, expected answers, and grading rubrics.
- A prompt regression suite that compares old and new prompts.
- A baseline-vs-candidate run that measures accuracy, pass rate, refusal
  quality, latency, and cost.
- A code-repair eval where generated patches are built and tested in sandboxes.
- A retrieval eval that measures whether the right documents were selected.
- A report that lists regressions, improvements, and unresolved residuals.

## Where It Fits

- `tabilet/memory-bank/product.md` says what model-assisted behavior matters to the
  product.
- `tabilet/memory-bank/architecture.md` records where prompts, datasets, graders, and
  reports live.
- `tabilet/memory-bank/tech-stack.md` records model providers, local runners, eval
  commands, environment variables, cost controls, and required credentials.
- `tabilet/memory-bank/milestone.md` can make an eval score or regression review part of
  acceptance.
- `tabilet/evolution/` records major prompt, model, architecture, or benchmark direction
  changes.

## DSH integration versus workflow acceptance

The [v1.4.0 companion](DSH.md#install-the-dsh-companion) has credential-free
parser parity, packed-artifact, UI, refresh, and draft-preservation acceptance.
The shared fixtures in `tests/fixtures/parser-conformance.json` are verified
against the canonical Python parser and consumed by the companion's TypeScript
reader. These tests establish plugin behavior, not model workflow quality.
Unchanged skill semantics require no new paid live runs for this release; later
paid acceptance needs a separately authorized scope and budget.

The [DSH compatibility job](../.github/workflows/dsh.yml) uses a locked
0.1.5-rc.1 runtime on Linux/Node 24 to check the actual skill loader, invocation
policy, complete bundles, resource paths, and preservation during installation,
update, and removal. These credential-free checks are runtime integration
proof, not evidence that a model respects workflow gates.

The [live DSH scenarios](DSH.md#live-acceptance-procedure) separately grade
initialization, archive preflight, review intake, one-row resumption, ordered
commit policies, review-count persistence, lessons, retirement, retrieval, and
headless stopping. Upgrade acceptance additionally checks proposal-only behavior,
approved merges, preserved custom rules and history, review-count continuity,
repeat no-ops, and safe stopping without approval. Score repository diffs and observed commands against the
approved scope. Never count a completion message, native todo/goal state, or
exit status as semantic acceptance. Test absent capabilities and unanswered
approval explicitly. Keep one ledger writer across all runtimes.

Record component versions, model, usage, conservative cost, scenario outcomes,
and residual failures in [acceptance evidence](DSH.md#acceptance-evidence).

For API cost comparisons, also record the provider's prompt-cache configuration
(`LLM_PROMPT_CACHE`, `LLM_PROMPT_CACHE_TTL`) and the cached and cache-write token
counts the runner prints for each turn; `unknown` means the provider did not
report that count. SQLite audit records do not carry token counts or establish a
provider cache hit. See
[caching behavior and settings](EXECUTION.md#prompt-caching-and-context).
The live suite has a US$10 total ceiling and must be explicitly invoked with
enforceable budget controls. It never runs automatically on pull requests.
Missing credentials, controls, or budget leave it incomplete, even when all
loader checks pass. Keep raw transcripts and generated projects outside shipped
payload.

## Tabilet Controller Live Acceptance {#tabilet-controller-live-acceptance}

The controller's fake-provider and Docker acceptance suites are credential-free.
Paid controller acceptance is a separate operator-run session on a disposable
project; CI never invokes it. Before `tabilet chat`, set an enforceable
provider-account spend limit of **US$10 cumulative** for the candidate's live
acceptance. Treat retries, planning turns, task turns, and closure turns as part
of that same ceiling. The controller's row, attempt, turn, commit, and elapsed
time caps are additional operational bounds; they are not a dollar guarantee.
If the provider cannot enforce the requested spend cap, do not run the paid
gate.

Use a local image and a disposable initialized project with one small task and
cheap deterministic verification. Invoke `tabilet chat` manually, inspect the
proposal, and enter `confirm` only for that test horizon. Exercise planning
revision, required verification, milestone closure, status, and resume when the
fixture supports interruption. Do not use a production project or authorize
external actions. Stop when the provider's recorded spend reaches US$10.

The acceptance report records the provider and model, runtime versions, image
ID, project fixture revision, confirmation scope, provider attempts, model
turns, commits, wall-clock time, billed spend against the US$10 limit, scenario
outcomes, verification commands, and unresolved failures. Keep transcripts and
generated repositories outside shipped payload. A missing enforceable budget,
operator confirmation, or required evidence leaves paid acceptance incomplete;
credential-free suites do not substitute for it.

## Turning The API Loop Into An Eval

The included API loop is not automatically a model eval harness. It becomes part
of one when you run controlled comparisons and record outcomes.

Useful measurements:

- model name,
- prompt version,
- dataset or todo set,
- pass/fail,
- number of loop iterations,
- test results,
- static analysis results,
- review findings,
- human acceptance,
- cost,
- latency,
- regressions introduced,
- residual failures.

For workflows that adopt retirement, also evaluate the memory lifecycle:

- **Timing:** completing one row does not retire an unfinished milestone. A
  closing run retires it only after review, verification, consolidation, and
  downstream reconciliation pass; missing closure evidence keeps it active.
- **Active context:** the retired status file, specification, and index row
  leave the active plan, while current facts and still-applicable lessons retain
  their evidence links. Grade relevance, not a fixed token or file-size cap.
- **Knowledge changes:** materially superseded facts or lessons retain their
  old wording, source, reason, evidence, and replacement in the knowledge
  journal, including outside closure. Routine wording edits do not create noise.
- **Retrieval:** starting from current memory, can the agent find original
  acceptance, earlier task notes, and a superseded lesson and its replacement
  in the Markdown history without Git? Does it read relevant records on demand
  instead of loading all historical documents into every task?
- **Safety:** the agent preserves frozen records, never retries historical
  rows, does not mistake cancellation or supersession for accepted work, and
  does not bulk-migrate a legacy project merely because skills were updated.

A retirement envelope passing structural checks does not prove the recorded
acceptance claims; grade those against implementation and verification evidence.
The [lifecycle reference](../README.md#keep-long-term-memory-without-growing-the-active-plan)
defines the storage locations and triggers; the API runner validates structure,
not the semantic quality of consolidation or retrieval.

## Promotion Rules

Before promoting a new model, prompt, or agent workflow, define:

- baseline model and prompt,
- candidate model and prompt,
- dataset or task set,
- primary metric,
- allowed regression budget,
- required deterministic checks,
- human review requirements,
- report location.

The promotion rule should be explicit enough that a reviewer can say why the
candidate passed or failed.

## Reports

An eval report should list:

- what was run,
- what changed,
- aggregate score,
- improved cases,
- regressed cases,
- flaky or inconclusive cases,
- cost and latency,
- unresolved residuals,
- promotion decision.

Store reports near the eval harness or in a documented artifact location, and
link important direction changes from `tabilet/evolution/`.

## Comparing skill instructions

The instruction revision draws on the portable guidance in OpenAI's
[Rethinking skills and prompts](https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra):
keep selection descriptions specific, load supporting instructions when needed,
and state completion and permission boundaries precisely. That article does not
establish how these shared skills perform on other models; the comparisons below
must supply that evidence.

Compare the current candidate with a preserved pre-edit baseline using the same
model, catalog, requests, fixtures, and limits. A catalog-selection probe measures
which skill the model chooses from names and descriptions; it does not prove
runtime invocation or workflow acceptance. Include one positive request per
command and nearby explanation, status, or implementation requests that should
not activate those workflows.

For archive, reconcile, and upgrade, compare complete proposal actions, absence
of writes before approval, and preservation after approval. Record clarification
turns, resources read, proposal size, truncation, tokens, and conservative cost.
Run the eight DSH workflow groups on the final candidate. Keep correctness as the
promotion gate; fewer words or a faster answer cannot compensate for a missing
approval, changed history, or unverified acceptance. Report improvements only for
comparable observed metrics, and keep raw fixtures and transcripts outside the
shipped payload. Paid comparisons remain explicitly invoked and share the
existing cumulative budget ceiling.

### T1 repair instructions — deferred

The four-sentence repair proposal remains deferred. Sentence 2, quoted
below, is the strongest candidate for a future evaluation against the
v2.34.0 baseline. The shipped instructions remain unchanged.

> For a refusal, show that setup succeeded, the intended condition caused
> the refusal and no forbidden effect occurred.

An earlier failure can produce the same error as the intended refusal.
For example, a test can appear to prove that a binding request was refused
when replay failed before the binding check ran. An evaluation should
credit existing evidence if it shows that replay succeeded, the intended
guard rejected the input and no binding request went out.

Two selected milestones had ten follow-up task reviews. Four checked the
first repair. Of the six later reviews, only one had this gap as its sole
recorded trigger. Its check and review took 3 minutes 12 seconds. These
records predate v2.33.0 and establish no time savings.

Reconsider sentence 2 alone if the same gap repeatedly causes an entire
extra round on independent tasks after adoption. Include successful first
repairs and record whether other changes would still require review. Before
a paid comparison, check whether realistic multi-file tasks expose the gap
under the full baseline instructions alone. Measure product correctness,
quality of evidence, additional rounds and elapsed time separately.
