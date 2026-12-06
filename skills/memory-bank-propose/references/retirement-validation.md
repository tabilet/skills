# Validate a retirement before publishing

Before publishing an ordinary or cleanup retirement, finish recording the
closing evidence and prepare the candidate in disposable storage under its
final `status-*`, `amend-*`, or `option-*` filename. Prepare the matching
history index in disposable storage. Validate every record in the retirement
batch with the host's Python 3.9+ interpreter.

```sh
python3 -I -B "<absolute-checker-path>" --index "<candidate-index-path>" -- "<candidate-path>"
```

Resolve the checker under `scripts/validate_retirement.py` in the retiring
skill's loaded bundle. If retirement is delegated, the coordinator gives the
executor the absolute checker path and its SHA-256 from that bundle. Verify
that digest before running the checker. Require exit status zero and record
the checker path and SHA-256 and the reported candidate SHA-256 in the closure
report or commit message. Never edit, bypass or substitute the checker, or
hand-validate in its place.

The checker runs the strict envelope reader and the historical reader on the
candidate without corrections. It rejects every reader error. The checker
reports `recorded review limit approval is ambiguous or unsupported` as a
warning. All other blockers stop retirement, including conflicts in review
evidence and counters. The strict envelope still requires approval provenance
for limits above 10 and a closing-review count within the recorded limit.
Until the reader is fixed, a record with this warning makes the stock API
runner exit 11 for invalid status/history. The status and horizon tools report
that history needs review, and the index projects Review as `unverified`.
If the project declares the stock projection as a required Retirement reader,
the different projected value counts as a rejection and holds retirement.

When this warning appears, confirm that `Review limit approval` names the
actual human approval and the same ceiling as `Review limit`. Confirm that
nothing later in the retained status negates, conditions, or withdraws that
approval. If either check fails or cannot be confirmed, hold retirement and
ask the owner. Never reword approval evidence to clear the warning.

The index preview checks that there is exactly one matching row and that its
ID, outcome, date, and record link agree with the envelope. Compare both
retained documents with their complete final sources and run any additional
declared reader previews. In a cleanup proposal, use a clearly marked draft
source for a prospective owner disposition. After approval, validate the final
bytes with the actual owner decision before applying the approved retirements.

## Correct a rejected candidate

If validation fails, correct the candidate envelope from the recorded evidence
when the problem is in the envelope. If a reader error or blocker comes from
retained text, correct the wording in the active source, then restage its
literal copy and recheck it. State the recorded closing review's count, limit,
and verdict together in one sentence. Keep earlier adverse results and label
them by iteration. Never delete or alter recorded evidence, outcomes,
counters, or `[+]` rows to satisfy the reader. If the source records a real
conflict or the affected text is in rows cleanup may not change, hold the
retirement and ask the owner. Make other cleanup corrections within the
approved actions. Otherwise revise the proposal or hold the retirement.

Run the checker again under the existing permissions and applicable limits.
If Python 3.9 or later, the checker, or permission to run it is unavailable,
report the gap and hold the affected retirement and its dependants. Keep the
active sources and the recorded review counter.

## Verify the published bytes

Write the checked history record and verify its actual bytes before removing
active sources. For each recheck, give `--index` the same disposable index
used in the final preview, or the live index once its matching row has been
written. Reuse the validated digest with `--expect-sha256 <digest>`
before `--`. Where the governing policy calls for a commit or amend, also
read the staged blob with `git show ":<repository-relative-history-path>"`
into a disposable file outside the worktree with the final basename. Check
it with the same digest. Require both the Git read and the checker to succeed.
If Git normalized CRLF to LF, compare the bytes and confirm that replacing
CRLF with LF accounts for the entire difference. Validate the staged bytes
afresh, with the index preview, and record their own digest. Hold on any other
difference until it is reconciled and the changed candidate has a fresh preview.
Keep each active source until every record required for its retirement passes.
Recheck the staged digest after restaging and before committing or amending.
After committing, verify the recorded digest from `git show HEAD:<repository-relative-history-path>`.
If a hook changed the committed blob, report the mismatch and hold closure
and its dependants until the record is reconciled under the commit policy.
