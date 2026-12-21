# Heavy cleanup of one named startup file

Use `/memory-bank-propose --cleanup heavy architecture.md`, or an equally
explicit heavy request naming the file. Follow the [common cleanup procedure](cleanup.md)
for the single writer, proposal, approval, review, resume and handoff. Heavy
cleanup grants no commit authority. Ordinary whole-file consolidation still
uses the existing outline and batch review.

## Consolidation by topic

Pin the exact opening bytes, including uncommitted edits. Inventory direct and
subtree spans with `sections FILE`. Use `coverage FILE --rules RULES.json` to
assign every byte, including preambles, later H1s, tables, diagrams and nested
headings, to a topic and bounded batch. Review the units against the actual
source. Inventory `duplicates BANK`, `inbound FILE --root ROOT`, the journal
headroom and the owner's readers. Inspect every duplicate in scope on both
sides. Quote the verbatim baseline rule, scope and qualifying conditions for
each cross-file carry, then identify the proposed current path, heading and
wording. Verify evidence for supersession and code-derived rewording. Keep an
uncertain rule active.

Show the map, source digest, soft target, journal destinations, inbound landings
and batch boundaries for approval. In every batch, use the
[removed-rule and byte comparisons](batch-verification.md). A rule inside a
historical paragraph still needs a disposition. A table column, diagram edge,
exception, quantifier or heading can determine who must do what. Give the
independent read-only reviewer the pinned original, current homes and quotes,
and have them answer the same design questions from the new locations. Fix
correctness before proposing more condensation. Review every batch including
the last. After two failed heavy reviews of a batch, pause it for the owner.

Report the reviewed residual against the existing startup target. If further
reduction would move current design, propose relocation against the **reviewed
post-consolidation bytes** under a fresh approval. An already organized and
reviewed file can proceed directly to that proposal. A size overrun grants no
permission to move or condense knowledge.

## Mechanical relocation

Require adoption of the current-chapter contract and compatible installed
readers. A chapter qualifies when the owner names it, it holds self-contained
current design, and no tool or protocol needs that material at its original
location. Architecture subsystem design and a self-contained design chapter
in `tech-stack.md` can qualify. Keep startup-wide boundaries, the archive
registry, machine-read verification policy, commands and limits needed at
startup in their owning files.

The startup stub is the sole registry. The first approved move adds one
unfenced `<!-- tabilet:current-chapters v1 -->` line to the owner. Each owning
H2 retains its heading and meaningful introduction plus a marked pointer:

```markdown
<!-- tabilet:chapter -->
Current design: [docs/architecture/provider.md](../../docs/architecture/provider.md)
```

Use the actual repository-relative Markdown path in the label, its canonical
relative destination from the startup file, and one chapter per marked H2.
The chapter links back to its owner. Register existing unmarked stubs only as
a separately approved edit after checking their exact paths, backlinks and
current contents. An ordinary link, fenced example or neighboring document
does not enroll a file. Run `chapters FILE` to check the registration and bytes.

Pin the before-images and every proposed output in authorized scratch outside
the project. Present the preview, patch digest, byte ranges, aliases, link
changes, journal prefix hash and complete output hashes to the owner. Recheck
the fresh preview before writing. Apply the exact approved patch once:

```sh
git apply --check --whitespace=nowarn "$patch"
git apply --whitespace=nowarn "$patch"
```

Use the worktree only. Review whitespace on new chapter files, including
trailing lines and Markdown hard breaks, with the project's whitespace policy.
The patch must preserve approved CRLF and final-LF choices. A read-only
reviewer runs `relocate PLAN --verify` on the actual final files and checks
each stub, backlink, inbound anchor and cross-chapter destination. Review the
closure-style size report and journal growth separately. Use the lean journal
entry only for a verified current-to-current move. Condensing or superseding
wording uses the adopted verbatim preservation rules. On resume a complete
result needs review or handoff. Mixed bytes stop the batch for reconciliation.
