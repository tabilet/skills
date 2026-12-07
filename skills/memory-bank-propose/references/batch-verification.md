# Verify a consolidation batch

Run the bundled [consolidation helper](../scripts/consolidation.py) with Python 3.
These commands read local evidence and print their results. Prepare inputs in
authorized scratch space outside the scanned tree. An approved outline can
cover multiple batches. Before writing a batch, record the intended byte edits
within that scope so the independent reviewer can check them. Keep the approved plan and before-images independent
of the writer's output. Replacing them with values inferred from the after-image
would make an unintended edit appear approved.

## Literal preservation and exact edits

From the project root run `verify FILE PLAN --base COMMIT`, or use
`--before SAVED_FILE` for a dirty or non-Git baseline. Repeat for each approved
source file. When invoking from elsewhere supply `--root PROJECT` and the
actual source file path. The plan is UTF-8 JSON. For example:

```json
{
  "source": "tabilet/memory-bank/product.md",
  "before_sha256": "<64 lowercase hex digits>",
  "edits": [
    {
      "start": 120,
      "end": 280,
      "replacement": "Current rule and its evidence.\n",
      "sha256": "<SHA-256 of bytes 120 through 279>",
      "archive": "tabilet/docs/history/product-20260115.md",
      "fence_line": 17
    }
  ]
}
```

Ranges are zero-based, half-open, non-overlapping and in source order.
`fence_line` is the one-based opening line in the destination. The verifier
matches the entire literal fence body to the removed bytes, allowing the
separator needed after a final partial line. It reconstructs the complete
after-image using the exact approved UTF-8 replacements. Specify CRLF explicitly
in JSON when applicable. An empty replacement removes a preserved span.
For a pure insertion set start equal to end and omit the three archive fields.
For an approved inline link repair use `old_link` with the complete original
link in place of the three archive fields and supply the new link as replacement.
For an approved wording change in retained text, use `old_text` with the exact
original UTF-8 text and a nonblank replacement. For example, replace “the
guide above” with a link to the guide. The reviewer checks that the approved
edit is routine. Superseded knowledge still requires a literal archive or an
adopted Git reference.
A mismatch exits nonzero. For an approved Git-backed excerpt, first run the
separate `reference` check in the cleanup procedure to establish remote
reachability. Supply its returned locator as `git_reference` in place of the
three archive fields. During batch review, `verify` compares the local blob's
committed line span with the removed bytes. Its offline result verifies byte
identity only.

On success, `edit_counts` gives counts for archived spans, Git references,
link repairs, routine text edits and insertions. `review_details` identifies
each Git reference and routine text edit by its original byte range. Match
each Git range to the separate remote reachability evidence. Routine text
entries explicitly report that the original wording was not preserved.

## Anchors and links

- `anchors FILE` lists heading fragments and explicit HTML anchor IDs or names
  with occurrence counts. Add `--base COMMIT` or `--before SAVED_FILE` to show
  additions and losses. A lost occurrence exits nonzero for review. Check the
  destination meaning even when an ID survives.
- `links ROOT --base COMMIT` compares the local Git tree to current tracked
  and non-ignored untracked files. Use `--before-dir SAVED_TREE` for a complete
  saved baseline with the same relative paths, including non-Markdown targets.
  It lists added link occurrences and newly unresolved local paths or Markdown
  fragments, including links from untouched files whose target changed.
  A pre-existing broken occurrence alone does not fail the comparison.
- The scanner handles ordinary Markdown headings, duplicate GitHub-style
  fragments, explicit heading IDs, HTML anchor aliases, and local inline and
  reference links. It resolves indentation relative to each bullet or numbered
  list item so nested links and anchors are checked. Fenced examples and
  indented code blocks are literal. Compare renderer-specific
  extensions, symlink destinations and generated pages with the project's own build. Remote
  URLs are outside this offline check.

## Coverage and meaning review

Invoke `python3 -I /installed/bundle/scripts/consolidation.py` followed by the
subcommand. From the project root:

- `sections FILE` reports the direct inclusive line span, half-open raw byte
  range `[start,end)` and SHA-256. The subtree has the same start and its own
  `subtree_end_line`, `subtree_end`, `subtree_bytes` and `subtree_sha256`.
- `coverage FILE --rules RULES.json` takes `before_sha256` and an array of
  `assignments`. Each gives the direct section's starting `line`, `batch`
  and `chapter`. Set `subtree: true` to cover descendants. Every direct unit
  must be covered once. Optional `overrides` select a single assigned unit by
  `line` and direct `sha256`, with its replacement `batch`, `chapter` and
  `reason`. Review the resulting tiling against the source.
- `inbound FILE --root ROOT` reports the physical source line, original base,
  canonical target, fragment, origin and baseline resolution. Retired literal
  documents use their Source specification/status fields. For dated literal
  records, identify the source using `Source path: path` or the span's
  `Original base: path` before its literal fence. Review unknown bases and
  pre-existing breakage separately. Keep frozen inbound links landing on a
  meaningful stub. Do not edit frozen sources.
- `removed-rules PLAN --before SAVED_FILE` or `--base COMMIT` uses the same
  approved edit plan as `verify`, including its `source`, `before_sha256` and
  original `edits`. Keep those fields pinned when recording dispositions. Include every removal or rewrite. First run it with an
  empty `dispositions` array to get the candidate table. Its nonzero exit lists
  the unresolved candidates. Keep the baseline and edit ranges through fixes.
  Each candidate ID binds its source path, whole-file digest and sentence
  range. The report searches all current startup and registered chapter homes.
  Supply exactly one disposition per ID, including table and diagram text:

```json
{
  "id": "<candidate id>",
  "outcome": "kept at a quoted equal-strength home",
  "evidence": {
    "path": "docs/architecture/provider.md",
    "anchor": "retry-policy",
    "quote": "Each provider must use the same retry ceiling.",
    "reason": "The provider-wide scope and mandatory ceiling survive."
  }
}
```

Other outcomes are `restored`, `proven superseded` and `historical with evidence`.
Quote the current home or supporting project evidence and explain the scope
and strength. An exact quote under a different heading or a weaker qualifier
can pass a text lookup. The independent reviewer must reject that disposition.
A restored rule must also match the baseline quotation. A stale or duplicate
ID, missing disposition or missing citation holds the batch.

## Relocation plan and final-byte verification

`relocate PLAN --preview`, `--emit-patch OUT` and `--verify` use the same pinned
inputs. The output patch must be a new file in authorized external scratch.
Pass `--root PROJECT` if running outside the project. Example plan shape:

```json
{
  "source": "tabilet/memory-bank/architecture.md",
  "before": {"saved": "/authorized/scratch/source", "sha256": "<digest>"},
  "journal": "tabilet/docs/history/knowledge.md",
  "journal_before": {"base": "<full commit>", "sha256": "<digest>"},
  "entry_heading": "2026-12-07 Provider design relocation",
  "reason": "Keep reviewed provider design available from its startup heading.",
  "chapters": [{
    "line": 8, "start": 250, "end": 640,
    "path": "docs/architecture/provider.md", "before": null,
    "aliases": ["retry-policy"],
    "rewrites": [{"start": 380, "end": 393, "old": "tech-stack.md", "new": "../../tabilet/memory-bank/tech-stack.md"}]
  }]
}
```

Use `null` for an absent journal, and require each new chapter destination
absent. For adopted segments choose an enrolled journal part with room.
Verify the root/segment index and arrange any required directory and index
entries under the adopted journal procedure. Run `journal-size tabilet/docs/history`
before approval. Choose a unique dated entry heading. Either baseline object
can use a saved dirty image or a full local commit and digest.

Give the chapter's H2 line, first body byte after the retained introduction
and the exclusive end. Blank separator lines before the following heading
belong to the startup file. The moved body's last line terminator belongs to
the body. At EOF the body owns every remaining byte. List all moved anchor IDs
as stub aliases. Each alias lands beside the owning pointer and resolves to
one anchor in that chapter. Supply exact parsed destination-token edits in
source order, using absolute source byte offsets. The helper calculates
equivalent destinations at the new paths. Classified inline destinations
may change. All other body bytes must agree, including titles, labels, table
cells, fences, whitespace and the final byte. Links in the copied H2 title,
nested link labels (including linked images), and other unclassified forms
hold the move pending an independently reviewed preparation batch.

Approve the preview before applying. A successful verify compares the entire
actual stub, all new chapters and the journal including its original prefix,
and prints their exact hashes. Run the existing whole-project link comparison
and inspect new files with `git diff --no-index --check /dev/null CHAPTER`.
Distinguish intentional baseline whitespace from introduced whitespace and
record its disposition. Never use whitespace fixing when applying the patch.
