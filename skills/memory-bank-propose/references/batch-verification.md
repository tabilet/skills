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
